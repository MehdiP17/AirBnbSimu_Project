"""API du modèle de prix (FastAPI).

Routes :
  GET  /health   : l'API répond, et dit si le vrai modèle est chargé.
  POST /predict  : prix par nuit estimé pour un logement.

Tant que model.joblib est vide (le notebook ML n'a pas encore tourné),
/predict renvoie un prix PROVISOIRE calculé par une formule simple.
Le contrat (entrées / sorties) ne changera pas quand le vrai modèle arrivera.
"""
import os
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Airbnb ou bail classique - API")

MODEL_PATH = Path(os.getenv("MODEL_PATH", "/app/model.joblib"))


def charger_modele():
    """Charge model.joblib s'il existe et n'est pas vide, sinon renvoie None."""
    if not MODEL_PATH.exists() or MODEL_PATH.stat().st_size == 0:
        return None
    import joblib

    return joblib.load(MODEL_PATH)


MODELE = charger_modele()


class Logement(BaseModel):
    """Les informations qu'on demande à l'utilisateur dans le simulateur."""

    arrondissement: int = Field(ge=1, le=20, description="Arrondissement de Paris (1 à 20)")
    pieces: int = Field(ge=1, le=10, description="Nombre de pièces")
    surface_m2: float = Field(gt=0, le=500, description="Surface en m²")
    capacite: int = Field(ge=1, le=16, description="Nombre de voyageurs accueillis")
    equipements: list[str] = Field(default_factory=list, description="Équipements (wifi, lave-linge…)")


def prix_provisoire(l: Logement) -> float:
    """Formule PROVISOIRE (à supprimer quand model.joblib existe)."""
    # base + surface + bonus centre de Paris + bonus par équipement
    centre = 15 if l.arrondissement <= 8 else 0
    return round(40 + 1.2 * l.surface_m2 + 6 * l.capacite + centre + 2 * len(l.equipements), 2)


@app.get("/health")
def health():
    return {"status": "ok", "modele_charge": MODELE is not None}


@app.post("/predict")
def predict(logement: Logement):
    if MODELE is None:
        return {"prix_nuit": prix_provisoire(logement), "modele": "provisoire"}
    # TODO : adapter l'ordre/les colonnes aux features du notebook ML.
    raise NotImplementedError("Brancher les features du vrai modèle ici.")
