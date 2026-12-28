# Cas documentés

Pour chaque cas : ce qu'on attend **avant** de lancer, la commande, ce qu'on observe et ce
qui permet de le vérifier. Les commandes se lancent depuis la racine du dépôt.

Les traces complètes écrites par l'outil (option `--trace`, ou le bouton « Télécharger la
trace » de la page) sont dans [`traces/`](traces/) : cas 1, cas 2 et le tour arabe.

## Cas 1 : résolu (tour réel D5D97A7957FA de la page Studrz)

**Attendu.** Un texte français qui a du sens, avec les mêmes espaces et la même ponctuation,
en moins de 15 secondes.

```powershell
python -m doublechiffre analyser --fichier exemples/tour_fr.txt
```

**Observé.**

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

**Vérification indépendante des modèles de langue.** On rechiffre le texte trouvé avec les
clés annoncées ; on doit retomber exactement sur le message de départ.

```powershell
python -m doublechiffre chiffrer -p cesar:19 -p vigenere:1,3,4 "UN PETIT GROUPE REPREND LE REFRAIN EN MARQUANT LE RYTHME DU PIED. LE PLAFOND EN BOIS DONNE AUX ACCORDS UNE CHALEUR PARTICULIERE. DES ELEVES ECOUTENT DEPUIS LA GALERIE QUI DOMINE LA SCENE."
```

La sortie est identique au contenu de `exemples/tour_fr.txt`.

Deux autres tours réels sont résolus de la même façon : `exemples/tour_en.txt` (anglais,
Affine puis ou après Rail Fence) et `exemples/tour_ar.txt` (arabe, César et Rail Fence).

## Cas 2 : incertain (trois lettres)

**Attendu.** `DEF` vient de `ABC`, mais trois lettres ne portent pas assez d'information :
l'outil doit répondre « incertain » et proposer plusieurs mots.

```powershell
python -m doublechiffre analyser DEF
```

**Observé.**

```text
Texte clair (anglais) :
  AND
Confiance : 30% (incertain)
Procédés possibles (2) :
  - Vigenère [1, 3, 2] puis Affine a=7, b=22
  - Vigenère [2, 4, 3] puis Affine a=7, b=15
Remarque : Moins de 6 lettres : d'autres clés donnent d'autres mots plausibles, aucun
résultat ne peut être sûr.
Autres candidats :
   15.2%  [fr]  LES
    6.0%  [en]  ARE
    2.9%  [en]  ALL
```

**Justification.** Il y a environ 20 000 couples de clés (14 bits d'incertitude) pour trois
lettres : beaucoup de couples de clés mènent à de vrais mots (`AND`, `LES`, `ARE`…). La réponse
`AND` n'est que le candidat le mieux classé ; le clair réel, `ABC`, n'est pas un mot et ne peut pas
être deviné. Il faudrait plus de texte, ou les clés.

## Cas 3 : le texte retrouvé prouve-t-il l'ordre ?

Un rapport affirme : « le texte retrouvé prouve que César a été appliqué avant Vigenère ».
**C'est faux.** Exercice du sujet, avec Vigenère de clé `B` (décalage 1, employé ici
seulement pour la démonstration : les messages notés utilisent 2 ou 3 décalages) :

| Ordre | Étapes |
|---|---|
| César +2 puis Vigenère B | `ABC → CDE → DEF` |
| Vigenère B puis César +2 | `ABC → BCD → DEF` |

```powershell
python -m doublechiffre chiffrer -p cesar:2 -p vigenere:1 ABC
```

```powershell
python -m doublechiffre chiffrer -p vigenere:1 -p cesar:2 ABC
```

Les deux commandes affichent `DEF`. La raison est générale : les deux procédés additionnent
des nombres modulo m, et l'addition est commutative. Le texte retrouvé prouve seulement le
**texte**, pas l'ordre. C'est ce que montre le cas 1 : l'outil liste les deux ordres.

## Cas 4 : quand l'ordre peut être retrouvé

Vigenère dépend de la position des lettres et Rail Fence les déplace : les deux ordres ne
donnent pas le même chiffré.

```powershell
python -m doublechiffre chiffrer -p vigenere:3,1,4 -p rail:3 "Le train de nuit arrive à la gare avant le lever du soleil."
```

donne `OB IWJPU BI HTMF UMEQMB U ZB DEFY RMOZS XS FOXQV VH HEWFHO.`, alors que

```powershell
python -m doublechiffre chiffrer -p rail:3 -p vigenere:3,1,4 "Le train de nuit arrive à la gare avant le lever du soleil."
```

donne `OB IWJPU BI HTMH SMGOMD S ZD BEHW ROMZU VS HMXQV VH HEWFHO.`

L'analyse de chacun de ces deux messages ne propose **qu'un seul** couple de clés, dans le
bon ordre.
