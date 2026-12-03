# Airbnb ou bail classique ?

Application qui aide un propriétaire parisien à choisir entre **location courte durée (Airbnb)** et **bail classique** (meublé annuel ou bail mobilité). Elle s'appuie sur les données du site [Inside Airbnb](https://insideairbnb.com/fr/get-the-data/) et sur la législation relative à l'[encadrement des loyers de Paris](https://www.data.gouv.fr/datasets/logement-encadrement-des-loyers).  
Un modèle de machine learning estime le prix par nuit d'un logement s'il est mis en location sur Airbnb.  
Un calcul est effectué pour estimer le revenu  généré par un bail classique.  
Le simulateur compare les revenus annuels des différentes options.


## Fonctionnalités

- **Pipeline ETL** : téléchargement des données brutes vers AWS S3, nettoyage, contrôles qualité, chargement dans Supabase (PostgreSQL).
- **Modèle de prix** : régression linéaire et Random Forest Regressor comparées ; le modèle qui minimise la MAE en validation croisée est sauvegardé dans `api/model.joblib`.
- **API FastAPI** : `GET /health` et `POST /predict` (prix par nuit estimé).
- **Application Streamlit** :
  - dashboard location courte durée (prix par mois, distribution, cartes par arrondissement, équipements) ;
  - dashboard loyers de référence (bail classique) ;
  - simulateur de revenus selon le statut du logement (résidence principale : 90 nuits/an maximum selon lé réglementation ; résidence secondaire : bail meublé ou bail mobilité).
- **CI GitHub Actions** sur `main` : compilation Python, build des 3 images Docker (api, streamlit, etl), test de l'API.

## Architecture

Schémas détaillés : [docs/architecture.png](docs/architecture.png),  
Modèle de données : [docs/ERD_AirBnB.png](docs/ERD_AirBnB.png),  
Dictionnaire : [docs/data_dictionnary.xlsx](docs/data_dictionnary.xlsx).

## Installation et lancement

### Prérequis

- Docker et Docker Compose
- Python 3.12 (pour lancer l'ETL ou le ML hors Docker)
- Un fichier `.env` à la racine (non versionné); en CI, les valeurs proviennent des *GitHub Secrets/Variables*
- Un compte AWS dont les clés sont définies dans le fichier .env
- Un compte Supabase dont les clés sont définies dans le fichier .env;  


### Mise en route

1. **Supabase** : exécuter sql/schema.sql pour créer les tables puis sql/grants.sql pour attribuer des droits au rôle utilisé par l'ETL. Récupérer les clés et chaîne de connexion (`postgresql://...`).

2. **S3** : créer un bucket dans une région, puis un utilisateur IAM affecté à un groupe avec les permissions suivantes
`AmazonS3ExpressFullAccess` / `AmazonS3FilesFullAccess` / `AmazonS3FullAccess` ; récupérer les clés.


### Lancer l'application (API + Streamlit)

```powershell
docker compose up --build
```

- API : http://localhost:8000/docs
- Streamlit : http://localhost:8501

Arrêt : `docker compose down`. Les dossiers `api/` et `streamlit/` sont montés en volume : une modification est prise en compte sans rebuild.

### Lancer l'ETL (à la demande)

```powershell
docker compose run --rm etl
```

Ou hors Docker, depuis la racine : `python -m src.etl`. Mettre `DRY_RUN = True` dans [src/etl.py](src/etl.py) pour un test à blanc (pas d'écriture S3/Supabase, export CSV dans un dossier `data/exports/`). L'extraction ne retélécharge les données que si la dernière mise à jour date de plus de 30 jours.

### Réentraîner le modèle

```powershell
pip install -r requirements.txt
```

```powershell
python -m ML.ml_train
```

Lit les tables Supabase, entraîne, compare et écrase `api/model.joblib`.  
Démarche et choix détaillés : [docs/etapes_construction_ml.md](docs/etapes_construction_ml.md).

## Structure des dossiers

```
.
├── api/              API FastAPI (app.py, ml_predict.py, model.joblib)
├── docs/             Architecture, ERD, dictionnaire de données, notes ML
├── etl/              Dockerfile et dépendances du pipeline
├── ML/               Extraction Supabase, preprocessing, entraînement
├── sql/              schema.sql (tables) et kpis.sql (requêtes des dashboards)
├── src/              ETL : extract.py, transform.py, load.py, checks.py, etl.py
├── streamlit/        app.py, pages/ (dashboards + simulateur), data_request.py, viz_projet.py
├── .github/workflows CI (ci.yaml)
├── docker-compose.yml
└── requirements.txt  Dépendances complètes (dev, notebooks, ML)
```

## Exemples d'utilisation

Prédire un prix par nuit :

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body '{"district": 11, "accommodates": 4, "bedrooms": 1, "bathrooms": 1, "n_amenities": 25, "checkin_month": 7}'
```

Réponse : `{"price": <prix en €>, "model": "ml"}`. Un arrondissement hors 1–20 renvoie une erreur 422.

Dans Streamlit : ouvrir la page **Simulateur**, choisir l'arrondissement, le quartier, les caractéristiques du logement et le statut (principale / secondaire / pas encore défini) ; le simulateur appelle `/predict` pour chaque mois et compare au loyer de référence.

## Choix et limites connues

- **Pas de base locale** : les données sont sur Supabase (hébergé). Sans .env, seule l'API fonctionne ; les dashboards et le simulateur affichent une erreur "Fichier .env manquant ou incomplet"
- **Modèle** : hypothèse d'un nouvel hôte sans profil ni note, ce qui plafonne probablement les prix prédits. Variables manquantes : localisation plus fine, type d'équipements, balcon/vue. Outliers retirés (± 2 écarts-types par capacité, ~5 % des annonces).
- **Simulateur** : [commission Airbnb fixée à 15,5 % et supportée par l'hôte depuis septembre 2026](https://fr.airbnb.be/resources/hosting-homes/a/simplifying-service-fees-on-airbnb-771), plafond légal de 90 nuits/an pour une résidence principale (avertissement en cas de dépassement mais pas de blocage).
- **Casse du dossier ML** : versionné en `ML/` mais importé en `ml` dans `ml_train.py` ; fonctionne sous Windows, à corriger pour Linux/Docker.

## État actuel et prochaines étapes

**En place** : ETL complet, schéma Supabase, modèle entraîné, API, dashboards, simulateur, CI.

**En cours** :
- tests `pytest` dans la CI,
- ETL planifié de façon hebdomadaire (avec secrets GitHub),
- déploiement sur Render pour rendre l'application publique
