from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import requests

app = FastAPI(title="Webfloox API")


class Movie(BaseModel):
    title: str
    year: str
    rated: str
    released: str
    runtime: str
    genre: str
    director: str
    writer: str
    actors: str
    plot: str
    language: str
    country: str
    awards: str
    poster: str
    ratings: list
    metascore: str
    imdbRating: str
    imdbVotes: str
    imdbID: str
    type: str
    dvd: str
    boxOffice: str
    production: str
    website: str
    response: str


@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <!DOCTYPE html>
    <html lang="ar" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Webfloox - البحث عن الأفلام</title>
        <style>
            body {
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
                background-color: #0f172a;
                color: #f8fafc;
                margin: 0;
                padding: 40px 20px;
                display: flex;
                flex-direction: column;
                align-items: center;
            }
            .container {
                max-width: 650px;
                width: 100%;
                background: #1e293b;
                padding: 30px;
                border-radius: 16px;
                box-shadow: 0 10px 25px rgba(0, 0, 0, 0.4);
            }
            h1 { margin-top: 0; text-align: center; color: #38bdf8; }
            .search-box {
                display: flex;
                gap: 10px;
                margin: 25px 0;
            }
            input {
                flex: 1;
                padding: 12px 16px;
                border-radius: 8px;
                border: 1px solid #334155;
                background: #0f172a;
                color: #fff;
                font-size: 16px;
                direction: ltr;
            }
            button {
                padding: 12px 24px;
                border: none;
                border-radius: 8px;
                background: #0284c7;
                color: white;
                font-size: 16px;
                font-weight: bold;
                cursor: pointer;
            }
            button:hover { background: #0369a1; }
            .movie-card {
                display: none;
                gap: 20px;
                margin-top: 25px;
                padding-top: 25px;
                border-top: 1px solid #334155;
                align-items: flex-start;
            }
            .movie-card img {
                width: 160px;
                border-radius: 10px;
                object-fit: cover;
            }
            .movie-info { flex: 1; direction: ltr; text-align: left; }
            .movie-info h2 { margin: 0 0 10px; color: #f8fafc; }
            .movie-info p { margin: 6px 0; color: #cbd5e1; line-height: 1.5; }
            .error { color: #f87171; text-align: center; margin-top: 15px; }
            .footer-links {
                margin-top: 25px;
                text-align: center;
                font-size: 14px;
            }
            .footer-links a { color: #38bdf8; text-decoration: none; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Webfloox</h1>
            <p style="text-align: center; color: #94a3b8;">أدخل معرّف الفيلم (IMDb ID) لعرض بياناته</p>

            <div class="search-box">
                <input type="text" id="movieId" placeholder="مثال: tt3896198" value="tt3896198">
                <button onclick="fetchMovie()">بحث</button>
            </div>

            <div id="error" class="error"></div>

            <div id="movieCard" class="movie-card">
                <img id="poster" src="" alt="Movie Poster">
                <div class="movie-info">
                    <h2 id="title"></h2>
                    <p><strong>Year:</strong> <span id="year"></span></p>
                    <p><strong>Genre:</strong> <span id="genre"></span></p>
                    <p><strong>IMDb Rating:</strong> <span id="rating"></span></p>
                    <p><strong>Plot:</strong> <span id="plot"></span></p>
                </div>
            </div>

            <div class="footer-links">
                <a href="/docs">فتح واجهة المطورين (Swagger API Docs)</a>
            </div>
        </div>

        <script>
            async function fetchMovie() {
                const id = document.getElementById('movieId').value.trim();
                const errorEl = document.getElementById('error');
                const cardEl = document.getElementById('movieCard');
                errorEl.textContent = '';
                cardEl.style.display = 'none';

                if (!id) {
                    errorEl.textContent = 'يرجى إدخال معرّف الفيلم أولاً.';
                    return;
                }

                try {
                    const res = await fetch(`/movies/${encodeURIComponent(id)}`);
                    const data = await res.json();

                    if (!res.ok) {
                        errorEl.textContent = data.detail || 'لم يتم العثور على الفيلم';
                        return;
                    }

                    document.getElementById('title').textContent = data.Title || '';
                    document.getElementById('year').textContent = data.Year || '';
                    document.getElementById('genre').textContent = data.Genre || '';
                    document.getElementById('rating').textContent = data.imdbRating || 'N/A';
                    document.getElementById('plot').textContent = data.Plot || '';
                    document.getElementById('poster').src = (data.Poster && data.Poster !== 'N/A') ? data.Poster : '';
                    cardEl.style.display = 'flex';
                } catch (err) {
                    errorEl.textContent = 'حدث خطأ أثناء الاتصال بالخادم.';
                }
            }
        </script>
    </body>
    </html>
    """


@app.get("/movies/{movie_id}")
def read_movie(movie_id: str):
    api_key = "bc442c47"
    url = f"http://www.omdbapi.com/?i={movie_id}&apikey={api_key}"

    try:
        response = requests.get(url)
        response.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Error fetching movie details: {e}")

    movie_data = response.json()
    if movie_data.get("Response", "False") == "False":
        raise HTTPException(status_code=404, detail="Movie not found")

    return movie_data


@app.get("/movies/{movie_id}/image")
def read_movie_image(movie_id: str):
    api_key = "bc442c47"
    movies_images_url = f"http://img.omdbapi.com/?i={movie_id}&apikey={api_key}"
    return {"image_url": movies_images_url}
