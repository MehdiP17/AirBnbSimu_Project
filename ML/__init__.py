# ML/__init__.py
from pathlib import Path
from dotenv import load_dotenv

# Charger le .env du projet dès que le package ML est importé
# (chemin calculé depuis ce fichier, donc ça marche peu importe d'où on lance le code)
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

#chemin partagé
# Modif Mirado (01/12) : le dossier s'appelle "api" en minuscules, et non "API".
# Sous Windows la casse est ignorée, donc "API" marchait chez nous ; sous Linux (Docker, GitHub Actions)
# les noms sont sensibles à la casse : le dossier "API" n'existe pas et la sauvegarde de model.joblib échouait.
API_PATH = BASE_DIR / "api"

# On expose directement les fonctions principales pour simplifier les imports
from .ml_extract import extract_ml_all
from .ml_preprocess import preprocess_ml_all
