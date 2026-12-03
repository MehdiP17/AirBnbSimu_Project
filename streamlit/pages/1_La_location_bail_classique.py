"""Page Dashboard : viz sur les annonces Airbnb."""
import matplotlib.pyplot as plt
import streamlit as st

import data_request #Accès à Supabase et requêtes SQL
import viz_projet #Pour appeler les fonctions des visualisations Python


st.set_page_config(page_title="Location bail classique", layout="wide")
st.title("Qu'en est-il des prix pour le marché de la location longue durée ?")
st.caption("Source: https://www.data.gouv.fr/datasets/logement-encadrement-des-loyers")



def montrer(fig):
    """Affiche une figure matplotlib ou plotly, ou un message si elle est vide."""
    if fig is None:
        st.info("Aucune donnée pour ces filtres.")
    elif hasattr(fig, "savefig"):
        st.pyplot(fig)
        plt.close(fig)  # libère la mémoire
    else:
        st.plotly_chart(fig)

st.header("Les informations principales à savoir.")

st.info("""Afin de vous aider à comparer les opportunités offertes par la location courte durée et la location longue durée, nous vous proposons plusieurs visualisations du marché actuel.

Ces indicateurs vous permettront de mieux appréhender les différences entre ces deux modes de location et d'évaluer leur potentiel afin d'orienter votre stratégie locative.""")

st.header(f"Loyers de référence ({data_request.ANNEE_LOYERS})")

df = data_request.loyers()
if df.empty:
    st.warning(f"Aucun loyer pour {data_request.ANNEE_LOYERS} dans la table rent.")
    st.stop()


def montrer(fig):
    if fig is None:
        st.info("Aucune donnée pour ces filtres.")
    elif hasattr(fig, "savefig"):
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.plotly_chart(fig)


def nom_arr(a):
    return "Tous" if a is None else f"{a}e"


def nom_statut(m):
    return "Meublé" if m else "Non meublé"


# ---------- Viz L1 : histogramme groupé ----------
st.markdown("""La location longue durée peut parfois s'avérer plus avantageuse pour votre bien. Afin de vous aider à estimer au mieux le loyer mensuel que vous pourriez pratiquer, nous vous proposons une analyse des loyers au m² selon différents critères, tels que la localisation et les caractéristiques du logement.

Ces indicateurs vous permettront d'affiner votre estimation et de définir un loyer cohérent avec les prix du marché.""")

st.subheader("Loyer selon le nombre de pièces et l'époque de construction")
c1, c2, c3 = st.columns(3)
arr1 = c1.selectbox("Arrondissement", [None] + list(range(1, 21)), format_func=nom_arr, key="arr1")
quartiers = sorted(df.loc[df["arrondissement"] == arr1, "nom_quartier"].unique()) if arr1 else []
quartier = c2.selectbox("Quartier", [None] + quartiers, format_func=lambda q: "Tous" if q is None else q,
                        key="quartier1", disabled=arr1 is None)
meuble1 = c3.radio("Statut", [True, False], format_func=nom_statut, horizontal=True, key="meuble1")
montrer(viz_projet.fig_loyers_pieces_epoque(df, arr1, quartier, meuble1))

# ---------- Viz L2 : carte et détail par quartier ----------
st.subheader("Carte des loyers par arrondissement")
st.markdown("Cette carte vous offre une vision globale du marché locatif traditionnel parisien et de ses disparités géographiques. Elle vous permet de mieux comprendre les niveaux de loyers pratiqués selon les secteurs et d'identifier les quartiers les plus attractifs.")
c4, c5 = st.columns(2)
pieces = c4.selectbox("Nombre de pièces", viz_projet.ORDRE_PIECES, index=1,
                      format_func=lambda p: viz_projet.LIBELLE_PIECES[p], key="pieces2")
meuble2 = c5.radio("Statut", [True, False], format_func=nom_statut, horizontal=True, key="meuble2")

geo = data_request.geojson()
if geo is None:
    st.warning("Fichier des arrondissements manquant : placez arrondissements.geojson dans streamlit/data/.")
else:
    # Le clic sur un arrondissement sélectionne son détail (à défaut, utiliser le menu ci-dessous)
    event = st.plotly_chart(viz_projet.fig_carte_loyers(df, geo, pieces, meuble2),
                            on_select="rerun", selection_mode="points", key="carte_loyers")
    points = event.selection.points if event and event.selection else []
    clic = points[0].get("location") if points else None
    if clic is not None and st.session_state.get("dernier_clic") != clic:
        st.session_state["detail_arr"] = int(clic)
        st.session_state["dernier_clic"] = clic

    detail = st.selectbox("Détail par quartier", [None] + list(range(1, 21)),
                          format_func=nom_arr, key="detail_arr")
    if detail is not None:
        montrer(viz_projet.fig_detail_quartiers(df, detail, pieces, meuble2))

st.info("Ces informations peuvent également constituer un précieux outil d'aide à la décision dans le cadre d'un futur investissement immobilier, en vous aidant à repérer les secteurs présentant un potentiel intéressant.")