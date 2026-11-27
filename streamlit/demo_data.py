"""Données de DÉMONSTRATION (fictives) pour afficher quelque chose avant que Supabase soit rempli.

À supprimer / remplacer par de vraies requêtes SQL quand load.py aura chargé la base.
"""
import numpy as np
import pandas as pd

COMMISSION = 0.20
SCENARIOS = {"Prudent": 0.72, "Central": 0.50, "Favorable": 0.305}

# Loyer meublé indicatif en €/m² par arrondissement (valeurs inventées, ordre de grandeur réaliste)
LOYER_M2 = {1: 36, 2: 35, 3: 36, 4: 37, 5: 34, 6: 38, 7: 37, 8: 35, 9: 33, 10: 31,
            11: 32, 12: 29, 13: 28, 14: 30, 15: 30, 16: 32, 17: 31, 18: 29, 19: 26, 20: 27}


def demo_listings(n=800, graine=42):
    """Fabrique n logements fictifs (toujours les mêmes grâce à la graine)."""
    rng = np.random.default_rng(graine)
    arr = rng.integers(1, 21, n)
    surface = rng.gamma(6, 7, n).clip(12, 150).round()
    capacite = np.clip((surface / 14).round() + rng.integers(0, 2, n), 1, 8).astype(int)
    centre = np.where(arr <= 8, 18, 0)
    prix = (45 + 1.1 * surface + 5 * capacite + centre + rng.normal(0, 12, n)).clip(35, 450).round()
    df = pd.DataFrame({"arrondissement": arr, "surface_m2": surface, "capacite": capacite, "prix_nuit": prix})
    df["loyer_bail_mois"] = (df["arrondissement"].map(LOYER_M2) * df["surface_m2"]).round()
    for nom, taux in SCENARIOS.items():
        df[f"net_{nom.lower()}"] = (df["prix_nuit"] * 30 * taux * (1 - COMMISSION)).round()
    df["airbnb_gagne"] = df["net_central"] > df["loyer_bail_mois"]
    return df
