"""Page Dashboard : viz sur les annonces Airbnb."""
import matplotlib.pyplot as plt
import streamlit as st

import data_request #Accès à Supabase et requêtes SQL
import viz_projet #Pour appeler les fonctions des visualisations Python


st.set_page_config(page_title="Location courte durée", layout="wide")
st.title("Mieux comprendre la location courte durée à Paris")
st.caption("Source: https://insideairbnb.com/fr/get-the-data/")

with st.sidebar:
    st.header("Filtres")
    arr = st.selectbox("Arrondissement", [None] + list(range(1, 21)),
                       format_func=lambda a: "Tous" if a is None else f"{a}e")
    type_ = st.selectbox("Type de logement", [None] + viz_projet.ORDRE_TYPES,
                         format_func=lambda t: "Tous" if t is None else t)


def montrer(fig):
    """Affiche une figure matplotlib ou plotly, ou un message si elle est vide."""
    if fig is None:
        st.info("Aucune donnée pour ces filtres.")
    elif hasattr(fig, "savefig"):
        st.pyplot(fig)
        plt.close(fig)  # libère la mémoire
    else:
        st.plotly_chart(fig)

st.header("1. Connaître le marché")

st.markdown("Pour vous accompagner dans votre prise de décision, découvrez quelques visualisations clés du marché immobilier.")

st.subheader("Volume d'annonces et prix moyen par arrondissement")  # viz 6
st.markdown("Cette carte interactive vous permet d'évaluer la concurrence sur le marché immobilier local, à travers le volume d'annonces disponibles et les prix moyens pratiqués.")
geo = data_request.geojson()
if geo:
    montrer(viz_projet.fig_heatmap(data_request.volume_prix(), geo, type_))
else:
    st.warning("Fichier des arrondissements manquant : placez arrondissements.geojson dans streamlit/data/.")

st.info("Ces informations sont essentielles pour situer votre bien par rapport aux offres concurrentes et définir un **positionnement tarifaire cohérent**.")


st.subheader("Prix moyen de la nuitée et nombre d'annonces par mois")  # viz 1 + 2
st.markdown("""Pour compléter cette analyse du marché de la location courte durée à Paris, nous vous proposons de découvrir l'évolution du prix moyen de la nuitée et du volume d'annonces disponibles tout au long de l'année.

Ces indicateurs vous permettront de mieux identifier les périodes les plus intéressantes pour mettre votre bien en location, d'adapter votre stratégie tarifaire et de choisir les mois durant lesquels vous souhaitez accueillir des voyageurs.""")
montrer(viz_projet.fig_prix_annonces(data_request.annonces_par_mois(), arr, type_))

st.markdown("*À noter : la réglementation parisienne limite la location de la résidence principale à 90 jours par an. Il est donc essentiel de sélectionner judicieusement les périodes de mise en location afin d'optimiser votre potentiel de revenus.*")

st.header("2. Se positionner face à la concurrence")

st.markdown("""Enfin, découvrez la distribution des prix à la nuitée selon le type de logement, ainsi que l'évolution du prix moyen de la nuitée en fonction du nombre d'équipements proposés.

Ces deux représentations vous permettront de mieux positionner votre bien sur le marché. En effet, au-delà de sa typologie et de sa localisation, les équipements mis à disposition des voyageurs constituent un facteur important dans le positionnement tarifaire de votre logement.""")

col1, col2 = st.columns(2)
with col1:
    st.subheader("Fourchette de prix par type")  # viz 4
    montrer(viz_projet.fig_prix_boxplot(data_request.prix_nuitee(), arr))
with col2:
    st.subheader("Nombre d'équipements")  # viz 8
    montrer(viz_projet.fig_equipements(data_request.equipements(), arr, type_))

with st.expander("ℹ️ Comment lire Fourchette de prix par type ?", expanded=False):

        st.caption("""
        Ce graphique permet de comparer les prix des nuitées
        selon le type de logement (T1, T2, T3…).

        Chaque boîte représente les prix pratiqués pour une
        catégorie de logements :

        - **Le trait au milieu :** indique le prix le plus
          représentatif (prix médian).
        - **La boîte :** montre où se situent la majorité des prix.
        - **Les moustaches :** donnent une idée de l'étendue
          des prix pratiqués.
        - **Le losange en pointillé :** indique le prix moyen
          ainsi que son écart-type, qui donne une indication
          sur la dispersion des prix autour de cette moyenne.

        **Comment interpréter le graphique ?**

        - Une boîte située plus haut signifie que les logements
          de cette catégorie sont généralement plus chers.
        - Une boîte plus grande signifie que les prix sont
          plus variés.
        - Une boîte plus petite signifie que les prix sont
          davantage regroupés.

        L'objectif est de vous aider à situer votre logement
        par rapport aux prix pratiqués sur le marché.
    """)
st.info("Ils peuvent ainsi vous aider à situer votre offre dans la fourchette de prix pratiquée dans votre quartier et à identifier les équipements susceptibles de valoriser votre bien.")
