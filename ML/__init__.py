# ml/__init__.py
from pathlib import Path
from dotenv import load_dotenv

# Charger le .env du projet dès que le package ML est importé
# (chemin calculé depuis ce fichier, donc ça marche peu importe d'où on lance le code)
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

#chemin partagé
API_PATH = BASE_DIR / "api"

# On expose directement les fonctions principales pour simplifier les imports
from .ml_extract import extract_ml_all
from .ml_preprocess import preprocess_ml_all
