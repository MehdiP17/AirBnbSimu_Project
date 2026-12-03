"""Transformer le dataframe et créer le préprocesseur utilisé sur les variables explicatives"""


from types import SimpleNamespace
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer



def nettoyage_dataframe(tables_supabase):
    """Garde un dataframe réduit à l'essentiel pour le ML\n"""
        
    dfs = tables_supabase
    df = SimpleNamespace(**dfs)

    print("Suppression des colonnes inutiles dans les tables listings et listing_snapshots...")
    
    # à faire varier si nécessaire
    useless_columns_listings = ['room_type', 'latitude', 'longitude', 'rooms']
    df.listings = df.listings.drop(useless_columns_listings, axis = 1)
    print("Colonnes restantes dans la table listings: ", df.listings.columns)

    # à faire varier si nécessaire
    useless_columns_listing_snapshots = ['snapshot_date', 'statement', 'with_taxes', 'days_before_checkin', 'test_nights', 'minimum_nights',
       'number_of_reviews_ltm', 'nights_an']
    df.listing_snapshots = df.listing_snapshots.drop(useless_columns_listing_snapshots, axis = 1)
    print("Colonnes restantes dans la table listing_snapshot: ", df.listing_snapshots.columns)
    print("Terminé.\n")

    print("Suppression des lignes avec des valeurs manquantes...")
    df.listings = df.listings.dropna(axis=0)
    print("Nombre de lignes gardées dans listings", len(df.listings))
    df.listing_snapshots = df.listing_snapshots.dropna(axis=0)
    print("Nombre de lignes gardées dans listing_snapshot", len(df.listing_snapshots))
    print("Terminé.\n")

    print("Fusion des tables...")
    dataset = df.listing_snapshots.merge(
    df.listings,
    on = "listing_id",
    how = "inner",
    validate='m:1'       # plante si listings a des doublons sur listing_id
    )
    print("Nombre de lignes gardées dans le dataset fusionné", len(dataset))
    print("Terminé.\n")

    print("Ajout des colonnes nécessaires aux regroupements...")
    # possibilité d'ajouter des colonnes de regroupement si besoin
    dataset["quarter"] = (dataset["checkin_month"] - 1) // 3 + 1
    dataset["bedrooms_grouped"] = dataset["bedrooms"].clip(upper=4)
    dataset["bathrooms_grouped"] = dataset["bathrooms"].clip(upper=3)
    dataset["accommodates_grouped"] = dataset["accommodates"].clip(upper=10)
    dataset = dataset.drop(["checkin_month", "bedrooms", "bathrooms", "accommodates"], axis = 1)
    print("Colonnes présentes dans le dataset final: ", dataset.columns)
    print("Terminé.\n")

    print("Conversion des types de colonnes...")
    # en fonction du typage de la colonne et du typage souhaité pour le ML (catégorielle ou numérique)
    dataset["district"] = dataset["district"].astype("str")
    dataset["quarter"] = (dataset["quarter"]).astype("str")
    print("Terminé.\n")

    print("Suppression des valeurs aberrantes...")
    # (+/- 2 écart-types de la moyenne lorsque les logements sont groupés par capacité d'accueil)
    grp = dataset.groupby('accommodates_grouped')['price']
    moyenne = grp.transform('mean')
    ecart_type = grp.transform('std').fillna(float('inf'))
    # garde les lignes avec des prix à moins de 2 écarts-types de la moyenne de leur groupe
    lignes_gardees = (dataset['price'] - moyenne).abs() <= 2 * ecart_type
    dataset = dataset[lignes_gardees].copy()
    # Affichage des contrôles   
    print(f"{(~lignes_gardees).sum()} lignes retirées du dataset au total.")
    print("Terminé.\n")

    print("Fin du traitement, dataset prêt pour le préprocessing avec scikit-learn.\n")
    return dataset



def preprocessing_scikit_learn(dataset):
    """Sépare le dataset en deux et applique toutes les transformations nécessaires avant de faire tourner le modèle"""
    
    print("Séparation de la cible (Y) et des variables explicatives (X)...")
    cible = "price"
    # on retire la colonne listing_id qui ne sert pas dans les variables du modèle mais qui sert après
    col_groupes = "listing_id"
    Y = dataset.loc[: , cible]
    X = dataset.drop(columns=[cible, col_groupes])
    variables_explicatives = X.columns
    print("Terminé.\n")

    print("Création d'un groupe par logement pour qu'un même logement ne soit pas dans l'entraînement et dans le test...")
    groupes = dataset[col_groupes]
    print("Terminé.\n")

    print("Séparation du dataset en deux parties pour l'entraînement et les tests...")
    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, test_idx = next(gss.split(X, Y, groups=groupes))
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    Y_train, Y_test = Y.iloc[train_idx], Y.iloc[test_idx]
    print("Proportion finale d'observations dans la portion de test: ",round((len(X_test) / len(X)*100),2))
    print("Terminé.\n")

    print("Détection automatique des variables catégorielles et numériques...")
    variables_numeriques = []
    variables_categorielles = []
    for column,type in X.dtypes.items():
        if ('float' in str(type)) or ('int' in str(type)) :
            variables_numeriques.append(column)
        else :
            variables_categorielles.append(column)
    print('Variables numériques ', variables_numeriques)
    print('Variables catégorielles ', variables_categorielles)
    print("Terminé.\n")

    print("Création du pipeline de traitement pour les variables explicatives numériques...")
    # ajouter un traitement des valeurs manquantes le cas échéant
    encodeur_var_numerique = Pipeline(
    steps=[
        ("scaler", StandardScaler()) 
    ]
    )
    print("Terminé.\n")


    print("Création du pipeline de traitement pour les variables explicatives catégorielles...")
    # ajouter un traitement des valeurs manquantes le cas échéant
    encodeur_var_categorielle = Pipeline(
    steps=[
        ("encoder", OneHotEncoder(drop="first"))
    ]
    )
    print("Terminé.\n")


    print("Création du préprocesseur qui décrit tous les traitements à effectuer sur les variables explicatives...")
    preprocessor = ColumnTransformer(
    transformers=[
        ('num', encodeur_var_numerique, variables_numeriques),
        ('cat', encodeur_var_categorielle, variables_categorielles)
    ])
    print("Terminé.\n")

    return X_train, Y_train, X_test, Y_test, preprocessor



# ---------- Programme principal ----------


def preprocess_ml_all(tables_supabase):

    dataset = nettoyage_dataframe(tables_supabase)
    return preprocessing_scikit_learn(dataset)


if __name__ == "__main__":

    from .ml_extract import extract_ml_all
    preprocess_ml_all(extract_ml_all())