"""Télécharger les jeux de données transformés et les envoyer dans Supabase."""


from dotenv import load_dotenv
import os
from supabase import create_client
from sqlalchemy import create_engine, inspect
import json
from .checks import log_error, log_warning


#---------- Initialisation de la connexion à supabase et tests préalables au chargement ----------


def recuperation_schema_supabase(url, key, connection_string):
    """Teste l'URL, la clé et renvoie le schéma de la base de données supabase"""
    
    try:
        
        supabase = create_client(url, key)
        engine = create_engine(connection_string)
        inspector = inspect(engine)

        tables_supabase = {
                    table: [col["name"] for col in inspector.get_columns(table)]
                    for table in inspector.get_table_names()
        }
        tables = ", ".join(tables_supabase.keys())
        print(f"Connexion Supabase OK. Les tables {tables} sont présentes dans la base de données supabase.")
    
        return supabase, tables_supabase
    
    except Exception as erreur:

        print(f"Erreur de connexion à Supabase: {erreur}")

    return None, None


def verification_correspondance_colonnes(supabase, tables_transformees, tables_supabase):
    """Vérifie que le schéma issu de la phase de transformation est fidèle au schéma supabase"""

    erreurs= []
    tables_manquantes_donnees = set(tables_supabase) - set(tables_transformees)
    tables_manquantes_supabase = set(tables_transformees) - set(tables_supabase)

    if tables_manquantes_donnees:
        erreurs.append(f"Tables manquantes dans le jeu de données : {sorted(tables_manquantes_donnees)}")
    if tables_manquantes_supabase: 
        erreurs.append(f"Tables manquantes dans supabase : {sorted(tables_manquantes_supabase)}")


    for table in set(tables_supabase) & set(tables_transformees):
        colonnes_table_supabase = set(tables_supabase[table])
        colonnes_table_transformee = set(tables_transformees[table].columns)

        if colonnes_table_supabase != colonnes_table_transformee:
            erreurs.append(
                f"Table '{table}' :\n"
                f"  manquantes dans le jeu de données : {sorted(colonnes_table_supabase - colonnes_table_transformee)}\n"
                f"  manquantes dans supabase : {sorted(colonnes_table_transformee - colonnes_table_supabase)}"
            )

    if erreurs:
        log_warning("Incohérence entre les schémas :\n" + "\n".join(erreurs))
#        return None
    
    return supabase


# ---------- Chargement des données ----------


def suppression_contenu_tables(supabase, tables_supabase, load_order):
    """Supprime le contenu des tables"""

    unload_order = load_order[::-1]

    for table in unload_order:
        premiere_colonne = tables_supabase[table][0]
        supabase.table(table).delete().or_(f"{premiere_colonne}.is.null,{premiere_colonne}.not.is.null").execute()
        print(f"Table {table} vidée")

    return supabase


def chargement_supabase(supabase, tables_transformees, load_order, taille_lot=1000):
    """Charge le contenu des tables transformees dans les tables supabase"""

    for table in load_order:
        df = tables_transformees[table]
        lignes = json.loads(df.to_json(orient="records", date_format="iso"))

        for i in range(0, len(lignes), taille_lot):
            supabase.table(table).insert(lignes[i : i + taille_lot]).execute()

        print(f"Table {table} chargée : {len(lignes)} lignes")
    
    return supabase


# ---------- Programme principal ----------


def load_all(tables_transformees):

    load_dotenv()
    url = os.getenv('SUPABASE_DB_URL')
    key = os.getenv('SUPABASE_KEY')
    connection_string = os.getenv('SUPABASE_CONNECTION_STRING')
    # penser à ajouter les 4 dernières tables à la liste load_order
    load_order= ["districts", "neighborhoods", "listings", "listing_snapshots", "rents"]
    supabase, tables_supabase = recuperation_schema_supabase(url, key, connection_string)
    if not supabase:
        return
    if not verification_correspondance_colonnes(supabase, tables_transformees, tables_supabase):
        return
    suppression_contenu_tables(supabase, tables_supabase, load_order)
    chargement_supabase(supabase, tables_transformees, load_order)


if __name__ == "__main__":
    # Pour lancer load seul python -m src.load

    from .transform import transform_all
    load_dotenv()
    load_all(transform_all())