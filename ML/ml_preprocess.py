"""Transformer le dataframe et créer le préprocesseur utilisé sur les variables explicatives"""


from types import SimpleNamespace
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer



def nettoyage_dataframe(tables_supabase):
    """Garde un dataframe réduit à l'essentiel pour le ML"""
        
    dfs = tables_supabase
    df = SimpleNamespace(**dfs)

    print("Baseline ML: seules les tables listings et listing_snapshots sont retenues.\n")

    print("Début des modifications sur listing_snapshots pour ne garder qu'un prix moyen par listing...")
    useless_columns_listing_snapshots = ['snapshot_date', 'statement', 'with_taxes',
       'checkin_month','number_of_reviews_ltm', 'days_before_checkin', 'test_nights', 'minimum_nights', 'nights_an']
    
    df.listing_snapshots = df.listing_snapshots.drop(useless_columns_listing_snapshots, axis = 1)

    df.listing_snapshots = (
        df.listing_snapshots
        .groupby("listing_id", as_index=False)
        .agg({
            "price": "mean"
        })
        .round(2)
    )
    print("Fin des modifications sur listing_snapshots.\n")

    print("Début de la fusion avec listings...")
    dataset = df.listings.merge(
        df.listing_snapshots[["listing_id", "price"]],
        on="listing_id",
        how="inner"
    )
    print("Fin de la fusion.\n")

    print("Suppression des colonnes non utilisées dans le dataset...")
    useless_columns_dataset_ml = ["listing_id", "room_type", "bedrooms", "bathrooms", "rooms", "latitude", "longitude"]
    dataset = dataset.drop(useless_columns_dataset_ml, axis = 1)

    print("Conversion des types de colonnes dans le dataset...")
    dataset["district"] = dataset["district"].astype("str")

    print("Fin du traitement, dataset prêt pour le préprocessing avec scikit-learn.\n")

    return dataset



def preprocessing_scikit_learn(dataset):
    """Sépare le dataset en deux et applique toutes les transformations nécessaires avant de faire tourner le modèle"""
    
    print("Séparation de la cible (Y) et des variables explicatives (X)...")
    cible = "price"
    Y = dataset.loc[: , cible]
    X = dataset.drop(cible, axis = 1)
    variables_explicatives = X.columns
    print("Terminé.\n")

    print("Séparation du dataset en deux parties pour l'entraînement et les tests...")
    X_train, X_test, Y_train, Y_test = train_test_split(X, Y, test_size=0.2, random_state=42)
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
    encodeur_var_numerique = Pipeline(
    steps=[
        ("scaler", StandardScaler()) 
    ]
    )
    print("Terminé.\n")


    print("Création du pipeline de traitement pour les variables explicatives catégorielles...")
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