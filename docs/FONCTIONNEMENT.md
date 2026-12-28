# Comment fonctionne l'outil

## Le problème

Un texte subit **deux procédés distincts**, l'un après l'autre. On reçoit seulement le
résultat. Il faut retrouver le texte d'origine en moins de 15 secondes.

| Procédé | Clés autorisées | Nombre de clés (latin / arabe) |
|---|---|---|
| César | décalage 1 à m−1 | 25 / 35 |
| Vigenère | 2 ou 3 décalages distincts parmi 1, 2, 3, 4 | 36 |
| Affine `(a·x+b) mod m` | a ∈ {5, 7, 11}, b de 0 à m−1 | 78 / 108 |
| Rail Fence | 2 à 5 rails | 4 |
| Colonnes | permutation non triviale de 3 ou 4 colonnes | 28 |

`m` vaut 26 (latin) ou 36 (arabe). Les espaces, chiffres et signes restent à leur place et ne
font pas avancer la clé.

## Pourquoi on peut tout essayer

Il y a 171 clés en alphabet latin et 211 en arabe. En comptant toutes les paires ordonnées
de procédés **différents** :

* latin : **20 436** hypothèses ;
* arabe : **29 536** hypothèses.

C'est assez petit pour déchiffrer **toutes** les hypothèses, sans heuristique : la bonne
réponse est forcément dans la liste. La difficulté n'est pas de chercher, c'est de
**reconnaître** le bon texte.

## Les cinq étapes

```
texte collé ─► normalisation ─► 20 436 déchiffrements ─► note « 4 lettres »
            ─► 300 meilleurs ─► note « mots » ─► texte, langue, confiance, clés
```

### 1. Normaliser (`texte.py`)

Unicode NFC, puis les règles du sujet : en français et anglais, `Œ → OE`, `Æ → AE`,
accents retirés, majuscules ; en arabe, on retire le tatweel et les voyelles brèves mais on
garde `أ إ آ ؤ ئ ة ى`. On retire aussi les marques invisibles qu'un copier-coller ajoute
autour du texte arabe. L'alphabet (latin ou arabe) est celui qui a le plus de lettres.

### 2. Tout déchiffrer (`procedes.py`, `moteur.py`)

Si le chiffrement est « procédé 1 puis procédé 2 », on défait d'abord le 2, puis le 1.
NumPy applique chaque clé à tous les textes d'un coup, ce qui évite une boucle Python par
hypothèse.

Une transposition (Rail Fence, Colonnes) est décrite par `ordre[i]` : la position, dans le
clair, de la i-ième lettre chiffrée. Chiffrer : `chiffré = clair[ordre]`. Déchiffrer :
`clair[ordre] = chiffré`.

### 3. Noter avec des 4-grammes (`langues.py`)

La note est calculée en deux passes (`analyse.py`), car presque toutes les mauvaises clés
donnent du charabia dès le début :

1. **premier tri** : les 32 premières lettres de *tous* les textes sont notées, sur plusieurs
   fils d'exécution, et on garde les 5 000 meilleurs de chaque langue ;
2. **note complète** : seuls ces candidats sont relus en entier.

Sur 750 messages de contrôle, le bon texte était premier dès 16 lettres : garder 5 000
candidats laisse une large marge. Sur 255 messages, les réponses sont identiques à celles
obtenues en notant tout en entier. Avec des plages de clés élargies à 1,8 million
d'hypothèses (essai sur 3 messages), l'analyse prend environ 8 secondes.

Un **4-gramme** est une suite de quatre signes (lettres ou séparateur de mots). Le modèle
donne, pour chaque langue, la probabilité d'une lettre sachant les trois précédentes. La
note d'un texte est la somme des logarithmes de ces probabilités : un texte français obtient
une note bien plus haute qu'une suite de lettres au hasard.

Comme beaucoup de suites n'apparaissent jamais dans les données, on utilise le lissage de
**Witten-Bell** : quand une suite est rare, on s'appuie davantage sur les suites plus courtes
(3, puis 2, puis 1 lettre). Sans lissage, une seule suite inconnue donnerait une probabilité
nulle.

Pour un très long message, seules les **600 premières lettres** sont notées (le texte est
tout de même déchiffré en entier) : cela suffit pour reconnaître le bon candidat, et un
message de près de 5 000 lettres reste traité en quelques secondes. La taille est limitée à
5 000 lettres.

### 4. Départager avec des mots

Les 300 meilleurs textes reçoivent une seconde note fondée sur la fréquence des mots entiers
(un mot inconnu est noté avec les 4-grammes, avec une pénalité). On mesure aussi la
**couverture** : la part des lettres qui appartiennent à des mots connus.

### 5. Calculer la confiance (`analyse.py`)

Deux questions différentes :

1. *Ce texte est-il nettement meilleur que les autres ?* Les notes sont transformées en
   probabilités (softmax avec une « température » réglée sur des textes de calibration).
2. *Est-ce seulement du vrai texte ?* Si le message utilise un autre procédé, un candidat
   gagne quand même. La couverture par le dictionnaire fait alors chuter la confiance.

La confiance affichée est le produit des deux : **fiable** (90 % et plus), **à vérifier**
(50 à 90 %) ou **incertain** (moins de 50 %).

Exception : **en dessous de 6 lettres, le résultat est toujours « incertain »**. C'est la
*distance d'unicité* de Shannon : environ 20 000 clés représentent 14 bits d'incertitude et
chaque lettre d'un texte n'apporte qu'environ 3 bits de redondance pour les lever. En dessous
de 5 lettres environ, plusieurs clés donnent forcément d'autres mots plausibles.

Les réglages (température, part des mots, seuils de couverture) sont choisis par
`outils/calibrer.py` sur 900 messages qui ne servent ni à l'apprentissage ni au test.

## Les hypothèses équivalentes

Plusieurs paires de clés peuvent donner **exactement** le même texte. L'outil les liste
toutes.

* **César + Vigenère** : les deux additionnent des décalages, donc l'ordre est indifférent et
  le résultat est un Vigenère unique. Exemple : César 2 puis Vigenère `[1, 4]` équivaut à
  Vigenère `[3, 6]`.
* **César + Affine** : la composition est encore une fonction affine, d'où plusieurs couples
  de clés possibles.
* **César ou Affine + transposition** : une substitution qui ne dépend pas de la position
  commute avec un déplacement de lettres. L'ordre ne change pas le chiffré.
* **Vigenère + transposition** : en général l'ordre **change** le chiffré, donc il peut être
  retrouvé.

Conséquence : **un texte clair correct ne prouve pas l'ordre des procédés**. L'outil
n'annonce un ordre unique que si toutes les clés compatibles ont le même.

## Organisation du code

```
double-chiffre/
  doublechiffre/
    regles.py     les règles publiées (alphabets, clés autorisées)
    texte.py      normalisation, positions des lettres
    procedes.py   les cinq procédés, chiffrement et déchiffrement
    moteur.py     toutes les hypothèses
    langues.py    notes « 4-grammes » et « mots »
    analyse.py    classement, confiance, équivalences
    serveur.py    page locale (127.0.0.1)
    page.html     interface « coller → résultat »
    __main__.py   ligne de commande
    modeles/      modèles de langue prêts à l'emploi
  outils/         construction des modèles, calibration, évaluation
  tests/
```

## Reconstruire les modèles (facultatif)

Les modèles sont fournis. Pour les recalculer depuis les sources (environ 210 Mo à
télécharger) :

```powershell
python -m outils.construire_modeles
```

```powershell
python -m outils.calibrer
```

```powershell
python -m outils.evaluer
```

Les articles Wikipédia évoluent : des modèles reconstruits plus tard peuvent donner des
chiffres légèrement différents.

## Limites

* L'outil ne traite que les cinq procédés publiés, avec leurs clés. Si les règles changent
  (des changements ont été annoncés à partir du 24 décembre 2026 ; le 25 décembre, la page
  affichait toujours la version 2026.1), il faut adapter `regles.py`, et `procedes.py` pour un
  nouveau procédé.
* Sur un texte très court, plusieurs réponses sont possibles : l'outil le dit au lieu de
  trancher.
* Un texte plein de noms propres ou d'abréviations est moins bien reconnu.
