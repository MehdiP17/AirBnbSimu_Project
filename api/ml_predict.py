"""Charger le modèle de ML sauvegardé et prédire le prix de nouveaux logements."""


from pathlib import Path
import joblib
import pandas as pd


# model.joblib est dans le même dossier que ce fichier
CHEMIN_MODELE = Path(__file__).resolve().parent / "model.joblib"


def chargement_modele(chemin=CHEMIN_MODELE):
    """Charge le fichier joblib qui contient le pipeline entraîné"""

    print(f"Chargement du modèle depuis {chemin}...")
    modele = joblib.load(chemin)
    print("Terminé.\n")

    return modele


def preparation_donnees(donnees_utilisateur, modele):
    """Transforme les données saisies par l'utilisateur pour avoir le même format que les données de l'entraînement"""

    # la saisie des données d'un appartement renvoie un dictionnaire à transformer en dataframe
    df = pd.DataFrame([donnees_utilisateur])

    # Mêmes conversions que dans nettoyage_dataframe()
    if "district" in df.columns:
        df["district"] = df["district"].astype("str")
    if "bedrooms" in df.columns:
        df["bedrooms_grouped"] = df["bedrooms"].clip(upper=4)
    if "bathrooms" in df.columns:
        df["bathrooms_grouped"] = df["bathrooms"].clip(upper=3)
    if "checkin_month" in df.columns:
        df["quarter"] = (df["checkin_month"] - 1) // 3 + 1
        df["quarter"] = (df["quarter"]).astype("str")
    if "accommodates" in df.columns:
        df["accommodates_grouped"] = df["accommodates"].clip(upper=10)
    

    # Vérifie qu'il ne manque aucune variable explicative attendue par le modèle
    colonnes_attendues = list(modele.feature_names_in_)
    colonnes_manquantes = set(colonnes_attendues) - set(df.columns)
    if colonnes_manquantes:
        raise ValueError(f"Colonnes manquantes pour la prédiction : {colonnes_manquantes}")

    # Garde uniquement les colonnes attendues, dans le bon ordre
    return df[colonnes_attendues]


def prediction_prix(modele, donnees_utilisateur):
    """Renvoie le prix prédit par le modèle"""

    observation = preparation_donnees(donnees_utilisateur, modele)
    prediction = modele.predict(observation)[0]

    return round(float(prediction), 2)


# ---------- Programme principal ----------


def predict_ml_all(donnees_utilisateur):

    modele = chargement_modele()
    return prediction_prix(modele, donnees_utilisateur)


if __name__ == "__main__": 
    
    # Vérification rapide : le modèle se charge et on affiche les colonnes à fournir
    modele = chargement_modele()
    print("Colonnes attendues par le modèle :", list(modele.feature_names_in_))

    #Exemple test
    donnees = {"district": "11", "quarter": "3", "accommodates_grouped": 4, "n_amenities": 25, "bedrooms_grouped": 2, "bathrooms_grouped": 1 }
    prix = predict_ml_all(donnees)
    print(f"Le simulateur recommande un prix aux alentours de {prix}€/nuit")