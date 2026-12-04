"""
Simulateur : combien un logement parisien peut rapporter en bail classique vs. airbnb ?

- Résidence principale : revenu Airbnb (90 nuits par an maximum à Paris) et bail mobilité (4 mois maximum).
- Résidence secondaire : bail meublé annuel contre bail mobilité
  (Airbnb interdit sans changement d'usage).
- Pas encore défini : les 3 revenus (Airbnb, bail meublé annuel, bail mobilité) comparés.

 Prix par nuit : API /predict, un appel par mois (le prix dépend du trimestre d'arrivée).
Loyers, quartiers, arrondissements : tables rents, neighborhoods, districts de Supabase.
"""
# =====================================================================
# ------------ IMPORTS ------------
# =====================================================================
import os       # Pour lire les variables d'environement
import requests     # Pour envoyer des requêtes HTPP à l'API
from sqlalchemy import text  #Pour ecrire du sql
from data_request import get_engine  #Connexion Supabase partagée par toute l'app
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
# Résidence principale = habitée au moins 8 mois par an --> 4 mois loués max en bail mobilité
MAX_MOBILITY_MONTHS_MAIN_HOME = 4
DEFAULT_COMMISSION = 0.155  # commission Airbnb payée par l'hôte (frais de service hôte, 15,5 %)

# ------------ Constantes : pour le calcul de loyer ------------
## Pour les menus de selection déroulants
CONSTRUCTION_PERIODS = ["Avant 1946", "1946-1970", "1971-1990", "Apres 1990"]
UNKNOWN_PERIOD = "Je ne sais pas"
UNKNOWN_NEIGHBORHOOD = 0
MAIN_HOME = "Résidence principale"
SECOND_HOME = "Résidence secondaire"
# Statut pas encore choisi : on affiche les 3 revenus pour comparer.
UNDECIDED = "Pas encore défini"
# Phrase affichée sous le radio, selon le statut choisi
STATUS_CAPTIONS = {
    MAIN_HOME: "Vous y habitez au moins 8 mois par an : Airbnb possible (90 nuits par an maximum), "
               "bail mobilité possible (4 mois par an maximum).",
    SECOND_HOME: "Airbnb interdit sans changement d'usage : le simulateur compare bail meublé et bail mobilité.",
    UNDECIDED: "Le simulateur compare les 3 options : Airbnb, bail meublé annuel et bail mobilité.",
}
# Pour prix mensuel : dict n° du mois -> nom (ex. 2 -> "Février") et n° du mois -> nb de jours (ex. 2 -> 28).
# Clés de 1 à 12 : on lit direct avec le n° du mois, pas besoin de -1.
MONTH_NAMES = {1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril", 5: "Mai", 6: "Juin",
               7: "Juillet", 8: "Août", 9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre"}
DAYS_IN_MONTH = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30,
                 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}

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
    engine = get_engine()  # même connexion que les autres pages (créée 1 seule fois)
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
# APPEL À L'API : un prix par mois sélectionné
# =====================================================================

# Un prix/nuit pour chaque mois choisi.
# L'API transforme le mois en trimestre (quarter) : 2 mois du même trimestre ont le même prix.
def predict_monthly_prices(listing, months):
    """
    Appelle /predict une fois par mois saisi par l'utilisateur
    Renvoie: pd series: index = [mois] ; values = [prix par nuit]
    """
    prices = {}     # {"month": price,}
    for month in months:
        # Copie du logement, pour ne pas modifier le dict.
        payload = listing.copy()
        # Ajoute le mois d'arrivée au payload à chaque fois
        # Seule valeur qui change à chaque appel
        payload["checkin_month"] = month
        response = requests.post(f"{API_URL}/predict", json=payload, timeout=5)
        # Erreur si API répond: 4xx ou 5xx
        response.raise_for_status()
        result = response.json()
        prices[month] = result["price"]
    return pd.Series(prices)


# =====================================================================
# REVENU AIRBNB SUR UN AN
# ====================================================================

def nights_chosen_months(prices, total_nights, chosen_months):
    """
    Répartit les nuits entre les mois choisis, sans dépasser les nb de nuits de chaque mois.
    Les nuits en trop d'un mois court passent aux mois suivants.
    - ex: 58 nuits, février + juillet --> février 28, juillet 30
    - prices: pd series de predict_monthly_prices() (index = mois)
    - total_nights, chosen_months: saisies useur
    Renvoie: pd series: index = [mois] ; values = [nuits]
    """
    # 0 nuit pour chaque mois au départ
    nights = pd.Series(0, index=prices.index)
    # nuits à placer, évolue avec la boucle à chaque distribution des nuits
    remaining = max(0, int(total_nights))
    # Mois triés du + court au + long en nbr de jours, à égalité ordre du calendrier
    months_by_length = sorted(chosen_months, key=lambda m: (DAYS_IN_MONTH[m], m))

    # On remplit les mois un par un, dans cet ordre:
    for position, month in enumerate(months_by_length):
        months_left = len(months_by_length) - position
        # Nuits restantes // mois restants, sans dépasser les jours du mois (min = plafond)
        # ex: février --> 58 // 2 = 29 --> min(29,28) --> 28 ; juillet --> 30 // 1 = 30
        nights[month] = min(DAYS_IN_MONTH[month], remaining // months_left)
        # On retire les nuits placées et on reboucle
        remaining = remaining - nights[month]
    return nights


def airbnb_monthly_revenue(prices, nights, commission):
    """ 
    Calcul du revenu sur un an pour de la location Airbnb 
    total = somme(prix du mois x nuits du mois) - commission.
    """
    return (prices * nights).sum() * (1 - commission)


def euros(x):
    """
    Met un montant au format français pour l'affichage : 15669.4 -> "15 669 €".
    :,.0f arrondit à l'euro et met une virgule entre les milliers,
    puis .replace() remplace cette virgule par un espace.
    """
    return f"{x:,.0f} €".replace(",", " ")

# =====================================================================
#  HAUT DE PAGE ET CHARGEMENT DES DONNÉES
# =====================================================================
# Titre de l'onglet navigateur
# layout="wide" : la page prend toute la largeur (formulaire à gauche, résultats à droite)
st.set_page_config(page_title="Simulateur", layout="wide")

# Sans connection supabase pas de calcul donc on arrête la page ici
if not DB_URL:
    st.error("SUPABASE_CONNECTION_STRING n'est pas défini dans .env : impossible de lire les loyers")
    st.stop()

# On essaie de lire les tables. Si ça échoue (base injoignable, tables vides),
# on affiche le type d'erreur au lieu d'une page qui plante
try:
    districts, neighborhoods, rents, median_amenities = load_reference_tables()
except Exception as error:
    # TEMPORAIRE : message complet de l'erreur, pour trouver la cause.
    st.error(f"Base Supabase injoignable ou vide : {error.__class__.__name__} : {error}")
    st.stop()

# Dict numéro -> nom d'arr. (ex. 11 -> "Popincourt"),
district_names = dict(zip(districts["number"], districts["name"]))
# Dict numéro -> nom de quartier (ex. 41 -> "Folie-Méricourt").
neighborhood_names = dict(zip(neighborhoods["neighborhood_id"], neighborhoods["neighborhood_name"]))

# =====================================================================
# MISE EN PAGE : 2 panneaux
# left.container : formulaire ; right.container : résultats
# =====================================================================
# Marges vides à gauche et à droite (les _ ) : la page est moins étalée sur grand écran
_, left, right, _ = st.columns([1, 3, 3, 1], gap="large")
# Titre dans le panneau de gauche : aligné avec les blocs du formulaire
left.subheader("Airbnb, bail mobilité, ou bail classique ?")

# =====================================================================
# INPUT UTILISATEUR: STATUT DU LOGEMENT
# =====================================================================
with left.container(border=True):
    st.markdown("#### Statut du logement")
    # Le statut décide du calcul : Airbnb (principale), bail (secondaire).
    status = st.radio(
        "Statut du logement",
        [MAIN_HOME, SECOND_HOME, UNDECIDED],
        label_visibility="collapsed",
        horizontal=True,
    )
    # Une seule phrase : celle du statut choisi
    st.caption(STATUS_CAPTIONS[status])

# =====================================================================
# INPUT UTILISATEUR: EMPLACEMENT : arr. puis quartier
# la liste des quartiers change en fonction de l'arrondissement
# =====================================================================
with left.container(border=True):
    st.markdown("#### Emplacement")

    col1, col2 = st.columns(2)

    # 1. Liste de selection des 20 arrondissements: "ex: 1 - Louvre"
    district = col1.selectbox(
        "Arrondissement", districts["number"], format_func=lambda n: f"{n} - {district_names[n]}"
    )
    
   # On garde que les quartiers correspondant à l'arr. choisi au-dessus
    district_neighborhoods = neighborhoods.loc[neighborhoods["district"] == district, "neighborhood_id"].tolist()
    # 2. Liste de selection des 4 quartiers de l'arr. choisi 
    # "Je ne sais pas" en choix +  les 4 quartiers de l'arr.
    neighborhood = col2.selectbox(
        "Quartier",
        [UNKNOWN_NEIGHBORHOOD] + district_neighborhoods,
        format_func=lambda n: "Je ne sais pas (moyenne des 4 quartiers)" if n == UNKNOWN_NEIGHBORHOOD else neighborhood_names[n],
        help="Sert aux calculs des loyers encadrés, fixés par quartier d'un arrondissement.",
    )

# =====================================================================
# INPUT UTILISATEUR: LE LOGEMENT
# Hors formulaire (comme statut et emplacement) pour garder l'ordre logement --> Airbnb
# number_input(texte, minimum, maximum, valeur par défaut)
# =====================================================================
with left.container(border=True):
    st.markdown("#### Le logement")

    col1, col2 = st.columns(2)

    with col1:
        surface = st.number_input("Surface (m²)", 9.0, 500.0, 40.0, step=0.5, format="%.1f")
        # Chambres : 0 pour un studio.
        bedrooms = st.number_input("Chambres", 0, 10, 1)
        st.caption("Saisir 0 chambres dans le cas d'un Studio")
        
    with col2:
        # Époque de construction, avec  option "Je ne sais pas" : mean(4 epoques).
        construction_period = st.selectbox("Époque de construction du logement",
                                            [UNKNOWN_PERIOD] + CONSTRUCTION_PERIODS)
        # Salles de bain par demi-unité (une salle d'eau sans douche = 0,5).
        bathrooms = st.number_input("Salles de bain", 0.0, 5.0, 1.0, step=0.5, format="%.1f")
        st.caption("Un lavabo avec WC, sans douche ni baignoire = 0,5")
        
        

# =====================================================================
# INPUT UTILISATEUR: LOCATION AIRBNB
# Hors formulaire : les messages s'affichent dès la saisie (pas besoin de cliquer sur Simuler)
# Ne s'affiche que si l'utilisateur selectionne "residence principale" ou "Pas encore défini"
# =====================================================================
if status in [MAIN_HOME, UNDECIDED]:
    with left.container(border=True):
        st.markdown("#### Location Airbnb")
        st.caption(
        "Indiquez combien de nuits par an vous souhaitez louer le logement sur Airbnb, et quels mois. "
        "Pour une résidence principale, la location est limitée à " \
        "90 nuits par an à Paris.  \n"
        "Le nombre de nuits sélectionnées est réparti équitablement entre les mois.")

        col1, col2 = st.columns(2)

        # 1. Selection de : nuits louées par an, 90 par défaut (le maximum légal).
        with col1:
            total_nights = st.number_input("Nombre de nuits", 0, 365,
                                           MAX_NIGHTS_MAIN_HOME)
            # Voyageurs, max 16 comme dans les tables.
            accommodates = st.number_input("Nombre de voyageurs", 1, MAX_ACCOMMODATES, 2)

        # 2. Selection de : mois de location : un appel à l'API par mois choisi.
        #  format_func() affiche les noms des mois (Janvier...)
        # default : juin, juillet, août en selection
        with col2:
            chosen_months = st.multiselect(
                "Mois de disponibilité", list(range(1, 13)),
                default=[6, 7, 8],
                format_func=lambda m: MONTH_NAMES[m],
            )

        # 3. Les messages de warning sur la selection de mois, et jours si incohérence
        # On calcule combien de nuits max représente la selection des mois
        max_nights = sum(DAYS_IN_MONTH[m] for m in chosen_months)
        # Si aucun mois sélectionné :
        if len(chosen_months) == 0:
            st.warning("Choisissez au moins un mois de disponibilité.")
        # Si saisi de nbr de nuits > que le nbr de nuits dans les mois choisis :
        elif total_nights > max_nights:
            st.warning(
                f"Les mois choisis ne comptent que {max_nights} nuits au total : "
                f"{total_nights - max_nights} nuits ne pourront pas être louées. "
                "Ajoutez des mois ou baissez le nombre de nuits."
            )
        # Si 0 nuit saisie : revenu Airbnb = 0 €
        elif total_nights == 0:
            st.warning("Saisissez au moins 1 nuit pour estimer un revenu Airbnb.")
        # Si moins de nuits que de mois choisis (ex. 2 nuits pour 3 mois) :
        elif total_nights < len(chosen_months):
            st.info(f"{total_nights} nuits pour {len(chosen_months)} mois : certains mois n'auront aucune nuit.")
        # Si + de 90 nuits : warning légal en plus des messages au-dessus, le calcul n'est pas bloqué
        if total_nights > MAX_NIGHTS_MAIN_HOME:
            st.warning(
                f"Au-delà de {MAX_NIGHTS_MAIN_HOME} nuits par an, louer sa résidence principale "
                "est illégal à Paris (amende jusqu'à 10 000 €)."
            )

# =====================================================================
# INPUT UTILISATEUR : BAIL MOBILITÉ
# Hors formulaire (comme Airbnb) : le warning s'affiche dès la saisie
# S'affiche pour tous les statuts
# =====================================================================
with left.container(border=True):
    st.markdown("#### Bail mobilité")
    st.caption(
            "Indiquez combien de mois par an le logement serait loué en bail mobilité.  \n"
            "Un bail mobilité dure 10 mois maximum, sans renouvellement : "
            "sur un an, plusieurs locataires peuvent se succéder. "
            "Le bail mobilité est soumis à l'encadrement des loyers.")
    # Par défaut : 4 mois pour une résidence principale (habitée au moins 8 mois par an), sinon 10
    default_months = MAX_MOBILITY_MONTHS_MAIN_HOME if status == MAIN_HOME else 10
    # 1 à 12 mois pour tous les statuts (plusieurs baux à la suite possibles)
    rented_months = st.number_input("Mois loués par an en bail mobilité", 1, 12, default_months)
    # Warning seulement si résidence principale ET plus de 4 mois ; le calcul n'est pas bloqué
    if status == MAIN_HOME and rented_months > MAX_MOBILITY_MONTHS_MAIN_HOME:
        st.warning(
            f"Résidence principale : vous devez y habiter au moins 8 mois par an, "
            f"donc {MAX_MOBILITY_MONTHS_MAIN_HOME} mois de location maximum "
            "(bail mobilité et nuits Airbnb compris)."
        )

# =====================================================================
# FORMULAIRE : bouton Simuler + calculs
# Conditions d'affichage des résultats selon le status du logement
# =====================================================================
with left.form("listing_form", border=False):
    # Bouton du formulaire pour lancer les calculs et prediction (affiché pour tous les statuts)
    # type="primary" : bouton en couleur ; width="stretch" : toute la largeur du panneau
    submitted = st.form_submit_button("Simuler", type="primary", width="stretch")

# Tant que l'utilisateur n'a pas cliqué : on n'affiche que le formulaire
if not submitted:
    # Message dans le panneau de droite, pour qu'il ne reste pas vide
    right.info("Remplissez le formulaire puis cliquez sur « Simuler » pour voir les résultats.")
    st.stop()

# On calcule le nbr de pièces à partir des chambres pour trouver le bon loyer 
# La table rents parle en pièce pas en chambre : pièce = chbr + 1, max 4 comme la table
rooms = min(bedrooms + 1, MAX_ROOMS)

# Quelles résultats afficher selon le statut du logement :
# (le bail mobilité, lui, est calculé pour tous les statuts)
show_airbnb = status in [MAIN_HOME, UNDECIDED]
show_rent = status in [SECOND_HOME, UNDECIDED]   # bail meublé annuel + message résidence secondaire


# =====================================================================
# AIRBNB (résidence principale ou pas encore défini)
# POST request à l'API pour récupérer le prix
# =====================================================================
# Aucun mois choisi : pas de calcul Airbnb
if show_airbnb and len(chosen_months) == 0:
    show_airbnb = False

if show_airbnb:
    # Mêmes noms que les variables du ML pour les envoyer à l'API
    listing = {
        "room_type": ROOM_TYPE,
        "accommodates": int(accommodates),
        "bedrooms": int(bedrooms),
        "bathrooms": float(bathrooms),
        "n_amenities": int(median_amenities),
        "district": int(district),
        # pas utilisé dans le modèle, placeholders si on le prend à l'avenir
        "days_before_checkin": DAYS_BEFORE_CHECKIN,
        "test_nights": TEST_NIGHTS,
    }
    # Request envoyé à l'API pour récupérer le prix/nuit. 
    # 1 appel par chosen_month avec predict_monthly_prices()
    try:
        prices = predict_monthly_prices(listing, chosen_months)
    except requests.RequestException as error:
        right.error(f"API injoignable ou entrées refusées ({API_URL}) : {error.__class__.__name__}")
        st.stop()

    # nights_chosen_months() : répartition des nuits sur les mois choisis.
    nights_chosen = nights_chosen_months(prices, total_nights, chosen_months)

    # Calcul du revenu airbnb : somme(prix du mois x nuits du mois) - la commission.
    airbnb_total = airbnb_monthly_revenue(prices, nights_chosen, DEFAULT_COMMISSION)

    # Total des nuits réellement placées
    placed_nights = int(nights_chosen.sum())

# =====================================================================
# AIRBNB (résidence principale ou pas encore défini)
# Affichage des résultats
# =====================================================================
# Place réservée en haut des résultats : la comparaison des 3 options sera écrite ici (plus bas)
comparison_box = right.container()

if show_airbnb:
    with right.container(border=True):
        # Commission en texte : 0.155 -> "15,5 %" (:.1% = x 100 avec 1 décimale, puis virgule française)
        commission_txt = f"{DEFAULT_COMMISSION:.1%}".replace(".", ",").replace("%", " %")
        st.subheader("Revenu Airbnb sur un an")
        st.caption(
            f"Revenu estimé pour: un logement entier, arrondissement {district} ({district_names[district]}), "
            f"{bedrooms} chambre(s), {bathrooms:g} salle(s) de bain, {accommodates} voyageur(s), "
            f"{median_amenities} équipements (nombre médian des annonces parisiennes).  \n"
            f"Le revenu total affiché retire les {commission_txt} de commission Airbnb. Hors frais de conciergerie, impôts et autres taxes applicables."
        )   #recap du logement et ce qui a été pris pour la prédiction

        # Affichage du prix moyen / nuit + du revenu total pour le nbr de nuits choisis
        
        col1, col2 = st.columns(2)
        col1.metric("Prix moyen par nuit (mois choisis)", euros(prices.mean()))
        col2.metric(f"Revenu pour {placed_nights} nuits :orange[(-{commission_txt})]", euros(airbnb_total),
                    help=f"Revenu après commission Airbnb payée par l'hôte ({commission_txt}). "
                            f"Les {placed_nights} nuits sont réparties à parts égales entre les mois choisis, "
                            "sans dépasser le nombre de jours de chaque mois.") #icone help pour donner du contexte

        # Bloc déroulant : tableau mois choisis - prix par nuit - nuits répartis sur ce mois
        with st.expander("Voir le prix estimé par nuit, mois par mois", expanded=False):
            st.caption("Le modèle estime un prix par trimestre : 2 mois du même trimestre ont le même prix.")
            table = pd.DataFrame({
                "Mois sélectionnés": [MONTH_NAMES[m] for m in prices.index],
                "Prix par nuit (€)": prices.round(0).values,
                "Nuits louées": nights_chosen.values,
            })
            st.dataframe(table, hide_index=True)

# =====================================================================
# BAUX : bail mobilité (tous les statuts)
# + bail meublé annuel (résidence secondaire ou pas encore défini)
# =====================================================================

# ------ Message d'avertisement (résidence secondaire ou pas encore défini) -----------
if show_rent:
    # Texte différent selon le statut (la fin de la phrase seulement).
    if status == SECOND_HOME:
        end_of_message = "Comparaison de bail mobilité et bail annuel meublé."
    else:
        end_of_message = "Le revenu Airbnb ci-dessus n'est donc possible que si c'est votre résidence principale."
    right.warning(
        "Résidence secondaire : la location Airbnb est interdite à Paris sans changement d'usage "
        f"(amende jusqu'à 100 000 €). {end_of_message}"
    )

# ------ Calcul des loyers/m2: ref + max légal (tous les statuts) -----------
# Calcul des loyers via fonction rent_per_m2
ref_m2, max_m2, year = rent_per_m2(rents, neighborhoods, district, neighborhood, rooms, construction_period)
if pd.isna(ref_m2):
    right.error("Aucun loyer trouvé pour ce logement dans la table rents.")
    st.stop()

# Bail meublé annuel : loyer au m² x surface x 12 mois.
annual_ref = ref_m2 * surface * 12
annual_max = max_m2 * surface * 12
# Bail mobilité : mêmes calculs, mais seulement sur les mois loués.
mobility_ref = ref_m2 * surface * rented_months
mobility_max = max_m2 * surface * rented_months

# Textes du récap en bas du bloc : le lieu et l'époque utilisés pour le calcul des loyers.
if neighborhood != UNKNOWN_NEIGHBORHOOD:
    place = f"quartier {neighborhood_names[neighborhood]}"
else:
    place = f"moyenne des quartiers du {district}e arrondissement"
if construction_period != UNKNOWN_PERIOD:
    construction_txt = construction_period
else:
    construction_txt = "non renseignée"

# --- Résultat : chiffres sur deux colonnes (référence à gauche, majoré à droite) ---
with right.container(border=True):
    st.subheader("Loyers sur un an")
    # Récap du logement pour lequel on fait le calcul.
    st.caption(
        f"Meublé · {rooms} pièce(s) · époque {construction_txt} · {place} · loyers {year}",
        help="L'encadrement des loyers s'applique aussi au bail mobilité. "
             "Source : https://www.data.gouv.fr/datasets/logement-encadrement-des-loyers",
    )
    col1, col2 = st.columns(2)
    # Titre des colonnes; la définition est dans le "?" (help=)
    col1.markdown(
        "**Loyer de référence**",
        help="Loyer médian au m² observé pour des logements similaires, fixé chaque année par arrêté préfectoral.",
    )
    col2.markdown(
        "**Loyer majoré** :orange[(+20 %)]",
        help="Plafond légal. Il ne peut être dépassé qu'avec un complément de loyer justifié "
             "(vue, terrasse...).",
    )
    # Bail meublé annuel : pas pour une résidence principale (on y habite 8 mois par an)
    if show_rent:
        col1.metric("Bail meublé annuel", euros(annual_ref))
        col2.metric("Bail meublé annuel", euros(annual_max))
    # Bail mobilité : tous les statuts
    col1.metric(f"Bail mobilité ({rented_months} mois loués)", euros(mobility_ref))
    col2.metric(f"Bail mobilité ({rented_months} mois loués)", euros(mobility_max))
        

# =====================================================================
# COMPARAISON DES 3 OPTIONS 
# seulement si le statut est : pas encore défini
# =====================================================================
if status == UNDECIDED and show_airbnb:
    # Écrit dans comparison_box : s'affiche en haut des résultats, au-dessus d'Airbnb et des loyers
    with comparison_box.container(border=True):
        st.subheader("Comparaison des 3 options sur un an")
        revenues = pd.Series({
            "Airbnb": airbnb_total,
            "Bail meublé annuel": annual_ref,
            "Bail mobilité": mobility_ref,
        })
        # .idxmax() : le nom de l'option qui rapporte le plus.
        # Verdict en premier, les chiffres en dessous
        st.success(f"Option la plus rentable : {revenues.idxmax()}.")
        col1, col2, col3 = st.columns(3)
        col1.metric("Airbnb", euros(airbnb_total))
        col2.metric("Bail meublé annuel", euros(annual_ref))
        col3.metric(f"Bail mobilité ({rented_months} mois loués)", euros(mobility_ref))
        # Graphique en barres des 3 revenus.
        # horizontal=True : barres couchées, les noms des options se lisent mieux
        st.bar_chart(revenues, horizontal=True)
