"""API du modèle de prix (FastAPI).

Pour l'instant : seulement /health. La route /predict viendra avec model.joblib.
"""
from fastapi import FastAPI

app = FastAPI(title="Airbnb ou bail classique - API")


@app.get("/health")
def health():
    return {"status": "ok"}
