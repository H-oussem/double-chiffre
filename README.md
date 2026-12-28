# Double Chiffre

**Mini-projet P1 · Sécurité informatique · 3LI · 2026/2027**

## Réalisé par

Ce projet a été réalisé en binôme par :

| Étudiant·e | Groupe |
|---|---|
| **Houssem Sassi** | TD1 · TP1 |
| **Nour El Houda Jaziri** | TD1 · TP1 |

ESSTHS · Responsable du cours : M. Ala Eddine Kharrat

## Présentation

On colle un message chiffré **deux fois** avec des procédés classiques, sans connaître ni les
procédés, ni leur ordre, ni les clés. L'outil retrouve le texte d'origine, sa langue
(français, anglais ou arabe), un indice de confiance et toutes les clés compatibles.
Tout s'exécute sur la machine : aucun texte n'est envoyé sur Internet.

![La page de l'outil après analyse d'un message en français : langue, confiance, temps et texte clair](docs/capture.png)

## Sujet

| Procédé | Clés autorisées |
|---|---|
| César | décalage de 1 à m−1 |
| Vigenère | 2 ou 3 décalages distincts parmi 1, 2, 3, 4 |
| Affine `(a·x + b) mod m` | a ∈ {5, 7, 11}, b de 0 à m−1 |
| Rail Fence | 2 à 5 rails |
| Transposition par colonnes | permutation non triviale de 3 ou 4 colonnes |

Deux procédés **distincts** sont appliqués l'un après l'autre. `m` est la taille de
l'alphabet : 26 lettres latines ou 36 lettres arabes. Les espaces, chiffres et signes restent
à leur place et ne font pas avancer la clé. Objectif : répondre en **moins de 15 secondes**.

## Installation

Il faut **Python 3.10 ou plus récent**. La seule dépendance est NumPy. Les modèles de langue
sont fournis dans le dépôt : rien d'autre à télécharger.

Dans un terminal :

```powershell
git clone https://github.com/H-oussem/double-chiffre.git
```

```powershell
cd double-chiffre
```

(Sans Git : bouton **Code → Download ZIP** sur GitHub, puis ouvrir un terminal dans le dossier
décompressé.)

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\Activate.ps1
```

```powershell
python -m pip install -r requirements.txt
```

Sous Linux ou macOS, utiliser `python3` pour créer l'environnement, puis
`source .venv/bin/activate` pour l'activer. Si PowerShell refuse d'exécuter `Activate.ps1`,
on peut s'en passer : remplacer `python` par `.venv\Scripts\python` dans les commandes.

## Lancement

```powershell
python -m doublechiffre
```

Une page locale s'ouvre sur <http://127.0.0.1:8765> : coller le texte chiffré, le résultat
s'affiche avec le temps écoulé. Sous Windows, on peut aussi double-cliquer sur `lancer.bat`.

En ligne de commande :

```powershell
python -m doublechiffre analyser --fichier exemples/tour_fr.txt
```

## Exemple d'essai

[`exemples/tour_fr.txt`](exemples/tour_fr.txt) contient un message réel de la page
d'entraînement. Résultat attendu (extrait) :

```text
Texte clair (français) :
  UN PETIT GROUPE REPREND LE REFRAIN EN MARQUANT LE RYTHME DU PIED. LE PLAFOND EN BOIS
  DONNE AUX ACCORDS UNE CHALEUR PARTICULIERE. DES ELEVES ECOUTENT DEPUIS LA GALERIE QUI
  DOMINE LA SCENE.
Confiance : 100% (fiable)
Procédés possibles (2) :
  - César +19 puis Vigenère [1, 3, 4]
  - Vigenère [1, 3, 4] puis César +19
L'ordre des procédés ne peut pas être prouvé à partir de ce texte.
```

Pour fabriquer un nouveau message, puis le coller dans la page :

```powershell
python -m doublechiffre chiffrer -p cesar:5 -p colonnes:2,4,1,3 "La réunion commence à huit heures dans la grande salle."
```

## Comment ça marche

```text
texte collé → normalisation → tous les déchiffrements → note « 4 lettres »
            → 300 meilleurs → note « mots » → texte, langue, confiance, clés
```

1. **Tout essayer.** Il y a 20 436 hypothèses en alphabet latin et 29 536 en arabe : la
   bonne réponse est forcément dans la liste. La difficulté est de la **reconnaître**.
2. **Noter chaque texte** avec des modèles de 4-grammes (lissage de Witten-Bell), puis avec
   la fréquence des mots.
3. **Mesurer la confiance** : le texte est-il nettement meilleur que les autres, et ses mots
   sont-ils connus ? En dessous de 6 lettres, la réponse est toujours « incertain ».

Le détail est dans [`docs/FONCTIONNEMENT.md`](docs/FONCTIONNEMENT.md).

## L'ordre des procédés ne se prouve pas toujours

| Ordre | Étapes |
|---|---|
| César +2 puis Vigenère B | `ABC → CDE → DEF` |
| Vigenère B puis César +2 | `ABC → BCD → DEF` |

(B vaut +1, pour cette démonstration seulement.) Les deux ordres donnent le même chiffré :
retrouver `ABC` ne dit pas lequel a été appliqué en premier. L'outil liste donc **toutes**
les clés compatibles et n'annonce un ordre unique que si elles s'accordent.

## Résultats mesurés

Sur 720 messages construits avec des phrases que les modèles n'avaient jamais vues :

| Mesure | Résultat |
|---|---|
| Texte exact | 99,7 % |
| Bonne langue | 100 % |
| Réponses fausses annoncées « fiables » | 0 |
| Temps d'analyse, médiane / maximum | 0,35 s / 2,33 s |

Ces messages viennent du même genre de sources que l'apprentissage : un texte très différent
sera plus difficile. Les plus courts messages mesurés ont environ 12 lettres : vers 6 ou 7 lettres,
une réponse affichée « fiable » peut encore être fausse. Tableaux complets : [`docs/RESULTATS.md`](docs/RESULTATS.md).

En plus, **52 tours réels** de la page d'entraînement font partie des tests automatiques
([`tests/tours_studrz.json`](tests/tours_studrz.json)).

## Reproduire la démonstration

| Cas | Commande | Attendu |
|---|---|---|
| Résolu | `python -m doublechiffre analyser --fichier exemples/tour_fr.txt` | français, « fiable » |
| Incertain | `python -m doublechiffre analyser DEF` | « incertain », plusieurs candidats |
| Même chiffré dans les deux ordres | `python -m doublechiffre chiffrer -p cesar:2 -p vigenere:1 ABC`, puis `python -m doublechiffre chiffrer -p vigenere:1 -p cesar:2 ABC` | `DEF` les deux fois |

Chaque cas est expliqué dans [`docs/CAS.md`](docs/CAS.md), avec les traces dans
[`docs/traces/`](docs/traces/).

## Tests

```powershell
python -m pip install -r requirements-dev.txt
```

```powershell
python -m pytest
```

## Organisation du code

| Fichier | Rôle |
|---|---|
| `doublechiffre/regles.py` | les règles publiées (alphabets, clés autorisées) |
| `doublechiffre/texte.py` | normalisation et positions des lettres |
| `doublechiffre/procedes.py` | les cinq procédés, chiffrement et déchiffrement |
| `doublechiffre/moteur.py` | génération de toutes les hypothèses |
| `doublechiffre/langues.py` | notes « 4-grammes » et « mots » |
| `doublechiffre/analyse.py` | classement, confiance, clés équivalentes |
| `doublechiffre/serveur.py`, `page.html` | page locale |
| `doublechiffre/__main__.py` | ligne de commande |
| `outils/` | construction des modèles, calibration, évaluation |
| `tests/` | tests automatiques |

## Limites

* Seuls les cinq procédés publiés (règles **2026.1**) sont traités.
* Sur un texte très court, plusieurs réponses sont possibles. En dessous de 6 lettres, l'outil
  répond toujours « incertain » ; juste au-dessus, il peut encore se tromper.
* Un texte plein de noms propres ou d'abréviations est moins bien reconnu.

## Aide extérieure

Ce mini-projet a été développé avec **Claude**, un assistant d'IA d'Anthropic, qui a écrit
une grande partie du code, des tests et de la documentation.

## Sources

* Règles : page P1 « Double Chiffre » de Studrz, version 2026.1.
* Modèles de langue et phrases de test : [Wikipédia](https://dumps.wikimedia.org)
  (CC BY-SA 4.0) et [Tatoeba](https://tatoeba.org) (CC BY 2.0 FR).
