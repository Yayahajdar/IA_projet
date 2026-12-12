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


def fetch_now_playing_movies(api_key):
    url = "https://api.themoviedb.org/3/movie/now_playing"
    response = requests.get(url, params={"api_key": api_key}, timeout=10)
    if response.status_code != 200:
        return []

    movies = []
    for movie in response.json().get('results', []):
        poster_url = f"{IMAGE_BASE_URL}{movie['poster_path']}" if movie.get('poster_path') else None
        movies.append({
            'id': movie.get('id'),
            'title': movie.get('title'),
            'release_date': movie.get('release_date'),
            'poster_url': poster_url,
            'overview': movie.get('overview')
        })
    return movies


def get_movie_full_context(movie_id, api_key):
    base_url = f"https://api.themoviedb.org/3/movie/{movie_id}"
    res = requests.get(base_url, params={"api_key": api_key}, timeout=10)
    if res.status_code != 200:
        return None, [], []

    movie = res.json()
    movie['poster_url'] = f"{IMAGE_BASE_URL}{movie['poster_path']}" if movie.get('poster_path') else None

    # Similar Movies
    sim_res = requests.get(f"{base_url}/similar", params={"api_key": api_key}, timeout=10)
    similar_movies = sim_res.json().get('results', [])[:8] if sim_res.status_code == 200 else []

    # Recommended Movies
    rec_res = requests.get(f"{base_url}/recommendations", params={"api_key": api_key}, timeout=10)
    recommended_movies = []
    if rec_res.status_code == 200:
        for rmovie in rec_res.json().get('results', [])[:8]:
            rmovie['poster_url'] = f"{IMAGE_BASE_URL}{rmovie['poster_path']}" if rmovie.get('poster_path') else None
            recommended_movies.append(rmovie)

    return movie, similar_movies, recommended_movies


@app.route("/")
def read_root():
    df = fetch_current_month_movies_to_df_with_posters(TMDB_API_KEY)
    movies_list = df.to_dict(orient="records") if not df.empty else []
    now_movies = fetch_now_playing_movies(TMDB_API_KEY)
    user = {"username": session["username"]} if "username" in session else None
    return render_template(
        "index.html",
        movies=movies_list,
        now_movies=now_movies,
        user=user,
        user_id=session.get("user_id", "")
    )


@app.route("/search_movie", methods=["GET", "POST"])
@app.route("/search_movie/", methods=["GET", "POST"])
def search_movie():
    movie_id = request.args.get("id") or request.form.get("id")
    title = (request.args.get("title") or request.form.get("title") or "").strip()

    if not movie_id and title:
        search_res = requests.get(
            "https://api.themoviedb.org/3/search/movie",
            params={"api_key": TMDB_API_KEY, "query": title},
            timeout=10
        )
        if search_res.status_code == 200 and search_res.json().get("results"):
            movie_id = search_res.json()["results"][0]["id"]

    if not movie_id:
        return redirect(url_for("read_root"))

    movie, similar_movies, recommended_movies = get_movie_full_context(movie_id, TMDB_API_KEY)
    if not movie:
        return redirect(url_for("read_root"))

    return render_template(
        "movie_details.html",
        movie=movie,
        movies=similar_movies,
        moviesr=recommended_movies
    )


@app.route("/toggle-like", methods=["POST"])
def toggle_like():
    return ("", 204)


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
