"""
Outils communs aux tests des pages Streamlit.

IDÉE : on fait tourner chaque page Streamlit « pour de vrai » (avec AppTest, l'outil
de test officiel de Streamlit), MAIS sans Supabase ni API :
  - pd.read_sql est remplacé par de FAUSSES données (voir fausse_base_de_donnees) ;
  - requests.get / requests.post sont remplacés par de FAUSSES réponses d'API.
Résultat : aucun secret, aucun réseau, et on détecte quand même une page qui plante.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_STREAMLIT = RACINE / "streamlit"

# Les pages font « import data_request » / « import viz_projet » : ces fichiers sont dans streamlit/
sys.path.insert(0, str(DOSSIER_STREAMLIT))

# Matplotlib sans écran (indispensable sur la machine GitHub)
import matplotlib  # noqa: E402

matplotlib.use("Agg")

TYPES_LOGEMENT = ["T1", "T2", "T3", "T4", "T5"]
EPOQUES_SIMULATEUR = ["Avant 1946", "1946-1970", "1971-1990", "Apres 1990"]  # orthographe du simulateur
EPOQUES_DASHBOARD = ["Avant 1946", "1946-1970", "1971-1990", "Après 1990"]  # orthographe de viz_projet


# ------------------------------------------------------------------ FAUSSES DONNÉES
def _arrondissements():
    return range(1, 21)


def _annonces_par_mois():
    lignes = [(a, m, t, 10, 10 * (90 + 4 * a + 15 * i))
              for a in _arrondissements() for m in range(1, 13)
              for i, t in enumerate(TYPES_LOGEMENT)]
    return pd.DataFrame(lignes, columns=["arrondissement", "mois", "type_logement", "nb_annonces", "total_prix"])


def _prix_nuitee():
    lignes = [(a, t, prix) for a in _arrondissements() for t in TYPES_LOGEMENT
              for prix in (70, 110, 150, 210, 320)]
    return pd.DataFrame(lignes, columns=["arrondissement", "type_logement", "price"])


def _carte_annonces():
    rng = np.random.default_rng(0)
    lignes = [(i, 48.85 + rng.normal(0, 0.02), 2.35 + rng.normal(0, 0.02),
               1 + i % 20, TYPES_LOGEMENT[i % 5], 100.0 + i % 90) for i in range(200)]
    return pd.DataFrame(lignes, columns=["listing_id", "latitude", "longitude",
                                         "arrondissement", "type_logement", "prix_moyen"])


def _volume_prix():
    lignes = [(a, t, 20 + a, 100.0 + 3 * a) for a in _arrondissements() for t in TYPES_LOGEMENT]
    return pd.DataFrame(lignes, columns=["arrondissement", "type_logement", "nb_logements", "prix_moyen"])


def _equipements():
    return pd.DataFrame({"nom": ["Wifi", "Cuisine", "Chauffage"], "nb_logements": [90, 80, 70],
                         "pct": [90.0, 80.0, 70.0]})


def _quartiers():
    return [(a, (a - 1) * 4 + q) for a in _arrondissements() for q in range(1, 5)]


def _loyers_dashboard():
    lignes = []
    for arr, quartier in _quartiers():
        for pieces in (1, 2, 3, 4):
            for epoque in EPOQUES_DASHBOARD:
                for meuble in (True, False):
                    ref = 25.0 + arr * 0.3 + pieces
                    lignes.append((arr, quartier, f"Quartier {quartier}", pieces, epoque,
                                   meuble, ref, ref * 1.2, ref * 0.7))
    return pd.DataFrame(lignes, columns=["arrondissement", "id_quartier", "nom_quartier", "pieces", "epoque",
                                         "meuble", "loyer_ref", "loyer_max", "loyer_min"])


def _districts():
    return pd.DataFrame({"number": list(_arrondissements()),
                         "name": [f"{a}e arrondissement" for a in _arrondissements()]})


def _neighborhoods():
    return pd.DataFrame([(q, f"Quartier {q}", a) for a, q in _quartiers()],
                        columns=["neighborhood_id", "neighborhood_name", "district"])


def _rents_simulateur():
    lignes = []
    for _, quartier in _quartiers():
        for pieces in (1, 2, 3, 4):
            for epoque in EPOQUES_SIMULATEUR:
                ref = 24.0 + pieces
                lignes.append((2025, quartier, pieces, epoque, True, ref, ref * 1.2, ref * 0.7))
    return pd.DataFrame(lignes, columns=["year", "neighborhood_id", "rooms", "construction_period",
                                         "furnished", "ref_rent", "max_rent", "min_rent"])


def fausse_lecture_sql(sql, *args, **kwargs):
    """Remplace pd.read_sql : choisit la fausse table d'après le texte de la requête SQL."""
    q = " ".join(str(sql).split())
    if "FROM listing_amenities" in q:
        return _equipements()
    if "FROM rents r JOIN neighborhoods" in q:
        return _loyers_dashboard()
    if "SELECT * FROM rents" in q:
        return _rents_simulateur()
    if "FROM districts" in q:
        return _districts()
    if "FROM neighborhoods" in q:
        return _neighborhoods()
    if "l.district AS arrondissement, l.n_amenities" in q:  # prix moyen par arrondissement, équipements et type
        return pd.DataFrame([(a, n, t, 80.0 + 3 * a + n * 2) for a in _arrondissements()
                             for n in (5, 15, 25, 35) for t in TYPES_LOGEMENT],
                            columns=["arrondissement", "n_amenities", "type_logement", "prix_moyen"])
    if "l.n_amenities, ROUND(AVG(ls.price)" in q:  # prix moyen selon le nombre d'équipements
        return pd.DataFrame({"n_amenities": [5, 15, 25, 35], "prix_moyen": [80.0, 110.0, 150.0, 190.0]})
    if "n_amenities FROM listings" in q:
        return pd.DataFrame({"n_amenities": [10, 20, 30]})
    if "GROUP BY 1, 2, 3, 4, 5" in q:
        return _carte_annonces()
    if "COUNT(DISTINCT" in q:
        return _volume_prix()
    if "COUNT(s.price)" in q:
        return _annonces_par_mois()
    if "s.price IS NOT NULL" in q:
        return _prix_nuitee()
    raise AssertionError(
        "Requête SQL inconnue des tests : une page lit une nouvelle table ou de nouvelles colonnes. "
        "Ajouter la fausse table correspondante dans tests/conftest.py.\n" + q[:300])


# ------------------------------------------------------------------ FAUSSE API
class _FausseReponse:
    def __init__(self, contenu):
        self._contenu = contenu

    def raise_for_status(self):
        return None

    def json(self):
        return self._contenu


def _faux_get(url, *args, **kwargs):
    return _FausseReponse({"status": "ok"})


def _faux_post(url, *args, **kwargs):
    return _FausseReponse({"price": 150.0, "model": "ml"})


class _FausseConnexion:
    """Remplace l'engine SQLAlchemy : « with engine.connect() » ne se connecte à rien."""

    def connect(self):
        return self

    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


# ------------------------------------------------------------------ FIXTURE
@pytest.fixture(autouse=True)
def environnement_de_test(monkeypatch):
    """Appliquée à CHAQUE test : fausse base, fausse API, variables d'environnement factices."""
    import sqlalchemy
    import streamlit as st

    monkeypatch.setenv("SUPABASE_CONNECTION_STRING", "postgresql://faux:faux@localhost:5432/faux")
    monkeypatch.setenv("API_URL", "http://api-factice:8000")

    monkeypatch.setattr(pd, "read_sql", fausse_lecture_sql)
    monkeypatch.setattr(requests, "get", _faux_get)
    monkeypatch.setattr(requests, "post", _faux_post)
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **k: _FausseConnexion())

    # data_request a déjà importé create_engine : on le remplace aussi, puis on vide les caches
    import data_request
    monkeypatch.setattr(data_request, "create_engine", lambda *a, **k: _FausseConnexion())
    st.cache_data.clear()
    st.cache_resource.clear()
    yield
    st.cache_data.clear()
    st.cache_resource.clear()
