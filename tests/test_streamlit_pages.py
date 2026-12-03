"""
Tests des pages Streamlit : chaque page doit se charger SANS erreur.

C'est ce qui empêche de déployer une page cassée (faute de syntaxe, import manquant,
colonne renommée, bouton qui plante...). On utilise AppTest, l'outil officiel de Streamlit :
il exécute le script de la page comme le ferait le navigateur, puis on regarde s'il y a
eu une exception.
"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

DOSSIER_STREAMLIT = Path(__file__).resolve().parent.parent / "streamlit"
PAGES = [
    "app.py",
    "pages/0_La_location_courte_duree.py",
    "pages/1_La_location_bail_classique.py",
    "pages/2_Simulateur_de_revenu.py",
]


def charger(page):
    """Lance la page et renvoie l'objet de test (30 s maximum)."""
    return AppTest.from_file(str(DOSSIER_STREAMLIT / page), default_timeout=30).run()


def messages(liste_elements):
    """Texte des exceptions / erreurs, pour un message d'échec lisible."""
    return [str(getattr(e, "value", e)) for e in liste_elements]


@pytest.mark.parametrize("page", PAGES)
def test_la_page_se_charge_sans_exception(page):
    at = charger(page)
    assert not at.exception, f"{page} a planté : {messages(at.exception)}"
    assert not at.error, f"{page} affiche une erreur : {messages(at.error)}"


def test_accueil_affiche_le_titre():
    # L'accueil n'affiche plus « API joignable » depuis la refonte de la page d'accueil.
    at = charger("app.py")
    assert at.title[0].value == "Airbnb ou bail classique ?"


def test_location_courte_duree_a_ses_filtres():
    at = charger("pages/0_La_location_courte_duree.py")
    libelles = [s.label for s in at.sidebar.selectbox]
    assert libelles == ["Arrondissement", "Type de logement"]


def test_location_courte_duree_accepte_un_filtre():
    at = charger("pages/0_La_location_courte_duree.py")
    at.sidebar.selectbox[0].select(11).run()  # arrondissement 11
    assert not at.exception, messages(at.exception)


def test_simulateur_propose_le_formulaire():
    at = charger("pages/2_Simulateur_de_revenu.py")
    assert "Simuler" in [b.label for b in at.button]


def test_simulateur_calcule_une_simulation():
    at = charger("pages/2_Simulateur_de_revenu.py")
    bouton = next(b for b in at.button if b.label == "Simuler")
    at = bouton.click().run()
    assert not at.exception, f"Le simulateur a planté : {messages(at.exception)}"
    assert not at.error, f"Le simulateur affiche une erreur : {messages(at.error)}"
    assert len(at.metric) > 0, "Aucun résultat affiché après le clic sur Simuler"
