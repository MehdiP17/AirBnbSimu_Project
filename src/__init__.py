# src/__init__.py
from pathlib import Path
from dotenv import load_dotenv

# Charger le .env du projet dès que le package src est importé
# (chemin calculé depuis ce fichier, donc ça marche peu importe d'où on lance le code)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# On expose directement les fonctions principales pour simplifier les imports
from .transform import transform_all
from .checks import summary