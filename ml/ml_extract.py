"""Télécharger les tables de supabase et les transformer en dataframes pandas."""

from dotenv import load_dotenv
import os
from sqlalchemy import create_engine, inspect
import pandas as pd


def supabase_to_dataframe(connection_string, schema="public"):
    """Se connecte à supabase et renvoie chaque table dans un dataframe"""
        
    engine = create_engine(connection_string)
    inspector = inspect(engine)

    dataframes = {}

    for table in inspector.get_table_names(schema=schema):
        dataframes[table] = pd.read_sql_table(table, engine, schema=schema)
    print("\nLes tables supabases sont chargées dans un dictionnaire de dataframes.\n")

    return dataframes


# ---------- Programme principal ----------


def extract_ml_all():

    load_dotenv()
    connection_string = os.getenv('SUPABASE_CONNECTION_STRING')
    return supabase_to_dataframe(connection_string, schema="public")


if __name__ == "__main__":

    extract_ml_all()