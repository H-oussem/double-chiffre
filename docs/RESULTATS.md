# Résultats mesurés

Produit par `python -m outils.evaluer` (règles 2026.1). Les textes viennent d'articles Wikipédia et de phrases Tatoeba qui n'ont pas servi à construire les modèles.

Machine : Windows 11, Python 3.14.2. Temps d'analyse (modèles chargés) : médiane 0.35 s, 95 % sous 1.08 s, maximum 2.33 s.

## Texte clair exact, ponctuation comprise

| Longueur (lettres) | français | anglais | arabe |
|---|---|---|---|
| environ 12 | 100.0% | 100.0% | 96.7% |
| environ 30 | 100.0% | 100.0% | 100.0% |
| environ 70 | 100.0% | 100.0% | 100.0% |
| environ 160 | 100.0% | 100.0% | 100.0% |

Sur les 720 messages : texte exact 99.7%, bon texte parmi les 5 premiers 100.0%, bonne langue 100.0%.

## Par couple de procédés (toutes langues et longueurs)

| Premier puis second | Exact |
|---|---|
| César puis Vigenère | 100.0% |
| César puis Affine | 100.0% |
| César puis Rail Fence | 100.0% |
| César puis Transposition par colonnes | 100.0% |
| Vigenère puis César | 100.0% |
| Vigenère puis Affine | 100.0% |
| Vigenère puis Rail Fence | 97.2% |
| Vigenère puis Transposition par colonnes | 100.0% |
| Affine puis César | 100.0% |
| Affine puis Vigenère | 100.0% |
| Affine puis Rail Fence | 100.0% |
| Affine puis Transposition par colonnes | 100.0% |
| Rail Fence puis César | 100.0% |
| Rail Fence puis Vigenère | 100.0% |
| Rail Fence puis Affine | 100.0% |
| Rail Fence puis Transposition par colonnes | 100.0% |
| Transposition par colonnes puis César | 100.0% |
| Transposition par colonnes puis Vigenère | 97.2% |
| Transposition par colonnes puis Affine | 100.0% |
| Transposition par colonnes puis Rail Fence | 100.0% |

## La confiance affichée dit-elle vrai ?

| Confiance affichée | Messages | Texte exact |
|---|---|---|
| fiable (90 % et plus) | 707 | 100.0% |
| à vérifier (50 à 90 %) | 7 | 100.0% |
| incertain (moins de 50 %) | 6 | 66.7% |

Réponses fausses annoncées « fiables » : 0 sur 707 réponses fiables.

## Messages hors règles (l'outil doit douter)

120 messages : substitution quelconque ou lettres tirées au hasard. Annoncés « fiables » : 0. Annoncés « incertains » : 120.

## Limites de cette mesure

* Les textes d'essai viennent du même genre de sources que l'apprentissage (encyclopédie, phrases courantes) ; un texte très différent (noms propres, abréviations, listes) sera plus difficile.
* Les clés sont tirées uniformément : la façon dont Studrz les choisit n'est pas publiée.
* Réglages de confiance : Calibration(temperature=1.5, poids_mots=0.75, couverture_basse=0.3, couverture_haute=0.6).
