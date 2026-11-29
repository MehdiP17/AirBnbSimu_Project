# checks.py : les fonctions de contrôle du pipeline.
# Elles sont ÉCRITES ici, mais LANCÉES dans transform.py et load.py (et summary() dans etl.py).
# Ce fichier ne se lance jamais seul.


import re                   
import pandas as pd          


# --------- CONSTANTES POUR LE CHECK ---------  

# On ne garde que les fichiers des années en cours: CURRENT_YEAR
# Et pour les listings : les fichiers trimestriels : REQUIRED_MONTHS : 03 mars, 06 juin, 09 septembre, 12 decembre
CURRENT_YEAR = str(pd.Timestamp.today().year)   
REQUIRED_MONTHS = ["03", "06", "09", "12"]                

# La structure de nommage des differents types de fichiers attendus: 
LISTINGS_PATTERN = r"inside-airbnb/paris/listings_(\d{4})-(\d{2})-\d{2}\.csv"   # listings
REVIEWS_PATTERN = r"inside-airbnb/paris/reviews_\d{4}-\d{2}-\d{2}\.csv"         # reviews_AAAA-MM-JJ.csv
RENT_PATTERN = r"encadrement-loyers/paris/encadrement-des-loyers_\d{4}-\d{2}-\d{2}\.csv"

# compteur des WARNING pre-transform
WARNING_COUNT = 0                                 

############################################################################################
# ----------------------- 0. AFFICHAGE DES LOGS -----------------------
############################################################################################
# Message d'affichage : uniquement pour afficher les messages et compter les warnings lors des checks pre et post transformation.

# on affiche et on continue
def log_ok(message):
    print(f"CHECK OK: {message}")             

# un warning ajoute +1 au compteur, affiche, continue les checks
def log_warning(message):
    global WARNING_COUNT                      
    WARNING_COUNT += 1                        
    print(f"WARNING: {message}")            

# un error bloque la pipeline 
## ex: il n'y a ni de fichier loyer ni de fichier reviews
def log_error(message):
    raise ValueError(message)                 

############################################################################################
# ----------------------- 1. CHECK FILES PRE-TRANSFORMATION -----------------------
############################################################################################

## --------- Check pre-transfo : List all files in S3  ---------
def list_files(s3, bucket):
    """
    Liste tous les fichiers du bucket S3, triés par nom
    ex. "inside-airbnb/paris/listings_2026-03-21.csv".
    """
    # demander à S3 la liste de tout le bucket 
    response = s3.list_objects_v2(Bucket=bucket)

    # garder seulement les noms des fichiers, pas les "dossiers" (leur nom finit par /)
    files = []
    for obj in response.get("Contents", []):
        if not obj["Key"].endswith("/"):
            files.append(obj["Key"])
    return sorted(files)                                            

## --------- Check pre-transfo : Select relevant files ---------
def choose_files(files):
    """
    Choisit les fichiers qui correspondent à la nomenclature pour chaque type : LISTINGS_PATTERN, REVIEWS_PATTERN, RENTS_PATTERN

    Pour la selection on garde uniquement les fichiers: 
    listings: année en cours & mois : 03, 06, 09, 12
    reviews: le plus récent
    rents: les plus récent

    Renvoie {"listings": {extract: file}, "reviews": file ou None, "rents": file ou None}.
    """
    # les fichiers qui seront selectionnées pour le transform
    selected_files = {
        "listings": {}, 
        "reviews": None, 
        "rents": None
        }        
    
    for file in files:
        # est-ce que la nomenclature du fichier est un listing
        match = re.fullmatch(LISTINGS_PATTERN, file)     
        # if listing de l'année en cours et un des REQUIRED_MONTHS alors on l'ajoute au dict des selected_files["listings"]                 
        if match:                                                        
            year = match.group(1)
            month = match.group(2)                
            if year == CURRENT_YEAR and month in REQUIRED_MONTHS:        
                selected_files["listings"][f"{year}-{month}"] = file            
        # est-ce que la nomenclature du fichier est un reviews
        elif re.fullmatch(REVIEWS_PATTERN, file):                         
            selected_files["reviews"] = file 
        # est-ce que la nomenclature du fichier est un rents                                               
        elif re.fullmatch(RENT_PATTERN, file):                          
            selected_files["rents"] = file
        # si ne correspond à aucun on signale
    # pas d'affichage des fichiers choisis ici : le récap de transform.py s'en charge
    return selected_files

## --------- Check pre-transfo : +=1 file for listings, rents, reviews ---------
def check_selection(files):
    """
    Fonction pour vérifier que tous les fichiers nécessaires sont là pour le transform:
        listings: warning s'il manque un fichier trimestriel, error s'il n'y a aucun fichier
        reviews: error s'il n'y a pas de fichier
        rents: error s'il n'y a pas de fichier
    """
    # Verifier quels fichiers listings on a, afficher un warning si un fichier trimestriel manque
    for month in REQUIRED_MONTHS:                                           
        extract = f"{CURRENT_YEAR}-{month}"                              
        if extract not in files["listings"]:
            log_warning(f"listings {extract} introuvable, à vérifier")
    # aucun relevé du tout: error
    if not files["listings"]:                                         
        log_error("aucun listings trouvé")
    # Verifier qu'il y a un fichier reviews et un rents
    for source in ["reviews", "rents"]:                                 
        if files[source] is None:
            log_error(f"fichier {source} introuvable")

############################################################################################
# ----------------------- 2. CHECK FILES POST-TRANSFORMATION -----------------------
############################################################################################

# --------- Check post-transfo: expected line count ---------
def check_counts(df, table_name, expected_count):
    if len(df) != expected_count:
        log_error(f"Table {table_name}: expected {expected_count} lines --> got {len(df)}")
    else:
        log_ok(f"Table {table_name}: expected {expected_count} lines --> got {len(df)}")

    # --------- Check post-transfo: unique primary keys ---------
def check_unique(df, table_name, cols):
    # keep=False : garde toutes les lignes doublons, pour les exemples
    duplicates = df[df.duplicated(subset=cols, keep=False)]
    if len(duplicates) > 0:
        print(duplicates.sort_values(cols).head(6))
        log_error(f"Table {table_name}: {len(duplicates)} duplicated line(s) on {cols}")
    else:
        log_ok(f"Table {table_name}: {cols} unique")

# --------- Check post-transfo: empty required columns ---------
# taux <= max_warning : OK ; entre max_warning et max_error : WARNING ; > max_error : ERROR
# par défaut (0.0, 0.0) : aucun vide toléré
def check_empty(df, table_name, cols, max_warning=0.0, max_error=0.0):
    for col in cols:
        empty_ratio = df[col].isna().mean()
        if empty_ratio > max_error:
            log_error(f"Table {table_name}: column {col} --> empty rate {empty_ratio:.1%} > error rate {max_error:.1%}")
        elif empty_ratio > max_warning:
            log_warning(f"Table {table_name}: column {col} --> empty rate {empty_ratio:.1%} > warning rate {max_warning:.1%}")
        else:
            log_ok(f"Table {table_name}: column {col} --> empty rate {empty_ratio:.1%}")

# --------- Check post-transfo: foreign key exists in parent table ---------
def check_fk(child, child_table_name, child_col, parent, parent_table_name, parent_col):
    # lignes de l'enfant dont la valeur n'existe pas dans le parent
    orphans = child[~child[child_col].isin(parent[parent_col])]
    if len(orphans) > 0:
        examples = orphans[child_col].unique()[:5].tolist()
        log_error(f"Table {child_table_name}: {len(orphans)} line(s) with {child_col} missing from "
                  f"{parent_table_name}[{parent_col}], ex. {examples}")
    else:
        log_ok(f"Table {child_table_name}: {child_col} in {parent_table_name}[{parent_col}]")

# --------- Check post-transfo: specific rules template ---------
# mask = série de True / False, chaque False = une ligne qui ne respecte pas la règle
def check_rule(df, table_name, mask, description):
    n_bad = (~mask).sum()
    if n_bad > 0:
        print(df[~mask].head(3))
        log_error(f"Table {table_name}: {n_bad} line(s) do not follow « {description} »")
    else:
        log_ok(f"Table {table_name}: {description}")

# --------- Check post-transfo: check_tables enchainement ---------
# seuils du nombre de lignes par relevé dans listing_snapshots
STATEMENT_MIN_OK = 15000
STATEMENT_MIN_WARNING = 5000

def check_tables(tables):
    """
    Vérifie les tables propres : nombre de lignes, clés uniques, vides, 
    règles de valeurs, clés étrangères.
    Une erreur arrête le pipeline, un warning est compté pour le bilan.
    """
    districts = tables["districts"]
    neighborhoods = tables["neighborhoods"]
    rents = tables["rents"]
    listings = tables["listings"]
    snapshots = tables["listing_snapshots"]

    # --- districts ---
    print("\n--- CHECK POST-TRANSFORMATION ---")
    print("\n--- districts ---")
    check_counts(districts, "districts", 20)    #20 arrondissements Paris
    check_unique(districts, "districts", ["number"])
    check_unique(districts, "districts", ["name"])
    check_empty(districts, "districts", ["number", "name"])
    check_rule(districts, "districts", districts["number"].between(1, 20), "number between 1 and 20")

    # --- neighborhoods ---
    print("\n--- neighborhoods ---")
    check_counts(neighborhoods, "neighborhoods", 80)    #80 quartiers admin Paris
    check_unique(neighborhoods, "neighborhoods", ["neighborhood_id"])
    check_unique(neighborhoods, "neighborhoods", ["neighborhood_name"])
    check_empty(neighborhoods, "neighborhoods", list(neighborhoods.columns))
    check_rule(neighborhoods, "neighborhoods", neighborhoods["neighborhood_id"].between(1, 80), "neighborhood_id between 1 and 80")
    # centre du quartier dans Paris
    check_rule(neighborhoods, "neighborhoods", neighborhoods["latitude"].between(48.8, 48.95), "latitude in Paris")
    check_rule(neighborhoods, "neighborhoods", neighborhoods["longitude"].between(2.2, 2.5), "longitude in Paris")
    check_fk(neighborhoods, "neighborhoods", "district", districts, "districts", "number")

    # --- rents ---
    print("\n--- rents ---")
    check_counts(rents, "rents", 17920)
    check_unique(rents, "rents", ["year", "neighborhood_id", "rooms", "construction_period", "furnished"])
    check_empty(rents, "rents", list(rents.columns))
    check_rule(rents, "rents", rents["rooms"].between(1, 4), "rooms between 1 and 4")
    check_rule(rents, "rents",
               (rents["min_rent"] <= rents["ref_rent"]) & (rents["ref_rent"] <= rents["max_rent"]),
               "min_rent <= ref_rent <= max_rent")
    check_fk(rents, "rents", "neighborhood_id", neighborhoods, "neighborhoods", "neighborhood_id")

    # --- listings ---
    print("\n--- listings ---")
    check_unique(listings, "listings", ["listing_id"])
    # colonnes indispensables : aucun vide toléré
    check_empty(listings, "listings", ["listing_id", "district", "room_type", "accommodates",
                                       "latitude", "longitude", "n_amenities"])
    # colonnes remplies en partie : warning au-delà de 1 % de vides, erreur au-delà de 5 %
    check_empty(listings, "listings", ["bedrooms", "bathrooms", "rooms"], max_warning=0.01, max_error=0.05)
    check_rule(listings, "listings", listings["accommodates"].between(1, 16), "accommodates between 1 and 16")
    # rooms peut être vide (bedrooms vide) : vides acceptés ici, check_empty les contrôle déjà
    check_rule(listings, "listings", listings["rooms"].between(1, 4) | listings["rooms"].isna(),
               "rooms between 1 and 4 (empty allowed)")
    check_rule(listings, "listings", listings["n_amenities"] >= 0, "n_amenities >= 0")
    check_fk(listings, "listings", "district", districts, "districts", "number")

    # --- listing_snapshots ---
    print("\n--- listing_snapshots ---")
    check_unique(snapshots, "listing_snapshots", ["listing_id", "snapshot_date"])
    check_empty(snapshots, "listing_snapshots", ["listing_id", "snapshot_date", "statement", "price",
                                                 "with_taxes", "checkin_month", "days_before_checkin",
                                                 "test_nights", "minimum_nights"])
    check_rule(snapshots, "listing_snapshots", snapshots["price"].between(20, 1000), "price between 20 and 1000")
    check_rule(snapshots, "listing_snapshots", snapshots["checkin_month"].between(1, 12), "checkin_month between 1 and 12")
    check_rule(snapshots, "listing_snapshots", snapshots["days_before_checkin"] >= 0, "days_before_checkin >= 0")
    check_rule(snapshots, "listing_snapshots", snapshots["test_nights"].between(1, 28), "test_nights between 1 and 28")
    check_rule(snapshots, "listing_snapshots", snapshots["minimum_nights"] < 28, "minimum_nights < 28")
    check_fk(snapshots, "listing_snapshots", "listing_id", listings, "listings", "listing_id")

    # nombre de lignes par relevé : value_counts() compte les lignes de chaque statement
    for statement, n in snapshots["statement"].value_counts().sort_index().items():
        label = f"Table listing_snapshots: statement {statement.date()} --> {n} lines"
        if n < STATEMENT_MIN_WARNING:
            log_error(label)
        elif n < STATEMENT_MIN_OK:
            log_warning(label)
        else:
            log_ok(label)

############################################################################################
# --------- 3. CONTRÔLE APRÈS CHARGEMENT (point 3, lancé dans load.py) ---------
############################################################################################
def check_db_counts(engine, tables):
    """
    Compare le nombre de lignes de chaque table dans Supabase à celui du DataFrame.
    TODO : à écrire.
    """
    print("check_db_counts() : à écrire")


# --------- 4. BILAN (lancé à la fin de etl.py) ---------
# si on arrive ici, aucune erreur n'a arrêté le pipeline : 0 erreur
def summary():
    print(f"Terminé : 0 erreur, {WARNING_COUNT} warning(s)")
