# Image du pipeline de données : extract -> transform -> load.
# Lancement : docker compose run --rm etl
FROM python:3.12-slim

WORKDIR /app

# Les bibliothèques d'abord : cette couche est mise en cache tant que le fichier ne change pas.
COPY etl/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Le code du pipeline et les fichiers SQL.
COPY src ./src
COPY sql ./sql

CMD ["python", "-m", "src.etl"]
