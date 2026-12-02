# Etapes de productions du modèle de ML #

## 1 - Choix du modèle et cible

Modèle de machine learning supervisé: on cherche à prédire un prix / nuit pour un logement donné

## 2 - Baseline

Régression linéaire à partir des variables explicatives disponibles sans retraitement dans le jeux de données:
* Arrondissement (traité en variable catégorielle)
* Capacité d'accueil
* Nombre d'équipements

Résultat: analyse du R² et de la MAE. 

## 3 - Amélioration du modèle avec ajout de nouvelles variables et groupes

Régression linéaire à partir de variables explicatives avec retraitements dans le jeux de données:
* Arrondissement (traité en variable catégorielle)
* Capacité d'accueil => groupée si capacité >10
* nombre de chambres => groupé si nombre >4; ajouté après analyse de la colinéarité avec la capacité d'accueil
* mois d'arrivée (saisonnalité) => trimestre d'arrivée car données manquantes sur certains mois (traité en variable catégorielle)
* Nombre d'équipements

Résultat: légère amélioration du R² et de la MAE.

## 4 - Amélioration du modèle avec ajout de nouvelles variables et traitement des valeurs aberrantes

Régression linéaire à partir de variables explicatives avec retraitements dans le jeux de données:
* Arrondissement (traité en variable catégorielle)
* Capacité d'accueil => groupée si capacité >10
* nombre de chambres => groupé si nombre >4
* nombre de salles de bain => groupé si nombre > 3; ajouté après analyse de la colinéarité avec la capacité d'accueil et le nombre de chambres
* mois d'arrivée (saisonnalité) => trimestre d'arrivée car données manquantes sur certains mois (traité en variable catégorielle)
* Nombre d'équipements

Retraitement des valeurs aberrantes avec la règle suivante:
* Les logements sont groupés par capacité d'accueil
* Le prix moyen est calculé pour chaque groupe
* Tout logement dont le prix diverge de plus de deux écart-types du prix moyen de son groupe est retiré du jeux de données (environ 5% du jeux)

Résultat: amélioration sensible du R² et de la MAE.


## 5 - Test de modèle alternatif: Random Forest Regressor et optimisation des hyperparamètres avec validation croisée

Pourquoi ce modèle: 
* Il peut capter les non-linéarités de la régression linéaire ne voit pas (passer d'un studio à un T1 n'a pas la même influence sur le prix que passer d'un T1 à un T2)
* Il peut capter des interactions et les intégrer au modèle (une chambre de plus dans le 1er n'a pas la même influence sur le prix qu'une chambre de plus dans le 19ième)

Résultat: le R² et la MAE sont sensiblement les mêmes que pour la régression linéaire

## 6 - Analyse de la prédiction

Les prix prédits sont potentiellement plafonnés par des hypothèses fortes dans le modèle:
* Hypothèse 1 : l'utilisateur qui rentre les données d'un logement qu'il souhaite louer n'a pas encore de profil sur Airbnb
* Hypothèse 2 : le logement qui serait à louer n'a pas encore de note

Or ces deux variables sont susceptibles d'avoir un impact sur le prix que l'utilisateur pourrait proposer. 

Le score: nous retenons la MAE en validation croisée comme critère de choix d'un modèle ou de l'autre.
Elle s'exprime en euros et correspond directement à l'erreur moyenne subie par l'utilisateur
Par ailleurs elle est moins influencée que le R² par les quelques biens atypiques au prix extrême. 
Le R² est conservé comme indicateur complémentaire de la part de variance expliquée.

**Ces points seraient à vérifier.**

## 7 - Pistes d'améliorations de la prédiction

Les scores obtenus sont potentiellement plafonnés par le manque de données sur certaines variables qui pourraient avoir un pouvoir explicatif:
* La localisation précise du logement au sein d'un arrondissement car la disparité de prix au sein d'un même arrondissement peut être grande.
* Le type d'équipement présent dans l'appartement. Avoir une climatisation pour une location au mois d'août n'a pas la même valeur qu'avoir un sèche-cheveux. 
* La présence d'un balcon ou d'une vue peut avoir un impact sur le prix. 
* Faire tourner le modèle avec un log(prix) car la distribution des prix est très asymétrique avec beaucoup de valeurs élevées. 

**Ces points seraient à vérifier.**
