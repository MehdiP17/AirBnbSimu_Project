"""Construction des figures. Chaque fonction renvoie une figure (ou None s'il n'y a pas de données)."""
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import seaborn as sns

sns.set_theme(style="darkgrid", context="notebook")

ORDRE_TYPES = ["T1", "T2", "T3", "T4", "T5+"]
ORDRE_PIECES = [1, 2, 3, 4]
LIBELLE_PIECES = {1: "1 pièce", 2: "2 pièces", 3: "3 pièces", 4: "4 pièces et +"}
ORDRE_EPOQUES = ["Avant 1946", "1946-1970", "1971-1990", "Après 1990"]  # à adapter aux données
CENTRE_PARIS = {"lat": 48.8566, "lon": 2.3522}
CHAMP_ARR = "c_ar"  # champ du GeoJSON qui contient le numéro d'arrondissement


def _filtre(df, arr=None, type_=None):
    if arr is not None and "arrondissement" in df:
        df = df[df["arrondissement"] == arr]
    if type_ is not None and "type_logement" in df:
        df = df[df["type_logement"] == type_]
    return df


def _lieu(arr):
    return "Paris" if arr is None else f"{arr}e arrondissement"


def _statut(meuble):
    return "meublé" if meuble else "non meublé"


# ---------- Annonces Airbnb ----------
def fig_prix_annonces(df, arr=None, type_=None):
    d = _filtre(df, arr, type_)
    if d.empty:
        return None
    g = d.groupby("mois", as_index=False)[["nb_annonces", "total_prix"]].sum()
    g["prix_moyen"] = g["total_prix"] / g["nb_annonces"]  # moyenne pondérée

    fig, ax1 = plt.subplots(figsize=(9, 4.5))
    ax1.bar(g["mois"], g["nb_annonces"], color="#6baed6", alpha=0.6)
    ax1.set_xlabel("Mois")
    ax1.set_ylabel("Nombre d'annonces")
    ax1.set_xticks(range(1, 13))

    ax2 = ax1.twinx()
    ax2.plot(g["mois"], g["prix_moyen"], color="#e08a1e", marker="o")
    ax2.set_ylabel("Prix moyen (€ / nuit)")
    ax2.grid(False)
    ax1.set_title(f"Prix moyen de la nuitée et nombre d'annonces par mois · {_lieu(arr)}")
    return fig



def fig_prix_boxplot(df, arr=None):
    d = _filtre(df, arr)
    if d.empty:
        return None
    ordre = [t for t in ORDRE_TYPES if t in d["type_logement"].unique()]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.boxplot(data=d, x="type_logement", y="price", order=ordre, showfliers=False, color="#6baed6", ax=ax)
    ax.set_xlabel("Type de logement")
    ax.set_ylabel("Prix de la nuitée (€)")
    ax.set_title(f"Fourchette de prix · {_lieu(arr)}")
    return fig

"""Non utilisé
def fig_carte_annonces(df, type_=None, arr=None, geo=None, max_points=10000):
    d = _filtre(df, arr, type_).dropna(subset=["latitude", "longitude", "prix_moyen"])
    if d.empty:
        return None
    if len(d) > max_points:  # garde la carte fluide
        d = d.sample(max_points, random_state=0)
    fig = px.scatter_map(
        d, lat="latitude", lon="longitude", color="prix_moyen",
        hover_data=["arrondissement", "type_logement", "prix_moyen"],
        color_continuous_scale="Viridis", zoom=11, height=600, map_style="open-street-map",
        title=f"Annonces actuelles · {_lieu(arr)}",
    )
    if geo:
        fig.update_layout(map_layers=[{"sourcetype": "geojson", "source": geo, "type": "line",
                                       "color": "#222222", "line": {"width": 1.5}}])
    return fig
"""

# A REVOIR
def fig_heatmap(df, type_=None):
    d = _filtre(df, type_=type_)
    if d.empty:
        return None
    vol = d.pivot_table(index="arrondissement", columns="type_logement", values="nb_logements", aggfunc="sum")
    prix = d.pivot_table(index="arrondissement", columns="type_logement", values="prix_moyen", aggfunc="mean")
    labels = prix.apply(lambda c: c.map(lambda v: "" if pd.isna(v) else f"{v:.0f} €"))
    fig, ax = plt.subplots(figsize=(6, 8))
    sns.heatmap(vol, annot=labels, fmt="", cmap="Blues", cbar_kws={"label": "Nombre de logements"}, ax=ax)
    ax.set_title("Volume (couleur) et prix moyen (texte)")
    ax.set_ylabel("Arrondissement")
    ax.set_xlabel("Type de logement")
    return fig


"""def fig_carte_airbnb(df, geo, pieces=2):
    d = _filtre(df, type_=type_)
    data = d.groupby("arrondissement", as_index=False)["loyer_ref"].mean().round(2)
    if data.empty:
        return None
    if hasattr(px, "choropleth_map"):  # plotly 5.24 ou plus
        trace, fond = px.choropleth_map, {"map_style": "carto-positron"}
    else:
        trace, fond = px.choropleth_mapbox, {"mapbox_style": "carto-positron"}
    fig = trace(data, geojson=geo, locations="arrondissement", featureidkey=f"properties.{CHAMP_ARR}",
                color="loyer_ref", color_continuous_scale="Blues", center=CENTRE_PARIS, zoom=10.5,
                opacity=0.8, labels={"loyer_ref": "Loyer (€/m²)", "arrondissement": "Arrondissement"},
                title=f"Loyer de référence · {LIBELLE_PIECES[pieces]} · {_statut(meuble)}", **fond)
    fig.update_layout(margin={"l": 0, "r": 0, "t": 50, "b": 0}, height=600)
    return fig"""

def fig_equipements(df):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    sns.barplot(data=df, y="nom", x="pct", color="#6baed6", ax=ax)
    ax.set_xlabel("% des logements")
    ax.set_ylabel("")
    ax.set_title("Équipements les plus présents")
    return fig


# ---------- Loyers de référence ----------
def _filtre_loyers(df, arrondissement=None, quartier=None, pieces=None, meuble=None):
    if arrondissement is not None:
        df = df[df["arrondissement"] == arrondissement]
    if quartier is not None:
        df = df[df["nom_quartier"] == quartier]
    if pieces is not None:
        df = df[df["pieces"] == pieces]
    if meuble is not None:
        df = df[df["meuble"] == meuble]
    return df


def fig_loyers_pieces_epoque(df, arrondissement=None, quartier=None, meuble=True):
    d = _filtre_loyers(df, arrondissement=arrondissement, quartier=quartier, meuble=meuble)
    if d.empty:
        return None
    pieces = [p for p in ORDRE_PIECES if p in d["pieces"].unique()]
    epoques = [e for e in ORDRE_EPOQUES if e in d["epoque"].unique()]
    fig, ax = plt.subplots(figsize=(9, 5))
    sns.barplot(data=d, x="pieces", y="loyer_ref", hue="epoque", order=pieces, hue_order=epoques,
                palette="plasma", errorbar=None, ax=ax)
    ax.set_xticks(range(len(pieces)))
    ax.set_xticklabels([LIBELLE_PIECES[p] for p in pieces])
    for conteneur in ax.containers:
        ax.bar_label(conteneur, fmt="%.1f", fontsize=8, padding=2)
    lieu = _lieu(arrondissement) + (f", quartier {quartier}" if quartier else "")
    ax.set_title(f"Loyer de référence · {lieu} · {_statut(meuble)}")
    ax.set_xlabel("Nombre de pièces")
    ax.set_ylabel("Loyer de référence (€/m²)")
    ax.legend(title="Époque de construction", loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    fig.tight_layout()
    return fig


def fig_carte_loyers(df, geo, pieces=2, meuble=True):
    d = _filtre_loyers(df, pieces=pieces, meuble=meuble)
    data = d.groupby("arrondissement", as_index=False)["loyer_ref"].mean().round(2)
    if data.empty:
        return None
    if hasattr(px, "choropleth_map"):  # plotly 5.24 ou plus
        trace, fond = px.choropleth_map, {"map_style": "carto-positron"}
    else:
        trace, fond = px.choropleth_mapbox, {"mapbox_style": "carto-positron"}
    fig = trace(data, geojson=geo, locations="arrondissement", featureidkey=f"properties.{CHAMP_ARR}",
                color="loyer_ref", color_continuous_scale="Blues", center=CENTRE_PARIS, zoom=10.5,
                opacity=0.8, labels={"loyer_ref": "Loyer (€/m²)", "arrondissement": "Arrondissement"},
                title=f"Loyer de référence · {LIBELLE_PIECES[pieces]} · {_statut(meuble)}", **fond)
    fig.update_layout(margin={"l": 0, "r": 0, "t": 50, "b": 0}, height=600)
    return fig


def fig_detail_quartiers(df, arrondissement, pieces=2, meuble=True):
    d = _filtre_loyers(df, arrondissement=arrondissement, pieces=pieces, meuble=meuble)
    t = d.groupby("nom_quartier", as_index=False)["loyer_ref"].mean().round(2).sort_values("loyer_ref", ascending=False)
    if t.empty:
        return None
    fig, ax = plt.subplots(figsize=(7, 3))
    sns.barplot(data=t, y="nom_quartier", x="loyer_ref", color="#1d6a96", ax=ax)
    ax.bar_label(ax.containers[0], fmt="%.1f €", padding=3)
    ax.set_xlabel("Loyer de référence (€/m²)")
    ax.set_ylabel("")
    ax.set_title(f"{arrondissement}e arrondissement · {LIBELLE_PIECES[pieces]} · {_statut(meuble)}")
    fig.tight_layout()
    return fig
