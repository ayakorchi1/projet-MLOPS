# Model Card – classifieur-ecoles

> Complétez les champs entre crochets avec vos résultats (MLflow, `reports/`).

## Identité
- Nom : `classifieur-ecoles`, version du registre : [v?] (alias `@production`)
- Famille : [forêt aléatoire / lgbm / …] – run MLflow : [run_id]
- Date : [date] – Auteurs : [noms]

## Usage prévu
- Aide à l'analyse territoriale : repérer, à partir d'indicateurs publics, les écoles dont la commune a un profil rural.
- Usages exclus : toute décision sur une école, un élève ou un enseignant ; le milieu officiel d'une commune est donné par son statut administratif, pas par ce modèle.

## Données
- Écoles : liste des établissements publics primaires, juillet 2026 (data.gov.ma), 7 963 écoles.
- Communes : indicateurs RGPH 2024 (HCP), 1 734 communes et arrondissements, 40 indicateurs gardés.
- Fusion : 7 873 écoles reliées (98,9 %) ; 90 écoles retirées (commune introuvable, presque toutes urbaines).
- Classes : 59 % rural, 41 % urbain. Version DVC : [hash] – version des données : v2.

## Performance (jeu de test, 25 % des communes)
| Modèle | F1 | Précision | Rappel | AUC |
|---|---|---|---|---|
| Régression logistique | [ ] | [ ] | [ ] | [ ] |
| Forêt 300/12 | [ ] | [ ] | [ ] | [ ] |
| FLAML [budget] | [ ] | [ ] | [ ] | [ ] |

Gain v1 → v2 (`dvc metrics diff`) : [ ].

## Explicabilité
- Variables principales (SHAP global) : [voir reports/shap.json]
- Exemple d'explication locale : [phrase de reports/shap.json]

## Limites et risques
- Indicateurs à l'échelle de la commune : deux écoles d'une même commune ont les mêmes indicateurs ; seule l'adresse les distingue.
- Communes mixtes (centre urbain dans une commune rurale) : erreurs attendues.
- Données 2024 : à mettre à jour au prochain recensement ; surveiller la dérive si de nouvelles communes sont créées.
- Fuites vérifiées : nom et statut de la commune, province, « Logement rural », valeurs manquantes, découpage par commune.

## Traçabilité
- Commit Git : [ ] – Hash DVC : [ ] – Run MLflow : [ ] – Image Docker : `ecoles-api:1.0`
