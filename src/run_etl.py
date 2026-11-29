"""Lance le pipeline complet : extract.py, puis transform.py, puis load.py.

On s'arrête à la première erreur (fail-fast) : inutile de charger la base
si l'étape précédente a échoué.
"""
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
ETAPES = ["extract.py", "transform.py", "load.py"]


def main():
    for nom in ETAPES:
        print(f"\n===== ÉTAPE : {nom} =====", flush=True)
        # cwd=ICI : transform.py fait « import checks », il doit trouver src/
        resultat = subprocess.run([sys.executable, nom], cwd=ICI)
        if resultat.returncode != 0:
            print(f"ERREUR dans {nom} (code {resultat.returncode}) : pipeline arrêté.", flush=True)
            sys.exit(resultat.returncode)
    print("\nPipeline terminé sans erreur.", flush=True)


if __name__ == "__main__":
    main()
