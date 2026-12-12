from flask import Flask, request, render_template, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2
import psycopg2.extras
import pandas as pd
import requests
from datetime import datetime
from calendar import monthrange
import os

app = Flask(__name__)
app.secret_key = 'A2310!'

TMDB_API_KEY = os.getenv('TMDB_API_KEY', 'b7cd3340a794e5a2f35e3abb820b497f')
IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"


def get_db_connection():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return psycopg2.connect(database_url)
    username = 'postgres'
    password = 'A2310'
    hostname = 'localhost'
    db = 'netfloox'
    sslmode = "require"
    conn_string = f"host={hostname} dbname={db} user={username} password={password} sslmode={sslmode}"
    return psycopg2.connect(conn_string)


def init_db():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(100) UNIQUE NOT NULL,
                password TEXT NOT NULL,
                email VARCHAR(150) UNIQUE NOT NULL
            );
        """)
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print("Database init warning:", e)


init_db()


def fetch_current_month_movies_to_df_with_posters(api_key):
    base_url = "https://api.themoviedb.org/3"
    current_date = datetime.now()
    year = current_date.year
    month = current_date.month

    start_date = f"{year}-{month:02d}-01"
    end_of_month_day = monthrange(year, month)[1]
    end_date = f"{year}-{month:02d}-{end_of_month_day}"

    discover_url = f"{base_url}/discover/movie?api_key={api_key}&primary_release_date.gte={start_date}&primary_release_date.lte={end_date}"

    response = requests.get(discover_url, timeout=10)
    if response.status_code != 200:
        return pd.DataFrame()

    movies = response.json().get('results', [])

    movie_details_list = []
    for movie in movies:
        poster_url = f"{IMAGE_BASE_URL}{movie['poster_path']}" if movie.get('poster_path') else None
        movie_details_list.append({
            'id': movie.get('id'),
            'title': movie.get('title'),
            'release_date': movie.get('release_date'),
            'poster_url': poster_url,
            'overview': movie.get('overview')
        })

    return pd.DataFrame(movie_details_list)


def search_tmdb_movies(query, api_key):
    base_url = "https://api.themoviedb.org/3/search/movie"
    response = requests.get(base_url, params={"api_key": api_key, "query": query}, timeout=10)
    if response.status_code != 200:
        return []

    results = []
    for movie in response.json().get('results', []):
        poster_url = f"{IMAGE_BASE_URL}{movie['poster_path']}" if movie.get('poster_path') else None
        results.append({
            'id': movie.get('id'),
            'title': movie.get('title'),
            'release_date': movie.get('release_date'),
            'poster_url': poster_url,
            'overview': movie.get('overview')
        })
    return results


def fetch_movie_details(movie_id, api_key):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}"
    response = requests.get(url, params={"api_key": api_key}, timeout=10)
    if response.status_code != 200:
        return None
    data = response.json()
    data['poster_url'] = f"{IMAGE_BASE_URL}{data['poster_path']}" if data.get('poster_path') else None
    return data


@app.route("/")
def read_root():
    df = fetch_current_month_movies_to_df_with_posters(TMDB_API_KEY)
    movies_list = df.to_dict(orient="records") if not df.empty else []
    return render_template("index.html", movies=movies_list)


@app.route("/search", methods=["GET", "POST"])
@app.route("/search_movie", methods=["GET", "POST"])
def search():
    query = (
        request.form.get("query")
        or request.form.get("movie_name")
        or request.form.get("search")
        or request.args.get("query")
        or request.args.get("q")
        or ""
    ).strip()

    if not query:
        return redirect(url_for("read_root"))

    movies_list = search_tmdb_movies(query, TMDB_API_KEY)
    return render_template("index.html", movies=movies_list, query=query)


@app.route("/movie/<int:movie_id>")
@app.route("/movie_details/<int:movie_id>")
@app.route("/movie_details")
@app.route("/movie_details.html")
def movie_details(movie_id=None):
    if movie_id is None:
        movie_id = request.args.get("id") or request.args.get("movie_id")

    movie = fetch_movie_details(movie_id, TMDB_API_KEY) if movie_id else None
    return render_template("movie_details.html", movie=movie)


@app.route('/users', methods=['GET'])
def get_users():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    cur.execute('SELECT * FROM users;')
    users = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify([dict(user) for user in users]), 200


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        password_hash = generate_password_hash(password)

        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO users (username, password, email) VALUES (%s, %s, %s)", (username, password_hash, email))
            conn.commit()
            flash('Signup successful. Please login.')
            return redirect(url_for('login'))
        except Exception as e:
            conn.rollback()
            flash('Signup failed. Please try again.')
            print(e)
        finally:
            cur.close()
            conn.close()
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        try:
            cur.execute("SELECT * FROM users WHERE username = %s", (username,))
            user = cur.fetchone()
            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                session['username'] = username
                return redirect(url_for('read_root'))
            else:
                flash('Invalid username or password')
        except Exception as e:
            flash('An error occurred. Please try again.')
            print(e)
        finally:
            cur.close()
            conn.close()
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    return redirect(url_for('read_root'))


@app.route('/home')
def home():
    return 'Welcome! You are logged in.'


@app.route('/index')
def index():
    return redirect(url_for('read_root'))


if __name__ == '__main__':
    app.run(debug=True)

