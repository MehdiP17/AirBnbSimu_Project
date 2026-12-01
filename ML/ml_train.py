"""Entraîner, évaluer et sauvegarder le modèle de machine learning"""


from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import r2_score, mean_absolute_error
import joblib
from .ml_extract import extract_ml_all
from .ml_preprocess import preprocess_ml_all
from ml import API_PATH


def entrainement_et_predictions_pipeline (X_train, Y_train, X_test, preprocessor):
    """Création du pipeline qui contient le préprocesseur et la régression linéaire, puis entraînement et prédictions"""

    print("Création du pipeline...")
    modele = Pipeline(steps=[
        ("preprocessor", preprocessor),
        ("regression", LinearRegression()),
    ])
    print("Terminé.\n")

    print("Début de l'entraînement...")
    modele.fit(X_train, Y_train)
    print("Fin de l'entraînement.\n")

    print("Prédiction sur la portion du dataset dédiée à l'entraînement...")
    Y_train_pred = modele.predict(X_train)
    print("Terminé.\n")

    print("Prédiction sur la portion du dataset dédiée aux tests...")
    Y_test_pred = modele.predict(X_test)
    print("Terminé.\n")

    return Y_train_pred, Y_test_pred, modele


def evaluation_performance_modele(Y_train, Y_train_pred, Y_test, Y_test_pred, nb_variables):
    """Calculs du coefficient de détermination, coefficient de détermination ajusté et erreur moyenne absolue"""

    print("Coefficient de détermination (R²):")
    print("Part de variance du prix expliquée par le modèle => tendre vers 1.")
    print("R² obtenu sur le dataset d'entraînement : ", r2_score(Y_train, Y_train_pred))
    print("R² obtenu sur le dataset de test : ", r2_score(Y_test, Y_test_pred))

    print("\nCoefficient de détermination ajusté (R² ajusté):")
    print("Part de variance du prix expliquée par le modèle, avec facteur pénalisant le nombre de variables => tendre vers 1.")    
    r2 = r2_score(Y_test, Y_test_pred)
    n = len(Y_test)        # Nombre d'observations
    p = nb_variables    # Nombre de variables explicatives
    r2_ajuste = 1 - (1 - r2) * (n - 1) / (n - p - 1)
    print(f"R² ajusté obtenu sur le dataset de test : {r2_ajuste:.4f}")

    print("\nErreur moyenne absolue (MAE):")
    print("Erreur moyenne en euros => tendre vers 0.") 
    print("MAE obtenue sur le dataset d'entraînement : ", mean_absolute_error(Y_train, Y_train_pred))
    print("MAE obtenue sur le dataset de test : ", mean_absolute_error(Y_test, Y_test_pred))

    return None



def sauvegarde_modele(modele, chemin=API_PATH/"model.joblib"):
    """Sauvegarde le pipeline entraîné dans un fichier joblib"""

    print(f"\nSauvegarde du modèle dans {chemin}")
    joblib.dump(modele, chemin)
    print("... Terminé.\n")



# ---------- Programme principal ----------


def train_ml_all(X_train, Y_train, X_test, Y_test, preprocessor):

    Y_train_pred, Y_test_pred, modele = entrainement_et_predictions_pipeline(X_train, Y_train, X_test, preprocessor)
    nb_variables = modele.named_steps["regression"].n_features_in_
    evaluation_performance_modele(Y_train, Y_train_pred, Y_test, Y_test_pred, nb_variables)
    sauvegarde_modele(modele)
    return modele


if __name__ == "__main__":

    train_ml_all(*preprocess_ml_all(extract_ml_all()))