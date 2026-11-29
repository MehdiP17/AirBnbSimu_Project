"""Simulateur : Airbnb ou bail classique ? (squelette branché sur l'API)."""
import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")
COMMISSION = 0.20  # commission de la conciergerie

st.set_page_config(page_title="Simulateur", page_icon="🏠")
st.title("🏠 Airbnb ou bail classique ?")

with st.form("logement"):
    arrondissement = st.number_input("Arrondissement", 1, 20, 11)
    pieces = st.number_input("Pièces", 1, 10, 2)
    surface = st.number_input("Surface (m²)", 5.0, 500.0, 40.0)
    capacite = st.number_input("Voyageurs", 1, 16, 4)
    equipements = st.multiselect("Équipements", ["wifi", "lave-linge", "balcon", "ascenseur", "climatisation"])
    loyer = st.number_input("Loyer mensuel en bail classique (€)", 0.0, 10000.0, 1200.0)
    envoyer = st.form_submit_button("Simuler")

if envoyer:
    donnees = {
        "arrondissement": int(arrondissement),
        "pieces": int(pieces),
        "surface_m2": float(surface),
        "capacite": int(capacite),
        "equipements": equipements,
    }
    try:
        reponse = requests.post(f"{API_URL}/predict", json=donnees, timeout=5)
        reponse.raise_for_status()
        resultat = reponse.json()
    except requests.RequestException as erreur:
        st.error(f"API injoignable ({API_URL}) : {erreur.__class__.__name__}")
        st.stop()

    prix = resultat["prix_nuit"]
    st.metric("Prix estimé par nuit", f"{prix:.0f} €")
    if resultat.get("modele") == "provisoire":
        st.caption("⚠️ Prix provisoire : le vrai modèle n'est pas encore branché.")

    # Verdict d'EXEMPLE : 3 scénarios d'occupation (prudent / central / favorable)
    st.subheader("Revenu mensuel net (exemple)")
    scenarios = {"Prudent": 0.72, "Central": 0.50, "Favorable": 0.305}
    nets = {nom: prix * 30 * taux * (1 - COMMISSION) for nom, taux in scenarios.items()}
    colonnes = st.columns(3)
    for col, (nom, net) in zip(colonnes, nets.items()):
        verdict = "Airbnb ✅" if net > loyer else "Bail classique 🏠"
        col.metric(f"{nom} ({scenarios[nom]:.0%} d'occupation)", f"{net:.0f} €/mois", f"{net - loyer:+.0f} € vs bail")
        col.caption(verdict)

    tableau = pd.DataFrame({"Airbnb net": nets, "Bail classique": {n: loyer for n in nets}})
    st.bar_chart(tableau)
