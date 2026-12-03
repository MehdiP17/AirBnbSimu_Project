"""Construction des figures. Chaque fonction renvoie une figure (ou None s'il n'y a pas de données)."""
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns
import numpy as np

sns.set_theme(style="darkgrid", context="notebook")

ORDRE_TYPES = ["T1", "T2", "T3", "T4", "T5"]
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

MOIS = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Août", "Sep", "Oct", "Nov", "Déc"]


def _par_mois(d):
    """Annonces et prix moyen (pondéré par le nombre d'annonces) pour chacun des 12 mois."""
    g = d.groupby("mois")[["nb_annonces", "total_prix"]].sum().reindex(range(1, 13))
    g["prix_moyen"] = g["total_prix"] / g["nb_annonces"]
    return g


def fig_prix_annonces(df, arr=None, type_=None):
    """Barres = nombre d'annonces, courbe = prix moyen de la nuitée, par mois (Plotly interactif)."""
    d = _filtre(df, arr, type_)
    if d.empty:
        return None
    g = _par_mois(d)

    fig = go.Figure()
    fig.add_bar(
        x=MOIS, y=g["nb_annonces"], name="Annonces", yaxis="y",
        marker_color="#0072B2", opacity=0.75,
        hovertemplate="Annonces : %{y:,.0f}<extra></extra>",
    )
    fig.add_scatter(
        x=MOIS, y=g["prix_moyen"], name="Prix moyen (€ / nuit)", yaxis="y2",
        mode="lines+markers", line={"color": "#E69F00", "width": 3}, marker={"size": 8},
        hovertemplate="Prix moyen : %{y:.1f} €<extra></extra>",
    )

    # Quand un filtre est actif, la moyenne de Paris sert de repère (clic sur la légende pour la masquer)
    if arr is not None or type_ is not None:
        ref = _par_mois(df)
        fig.add_scatter(
            x=MOIS, y=ref["prix_moyen"], name="Prix moyen Paris (tous types)", yaxis="y2",
            mode="lines", line={"color": "#7f8c8d", "width": 2, "dash": "dash"},
            hovertemplate="Paris : %{y:.1f} €<extra></extra>",
        )

    titre = _lieu(arr) + (f", {type_}" if type_ else "")
    fig.update_layout(
        title=f"Prix moyen et annonces par mois · {titre}",
        template="plotly_white", hovermode="x unified", separators=", ",  # virgule décimale, espace des milliers
        height=450, margin={"l": 10, "r": 10, "t": 80, "b": 10},
        legend={"orientation": "h", "x": 0, "y": 1.12},
        xaxis={"title": "Mois"},
        yaxis={"title": "Nombre d'annonces", "rangemode": "tozero"},
        yaxis2={"title": "Prix moyen (€ / nuit)", "overlaying": "y", "side": "right", "showgrid": False},
    )
    return fig


def fig_prix_boxplot(df, arr=None):
    d = _filtre(df, arr)
    if d.empty:
        return None
    ordre = [t for t in ORDRE_TYPES if t in d["type_logement"].unique()]
    fig = go.Figure()
    couleurs = [
        "#0072B2", "#E69F00", "#009E73",
        "#D55E00", "#CC79A7", "#F0E442"
    ]
    for i, type_logement in enumerate(ordre):
        valeurs = d.loc[d["type_logement"] == type_logement,"price"].dropna()
        fig.add_trace(
            go.Box(
                y=valeurs,
                name=type_logement,
                width=0.65,
                marker_color=couleurs[i % len(couleurs)],
                boxmean="sd",
                boxpoints=False,
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "Prix : %{y:.2f} €<extra></extra>"
                )
            )
        )
    fig.update_layout(
        title=dict(
            text=f"Distribution des prix · {_lieu(arr)}",
            x=0.5,
            xanchor="center"
        ),
        xaxis_title="Type de logement",
        yaxis_title="Prix de la nuitée (€)",
        template="plotly_white",
        height=550,
        boxmode="group",
        hovermode="closest",
        showlegend=False,
        margin=dict(l=50, r=30, t=80, b=80)
    )
    fig.update_yaxes(
        rangemode="tozero",
        showgrid=True,
        gridcolor="#eeeeee"
    )
    return fig



def _aire(anneau):
    """Aire signée d'un contour (formule du lacet)."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(anneau, anneau[1:] + anneau[:1])) / 2


def _centroides(geo, champ=CHAMP_ARR):
    """Centre de chaque arrondissement : {numéro: (lat, lon)}, centroïde du plus grand polygone."""
    centres = {}
    for f in geo["features"]:
        g = f["geometry"]
        polygones = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        anneau = max((p[0] for p in polygones), key=lambda r: abs(_aire(r)))  # contour extérieur
        aire = _aire(anneau)
        cx = cy = 0.0
        for a, b in zip(anneau, anneau[1:] + anneau[:1]):
            croix = a[0] * b[1] - b[0] * a[1]
            cx += (a[0] + b[0]) * croix
            cy += (a[1] + b[1]) * croix
        if aire == 0:  # polygone dégénéré : moyenne des sommets
            lon = sum(p[0] for p in anneau) / len(anneau)
            lat = sum(p[1] for p in anneau) / len(anneau)
        else:
            lon, lat = cx / (6 * aire), cy / (6 * aire)
        centres[int(f["properties"][champ])] = (lat, lon)
    return centres


def fig_heatmap(df, geo, type_=None):
    """Carte de Paris : couleur = volume d'annonces, texte = prix moyen par nuit."""
    d = _filtre(df, type_=type_)
    if d.empty:
        return None
    d = d.assign(total=d["prix_moyen"] * d["nb_logements"])
    agg = d.groupby("arrondissement", as_index=False)[["nb_logements", "total"]].sum()
    agg["prix_moyen"] = agg["total"] / agg["nb_logements"]  # moyenne pondérée par le volume

    if hasattr(px, "choropleth_map"):  # plotly 5.24 ou plus
        trace, fond = px.choropleth_map, {"map_style": "carto-positron"}
        texte = go.Scattermap
    else:
        trace, fond = px.choropleth_mapbox, {"mapbox_style": "carto-positron"}
        texte = go.Scattermapbox
    fig = trace(
        agg, geojson=geo, locations="arrondissement", featureidkey=f"properties.{CHAMP_ARR}",
        color="nb_logements", color_continuous_scale="viridis",
        center=CENTRE_PARIS, zoom=10.5, opacity=0.80, hover_data={"prix_moyen": ":.0f"},
        labels={"nb_logements": "Logements", "arrondissement": "Arrondissement", "prix_moyen": "Prix moyen (€)"},
        title=f"Volume (couleur) et prix moyen par nuit (texte) · {'tous types' if type_ is None else type_}",
        **fond,
    )
    fig.update_traces(marker_line_width=1.2, marker_line_color="#000000")  # contours des arrondissements

    # Le prix moyen est écrit au centre de chaque arrondissement
    centres = _centroides(geo)
    agg = agg[agg["arrondissement"].isin(centres)]
    fig.add_trace(texte(
        lat=[centres[a][0] for a in agg["arrondissement"]],
        lon=[centres[a][1] for a in agg["arrondissement"]],
        mode="text", text=[f"{p:.0f} €" for p in agg["prix_moyen"]],
        textfont={"size": 13, "color": "#0b1b27","weight":"bold"}, hoverinfo="skip", showlegend=False,
    ))
    fig.update_layout(margin={"l": 0, "r": 0, "t": 50, "b": 0}, height=600)
    return fig


"""def fig_equipements(df):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    sns.barplot(data=df, y="nom", x="pct", color="#0072B2", ax=ax)
    ax.set_xlabel("% des logements")
    ax.set_ylabel("")
    ax.set_title("Équipements les plus présents")
    return fig"""

"""def fig_equipements(df):
        x = df["n_amenities"].to_numpy(dtype=float)
        y = df["prix_moyen"].to_numpy(dtype=float)
        #Régression linéaire : y = a*x + b
        a, b = np.polyfit(x, y, 1)
        x_line = np.linspace(x.min(), x.max(), 100)
        y_line = a * x_line + b
        #Coefficient de détermination R²
        y_pred = a * x + b
        r2 = 1 - np.sum((y - y_pred)**2) / np.sum((y - y.mean())**2)
        fig = go.Figure()
        #Nuage de points
        fig.add_trace(go.Scatter(x=x, y=y, mode="markers",name="Prix moyen",marker=dict(size=8, color="#4C78A8", opacity=0.8),
            hovertemplate="Équipements : %{x}<br>Prix moyen : %{y:.1f} €<extra></extra>",))
        #Droite de tendance
        fig.add_trace(go.Scatter(x=x_line, y=y_line,mode="lines",name=f"Tendance : y = {a:.2f}x + {b:.1f} (R² = {r2:.2f})",
            line=dict(color="#E45756", width=2, dash="dash"),hoverinfo="skip",))
        fig.update_layout(title="Prix moyen selon le nombre d'équipements",
            xaxis_title="Nombre d'équipements",
            yaxis_title="Prix moyen (€)",
            height=550,
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),)
        return fig"""

def fig_equipements(df, arr=None):
    df = _filtre(df, arr).dropna(subset=["n_amenities", "prix_moyen"])
    if len(df) < 2 or df["n_amenities"].nunique() < 2:
        return None  # pas assez de points pour tracer une tendance

    x = df["n_amenities"].to_numpy(dtype=float)
    y = df["prix_moyen"].to_numpy(dtype=float)

    # Régression linéaire : y = a*x + b
    a, b = np.polyfit(x, y, 1)
    x_line = np.linspace(x.min(), x.max(), 100)
    y_line = a * x_line + b

    # Coefficient de détermination R²
    y_pred = a * x + b
    ss_tot = np.sum((y - y.mean()) ** 2)
    r2 = 1 - np.sum((y - y_pred) ** 2) / ss_tot if ss_tot else float("nan")

    fig = go.Figure()

    # Nuage de points
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="markers", name="Prix moyen",
        marker=dict(size=8, color="#4C78A8", opacity=0.8),
        hovertemplate="Équipements : %{x}<br>Prix moyen : %{y:.1f} €<extra></extra>",
    ))

    # Droite de tendance
    fig.add_trace(go.Scatter(
        x=x_line, y=y_line, mode="lines",
        name=f"Tendance : y = {a:.2f}x + {b:.1f} (R² = {r2:.2f})",
        line=dict(color="#E45756", width=2, dash="dash"), hoverinfo="skip",
    ))

    fig.update_layout(
        title=f"Prix moyen selon le nombre d'équipements · {_lieu(arr)}",
        xaxis_title="Nombre d'équipements",
        yaxis_title="Prix moyen (€)",
        height=550,
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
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


COULEURS_EPOQUES = ["#0072B2", "#E69F00","#009E73","#D55E00"]

def fig_loyers_pieces_epoque(df, arrondissement=None, quartier=None, meuble=True):
    """Barres groupées : pièces en x, une barre par époque de construction, loyer de référence en y."""
    d = _filtre_loyers(df, arrondissement=arrondissement, quartier=quartier, meuble=meuble)
    if d.empty:
        return None
    for col in ("loyer_max", "loyer_min"):  # colonnes facultatives
        if col not in d:
            d = d.assign(**{col: float("nan")})

    pieces = [p for p in ORDRE_PIECES if p in d["pieces"].unique()]
    epoques = [e for e in ORDRE_EPOQUES if e in d["epoque"].unique()]
    x = [LIBELLE_PIECES[p] for p in pieces]
    agg = d.groupby(["pieces", "epoque"]).agg(
        ref=("loyer_ref", "mean"), maxi=("loyer_max", "mean"), mini=("loyer_min", "mean"))

    # Une table par époque, alignée sur les pièces (trou si une combinaison n'existe pas)
    tab = {e: agg.xs(e, level="epoque").reindex(pieces) for e in epoques}

    fig = go.Figure()
    for e in epoques:
        t = tab[e]
        fig.add_bar(
            x=x, y=t["ref"], name=e, marker_color=COULEURS_EPOQUES[ORDRE_EPOQUES.index(e)],
            texttemplate="%{y:.1f}", textposition="outside", cliponaxis=False,
            customdata=t[["ref", "maxi", "mini"]].to_numpy(),
            hovertemplate="%{customdata[0]:.1f} €/m² (min %{customdata[2]:.1f} · max %{customdata[1]:.1f})<extra></extra>",
        )

    # Boutons pour changer de mesure : loyer de référence, majoré (max) ou minoré (min)
    menus = []
    if d["loyer_max"].notna().any() and d["loyer_min"].notna().any():
        mesures = {"Loyer de référence": "ref", "Loyer majoré (max)": "maxi", "Loyer minoré (min)": "mini"}
        menus = [{
            "type": "buttons", "direction": "right", "x": 0, "y": 1.2, "xanchor": "left", "showactive": True,
            "buttons": [{"label": nom, "method": "update",
                         "args": [{"y": [tab[e][col].tolist() for e in epoques]},
                                  {"yaxis.title.text": f"{nom} (€/m²)"}]}
                        for nom, col in mesures.items()],
        }]

    lieu = _lieu(arrondissement) + (f", quartier {quartier}" if quartier else "")
    fig.update_layout(
        title=f"Loyer de référence · {lieu} · {_statut(meuble)}",
        template="plotly_white", barmode="group", bargap=0.2, bargroupgap=0.05,
        hovermode="x unified", separators=", ", height=500,
        margin={"l": 10, "r": 10, "t": 130, "b": 10},
        legend={"title": {"text": "Époque de construction"}, "orientation": "h", "x": 0, "y": 1.08},
        xaxis={"title": "Nombre de pièces"},
        yaxis={"title": "Loyer de référence (€/m²)", "rangemode": "tozero"},
        updatemenus=menus,
    )
    return fig


def fig_carte_loyers(df, geo, pieces=2, meuble=True):
    """Carte de Paris : couleur et texte = loyer de référence moyen (€/m²) par arrondissement."""
    d = _filtre_loyers(df, pieces=pieces, meuble=meuble)
    data = d.groupby("arrondissement", as_index=False)["loyer_ref"].mean().round(2)
    if data.empty:
        return None
    if hasattr(px, "choropleth_map"):  # plotly 5.24 ou plus
        trace, fond, texte = px.choropleth_map, {"map_style": "carto-positron"}, go.Scattermap
    else:
        trace, fond, texte = px.choropleth_mapbox, {"mapbox_style": "carto-positron"}, go.Scattermapbox
    fig = trace(data, geojson=geo, locations="arrondissement", featureidkey=f"properties.{CHAMP_ARR}",
                color="loyer_ref", color_continuous_scale="viridis",
                center=CENTRE_PARIS, zoom=10.5, opacity=0.85,
                labels={"loyer_ref": "Loyer (€/m²)", "arrondissement": "Arrondissement"},
                title=f"Loyer de référence (€/m²) · {LIBELLE_PIECES[pieces]} · {_statut(meuble)}", **fond)
    fig.update_traces(marker_line_width=1.2, marker_line_color="#000000")  # contours des arrondissements

    # Le loyer moyen au m² est écrit au centre de chaque arrondissement
    centres = _centroides(geo)
    data = data[data["arrondissement"].isin(centres)]
    fig.add_trace(texte(
        lat=[centres[a][0] for a in data["arrondissement"]],
        lon=[centres[a][1] for a in data["arrondissement"]],
        mode="text", text=[f"{v:.1f}".replace(".", ",") + " €" for v in data["loyer_ref"]],
        textfont={"size": 12, "color": "#0b1b27","weight":"bold"},
        hoverinfo="skip",  # le texte ne capte ni survol ni clic : le clic sur l'arrondissement reste actif
        showlegend=False,
    ))
    fig.update_layout(margin={"l": 0, "r": 0, "t": 50, "b": 0}, height=600)
    return fig


def fig_detail_quartiers(df, arrondissement, pieces=2, meuble=True):
    d = _filtre_loyers(df, arrondissement=arrondissement, pieces=pieces, meuble=meuble)
    t = d.groupby("nom_quartier", as_index=False)["loyer_ref"].mean().round(2).sort_values("loyer_ref", ascending=False)
    if t.empty:
        return None
    fig, ax = plt.subplots(figsize=(7, 3))
    sns.barplot(data=t, y="nom_quartier", x="loyer_ref", color="#0072B2", ax=ax)
    ax.bar_label(ax.containers[0], fmt="%.1f €", padding=3)
    ax.set_xlabel("Loyer de référence (€/m²)")
    ax.set_ylabel("")
    ax.set_title(f"{arrondissement}e arrondissement · {LIBELLE_PIECES[pieces]} · {_statut(meuble)}")
    fig.tight_layout()
    return fig
