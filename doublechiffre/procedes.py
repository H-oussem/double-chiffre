"""Les cinq procédés : César, Vigenère, affine, Rail Fence, colonnes.

Toutes les fonctions travaillent sur des index de lettres (0 à m-1), jamais sur les
espaces ni la ponctuation. Deux familles :

* **substitutions** (César, Vigenère, affine) : chaque lettre change, sa place reste ;
* **transpositions** (Rail Fence, colonnes) : les lettres restent, leur place change.
"""

from __future__ import annotations

from itertools import permutations

import numpy as np

from .regles import REGLES, Regles
from .texte import lire_message


def cles(nom: str, m: int, regles: Regles = REGLES) -> list:
    """Toutes les clés autorisées d'un procédé pour un alphabet de taille ``m``."""
    if nom == "cesar":
        return list(range(1, m))
    if nom == "vigenere":
        # 2 ou 3 décalages distincts, l'ordre compte.
        return [
            cle
            for longueur in regles.vigenere_longueurs
            for cle in permutations(regles.vigenere_decalages, longueur)
        ]
    if nom == "affine":
        return [(a, b) for a in regles.affine_a for b in range(m)]
    if nom == "rail":
        return list(regles.rails)
    if nom == "colonnes":
        # Toutes les permutations des colonnes sauf l'identité.
        return [
            perm
            for largeur in regles.largeurs_colonnes
            for perm in permutations(range(1, largeur + 1))
            if list(perm) != sorted(perm)
        ]
    raise ValueError(f"procédé inconnu : {nom!r}")


def ordre_transposition(nom: str, cle, n: int) -> np.ndarray:
    """Pour une transposition : ``chiffré[i] = clair[ordre[i]]``.

    >>> "".join("ABCDEFGHIJ"[i] for i in ordre_transposition("rail", 3, 10))
    'AEIBDFHJCG'
    >>> "".join("ABCDEFGHIJ"[i] for i in ordre_transposition("colonnes", (3, 1, 2), 10))
    'CFIADGJBEH'
    """
    if nom == "rail":
        # Zigzag : le rail de la lettre i monte puis descend avec la période 2(rails-1).
        periode = 2 * (cle - 1)
        rail = [min(i % periode, periode - i % periode) for i in range(n)]
        return np.array(sorted(range(n), key=lambda i: (rail[i], i)), dtype=np.intp)
    if nom == "colonnes":
        # Remplissage en lignes, lecture des colonnes dans l'ordre donné par la clé.
        largeur = len(cle)
        return np.array(
            [i for colonne in cle for i in range(colonne - 1, n, largeur)], dtype=np.intp
        )
    raise ValueError(f"{nom!r} n'est pas une transposition")


def chiffrer(nom: str, cle, lettres: np.ndarray, m: int) -> np.ndarray:
    """Chiffre une suite d'index avec un procédé et une clé."""
    x = lettres.astype(np.int64)
    if nom == "cesar":
        y = (x + cle) % m
    elif nom == "vigenere":
        y = (x + np.resize(np.array(cle), len(x))) % m
    elif nom == "affine":
        a, b = cle
        y = (a * x + b) % m
    else:
        y = x[ordre_transposition(nom, cle, len(x))]
    return y.astype(np.uint8)


def dechiffrer_toutes(nom: str, liste_cles: list, lot: np.ndarray, m: int) -> np.ndarray:
    """Déchiffre chaque ligne de ``lot`` (N × L) avec chaque clé de ``liste_cles``.

    Le calcul est vectorisé : c'est ce qui permet d'essayer des dizaines de milliers
    d'hypothèses en moins d'une seconde.

    Returns:
        Un tableau (K × N × L) : ``[k, n]`` est la ligne ``n`` déchiffrée avec la clé ``k``.
    """
    n_lignes, longueur = lot.shape
    if nom in ("cesar", "vigenere"):
        # Un « flux de clé » par clé, soustrait modulo m.
        flux = np.array(
            [np.resize(np.atleast_1d(cle), longueur) for cle in liste_cles], dtype=np.int16
        )
        return ((lot[None, :, :].astype(np.int16) - flux[:, None, :]) % m).astype(np.uint8)
    if nom == "affine":
        # Une table de correspondance par clé : x = a⁻¹ (y - b) mod m.
        y = np.arange(m)
        tables = np.array([(pow(a, -1, m) * (y - b)) % m for a, b in liste_cles], dtype=np.uint8)
        return tables[:, lot]
    # Transpositions : on applique la permutation inverse à toutes les lignes d'un coup.
    resultat = np.empty((len(liste_cles), n_lignes, longueur), dtype=np.uint8)
    for k, cle in enumerate(liste_cles):
        inverse = np.argsort(ordre_transposition(nom, cle, longueur))
        resultat[k] = lot[:, inverse]
    return resultat


def dechiffrer(nom: str, cle, lettres: np.ndarray, m: int) -> np.ndarray:
    """Déchiffre une seule suite d'index (l'inverse de :func:`chiffrer`)."""
    return dechiffrer_toutes(nom, [cle], lettres[None, :], m)[0, 0]


def chiffrer_texte(texte: str, etapes: list[tuple[str, object]]) -> str:
    """Applique les procédés dans l'ordre donné ; espaces et ponctuation restent en place.

    >>> chiffrer_texte("ABC", [("cesar", 2), ("vigenere", (1,))])
    'DEF'
    >>> chiffrer_texte("AB CD!", [("vigenere", (1, 2, 3))])
    'BD FE!'
    """
    message = lire_message(texte)
    lettres = message.lettres
    for nom, cle in etapes:
        lettres = chiffrer(nom, cle, lettres, message.m)
    return message.reconstruire(lettres)
