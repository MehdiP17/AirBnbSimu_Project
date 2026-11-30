"""Page Dashboard : viz sur les annonces Airbnb."""
import matplotlib.pyplot as plt
import streamlit as st

import data_request #Accès à Supabase et requêtes SQL
import viz_projet #Pour appeler les fonctions des visualisations Python


st.set_page_config(page_title="Dashboards", layout="wide")
st.title("Tableaux de bords de la location à Paris")

with st.sidebar:
    st.header("Filtres (Location courte durée)")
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

st.header("1. Location courte durée")

st.subheader("Prix moyen de la nuitée et nombre d'annonces par mois")  # viz 1 + 2
montrer(viz_projet.fig_prix_annonces(data_request.annonces_par_mois(), arr, type_))

st.subheader("Volume et prix par arrondissement")  # viz 6
montrer(viz_projet.fig_heatmap(data_request.volume_prix(), type_))

col1, col2 = st.columns(2)
with col1:
    st.subheader("Fourchette de prix par type")  # viz 4
    montrer(viz_projet.fig_prix_boxplot(data_request.prix_nuitee(), arr))
#with col2:
    #st.subheader("Équipements les plus présents")  # viz 8
    #montrer(viz_projet.fig_equipements(data_request.equipements()))

#Viz supprimé
"""st.subheader("Annonces actuelles")  # viz 5
montrer(viz_projet.fig_carte_annonces(data_requests.carte_annonces(), type_, arr, data_requests.geojson()))"""

"""Page Loyers : loyers de référence (histogramme groupé et carte avec détail par quartier)."""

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