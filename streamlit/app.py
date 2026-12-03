"""Page d'accueil Streamlit : vérifie que l'application et l'API répondent."""
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")


# Configuration de l'application
st.set_page_config(
    page_title="Simulateur immobilier",
    page_icon="🏡",
    layout="wide"
)

# Définition des pages
accueil = st.Page(
    "pages/Accueil.py",
    title="Accueil",
    icon="🏡",
    default=True
)

courte_duree = st.Page(
    "pages/0_La location courte durée.py",
    title="Location courte durée",
    icon="🏠"
)

bail_classique = st.Page(
    "pages/1_La location bail classique.py",
    title="Location bail classique",
    icon="🔑"
)

simulateur = st.Page(
    "pages/2_Simulateur de revenu.py",
    title="Simulateur",
    icon="📊"
)

# Création du menu de navigation
navigation = st.navigation([
    accueil,
    courte_duree,
    bail_classique,
    simulateur
])

# Lancement de la page sélectionnée
navigation.run()



