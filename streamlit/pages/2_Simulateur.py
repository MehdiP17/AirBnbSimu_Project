"""
Simulateur : combien un logement parisien peut rapporter en bail classique vs. airbnb ?

- Résidence principale : revenu Airbnb (90 nuits par an maximum à Paris).
- Résidence secondaire : bail meublé annuel contre bail mobilité
  (Airbnb interdit sans changement d'usage).

Prix par nuit : API /predict (un appel par mois d'arrivée).
Loyers, quartiers, arrondissements : tables rents, neighborhoods, districts de Supabase.
"""
# =====================================================================
# ------------ IMPORTS ------------
# =====================================================================
import os       # Pour lire les variables d'environement
import requests     # Pour envoyer des requêtes HTPP à l'API
from sqlalchemy import create_engine, text  #Pour la connexion à Supabase, et ecrire du sql
import pandas as pd
import streamlit as st

# =====================================================================
# ------------ CONSTANTES ------------
# =====================================================================
# ------------ Constantes : de connexion ------------
API_URL = os.getenv("API_URL", "http://localhost:8000")
# Adresse de la base Supabase, lue dans .env (jamais écrite dans le code).
DB_URL = os.getenv("SUPABASE_DB_URL")

# ------------ Constantes : pour le ML, valeurs par defaut non prompté à l'utilisateur ------------
ROOM_TYPE = "Entire home/apt"
MAX_ACCOMMODATES = 16
MAX_ROOMS = 4
DAYS_BEFORE_CHECKIN = 30
TEST_NIGHTS = 3
MAX_NIGHTS_MAIN_HOME = 90
DEFAULT_COMMISSION = 0.20  # TODO: vérifier commission de la conciergerie

# ------------ Constantes : pour le calcul de loyer ------------
## Pour les menus de selection déroulants
CONSTRUCTION_PERIODS = ["Avant 1946", "1946-1970", "1971-1990", "Apres 1990"]
UNKNOWN_PERIOD = "Je ne sais pas"
UNKNOWN_NEIGHBORHOOD = 0
MAIN_HOME = "Résidence principale"
SECOND_HOME = "Résidence secondaire"
# Noms des mois pour l'affichage
MONTH_NAMES = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
               "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
# Nb de jour par mois
DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

# =====================================================================
# ------------ LECTURE DES TABLES DANS SUPABASE 
# (pour le calcul de loyer + valeurs par défaut) ------------
# =====================================================================
# @st.cache_data : Streamlit cache pendant 1H, sinon la base serait relue à chaque clic.
@st.cache_data(ttl=3600)
def load_reference_tables():
    """
    Lit les tables de supabase:
    - districts: pour remplir le menu déroulant de selection
    - neighborhoods, 
    - rents 
    - nb amenities.
    """
# Connexion à Supabase avec l'adresse lue dans .env.
    engine = create_engine(DB_URL)
    with engine.connect() as connection:
        # Les 20 arrondissements et 80 quartiers pour menu déroulant
        districts = pd.read_sql(text("SELECT number, name FROM districts ORDER BY number"), connection)
        neighborhoods = pd.read_sql(
            text("SELECT neighborhood_id, neighborhood_name, district FROM neighborhoods ORDER BY neighborhood_id"),
            connection,
        )
        rents = pd.read_sql(text("SELECT * FROM rents"), connection)
        # Nb equipements (pour calculer une valeur par défaut)
        amenities = pd.read_sql(text("SELECT n_amenities FROM listings"), connection)
    # Conversion des Decimal PostgreSQL en float pour les calculs pandas.
    rents[["ref_rent", "max_rent", "min_rent"]] = rents[["ref_rent", "max_rent", "min_rent"]].astype(float)
    # Median amenities : valeur par défaut.
    median_amenities = int(amenities["n_amenities"].median())
    return districts, neighborhoods, rents, median_amenities


def rent_per_m2(rents, neighborhoods, district, neighborhood, rooms, period):
    """
    Loyer au m²/mois (ref et max) : 
    dernière année, meublé, quartier choisi.
    """
    # Quartier connu : on garde seulement ce quartier.
    # Quartier inconnu : les 4 quartiers de l'arrondissement
    # (rents n'a pas de colonne district : on passe par neighborhoods).
    if neighborhood != UNKNOWN_NEIGHBORHOOD:
        neighborhood_ids = [neighborhood]
    else:
        neighborhood_ids = neighborhoods.loc[neighborhoods["district"] == district, "neighborhood_id"]
    # Année la plus récente présente dans la table rents.
    last_year = int(rents["year"].max())
    # Le filtre combine 4 conditions avec « & » (toutes doivent être vraies) :
    # dernière année, meublé, bon nombre de pièces, bon(s) quartier(s).
    mask = (
        (rents["year"] == last_year)
        & (rents["furnished"])
        & (rents["rooms"] == rooms)
        & (rents["neighborhood_id"].isin(neighborhood_ids))
    )
    # Époque connue : on ajoute une 5e condition.
    # Époque inconnue : on ne filtre pas, donc la moyenne portera sur les 4 époques.
    if period != UNKNOWN_PERIOD:
        mask = mask & (rents["construction_period"] == period)
    # Applique le filtre : on garde seulement les lignes qui le respectent.
    selection = rents[mask]
    # Renvoie la moyenne du loyer de référence, la moyenne du loyer majoré et l'année utilisée.
    return selection["ref_rent"].mean(), selection["max_rent"].mean(), last_year





# =====================================================================
# ------------ FORMULAIRES ---------------------------------
# =====================================================================
st.set_page_config(page_title="Simulateur de rentabilité", page_icon="🏠")
st.title("🏠 Airbnb ou bail classique ?!")

with st.form("listing_form"):
    # Le statut décide du calcul : Airbnb (principale) ou bail (secondaire).
    status = st.radio("Statut du logement", [MAIN_HOME, SECOND_HOME])
    # --- Description du logement ---
    st.subheader("Le logement")
    district = st.number_input("Arrondissement", 1, 20, 11)
    pieces = st.number_input("Pièces", 1, 10, 2)
    surface = st.number_input("Surface (m²)", 5.0, 500.0, 40.0)
    capacite = st.number_input("Voyageurs", 1, 16, 4)
    equipements = st.multiselect("Équipements", ["wifi", "lave-linge", "balcon", "ascenseur", "climatisation"])
    loyer = st.number_input("Loyer mensuel en bail classique (€)", 0.0, 10000.0, 1200.0)
    envoyer = st.form_submit_button("Lancer la simulation")

if envoyer:
    # Modif Mirado (01/12) : le simulateur plantait avec la nouvelle API (api/app.py réécrite par Anahi).
    # Ce qui a changé et pourquoi :
    #  1. L'API attend maintenant les champs du modèle (district, accommodates, bedrooms, bathrooms,
    #     n_amenities, checkin_month), plus (arrondissement, pieces, surface_m2...) : sinon erreur 422.
    #  2. Elle répond {"price": ...} et non plus {"prix_nuit": ...} : on lit donc la clé "price".
    #  3. checkin_month est obligatoire et le prix dépend du mois : on appelle l'API 12 fois
    #     (un appel par mois d'arrivée) puis on prend la moyenne des 12 prix.
    # À adapter par l'auteur : prix par mois réel, limite de 90 nuits, statut, loyer depuis la base.
    prix_par_mois = []
    try:
        for mois in range(1, 13):
            donnees = {
                "district": int(district),
                "accommodates": int(capacite),
                # pièces = chambres + 1 (même règle que add_columns() dans transform.py)
                "bedrooms": max(int(pieces) - 1, 0),
                # le formulaire ne demande pas les salles de bain : valeur par défaut (à demander plus tard ?)
                "bathrooms": 1.0,
                "n_amenities": len(equipements),
                "checkin_month": mois,
            }
            reponse = requests.post(f"{API_URL}/predict", json=donnees, timeout=5)
            reponse.raise_for_status()
            prix_par_mois.append(reponse.json()["price"])
    except requests.RequestException as erreur:
        st.error(f"API injoignable ou refus ({API_URL}) : {erreur.__class__.__name__}")
        st.stop()

    prix = sum(prix_par_mois) / len(prix_par_mois)
    st.metric("Prix estimé par nuit (moyenne sur 12 mois)", f"{prix:.0f} €")

    # Verdict d'EXEMPLE : 3 scénarios d'occupation (prudent / central / favorable)
    st.subheader("Revenu mensuel net (exemple)")
    scenarios = {"Prudent": 0.72, "Central": 0.50, "Favorable": 0.305}
    nets = {nom: prix * 30 * taux * (1 - DEFAULT_COMMISSION) for nom, taux in scenarios.items()}
    # Modif Mirado (01/12) : COMMISSION n'existait plus (renommée DEFAULT_COMMISSION en haut du fichier),
    # ce qui provoquait un NameError dès que l'API répondait.
    colonnes = st.columns(3)
    for col, (nom, net) in zip(colonnes, nets.items()):
        verdict = "Airbnb ✅" if net > loyer else "Bail classique 🏠"
        col.metric(f"{nom} ({scenarios[nom]:.0%} d'occupation)", f"{net:.0f} €/mois", f"{net - loyer:+.0f} € vs bail")
        col.caption(verdict)

    tableau = pd.DataFrame({"Airbnb net": nets, "Bail classique": {n: loyer for n in nets}})
    st.bar_chart(tableau)
