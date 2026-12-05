# Airbnb ou bail classique ?

Application d'aide à la décision pour un propriétaire parisien : vaut-il mieux louer son
logement en **courte durée (Airbnb)**, en **bail meublé annuel** ou en **bail mobilité** ?

---

## 1. Contexte et objectif

À Paris, la location courte durée est encadrée (90 nuits par an maximum pour une résidence
principale, changement d'usage obligatoire pour une résidence secondaire) et les loyers des
baux classiques sont plafonnés par l'encadrement des loyers. Un propriétaire a donc
besoin d'un chiffrage concret pour comparer les options qui s'offrent à lui.

Le projet couvre toute la chaîne, de la donnée brute à l'application :

- **collecte et préparation des données** publiques ([Inside Airbnb](https://insideairbnb.com/fr/get-the-data/)
  et [encadrement des loyers de Paris](https://www.data.gouv.fr/datasets/logement-encadrement-des-loyers))
  via un pipeline ETL contrôlé ;
- **modèle de machine learning** qui estime le prix par nuit d'un logement mis en location sur Airbnb ;
- **API REST** (FastAPI) qui expose ce modèle ;
- **application Streamlit** : dashboards de marché et simulateur qui compare les revenus
  annuels Airbnb / bail meublé / bail mobilité ;
- **industrialisation** : conteneurs Docker, CI GitHub Actions, ETL rejoué chaque mois
pour contrôler les données (version simulation).

---

## 2. Architecture

![Architecture du projet](docs/architecture.png)

Les données suivent une **architecture médaillon** :

**Bronze**: Données brutes, telles qu'extraites des sources (colonnes contenant des informations personnelles retirées) 
AWS S3
**Silver**: Données nettoyées, filtrées, contrôlées et normalisées
Tables PostgreSQL (Supabase)
**Gold**: Données prêtes à consommer, servies à Streamlit et au machine learning
Requêtes SQL des dashboards, jeu d'entraînement

Documentation complémentaire :

- **Modèle de données** : [docs/ERD_AirBnB.png](docs/ERD_AirBnB.png) — schéma SQL dans [sql/schema.sql](sql/schema.sql).
- **Dictionnaire de données** : [docs/data_dictionnary.xlsx](docs/data_dictionnary.xlsx).
- **Démarche ML** : [docs/etapes_construction_ml.md](docs/etapes_construction_ml.md).

Trois services Docker sont définis dans [docker-compose.yml](docker-compose.yml) :

| Service | Rôle | Démarrage | URL locale |
| --- | --- | --- | --- |
| `api` | FastAPI, sert le modèle de prix | `docker compose up` | http://localhost:8000/docs |
| `streamlit` | Dashboards et simulateur | `docker compose up` | http://localhost:8501 |
| `etl` | Pipeline extract → transform → load | à la demande (`profile: etl`) | — |

Il n'y a **pas de base locale** : les données sont sur Supabase (PostgreSQL).

---

## 3. Pile technique

- **Langage** : Python 3.12
- **Données** : pandas, boto3 (AWS S3), SQLAlchemy + psycopg2 (Supabase / PostgreSQL)
- **Modèle** : scikit-learn (régression linéaire et Random Forest Regressor, `GridSearchCV`), joblib
- **API** : FastAPI + Uvicorn, validation des entrées avec Pydantic
- **Application** : Streamlit, Plotly, Matplotlib / Seaborn
- **Conteneurisation** : Docker, Docker Compose
- **CI / planification** : GitHub Actions
- **Tests** : pytest + `streamlit.testing` (AppTest)

---

## 4. Structure du dépôt

```
.
├── .github/workflows/
│   ├── ci.yaml                     # CI : compilation, build Docker, test API, tests Streamlit
│   └── etl.yaml                    # ETL en simulation (manuel + le 1er de chaque mois)
├── api/                            # Service API (FastAPI)
│   ├── app.py                      # Routes /health et /predict
│   ├── ml_predict.py               # Préparation des entrées + prédiction
│   ├── model.joblib                # Modèle entraîné (versionné)
│   ├── Dockerfile
│   └── requirements.txt
├── docs/                           # Architecture, ERD, dictionnaire, démarche ML
├── etl/                            # Image Docker du pipeline
│   ├── Dockerfile
│   └── requirements.txt
├── ml/                             # Entraînement du modèle
│   ├── ml_extract.py               # Lecture des tables Supabase
│   ├── ml_preprocess.py            # Nettoyage, outliers, split, préprocesseur
│   └── ml_train.py                 # Entraînement, comparaison, sauvegarde
├── sql/
│   ├── schema.sql                  # Création des tables
│   ├── grant.sql                   # Droits du rôle utilisé par l'ETL
│   └── kpis.sql                    # Requêtes des dashboards (référence)
├── src/                            # Pipeline ETL
│   ├── extract.py                  # Sources web -> S3 (bronze)
│   ├── transform.py                # S3 -> tables propres (silver)
│   ├── load.py                     # Tables -> Supabase (transactionnel)
│   ├── checks.py                   # Contrôles qualité pré / post-transformation
│   └── etl.py                      # Point d'entrée : python -m src.etl
├── streamlit/                      # Application
│   ├── app.py                      # Navigation entre les pages
│   ├── pages/
│   │   ├── Accueil.py
│   │   ├── 0_La_location_courte_duree.py
│   │   ├── 1_La_location_bail_classique.py
│   │   └── 2_Simulateur_de_revenu.py
│   ├── data_request.py             # Connexion Supabase + requêtes (cache 1 h)
│   ├── viz_projet.py               # Graphiques et cartes
│   ├── arrondissements.geojson
│   ├── Dockerfile
│   └── requirements.txt
├── tests/                          # Tests des pages Streamlit (fausse base, fausse API)
│   ├── conftest.py
│   ├── test_streamlit_pages.py
│   └── requirements.txt
├── docker-compose.yml
├── requirements.txt                # Dépendances complètes (dev, notebooks, ML)
└── .env.example
```

---

## 5. Prérequis

- **Docker** et **Docker Compose**
- **Python 3.12** (pour lancer l'ETL, l'entraînement ou les tests hors Docker)
- Un compte **AWS** avec un bucket **S3** et une paire de clés IAM
- Un projet **Supabase** (PostgreSQL)

---

## 6. Variables d'environnement

Copier [.env.example](.env.example) en `.env` à la racine et le remplir. Le fichier `.env`
n'est **jamais versionné** (ignoré par `.gitignore`) ; en CI, les valeurs viennent des
*GitHub Secrets*.

| Variable | Utilisée par | Rôle |
| --- | --- | --- |
| `AWS_ACCESS_KEY_ID` | ETL | Clé IAM |
| `AWS_SECRET_ACCESS_KEY` | ETL | Secret IAM |
| `AWS_BUCKET_NAME` | ETL | Bucket S3 des fichiers bruts |
| `AWS_REGION_NAME` | ETL | Région du bucket (ex. `eu-west-3`) |
| `SUPABASE_CONNECTION_STRING` | ETL (load), ML, Streamlit | Chaîne de connexion `postgresql://...` |

Variables techniques (valeurs par défaut adaptées, à ne modifier qu'au besoin) :

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `DRY_RUN` | `true` | ETL en simulation |
| `API_URL` | `http://localhost:8000` (`http://api:8000` dans Docker) | Adresse de l'API appelée par Streamlit |
| `MODEL_PATH` | `/app/model.joblib` | Chemin du modèle chargé par l'API |
| `PORT` | `8000` / `8501` | Port d'écoute de l'API / de Streamlit |

> **Sans `.env`**, l'API démarre quand même (le modèle est dans le dépôt), mais les pages
> Streamlit affichent « Fichier .env manquant ou incomplet ».

---

## 7. Mise en route

### 7.1 Préparer le stockage

1. **Supabase** : dans l'éditeur SQL, exécuter [sql/schema.sql](sql/schema.sql) pour créer
   les tables, puis [sql/grant.sql](sql/grant.sql) pour donner les droits au rôle utilisé
   par l'ETL. Récupérer la chaîne de connexion (`postgresql://...`) →
   `SUPABASE_CONNECTION_STRING`.
2. **S3** : créer un bucket dans une région, puis un utilisateur IAM rattaché à un groupe
   auquel est attachée une policy personnalisée limitée à ce bucket (principe du moindre
   privilège) ; récupérer la paire de clés. Dans **IAM → Policies → Create policy → JSON**, coller le contenu de
[docs/iam-policy-s3.json](docs/iam-policy-s3.json) en remplaçant `nom-du-bucket`, puis
attacher la policy au groupe (**User groups → groupe → Permissions → Add permissions →
Attach policies**). 

   | Action S3 | Utilisée par l'ETL pour |
   | --- | --- |
   | `s3:ListBucket` | lister les fichiers du bucket (`checks.py`) |
   | `s3:GetObject` | lire le fichier témoin et télécharger les fichiers bruts (`extract.py`, `transform.py`) |
   | `s3:PutObject` | déposer les fichiers bruts et le fichier témoin (`extract.py`) |

### 7.2 Lancer l'application (API + Streamlit)

```powershell
docker compose up --build
```

- API (Swagger) : http://localhost:8000/docs
- Streamlit : http://localhost:8501

Arrêt : `docker compose down`. Les dossiers `api/` et `streamlit/` sont montés en volume :
une modification du code est prise en compte sans rebuild.

### 7.3 Alimenter la base (ETL)

```powershell
docker compose run --rm -e DRY_RUN=false etl
```

Ou hors Docker, depuis la racine :

```powershell
pip install -r requirements.txt
```

```powershell
$env:DRY_RUN = "false"; python -m src.etl
```

Sans `DRY_RUN=false`, l'ETL tourne **en simulation** (voir section 8).

### 7.4 (Ré)entraîner le modèle

```powershell
python -m ml.ml_train
```

Lit les tables Supabase, entraîne et compare les modèles, puis écrase `api/model.joblib`
(voir section 9).

---

## 8. Pipeline ETL

Le point d'entrée [src/etl.py](src/etl.py) enchaîne trois étapes, puis affiche un bilan
« Terminé : 0 erreur, N warning(s) ».

1. **Extract** ([src/extract.py](src/extract.py)) — télécharge les données brutes et les dépose
   sur S3 (couche **bronze**) :
   - encadrement des loyers (API tabulaire data.gouv.fr) → `encadrement-loyers/paris/` ;
   - annonces Inside Airbnb (relevés trimestriels) → `inside-airbnb/paris/listings_AAAA-MM-JJ.csv` ;
   - commentaires Inside Airbnb → `inside-airbnb/paris/reviews_AAAA-MM-JJ.csv`.

   **Minimisation RGPD** : avant l'envoi dans S3, les colonnes qui décrivent l'hôte ou
   peuvent contenir des informations personnelles (nom et profil de l'hôte, URL et photos,
   titre, description…) sont retirées des annonces. Elles ne sont jamais utilisées ensuite.

   Un fichier témoin `_derniere_maj_reussie.txt` évite de retélécharger : l'extraction ne
   s'exécute que si la dernière mise à jour date de **plus de 30 jours** (sinon le pipeline s'arrête).
2. **Transform** ([src/transform.py](src/transform.py)) — lit S3 et produit les tables propres
   (couche **silver**) `districts`, `neighborhoods`, `rents`, `listings`,
   `listing_snapshots`. Principaux filtres sur les annonces : logement entier, au moins
   3 commentaires sur 12 mois (annonce active), séjour minimum < 28 nuits, hors hôtels et
   baux mobilité seuls, prix entre 20 et 1 000 €, 16 voyageurs maximum.
3. **Load** ([src/load.py](src/load.py)) — vérifie que les colonnes correspondent au schéma
   Supabase, puis vide et recharge toutes les tables **dans une seule transaction**
   (« tout ou rien ») : en cas d'erreur, rien n'est modifié. La connexion utilise le pilote
   psycopg2.

**Contrôles qualité** ([src/checks.py](src/checks.py)) :

| Moment | Contrôles | Effet |
| --- | --- | --- |
| Avant transformation | Présence des relevés trimestriels de l'année, d'un fichier loyers et d'un fichier commentaires | Warning si un trimestre manque, erreur si une source manque |
| Après transformation | Nombre de lignes attendu (pour Paris: 20 arrondissements, 80 quartiers…), clés uniques, taux de vides, règles de valeurs (prix, mois, coordonnées dans Paris…), clés étrangères, volume par relevé | Une erreur arrête le pipeline ; les warnings sont comptés au bilan |

**Mode simulation (`DRY_RUN`, par défaut)** : l'extraction et le chargement sont sautés,
la transformation et tous les contrôles s'exécutent réellement, et les tables sont
exportées en CSV dans `data/exports/` pour vérification.

**Exécution planifiée** : le workflow GitHub Actions [etl.yaml](.github/workflows/etl.yaml)
rejoue le pipeline **en simulation** (`DRY_RUN=true`, écrit en dur dans le workflow) le 1er
de chaque mois et à la demande. Il vérifie que les données de S3 passent toujours la
transformation et les contrôles qualité, sans rien écrire dans S3 ni dans Supabase (voir
section 12). Le vrai chargement de la base se lance à la main (section 7.3).

---

## 9. Modèle de prix

Démarche complète et choix détaillés : [docs/etapes_construction_ml.md](docs/etapes_construction_ml.md).

- **Cible** : prix par nuit (`price`).
- **Variables** : arrondissement (catégorielle), trimestre d'arrivée (catégorielle),
  capacité d'accueil, chambres, salles de bain, nombre d'équipements.
- **Valeurs aberrantes** : retrait des annonces à plus de 2 écarts-types du prix moyen de
  leur groupe de capacité d'accueil.
- **Découpage** : `GroupShuffleSplit` 80 / 20 par annonce, pour qu'un même logement ne soit
  pas à la fois dans l'entraînement et le test.
- **Préprocessing** : `StandardScaler` (numériques) + `OneHotEncoder` (catégorielles),
  intégrés au pipeline scikit-learn sauvegardé.
- **Modèles comparés** : régression linéaire et Random Forest (`GridSearchCV` sur 27
  combinaisons d'hyperparamètres, validation croisée à 3 plis).
- **Critère de choix** : la **MAE minimmisée en validation croisée** (erreur moyenne en euros, peu
  sensible aux biens atypiques) ; le R² est suivi en complément. Le meilleur modèle est
  sauvegardé dans `api/model.joblib`.

---

## 10. API

[api/app.py](api/app.py) charge le modèle une seule fois au démarrage (l'API refuse de
démarrer si `model.joblib` est absent).

| Route | Description |
| --- | --- |
| `GET /health` | `{"status": "ok"}` si l'API et le modèle sont chargés |
| `POST /predict` | Prix par nuit estimé pour un logement |

Entrées de `/predict` validées par Pydantic, une valeur hors bornes renvoie **422**

Exemple d'appel :

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body '{"district": 11, "accommodates": 4, "bedrooms": 1, "bathrooms": 1, "n_amenities": 25, "checkin_month": 7}'
```

Réponse : `{"price": <prix en €>, "model": "ml"}`.

---

## 11. Application Streamlit

| Page | Contenu |
| --- | --- |
| **Accueil** | Présentation de l'outil |
| **Location courte durée** | Volume d'annonces et prix moyen par arrondissement (carte), prix moyen et nombre d'annonces par mois, fourchette de prix par type de logement, effet du nombre d'équipements. Filtres : arrondissement, type de logement |
| **Location bail classique** | Loyers de référence 2025 selon le nombre de pièces et l'époque de construction, carte des loyers par arrondissement, détail par quartier |
| **Simulateur** | Comparaison des revenus annuels selon le statut du logement |

**Fonctionnement du simulateur** : l'utilisateur choisit le statut du logement,
l'arrondissement et le quartier, puis décrit le logement (surface, chambres, salles de
bain, époque de construction, voyageurs, nuits et mois de disponibilité).

| Statut | Options comparées |
| --- | --- |
| Résidence principale | Airbnb (90 nuits/an max) et bail mobilité (4 mois/an max) |
| Résidence secondaire | Bail meublé annuel et bail mobilité (Airbnb interdit sans changement d'usage) |
| Pas encore défini | Les trois options |

- Revenu Airbnb : un appel à `/predict` par mois choisi, nuits réparties sur ces mois,
  commission Airbnb de 15,5 % déduite.
- Baux : loyer de référence et loyer maximal légal au m² (table `rents`) × surface × nombre
  de mois loués.

---

## 12. Tests et CI/CD

### Tests

```powershell
pip install -r streamlit/requirements.txt -r tests/requirements.txt
```

```powershell
python -m pytest tests -q
```

Chaque page Streamlit est exécutée avec **AppTest** (outil de test officiel de
Streamlit), mais avec une **fausse base** et une **fausse API** définies dans
[tests/conftest.py](tests/conftest.py) : aucun secret ni réseau nécessaire. Les tests
vérifient que chaque page se charge sans erreur, que les filtres fonctionnent et que le
simulateur produit un résultat après clic sur « Simuler ».

### Workflows GitHub Actions

| Workflow | Déclenchement | Étapes | Secrets |
| --- | --- | --- | --- |
| [ci.yaml](.github/workflows/ci.yaml) — *Contrôle qualité* | push et pull request sur `main`, manuel | 1. compilation Python · 2. build des 3 images Docker · 3. démarrage de l'API et test de `/health`, `/predict` (cas valide et refus 422) · 4. tests pytest des pages Streamlit | aucun |
| [etl.yaml](.github/workflows/etl.yaml) — *ETL en simulation* | manuel + le 1er de chaque mois à 03:00 UTC | ETL dans Docker avec `DRY_RUN=true` : extract sauté, transform et contrôles qualité réels, load remplacé par un export CSV | les 4 secrets AWS (lecture S3) |

Le workflow ETL ne modifie rien : il sert de **contrôle mensuel** des données déjà
présentes dans S3. Si elles sont cassées ou si un contrôle qualité échoue, le job échoue
et GitHub envoie une alerte par e-mail. Les tables produites sont exportées en CSV et
téléchargeables 7 jours dans l'onglet **Actions** (lancement concerné → *Artifacts*),
même en cas d'échec, pour comprendre le problème.

Les quatre secrets (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_BUCKET_NAME`,
`AWS_REGION_NAME`) se définissent dans **Settings → Secrets and variables → Actions** ;
une clé IAM en lecture seule sur le bucket suffit. `SUPABASE_CONNECTION_STRING` n'est
volontairement **pas** fournie au workflow : même par erreur, il ne pourrait pas écrire
dans la base.

---

## 13. Sécurité et données personnelles

- Aucun secret dans le code ni dans les Dockerfiles : tout passe par `.env` (local) ou les
  *GitHub Secrets* (CI).
- La CI principale n'utilise aucun secret. Le workflow ETL tourne en simulation
  (`DRY_RUN=true` écrit en dur), ne reçoit que les secrets AWS (pas Supabase), ne se lance
  jamais sur un push ni sur une pull request (seulement le 1er du mois ou manuellement) et
  ne peut pas modifier le dépôt (`permissions: contents: read`).
- En local, l'ETL tourne en simulation par défaut : un vrai chargement doit être demandé
  explicitement (`DRY_RUN=false`).
- Le chargement Supabase est transactionnel : un échec laisse la base intacte.
- **RGPD** : les colonnes personnelles des annonces (hôte, URL, photos, textes libres) sont
  supprimées dès l'extraction et ne sont jamais stockées dans S3 ni dans Supabase.

---

## 14. Choix et limites connues

- **Modèle** : hypothèse d'un nouvel hôte sans profil ni note, ce qui plafonne
  probablement les prix prédits. Variables manquantes : localisation plus fine, type
  d'équipements, balcon / vue. Le modèle estime un prix par **trimestre** : deux mois du
  même trimestre ont le même prix.
- **Simulateur** : [commission Airbnb fixée à 15,5 % et supportée par l'hôte depuis septembre 2026](https://fr.airbnb.be/resources/hosting-homes/a/simplifying-service-fees-on-airbnb-771) ;
  le dépassement du plafond de 90 nuits/an (résidence principale) affiche un avertissement
  sans bloquer la simulation. Les revenus sont bruts (hors charges et fiscalité).
- **Données** : seules les tables `districts`, `neighborhoods`, `listings`,
  `listing_snapshots` et `rents` sont alimentées ; `months`, `amenities`,
  `listing_amenities` et `reviews` sont prévues dans le schéma mais pas encore chargées.
- **Tests** : les requêtes SQL réelles ne sont pas vérifiées contre la vraie base (fausse
  base dans les tests).

---

## 15. État actuel et prochaines étapes

**En place** : ETL complet avec contrôles qualité et minimisation RGPD, schéma Supabase,
modèle entraîné, API, dashboards, simulateur (Airbnb, bail meublé, bail mobilité), CI avec
tests, ETL rejoué chaque mois en simulation dans GitHub Actions.

**Pistes** :
- sauvegarde de la base Supabase avant chaque chargement ;
- **déploiement** sur Render en cours pour rendre l'application publique ;
- enrichissement du modèle (équipements détaillés, localisation fine, `log(prix)`) ;
- chargement des tables `amenities` / `reviews` et contrôle post-chargement.

---

## 16. Démarrage rapide

```powershell
# 1. Configurer les secrets
Copy-Item .env.example .env        # puis remplir les valeurs

# 2. Créer les tables : exécuter sql/schema.sql puis sql/grant.sql dans Supabase

# 3. Alimenter la base
docker compose run --rm -e DRY_RUN=false etl

# 4. (Optionnel) réentraîner le modèle
pip install -r requirements.txt
python -m ml.ml_train

# 5. Lancer l'application
docker compose up --build          # API : http://localhost:8000/docs — Streamlit : http://localhost:8501

# 6. Tests
pip install -r streamlit/requirements.txt -r tests/requirements.txt
python -m pytest tests -q
```
