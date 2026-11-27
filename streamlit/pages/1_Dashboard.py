"""Dashboard : vue d'ensemble du marché (données de démonstration tant que la base est vide)."""
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

sys.path.append(str(Path(__file__).resolve().parent.parent))  # pour importer demo_data.py
from demo_data import demo_listings

st.set_page_config(page_title="Dashboard", page_icon="📊", layout="wide")
st.title("📊 Dashboard — Airbnb ou bail classique ?")
st.warning("Données de DÉMONSTRATION (fictives) : elles seront remplacées par celles de Supabase.")

# --- État de la base (information seulement) ---
DB_URL = os.getenv("SUPABASE_DB_URL")
if not DB_URL:
    st.sidebar.info("Base : SUPABASE_DB_URL non défini.")
else:
    try:
        with create_engine(DB_URL).connect() as cx:
            nb = pd.read_sql(text("SELECT COUNT(*) AS n FROM listings"), cx)["n"][0]
        st.sidebar.success(f"Base connectée : {int(nb)} logements.")
    except Exception as erreur:
        st.sidebar.warning(f"Base injoignable ou vide : {erreur.__class__.__name__}")

df = demo_listings()

# --- Filtre ---
arrs = st.sidebar.multiselect("Arrondissements", sorted(df["arrondissement"].unique()),
                              default=sorted(df["arrondissement"].unique()))
df = df[df["arrondissement"].isin(arrs)]
if df.empty:
    st.info("Choisis au moins un arrondissement.")
    st.stop()

# --- Chiffres clés ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Logements", len(df))
c2.metric("Prix médian / nuit", f"{df['prix_nuit'].median():.0f} €")
c3.metric("Revenu Airbnb net (central)", f"{df['net_central'].median():.0f} €/mois")
c4.metric("Airbnb plus rentable", f"{df['airbnb_gagne'].mean():.0%} des cas")

# --- Graphiques ---
g1, g2 = st.columns(2)
with g1:
    st.subheader("Prix médian par nuit (€)")
    st.bar_chart(df.groupby("arrondissement")["prix_nuit"].median())
with g2:
    st.subheader("Airbnb net vs bail classique (€/mois, médianes)")
    st.bar_chart(df.groupby("arrondissement")[["net_central", "loyer_bail_mois"]].median()
                 .rename(columns={"net_central": "Airbnb (central)", "loyer_bail_mois": "Bail classique"}))

st.subheader("Part des logements où Airbnb gagne, par arrondissement")
st.bar_chart(df.groupby("arrondissement")["airbnb_gagne"].mean())

with st.expander("Voir les données"):
    st.dataframe(df, width="stretch")
