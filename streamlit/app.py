"""Page d'accueil Streamlit : vérifie que l'application et l'API répondent."""
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Airbnb ou bail classique ?", page_icon="🏠")
st.title("Airbnb ou bail classique ?")
st.write("Bonjour ! L'application Streamlit tourne.")

try:
    reponse = requests.get(f"{API_URL}/health", timeout=3)
    st.success(f"API joignable : {reponse.json()}")
except requests.RequestException as erreur:
    st.warning(f"API injoignable ({API_URL}) : {erreur.__class__.__name__}")
