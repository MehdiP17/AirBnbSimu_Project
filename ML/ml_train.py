"""Entraîner, comparer et sauvegarder les modèles de machine learning"""


import joblib                                      
import pandas as pd                                
from sklearn.base import clone                     
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GridSearchCV, cross_val_score
from sklearn.pipeline import Pipeline
from ml import API_PATH                            
from .ml_extract import extract_ml_all
from .ml_preprocess import preprocess_ml_all


def creation_pipelines_modeles(preprocessor):

    # Chaque modèle est un Pipeline avec le préprocesseur et la régression
    lineaire = Pipeline([
        ("preprocessor", clone(preprocessor)),
        ("regression", LinearRegression()),
    ])

    # Pour le Random Forest, GridSearchCV teste toutes les combinaisons
    # d'hyperparamètres (3 x 3 x 3 = 27) en validation croisée sur 3 plis
    # et garde la meilleure selon la MAE
    foret = GridSearchCV(
        Pipeline([
            ("preprocessor", clone(preprocessor)),
            ("regression", RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=1)),
        ]),
        param_grid={
            #possibilité de passer n_estimators en paramètre
            #profondeur maximale de l'arbre
            "regression__max_depth": [None, 10, 20],
            #nb min d'observations dans chaque feuille
            "regression__min_samples_leaf": [1, 5, 10],
            #part de variables que l'arbre peut regarder à chaque étape
            "regression__max_features": [1.0, 0.5, "sqrt"],
        },
        cv=3,
        #neg_MAE car scikit-learn veut toujours une métrique « plus grand = mieux »
        scoring="neg_mean_absolute_error",
        #tous les coeurs disponibles du processeur sont utilisés en parallèle pour le GridSearch
        n_jobs=-1,
    )

    modeles = {"Régression linéaire": lineaire, "Random Forest": foret}

    print("Le pipeline est créé pour chaque modèle.\n")

    return modeles

def entrainement_et_evaluation_modeles(X_train, Y_train, X_test, Y_test, modeles):

    resultats = []

    for nom, modele in modeles.items():

        print(f"Début de l'entraînement du modèle {nom}")
        # Entraînement du modèle
        print(f"Entraînement : {nom}...")
        modele.fit(X_train, Y_train)

        # Pour le Random Forest, on garde uniquement le meilleur pipeline trouvé
        if hasattr(modele, "best_estimator_"):
            # best_score_ est négatif à cause du neg_
            mae_cv = -modele.best_score_
            print(f"Meilleurs hyperparamètres pour {nom} :", modele.best_params_)
            modele = modeles[nom] = modele.best_estimator_

        # Pour la régression linéaire on calcule la MAE en validation croisée aussi
        else:
            mae_cv = -cross_val_score(
            modele, X_train, Y_train, cv=3, scoring="neg_mean_absolute_error"
            ).mean()
            print(-cross_val_score(
            modele, X_train, Y_train, cv=3, scoring="neg_mean_absolute_error"
            ))

        # Prédictions sur les données d'entraînement et de test
        pred_train = modele.predict(X_train)
        pred_test = modele.predict(X_test)

        # R² : part de variance du prix expliquée (proche de 1 = bien)
        # MAE : erreur moyenne en euros (proche de 0 = bien)
        # Un gros écart train/test signale du surapprentissage.
        resultats.append({
            "Modèle": nom,
            "R² train": r2_score(Y_train, pred_train),
            "R² test": r2_score(Y_test, pred_test),
            "MAE train (€)": mean_absolute_error(Y_train, pred_train),
            "MAE CV (€)": mae_cv, 
            "MAE test (€)": mean_absolute_error(Y_test, pred_test),
        })

        print(f"Fin de l'entraînement du modèle {nom}\n")

    print("Stockage des résultats dans un tableau...")
    tableau_comparaison_modeles = pd.DataFrame(resultats).set_index("Modèle").round(4)
    print("\n", tableau_comparaison_modeles.to_string(), "\n")

    return tableau_comparaison_modeles, modeles

def choix_modele_et_sauvegarde(tableau_comparaison_modeles, modeles):

    print("Choix du modèle en fonction de la MAE...")
    #choix du modèle qui minimise l'erreur moyenne
    meilleur_nom = tableau_comparaison_modeles["MAE CV (€)"].idxmin()
    meilleur_modele = modeles[meilleur_nom]
    print(f"Meilleur modèle : {meilleur_nom}")

    print("Sauvegarde du meilleur modèle...")
    #sauvegarde du modèle
    joblib.dump(meilleur_modele, API_PATH / "model.joblib", compress=3)
    print(f"Modèle sauvegardé dans {API_PATH / 'model.joblib'}")

    return meilleur_modele, tableau_comparaison_modeles


# ---------- Programme principal ----------

def train_ml_all(X_train, Y_train, X_test, Y_test, preprocessor):
    modeles = creation_pipelines_modeles(preprocessor)
    tableau_comparaison_modeles , modeles = entrainement_et_evaluation_modeles (X_train, Y_train, X_test, Y_test, modeles)
    return choix_modele_et_sauvegarde (tableau_comparaison_modeles, modeles)


if __name__ == "__main__":
    train_ml_all(*preprocess_ml_all(extract_ml_all()))
