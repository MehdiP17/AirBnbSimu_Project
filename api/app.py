"""API du modèle de prix (FastAPI).

Routes :
  GET  /health   : l'API répond, et dit si le vrai modèle est chargé.
  POST /predict  : prix par nuit estimé pour un logement.

Entrées de /predict : les mêmes noms que les colonnes de listings et listing_snapshots
(ceux qu'envoie le simulateur Streamlit).
Sortie de /predict : {"price": prix par nuit, "model": "ml"}.
Si model.joblib manque, l'API refuse de démarrer (erreur visible dans les logs).
"""
import os
from pathlib import Path

import joblib
from fastapi import FastAPI
from pydantic import BaseModel, Field

# prediction_prix() : garde les colonnes attendues par le modèle, dans le bon ordre, puis prédit.
from ml_predict import prediction_prix

app = FastAPI(title="Airbnb ou bail classique - API")

# Chemin du modèle dans Docker - docker-compose.yml --> /app/model.joblib.
MODEL_PATH = Path(os.getenv("MODEL_PATH", "/app/model.joblib"))


def load_model():
    """Charge model.joblib. Arrête l'API avec un message clair si le fichier manque."""
    # Si le modèle ne charge pas --> raise erreur
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Modèle introuvable : {MODEL_PATH}.")
    return joblib.load(MODEL_PATH)

# Le modèle est chargé une seule fois, au démarrage de l'API.
MODEL = load_model()

# Definir noms, type, regle de chaque champ récupéré du simulateur
# Exactement comme attendu par l'API
class Listing(BaseModel):
    """Le logement envoyé par le simulateur (mêmes noms que les variables X du modèle)."""

    # Variables décrites par l'utilisateur
    # Champs obligatoires à remplir
    district: int = Field(ge=1, le=20, description="Arrondissement de Paris (1 à 20)")
    accommodates: int = Field(ge=1, le=16, description="Nombre de voyageurs")
    bedrooms: int = Field(ge=0, le=10, description="Nombre de chambres (0 = studio)")
    bathrooms: float = Field(ge=0, le=5, description="Nombre de salles de bain")
    n_amenities: int = Field(ge=0, description="Nombre d'équipements")
    # Variables fixées par le simulateur 
    # Valeurs par défaut si elles manquent
    room_type: str = Field(default="Entire home/apt", description="Type de logement")
    days_before_checkin: int = Field(default=30, ge=0, description="Jours entre la réservation et l'arrivée")
    test_nights: int = Field(default=3, ge=1, le=28, description="Durée du séjour test, en nuits")
    checkin_month: int = Field(ge=1, le=12, description="Mois d'arrivée (1 à 12)")

@app.get("/health")
def health():
    """Vérifie que l'API répond et donc le modèle est chargé."""
    return {"status": "ok"}

# listing: Listing --> le listing doit == à la classe listing
@app.post("/predict")
def predict(listing: Listing):
    """Prix par nuit estimé pour le logement reçu."""
    # model_dump() : transforme le logement reçu en dictionnaire Python.
    # prediction_prix() ne garde que les colonnes connues du modèle (les autres sont ignorées).
    price = prediction_prix(MODEL, listing.model_dump())
    return {"price": price, "model": "ml"}

