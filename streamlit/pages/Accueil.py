
import streamlit as st

st.set_page_config(page_title="Airbnb ou bail classique ?", page_icon="🏠")
st.title("Airbnb ou bail classique ?")
st.Page("app.py", title="Accueil", icon="🏡", default=True)


# Configuration
st.set_page_config(
    page_title="Accueil | Simulateur immobilier",
    page_icon="🏡",
    layout="wide"
)

# CSS personnalisé
st.markdown("""
<style>
.main {
    background-color: #F7F9FC;
}

.hero {
    background: linear-gradient(120deg, #17365D, #286090);
    padding: 45px 40px;
    border-radius: 16px;
    color: white;
    margin-bottom: 30px;
}

.hero h1 {
    color: white;
    font-size: 38px;
    margin-bottom: 15px;
}

.hero p {
    color: #E8EEF6;
    font-size: 17px;
    line-height: 1.7;
}

.intro {
    font-size: 17px;
    line-height: 1.8;
    /* pas de couleur ici : le texte prend textColor du thème (config.toml) */
    margin-bottom: 25px;
}

.feature-card {
    background-color: white;
    padding: 25px;
    border-radius: 14px;
    border: 1px solid #E5EAF0;
    min-height: 245px;
    box-shadow: 0 3px 12px rgba(0,0,0,0.04);
}

.feature-card h3 {
    color: #17365D;
    margin-bottom: 12px;
}

.feature-card p {
    color: #596579;
    line-height: 1.6;
}

.footer {
    text-align: center;
    color: #8491A3;
    margin-top: 45px;
    font-size: 14px;
}
</style>
""", unsafe_allow_html=True)


# En-tête
st.markdown("""
<div class="hero">
    <h1>🏡 Bienvenue sur notre outil de simulation !</h1>
    <p>
        Prenez les bonnes décisions pour votre projet locatif.
        Explorez le marché immobilier parisien, analysez la concurrence
        et estimez le potentiel de rentabilité de votre investissement.
    </p>
</div>
""", unsafe_allow_html=True)


# Présentation
st.markdown("""
<div class="intro">
Notre outil a été conçu pour vous accompagner dans la définition
de votre stratégie locative. Il vous donne accès à des données
de marché, des visualisations statistiques et un simulateur
afin de vous aider à évaluer la pertinence de votre projet.

<br>

Pour le moment, l'analyse se concentre sur <b>la ville de Paris</b>
et s'organise autour de trois grandes étapes.
</div>
""", unsafe_allow_html=True)


# Les trois parties
st.markdown("## Découvrez les différentes fonctionnalités")
st.markdown("Explorez les trois espaces de l'application pour construire votre stratégie locative.")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("""
    <div class="feature-card">
        <h3>🏠 Location courte durée</h3>
        <p>
            Découvrez le marché de la location courte durée à Paris.
            Analysez les prix pratiqués, la concurrence et les
            caractéristiques des logements proposés afin de mieux
            comprendre les opportunités du marché.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.page_link(
        "pages/0_La_location_courte_duree.py",
        label="Explorer la location courte durée →"
    )

with col2:
    st.markdown("""
    <div class="feature-card">
        <h3>🔑 Location bail classique</h3>
        <p>
            Étudiez le marché de la location longue durée.
            Consultez les loyers observés et les caractéristiques
            des biens afin de comparer les perspectives de revenus
            entre les deux stratégies locatives.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.page_link(
        "pages/1_La_location_bail_classique.py",
        label="Explorer la location longue durée →"
    )

with col3:
    st.markdown("""
    <div class="feature-card">
        <h3>📊 Simulateur de rentabilité</h3>
        <p>
            Passez de l'analyse à la décision !
            Renseignez les caractéristiques de votre projet pour
            obtenir une estimation du prix à la nuitée et du revenu
            annuel potentiel de votre logement.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.page_link(
        "pages/2_Simulateur_de_revenu.py",
        label="Accéder au simulateur →"
    )


# Conclusion
st.markdown("---")


st.markdown("""
<div class="intro">
    <h3>🎯 À vous de jouer !</h3>
    <p>
        Commencez par explorer les données du marché pour comprendre
        votre environnement concurrentiel et identifier les opportunités.
        Vous pourrez ensuite utiliser le simulateur pour affiner votre
        positionnement tarifaire et évaluer le potentiel de votre projet.
    </p>
    <p>
        Vous pouvez naviguer librement entre les différentes rubriques
        grâce au menu latéral ou aux liens présents sur cette page.
        <strong>Bonne exploration !</strong>
    </p>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<div class="footer">
    Outil d'aide à la décision locative · Paris
</div>
""", unsafe_allow_html=True)