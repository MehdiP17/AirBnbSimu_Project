"""Accès à la base Supabase : connexion et requêtes (résultats mis en cache)."""
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()  # lit le .env en local ; dans Docker, les variables viennent de --env-file

# Type de logement (T1, T2, ...) déduit du nombre de pièces
SQL_TYPE = "CASE WHEN l.rooms >= 5 THEN 'T5+' ELSE 'T' || (l.rooms + 1) END"
ANNEE_LOYERS = 2025
CHEMIN_GEOJSON = Path(__file__).resolve().parent / "arrondissements.geojson"


@st.cache_resource
def get_engine():
    """Une seule connexion partagée par toute l'application."""
    url = os.environ["SUPABASE_CONNECTION_STRING"]
    url = url.replace("postgres://", "postgresql://", 1)
    url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return create_engine(url, pool_pre_ping=True)


@st.cache_data(ttl=3600, show_spinner="Chargement des données…")
def lire(sql: str) -> pd.DataFrame:
    """Exécute une requête et garde le résultat 1 h en mémoire (clé = texte de la requête)."""
    return pd.read_sql(text(sql), get_engine())


# ---------- Annonces Airbnb ----------
def annonces_par_mois() -> pd.DataFrame:
    return lire(f"""
        SELECT l.district AS arrondissement,
               s.checkin_month AS mois,
               {SQL_TYPE} AS type_logement,
               COUNT(s.price) AS nb_annonces,
               SUM(s.price) AS total_prix
        FROM listing_snapshots s JOIN listings l ON l.listing_id = s.listing_id
        GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
    """)


def prix_nuitee() -> pd.DataFrame:
    return lire(f"""
        SELECT l.district AS arrondissement,
               {SQL_TYPE} AS type_logement,
               s.price
        FROM listing_snapshots s JOIN listings l ON l.listing_id = s.listing_id
        WHERE s.price IS NOT NULL
    """)


def carte_annonces() -> pd.DataFrame:
    return lire(f"""
        SELECT l.listing_id,
               l.latitude,
               l.longitude,
               l.district AS arrondissement,
               {SQL_TYPE} AS type_logement,
               AVG(s.price) AS prix_moyen
        FROM listing_snapshots s JOIN listings l ON l.listing_id = s.listing_id
        WHERE s.snapshot_date = (SELECT MAX(snapshot_date) FROM listing_snapshots)
        GROUP BY 1, 2, 3, 4, 5
    """)


def volume_prix() -> pd.DataFrame:
    return lire(f"""
        SELECT l.district AS arrondissement,
               {SQL_TYPE} AS type_logement,
               COUNT(DISTINCT l.listing_id) AS nb_logements,
               AVG(s.price) AS prix_moyen
        FROM listing_snapshots s JOIN listings l ON l.listing_id = s.listing_id
        WHERE s.snapshot_date = (SELECT MAX(snapshot_date) FROM listing_snapshots)
        GROUP BY 1, 2
    """)



def equipements() -> pd.DataFrame:
    return lire("""
        SELECT a.name AS nom,
               COUNT(*) AS nb_logements,
               ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM listings), 1) AS pct
        FROM listing_amenities la JOIN amenities a ON a.amenity_id = la.amenity_id
        GROUP BY a.name ORDER BY nb_logements DESC LIMIT 10
    """)


# ---------- Loyers de référence ----------
def loyers(annee: int = ANNEE_LOYERS) -> pd.DataFrame:
    return lire(f"""
        SELECT n.district AS arrondissement,
               n.neighborhood_id AS id_quartier,
               n.neighborhood_name AS nom_quartier,
               r.rooms AS pieces,
               r.construction_period AS epoque,
               r.furnished AS meuble,
               r.ref_rent AS loyer_ref,
               r.max_rent AS loyer_max,
               r.min_rent AS loyer_min
        FROM rents r JOIN neighborhoods n ON n.neighborhood_id = r.neighborhood_id
        WHERE r.year = {int(annee)}
    """)


@st.cache_data
def geojson():
    """Contours des arrondissements, ou None si le fichier est absent."""
    if not CHEMIN_GEOJSON.exists():
        return None
    return json.loads(CHEMIN_GEOJSON.read_text(encoding="utf-8"))
