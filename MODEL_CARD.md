# Model Card – classifieur-ecoles

## Identité
- Nom : `classifieur-ecoles`, version 1 du registre MLflow, alias `@production`
- Famille : forêt aléatoire (`RandomForestClassifier`, 500 arbres, profondeur 16), format skops
- Run MLflow : `foret-500-16` (`edb1e8b63a924d7f8948d405b54a93d8`), expérience `ecoles-rural`
- Date : 9 décembre 2026 – Projet du module Déploiement d'IA (5IASD)

## Usage prévu
- Aide à l'analyse territoriale : repérer, à partir d'indicateurs publics, les écoles primaires publiques dont la commune a un profil rural.
- Usages exclus : toute décision sur une école, un élève ou un enseignant (budget, affectation, fermeture). Le milieu officiel d'une commune est donné par son statut administratif, pas par ce modèle.

## Données
- Écoles : liste des établissements publics primaires, juillet 2026 (data.gov.ma), 7 963 écoles.
- Communes : indicateurs démographiques et socioéconomiques RGPH 2024 (HCP), 1 734 communes et arrondissements ; 40 indicateurs gardés.
- Fusion : 7 873 écoles reliées à leur commune (98,9 %). Les 90 autres sont retirées : presque toutes urbaines, elles auraient créé une fuite (« valeur manquante » = urbain).
- Classes : 59 % rural, 41 % urbain. Variables : 40 indicateurs HCP, 10 variables tirées de l'adresse, 12 indicatrices de région.
- Découpage par commune (GroupShuffleSplit, 25 %) : 6 163 écoles d'entraînement, 1 710 écoles de test (372 communes jamais vues, 1 043 écoles rurales).
- Version DVC des données brutes : `ed0b40c7` (écoles) et `add6175e` (HCP) – version des données : v2.

## Performance (jeu de test)
| Modèle | F1 | Précision | Rappel | AUC | Durée |
|---|---|---|---|---|---|
| Régression logistique | 0,985 | 0,980 | 0,990 | 0,999 | 0,4 s |
| Forêt 300 / 12 | 0,981 | 0,963 | 1,000 | 0,999 | 2,1 s |
| Forêt 300 / 8 | 0,982 | 0,965 | 1,000 | 0,999 | 2,1 s |
| **Forêt 500 / 16 (production)** | **0,982** | **0,965** | **1,000** | **0,999** | 3,4 s |
| FLAML 30 s et 90 s (lgbm) | 0,959 | 0,935 | 0,986 | 0,998 | 30 s / 90 s de recherche |

- Gain v1 → v2 (`dvc metrics diff`) : forêt 0,918 → 0,982 ; logistique 0,917 → 0,985.
- Choix de production : la forêt 500/16 bat FLAML de 0,023 de F1. Le registre la retient : la règle ne compare que la meilleure forêt et la meilleure recherche FLAML. La logistique, aussi bonne et plus lisible, reste une alternative crédible (écart de 0,003, du bruit).

## Explicabilité (SHAP, `reports/shap_global.png` et `reports/shap_local.png`)
- Variables les plus importantes : raccordement à l'assainissement, ordures jetées dans la nature, part de ménages locataires, niveau d'études supérieur, part de la population sans niveau d'études.
- Exemple local : « Cette école est classée rurale (probabilité 1,00) surtout à cause de : assainissement = 1,2 %, ordures jetées dans la nature = 99,1 %, locataires = 0,2 %. »

## Limites et risques
- Les indicateurs sont ceux de la commune : deux écoles d'une même commune reçoivent presque la même prédiction ; l'adresse pèse peu. Exemple : « Douar Ouled Ahmed » à Agdal Riyad (Rabat) est classé urbain (probabilité rurale 0,038).
- Communes mixtes (centre urbain dans une commune rurale, périphéries des grandes villes) : erreurs attendues.
- Score très élevé : vérifié, ce n'est pas une fuite (aucune variable ne domine seule, découpage par commune). Il reflète que le statut urbain d'une commune se lit dans ses équipements.
- Données 2024 : à mettre à jour au prochain recensement et à chaque nouvelle liste d'écoles (le flow Prefect tourne chaque lundi).

## Traçabilité
- Code : dépôt GitHub `ayakorchi1/projet-MLOPS` – Données : DVC (`dvc-stockage`) – Run : MLflow `edb1e8b6…`
- Image Docker : `ecoles-api:1.0` – Déploiement : Kubernetes (kind, cluster `tp-mlops`, Deployment `ecoles-api`)
