"""
Simulateur : combien un logement parisien peut rapporter en bail classique vs. airbnb ?

- Résidence principale : revenu Airbnb (90 nuits par an maximum à Paris).
- Résidence secondaire : bail meublé annuel contre bail mobilité
  (Airbnb interdit sans changement d'usage).
- Pas encore défini : les 3 revenus (Airbnb, bail meublé annuel, bail mobilité) comparés.

Prix par nuit : API /predict (un seul appel : le modèle renvoie un prix unique, le même pour tous les mois).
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
DB_URL = os.getenv("SUPABASE_CONNECTION_STRING")

# ------------ Constantes : pour le ML, valeurs par defaut non prompté à l'utilisateur ------------
ROOM_TYPE = "Entire home/apt"
MAX_ACCOMMODATES = 16
MAX_ROOMS = 4
DAYS_BEFORE_CHECKIN = 30
TEST_NIGHTS = 3
MAX_NIGHTS_MAIN_HOME = 90
# CHECKIN_MONTH : champ obligatoire dans api/app.py, par defaut 1 car prix annualisé
CHECKIN_MONTH = 1
DEFAULT_COMMISSION = 0.20  # TODO: vérifier commission de la conciergerie

# ------------ Constantes : pour le calcul de loyer ------------
## Pour les menus de selection déroulants
CONSTRUCTION_PERIODS = ["Avant 1946", "1946-1970", "1971-1990", "Apres 1990"]
UNKNOWN_PERIOD = "Je ne sais pas"
UNKNOWN_NEIGHBORHOOD = 0
MAIN_HOME = "Résidence principale"
SECOND_HOME = "Résidence secondaire"
# Statut pas encore choisi : on affiche les 3 revenus pour comparer.
UNDECIDED = "Pas encore défini"
# Pour prix mensuel : noms des mois pour l'affichage, nb de jours par mois.
# MONTH_NAMES = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
#                "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
# DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

# =====================================================================
#  LECTURE DES TABLES DANS SUPABASE
# =====================================================================
# @st.cache_data : Streamlit cache pendant 1H, sinon la base serait relue à chaque clic.
@st.cache_data(ttl=3600)
def load_reference_tables():
    """
    Connexion à Supabase avec engine.
    Lit les tables de supabase:
    - districts: pour remplir le menu déroulant de selection
    - neighborhoods: pour remplir le menu déroulant de selection, 
    - rents: récupérer la table loyer et calculé prix/m2,
    - nb amenities: le nombre d'equipement pour calculer une valeur par défaut.
    Conversion des Decimal PostgreSQL en float pour les calculs pandas.
    """
    engine = create_engine(DB_URL.replace("postgresql://", "postgresql+psycopg2://", 1))
    with engine.connect() as connection:
        districts = pd.read_sql(text("SELECT number, name FROM districts ORDER BY number"), connection)
        neighborhoods = pd.read_sql(
            text("SELECT neighborhood_id, neighborhood_name, district FROM neighborhoods ORDER BY neighborhood_id"),
            connection,
        )
        rents = pd.read_sql(text("SELECT * FROM rents"), connection)    
        amenities = pd.read_sql(text("SELECT n_amenities FROM listings"), connection) 
    # On convertie de numeric en float pour les calculs 
    rents[["ref_rent", "max_rent", "min_rent"]] = rents[["ref_rent", "max_rent", "min_rent"]].astype(float)
    # Pour calculer: par défaut le nb_amenities = mediane des listings
    median_amenities = int(amenities["n_amenities"].median())
    return districts, neighborhoods, rents, median_amenities
# =====================================================================
#  CALCUL DU LOYER EN EUROS/M2
# =====================================================================
def rent_per_m2(rents_table, neighborhoods_table, district, neighborhood, rooms, period):
    """
        Loyer au m²/mois (ref et max) : calculé selon: 
        - year: last_year: année la + récente de la directive des loyers, 
        - furnished: uniquement pour des biens meublés, 
        - quartier: neighborhood_id de 1 à 80 - si connu saisie, sinon moyenne des 4 arr.
        - rooms: le nb pièces --> calculés à partir du nb chambres 
        - period: année de construction du bien - - si connu saisie, sinon moyenne
    """
    if neighborhood != UNKNOWN_NEIGHBORHOOD:
        neighborhood_ids = [neighborhood]
    else:
        neighborhood_ids = neighborhoods_table.loc[neighborhoods_table["district"] == district, "neighborhood_id"]
    last_year = int(rents_table["year"].max())
    # 4 conditions : max year, meublé, bon nb de pièces, bon(s) quartier(s).
    mask = (
        (rents_table["year"] == last_year)
        & (rents_table["furnished"])
        & (rents_table["rooms"] == rooms)
        & (rents_table["neighborhood_id"].isin(neighborhood_ids))
    )
    # Époque connue : ajout de la période. 
    if period != UNKNOWN_PERIOD:
        mask = mask & (rents_table["construction_period"] == period)
    selection = rents_table[mask]
    # Mean du loyer ref, mean loyer max et l'année utilisée.
    return selection["ref_rent"].mean(), selection["max_rent"].mean(), last_year

# =====================================================================
# APPEL À L'API : un prix par nuit unique
# =====================================================================
def predict_price(listing):
    """Appelle /predict une seule fois. Renvoie le prix par nuit."""
    # Copie du logement, pour ne pas modifier le dictionnaire d'origine.
    payload = listing.copy()
    # Mois d'arrivée fixe pour l'instant
    payload["checkin_month"] = CHECKIN_MONTH
    # Envoie des infos logements à l'API
    response = requests.post(f"{API_URL}/predict", json=payload, timeout=5)
    # Lève une erreur si API responde code 4XX ou 5XX 
    response.raise_for_status()
    # Response JSON --> dict Python : extract le prix
    return response.json()["price"]


# Pour prix mensuel : un prix par nuit pour chacun des 12 mois (12 appels à l'API).
# def predict_monthly_prices(listing):
#     """Appelle /predict 12 fois (un mois d'arrivée à chaque fois). Renvoie une Series mois -> prix."""
#     # Dictionnaire vide qui recevra : numéro du mois -> prix par nuit.
#     prices = {}
#     # Boucle sur les mois de 1 (janvier) à 12 (décembre).
#     for month in range(1, 13):
#         # Copie du logement, pour ne pas modifier le dictionnaire d'origine.
#         payload = listing.copy()
#         # Ajoute le mois d'arrivée : c'est la seule valeur qui change d'un appel à l'autre.
#         payload["checkin_month"] = month
#         # Envoie le logement à l'API en JSON. On attend 5 secondes maximum.
#         response = requests.post(f"{API_URL}/predict", json=payload, timeout=5)
#         # Lève une erreur si l'API répond par un code d'erreur (4xx ou 5xx).
#         response.raise_for_status()
#         # Transforme la réponse JSON en dictionnaire Python.
#         result = response.json()
#         # Range le prix du mois dans le dictionnaire.
#         prices[month] = result["price"]
#     # Transforme le dictionnaire en Series pandas (index = mois de 1 à 12).
#     return pd.Series(prices)


# =====================================================================
# REVENU AIRBNB SUR UN AN
# =====================================================================
def airbnb_revenue(price, total_nights, commission):
    """Revenu sur un an = prix par nuit x nuits louées, moins la commission."""
    # (1 - commission) : retire la commission (0.20 -> on garde 80 %).
    return price * total_nights * (1 - commission)


# Pour prix mensuel : répartition des nuits dans l'année (deux scénarios) et revenu mois par mois.
# def nights_most_expensive_first(prices, total_nights):
#     """Remplit les nuits dans les mois au prix le plus haut d'abord."""
#     # Au départ : 0 nuit pour chacun des 12 mois.
#     nights = pd.Series(0, index=prices.index)
#     # Nombre de nuits qui restent à placer.
#     remaining = total_nights
#     # Parcourt les mois du plus cher au moins cher.
#     for month in prices.sort_values(ascending=False).index:
#         # Place autant de nuits que possible : pas plus que les jours du mois,
#         # et pas plus que ce qu'il reste à placer.
#         # (month - 1 : la liste commence à 0, les mois à 1.)
#         nights[month] = min(DAYS_IN_MONTH[month - 1], remaining)
#         # Retire les nuits placées du reste à placer.
#         remaining = remaining - nights[month]
#     return nights
#
#
# def nights_chosen_months(prices, total_nights, chosen_months):
#     """Répartit les nuits à parts égales dans les mois choisis."""
#     # Au départ : 0 nuit pour chacun des 12 mois.
#     nights = pd.Series(0, index=prices.index)
#     # Aucun mois choisi : on renvoie 0 nuit partout (évite une division par zéro).
#     if len(chosen_months) == 0:
#         return nights
#     # Nuits par mois = total divisé par le nombre de mois (« // » = division entière).
#     per_month = total_nights // len(chosen_months)
#     # Pour chaque mois choisi : la part calculée, sans dépasser les jours du mois.
#     for month in chosen_months:
#         nights[month] = min(DAYS_IN_MONTH[month - 1], per_month)
#     return nights
#
#
# def airbnb_monthly_revenue(prices, nights, commission):
#     """Revenu sur un an = somme(prix du mois x nuits du mois), moins la commission."""
#     # prices * nights : multiplie mois par mois (janvier x janvier, etc.).
#     # .sum() : additionne les 12 mois.
#     # (1 - commission) : retire la commission (0.20 -> on garde 80 %).
#     return (prices * nights).sum() * (1 - commission)


# =====================================================================
#  HAUT DE PAGE ET CHARGEMENT DES DONNÉES
# =====================================================================
# Titre de l'onglet navigateur, titre en haut de la page.
st.set_page_config(page_title="Simulateur")
st.title("Airbnb, bail mobilité, ou bail classique ?")

# Sans DB_URL, on ne peut rien calculer : message + st.stop() arrête la page ici.
if not DB_URL:
    st.error("SUPABASE_CONNECTION_STRING n'est pas défini dans .env : impossible de lire les loyers.")
    st.stop()

# On essaie de lire les tables. Si ça échoue (base injoignable, tables vides),
# on affiche le type d'erreur au lieu d'une page qui plante.
try:
    districts, neighborhoods, rents, median_amenities = load_reference_tables()
except Exception as error:
    # TEMPORAIRE : message complet de l'erreur, pour trouver la cause.
    st.error(f"Base Supabase injoignable ou vide : {error.__class__.__name__} : {error}")
    st.stop()

# Dictionnaire numéro -> nom d'arrondissement (ex. 11 -> "Popincourt"),
district_names = dict(zip(districts["number"], districts["name"]))
# Dictionnaire numéro -> nom de quartier (ex. 41 -> "Folie-Méricourt").
neighborhood_names = dict(zip(neighborhoods["neighborhood_id"], neighborhoods["neighborhood_name"]))

# =====================================================================
# INPUT UTILISATEUR: STATUT DU LOGEMENT
# =====================================================================
with st.container(border=True):
    st.subheader("Statut du logement")
    # Le statut décide du calcul : Airbnb (principale), bail (secondaire).
    status = st.radio(
        "Statut du logement",
        [MAIN_HOME, SECOND_HOME, UNDECIDED],
        label_visibility="collapsed",
        captions=[
            "Vous y habitez au moins 8 mois par an. Airbnb possible, 90 nuits/an maximum à Paris.  \n"
            "Le simulateur estime votre revenu Airbnb.",
            "Vous n'y habitez pas (logement vide ou investissement). Airbnb interdit sans changement d'usage.  \n"
            "Le simulateur compare bail meublé annuel et bail mobilité.",
            "Vous hésitez encore.  \n"
            "Le simulateur compare les 3 options : Airbnb, bail meublé annuel et bail mobilité.",
        ],
    )

# =====================================================================
# INPUT UTILISATEUR: EMPLACEMENT : arr. puis quartier
# la liste des quartiers doit changer dès qu'on change d'arrondissement.
# =====================================================================
with st.container(border=True):
    st.subheader("Emplacement")
    col1, col2 = st.columns(2)
    # Liste des 20 arrondissements: "ex: 1 - Louvre"
    district = col1.selectbox(
        "Arrondissement", districts["number"], format_func=lambda n: f"{n} - {district_names[n]}"
    )
    # Affiche les 4 quartiers de l'arr. choisi 
    district_neighborhoods = neighborhoods.loc[neighborhoods["district"] == district, "neighborhood_id"].tolist()
    # « Je ne sais pas » en premier choix, puis les 4 quartiers.
    neighborhood = col2.selectbox(
        "Quartier",
        [UNKNOWN_NEIGHBORHOOD] + district_neighborhoods,
        format_func=lambda n: "Je ne sais pas (moyenne des 4 quartiers)" if n == UNKNOWN_NEIGHBORHOOD else neighborhood_names[n],
        help="Sert au loyer encadré, fixé quartier par quartier.",
    )

# =====================================================================
# FORMULAIRE : le logement, puis les saisies Airbnb et bail
# =====================================================================
with st.form("listing_form", border=False):
    # --- Description du logement ---
    with st.container(border=True):
        st.subheader("Le logement")
        # number_input(texte, minimum, maximum, valeur par défaut).
        # La surface sert seulement au calcul du bail (pas au modèle).

        col1, col2 = st.columns(2)
        with col1:
            surface = st.number_input("Surface (m²)", 9.0, 500.0, 40.0)
            # Chambres : 0 pour un studio.
            bedrooms = st.number_input("Chambres (0 = studio)", 0, 10, 1)
            # Salles de bain par demi-unité (une salle d'eau sans douche = 0,5).
            bathrooms = st.number_input("Salles de bain", 0.0, 5.0, 1.0, step=0.5)
        with col2:
            # Voyageurs, max 16 comme dans les tables.
            accommodates = st.number_input("Voyageurs", 1, MAX_ACCOMMODATES, 2)
            # Époque de construction, avec  option "Je ne sais pas" : mean(4 epoques).
            construction_period = st.selectbox("Époque de construction", [UNKNOWN_PERIOD] + CONSTRUCTION_PERIODS)

    # --- Saisies utiles seulement pour la résidence principale ---
    with st.container(border=True):
        st.subheader("Airbnb (résidence principale)")

        # Nuits louées par an, 90 par défaut (le maximum légal).
        total_nights = st.number_input("Nuits louées par an", 0, 365, MAX_NIGHTS_MAIN_HOME)

        # Pour prix mensuel : choix de plusieurs mois (scénario « mois choisis »).
        # La variable garde les numéros (1 à 12), format_func affiche les noms (Janvier...).
        # À remettre dans 2 colonnes (col1 : nuits, col2 : mois) si on le réactive.
        # chosen_months = st.multiselect(
        #     "Mois où vous louez (scénario « mois choisis »)", list(range(1, 13)),
        #     format_func=lambda m: MONTH_NAMES[m - 1],
        # )

    # --- Saisie utile seulement pour la résidence secondaire ---
    with st.container(border=True):
        st.subheader("Bail (résidence secondaire)")
        # Nbr de mois où le logement est dispo pour un bail mobilité
        empty_months = st.number_input("Mois vides par an en bail mobilité", 0, 11, 2)

    # Bouton du formulaire  pour lancer les calculs et prediction
    submitted = st.form_submit_button("Simuler")

# Tant que l'utilisateur n'a pas cliqué: on n'affiche que le formulaire.
if not submitted:
    st.stop()

# Nbr de pièces comme dans la table rents : chambres + séjour, max 4.
# Même calcul que add_columns() dans src/transform.py.
rooms = min(bedrooms + 1, MAX_ROOMS)

# Quelles parties afficher selon le statut du logement :
# Airbnb pour la résidence principale, les baux pour la secondaire, tout si pas encore défini.
show_airbnb = status in [MAIN_HOME, UNDECIDED]
show_rent = status in [SECOND_HOME, UNDECIDED]

# =====================================================================
# AIRBNB (résidence principale ou pas encore défini)
# =====================================================================
if show_airbnb:
    # Mêmes noms que les variables X du modèle pour les passer à l'API.
    listing = {
        "room_type": ROOM_TYPE,
        "accommodates": int(accommodates),
        "bedrooms": int(bedrooms),
        "bathrooms": float(bathrooms),
        # Nombre d'équipements : pas demandé à l'utilisateur, valeur par défaut =
        # nombre médian des annonces parisiennes (lu dans listings).
        "n_amenities": int(median_amenities),
        "district": int(district),
        "days_before_checkin": DAYS_BEFORE_CHECKIN,
        "test_nights": TEST_NIGHTS,
    }
    # Demande le prix par nuit à l'API.
    # Si erreur: affichage d'un message et arrêt de la page.
    try:
        price = predict_price(listing)
        # Pour prix mensuel : les 12 prix (un par mois d'arrivée).
        # prices = predict_monthly_prices(listing)
    except requests.RequestException as error:
        st.error(f"API injoignable ou entrées refusées ({API_URL}) : {error.__class__.__name__}")
        st.stop()

    # Si + 90 nuits : avertissement légal, mais on ne bloque pas le calcul.
    if total_nights > MAX_NIGHTS_MAIN_HOME:
        st.warning(
            f"Au-delà de {MAX_NIGHTS_MAIN_HOME} nuits par an, louer sa résidence principale "
            "est illégal à Paris (amende jusqu'à 10 000 €)."
        )

    # Revenu sur un an airbnb
    airbnb_total = airbnb_revenue(price, total_nights, DEFAULT_COMMISSION)

    # --- RESULTAT : prix/nuit et total/an ---
    st.subheader("Revenu Airbnb sur un an (après commission)")
    col1, col2 = st.columns(2)
    col1.metric("Prix estimé par nuit", f"{price:,.0f} €")
    col2.metric(f"Revenu pour {total_nights} nuits", f"{airbnb_total:,.0f} €")

    # Pour prix mensuel : les deux répartitions des nuits dans l'année et leurs revenus.
    # nights_expensive = nights_most_expensive_first(prices, total_nights)
    # nights_chosen = nights_chosen_months(prices, total_nights, chosen_months)
    # airbnb_expensive = airbnb_monthly_revenue(prices, nights_expensive, DEFAULT_COMMISSION)
    # col1.metric("Mois les plus chers d'abord", f"{airbnb_expensive:,.0f} €")

    # Pour prix mensuel : calcul du prix Airbnb « Mois choisis » (seulement si des mois sont choisis).
    # if chosen_months:
    #     col2.metric("Mois choisis", f"{airbnb_monthly_revenue(prices, nights_chosen, DEFAULT_COMMISSION):,.0f} €")
    # else:
    #     col2.info("Choisissez des mois pour voir ce scénario.")

    # Pour prix mensuel : section « Prix estimé par nuit selon le mois d'arrivée », tableau mois par mois.
    # .values : prend seulement les nombres (sans l'index 1 à 12), pour les aligner sur MONTH_NAMES.
    # hide_index=True : n'affiche pas la colonne de numéros de ligne.
    # st.subheader("Prix estimé par nuit selon le mois d'arrivée")
    # table = pd.DataFrame({
    #     "Mois": MONTH_NAMES,
    #     "Prix par nuit (€)": prices.round(0).values,
    #     "Nuits (mois les plus chers)": nights_expensive.values,
    #     "Nuits (mois choisis)": nights_chosen.values,
    # })
    # st.dataframe(table, hide_index=True)

# =====================================================================
# BAUX (résidence secondaire ou pas encore défini) : 
# bail meublé annuel VS. bail mobilité
# =====================================================================

# ------ Message d'avertisement -----------
if show_rent:
    # Texte différent selon le statut (la fin de la phrase seulement).
    if status == SECOND_HOME:
        end_of_message = "Comparaison de bail mobilité et bail annuel meublé."
    else:
        end_of_message = "Le revenu Airbnb ci-dessus n'est donc possible que si c'est votre résidence principale."
    st.warning(
        "Résidence secondaire : la location Airbnb est interdite à Paris sans changement d'usage "
        f"(amende jusqu'à 100 000 €). {end_of_message}"
    )
    # ------ Calcul des loyers/m2: ref + max légal -----------
    # Calcul des loyers via fonction rent_per_m2
    ref_m2, max_m2, year = rent_per_m2(rents, neighborhoods, district, neighborhood, rooms, construction_period)
    if pd.isna(ref_m2):
        st.error("Aucun loyer trouvé pour ce logement dans la table rents.")
        st.stop()

    # Bail meublé annuel : loyer au m² x surface x 12 mois.
    annual_ref = ref_m2 * surface * 12
    annual_max = max_m2 * surface * 12
    # Bail mobilité : mêmes calculs, mais sans les mois vides entre deux locataires.
    mobility_ref = ref_m2 * surface * (12 - empty_months)
    mobility_max = max_m2 * surface * (12 - empty_months)

    # --- Résultat : 4 chiffres sur deux colonnes ---
    st.subheader("Loyers sur un an")
    col1, col2 = st.columns(2)
    # bail meublé annuel
    col1.metric("Bail meublé annuel (référence)", f"{annual_ref:,.0f} €")
    col1.metric("Bail meublé annuel (majoré)", f"{annual_max:,.0f} €")
    # bail mobilité
    col2.metric(f"Bail mobilité, {empty_months} mois vides (référence)", f"{mobility_ref:,.0f} €")
    col2.metric(f"Bail mobilité, {empty_months} mois vides (majoré)", f"{mobility_max:,.0f} €")

    # Note en bas du bloc : recap des infos utilisées pour le calcul des loyers.
    if neighborhood != UNKNOWN_NEIGHBORHOOD:
        place = f"quartier {neighborhood_names[neighborhood]}"
    else:
        place = f"moyenne des quartiers du {district}e arrondissement"
    st.caption(
        f"Loyers de référence {year}, meublé, {rooms} pièce(s), époque : {construction_period}, {place}. "
        "L'encadrement des loyers s'applique aussi au bail mobilité. "
        "Source : https://www.data.gouv.fr/datasets/logement-encadrement-des-loyers"
    )

# =====================================================================
# COMPARAISON DES 3 OPTIONS 
# (seulement si le statut n'est pas encore défini)
# =====================================================================
if status == UNDECIDED:
    st.subheader("Comparaison des 3 options sur un an")
    revenues = pd.Series({
        "Airbnb": airbnb_total,
        "Bail meublé annuel": annual_ref,
        "Bail mobilité": mobility_ref,
    })
    col1, col2, col3 = st.columns(3)
    col1.metric("Airbnb", f"{airbnb_total:,.0f} €")
    col2.metric("Bail meublé annuel", f"{annual_ref:,.0f} €")
    col3.metric(f"Bail mobilité ({empty_months} mois vides)", f"{mobility_ref:,.0f} €")
    # .idxmax() : le nom de l'option qui rapporte le plus.
    st.success(f"Option la plus rentable : {revenues.idxmax()}.")
    # Graphique en barres des 3 revenus.
    st.bar_chart(revenues)
    # Note pour que l'utilisateur sache d'où viennent les chiffres.
    st.caption(
        f"Airbnb : {total_nights} nuits au prix estimé par nuit, après commission. "
        "Baux : loyer de référence (scénario prudent), sans commission. "
        f"Airbnb n'est possible que pour une résidence principale ({MAX_NIGHTS_MAIN_HOME} nuits par an maximum)."
    )
