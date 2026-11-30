import bz2
import os
import pickle

import requests
import streamlit as st

TMDB_URL = "https://api.themoviedb.org/3/movie/{}"
POSTER_BASE = "https://image.tmdb.org/t/p/w500/"
PLACEHOLDER = "https://placehold.co/500x750?text=No+Poster"


def get_api_key():
    """Read the TMDB key from Streamlit secrets or an environment variable.
    The key is never stored in the code."""
    try:
        return st.secrets["TMDB_API_KEY"]
    except Exception:
        return os.environ.get("TMDB_API_KEY")


@st.cache_resource
def load_data():
    """Load the movies table and the compressed similarity matrix once per server."""
    with open("movies.pkl", "rb") as f:
        movies = pickle.load(f)
    with bz2.BZ2File("similarity.pkl.bz2", "rb") as f:
        similarity = pickle.load(f)
    return movies, similarity


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def fetch_poster(movie_id):
    """Return the poster URL for a TMDB movie id, or a placeholder on any failure."""
    api_key = get_api_key()
    if not api_key:
        return PLACEHOLDER
    try:
        response = requests.get(
            TMDB_URL.format(movie_id),
            params={"api_key": api_key, "language": "en-US"},
            timeout=5,
        )
        response.raise_for_status()
        poster_path = response.json().get("poster_path")
        return POSTER_BASE + poster_path if poster_path else PLACEHOLDER
    except requests.exceptions.RequestException as e:
        print(f"Error fetching poster for {movie_id}: {e}")
        return PLACEHOLDER


def recommend(movie, movies, similarity, k=5):
    """Return the k movies with the highest cosine similarity to the selected one."""
    movie_index = movies[movies["title"] == movie].index[0]
    distances = similarity[movie_index]
    # Skip position 0: the most similar movie is always the movie itself.
    top_matches = sorted(enumerate(distances), reverse=True, key=lambda x: x[1])[1 : k + 1]

    names, posters = [], []
    for idx, _score in top_matches:
        row = movies.iloc[idx]
        names.append(row["title"])
        posters.append(fetch_poster(row["id"]))
    return names, posters


st.title("Movie Recommender System")

movies, similarity = load_data()

if not get_api_key():
    st.info("Posters are disabled: no TMDB_API_KEY is set. Recommendations still work.")

selected_movie_name = st.selectbox("Select a movie you like:", movies["title"].values)

if st.button("Recommend"):
    names, posters = recommend(selected_movie_name, movies, similarity)
    for col, name, poster in zip(st.columns(len(names)), names, posters):
        with col:
            st.text(name)
            st.image(poster)
