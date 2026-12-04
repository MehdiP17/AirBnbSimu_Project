"""Télécharger les jeux de données transformés et les envoyer dans Supabase."""


from dotenv import load_dotenv
import os
from sqlalchemy import create_engine, inspect, text
from .checks import log_error, log_warning


#---------- Initialisation de la connexion à supabase et tests préalables au chargement ----------


def recuperation_schema_supabase(connection_string):
    """Teste la connexion et renvoie le moteur SQLAlchemy et le schéma de la base supabase"""
    
    try:
        
        engine = create_engine(connection_string)
        inspector = inspect(engine)

        tables_supabase = {
                    table: [col["name"] for col in inspector.get_columns(table)]
                    for table in inspector.get_table_names()
        }
        tables = ", ".join(tables_supabase.keys())
        print(f"Connexion Supabase OK. Les tables {tables} sont présentes dans la base de données supabase.")
    
        return engine, tables_supabase
    
    except Exception as erreur:

        raise RuntimeError(f"Erreur de connexion à Supabase : {erreur}") from erreur


def verification_correspondance_colonnes(tables_transformees, tables_supabase):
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
        return True
    
    return True


# ---------- Chargement des données ----------

def chargement_transactionnel(engine, tables_transformees, load_order, taille_lot=1000):
    """Vide puis recharge toutes les tables dans UNE transaction :
    en cas d'erreur, tout est annulé et l'ancienne base reste intacte"""

    try:
        with engine.begin() as connexion_supabase:  # COMMIT à la sortie du bloc, ROLLBACK si exception
            for table in reversed(load_order):
                connexion_supabase.execute(text(f'DELETE FROM "{table}"'))
                print(f"Table {table} vidée si l'opération va jusqu'au bout.")

            for table in load_order:
                df = tables_transformees[table]
                df.to_sql(
                    table, connexion_supabase, if_exists="append", index=False,
                    method="multi", chunksize=taille_lot,
                )
                print(f"Table {table} chargée : {len(df)} lignes si l'opération va jusqu'au bout.")

        print("Transaction validée : chargement terminé.")

    except Exception as erreur:
        log_error(f"Chargement annulé, la base n'a pas été modifiée : {erreur}")
        raise


# ---------- Programme principal ----------


def load_all(tables_transformees):

    load_dotenv()
    connection_string = os.getenv('SUPABASE_CONNECTION_STRING')
    # SQLAlchemy 2.1 choisit psycopg 3 par défaut ; on force psycopg2 (comme streamlit/data_request.py),
    # qui laisse PostgreSQL convertir le texte de geoshape en jsonb
    connection_string = connection_string.replace("postgresql://", "postgresql+psycopg2://", 1)
    # penser à ajouter les 4 dernières tables à la liste load_order
    load_order= ["districts", "neighborhoods", "listings", "listing_snapshots", "rents"]
    engine, tables_supabase = recuperation_schema_supabase(connection_string)
    if not verification_correspondance_colonnes(tables_transformees, tables_supabase):
        return
    chargement_transactionnel(engine, tables_transformees, load_order)


if __name__ == "__main__":
    # Pour lancer load seul python -m src.load

    from .transform import transform_all
    load_dotenv()
    load_all(transform_all())