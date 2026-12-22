"""Normalisation publiée et découpage d'un message en lettres et positions fixes.

Règles « Alphabets and normalisation » :

* Unicode NFC ; en français et en anglais, Œ→OE, Æ→AE, accents retirés, majuscules ;
* en arabe, on retire le tatweel et les signes U+064B à U+0652 et U+0670, mais on
  garde les formes avec hamza (أ إ آ ؤ ئ ء), ة et ى ;
* les espaces, chiffres et signes de ponctuation gardent leur place et ne font jamais
  avancer la clé.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

import numpy as np

from .regles import REGLES, Regles

_SIGNES_ARABES = {chr(c) for c in range(0x064B, 0x0653)} | {"\u0670", "\u0640"}
_LIGATURES = {"Œ": "OE", "œ": "OE", "Æ": "AE", "æ": "AE"}


def normaliser(texte: str) -> str:
    """Forme canonique d'un texte (clair ou chiffré), ponctuation conservée.

    >>> normaliser("L'été à l'école")
    "L'ETE A L'ECOLE"
    """
    sortie: list[str] = []
    for car in unicodedata.normalize("NFC", texte):
        code = ord(car)
        # Marques invisibles (sens d'écriture, BOM...) ajoutées par un copier-coller,
        # et demi-caractères isolés (« surrogates »), qui ne s'encodent pas en UTF-8.
        if unicodedata.category(car) in ("Cf", "Cs"):
            continue
        if car in _SIGNES_ARABES:
            continue
        # Formes de présentation arabes (ex. ligature lam-alef collée depuis un PDF).
        # Certains caractères de ces blocs (ornements) se décomposent en eux-mêmes.
        if 0xFB50 <= code <= 0xFDFF or 0xFE70 <= code <= 0xFEFF:
            simple = unicodedata.normalize("NFKC", car)
            sortie.append(car if simple == car else normaliser(simple))
            continue
        if car in _LIGATURES:
            sortie.append(_LIGATURES[car])
            continue
        # On retire les accents des lettres latines seulement : appliquer la même
        # décomposition à l'arabe transformerait أ en ا, ce que les règles interdisent.
        base = unicodedata.normalize("NFD", car)[0]
        if base.isascii() and base.isalpha():
            sortie.append(base.upper())
        elif not 0x0300 <= code <= 0x036F:  # accent latin isolé : retiré
            sortie.append(car)
    return "".join(sortie)


def detecter_alphabet(texte: str, regles: Regles = REGLES) -> str:
    """``"latin"`` ou ``"arabe"`` selon l'écriture majoritaire du texte normalisé."""
    latin = sum(car in regles.alphabet_latin for car in texte)
    arabe = sum(car in regles.alphabet_arabe for car in texte)
    return "arabe" if arabe > latin else "latin"


@dataclass(frozen=True)
class Message:
    """Un texte découpé entre les lettres (chiffrées) et le reste (immobile)."""

    texte: str
    """Texte normalisé, avec sa ponctuation."""
    alphabet: str
    """``"latin"`` ou ``"arabe"``."""
    symboles: str
    """Les lettres de l'alphabet, dans l'ordre des index."""
    lettres: np.ndarray
    """Index (0 à m-1) des lettres, dans l'ordre logique Unicode."""
    positions: tuple[int, ...]
    """Position de chaque lettre dans :attr:`texte`."""

    @property
    def m(self) -> int:
        """Taille de l'alphabet."""
        return len(self.symboles)

    def reconstruire(self, lettres: np.ndarray) -> str:
        """Replace des lettres (index) aux positions d'origine, ponctuation intacte."""
        sortie = list(self.texte)
        for position, indice in zip(self.positions, lettres.tolist(), strict=True):
            sortie[position] = self.symboles[indice]
        return "".join(sortie)

    def gabarit(self) -> tuple[np.ndarray, np.ndarray]:
        """Suite de symboles pour les modèles de langue : lettres et séparateurs.

        Toute suite de non-lettres devient un seul séparateur, codé ``m``. On ajoute
        trois séparateurs au début et un à la fin pour noter le premier et le dernier mot.

        Returns:
            ``(modele, cases)`` : ``modele`` contient ``m`` partout, et ``cases`` liste
            les indices où il faut écrire les lettres d'un candidat.
        """
        m = self.m
        suite = [m, m, m]
        cases: list[int] = []
        lettres_aux = set(self.positions)
        for position in range(len(self.texte)):
            if position in lettres_aux:
                cases.append(len(suite))
                suite.append(0)
            elif suite[-1] != m:
                suite.append(m)
        if suite[-1] != m:
            suite.append(m)
        modele = np.array(suite, dtype=np.uint8)
        modele[cases] = 0
        return modele, np.array(cases, dtype=np.intp)


def lire_message(brut: str, regles: Regles = REGLES, alphabet: str | None = None) -> Message:
    """Normalise ``brut`` et repère ses lettres."""
    texte = normaliser(brut)
    nom = alphabet or detecter_alphabet(texte, regles)
    symboles = regles.alphabet(nom)
    index = {car: i for i, car in enumerate(symboles)}
    positions = tuple(i for i, car in enumerate(texte) if car in index)
    lettres = np.array([index[texte[i]] for i in positions], dtype=np.uint8)
    return Message(texte, nom, symboles, lettres, positions)
