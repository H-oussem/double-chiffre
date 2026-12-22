"""Modèles de langue : dire si un texte ressemble à du français, de l'anglais ou de l'arabe.

Deux indices complémentaires, appris sur Wikipédia et Tatoeba
(voir ``outils/construire_modeles.py``) :

1. **4-grammes de caractères** (espace compris) : probabilité de chaque lettre sachant
   les trois précédentes. Rapide, sert à classer les dizaines de milliers d'hypothèses.
2. **Fréquences des mots** : sert à départager les meilleurs candidats. Les espaces du
   message chiffré sont les vrais espaces du texte clair, on peut donc lire les mots.
"""

from __future__ import annotations

import math
from functools import cache
from pathlib import Path

import numpy as np

DOSSIER_MODELES = Path(__file__).resolve().parent / "modeles"
POIDS_DICTIONNAIRE = 0.9
"""Part du dictionnaire dans la probabilité d'un mot (le reste vient des 4-grammes)."""
_LIGNES_PAR_PAQUET = 2_000_000


class Modele:
    """Modèle d'une langue (``fr``, ``en`` ou ``ar``)."""

    def __init__(self, langue: str, alphabet: str, table: np.ndarray, mots: dict[str, float]):
        self.langue = langue
        self.alphabet = alphabet
        self.v = len(alphabet) + 1  # lettres + séparateur
        self.table = table
        """log10 P(d | a b c), rangé à l'index ((a·v + b)·v + c)·v + d."""
        self.mots = mots
        """mot → probabilité (fréquence relative dans le corpus)."""
        self._deja_notes: dict[str, float] = {}
        self._index = {lettre: i for i, lettre in enumerate(alphabet)}

    def scores(self, suites: np.ndarray) -> np.ndarray:
        """Note chaque ligne de ``suites`` (N × T de symboles) : somme des log-probabilités."""
        n, t = suites.shape
        paquet = max(1, _LIGNES_PAR_PAQUET // t)
        total = np.empty(n, dtype=np.float64)
        v = self.v
        for debut in range(0, n, paquet):
            s = suites[debut : debut + paquet].astype(np.int32)
            index = ((s[:, :-3] * v + s[:, 1:-2]) * v + s[:, 2:-1]) * v + s[:, 3:]
            total[debut : debut + paquet] = self.table[index].sum(axis=1, dtype=np.float64)
        return total

    def _log_caracteres(self, mot: str) -> float:
        """Probabilité d'un mot d'après les seuls 4-grammes (pour les mots inconnus)."""
        # Un mot est court : une boucle Python est ici bien plus rapide qu'un appel NumPy.
        v, index, lire = self.v, self._index, self.table.item
        sep = v - 1
        a = b = c = sep
        total = 0.0
        for lettre in mot:
            d = index[lettre]
            total += lire(((a * v + b) * v + c) * v + d)
            a, b, c = b, c, d
        return total + lire(((a * v + b) * v + c) * v + sep)

    def analyse_mots(self, texte: str) -> tuple[float, float]:
        """Note mot par mot.

        Returns:
            ``(score, couverture)`` : somme des log10 P(mot), et part des lettres du texte
            qui appartiennent à des mots connus (entre 0 et 1).
        """
        score, connues, total = 0.0, 0, 0
        for mot in decouper(texte, self.alphabet):
            score += self._log_mot(mot)
            total += len(mot)
            if mot in self.mots:
                connues += len(mot)
        return score, (connues / total if total else 0.0)

    def _log_mot(self, mot: str) -> float:
        """log10 d'un mot : mélange du dictionnaire et des 4-grammes (avec mémoire)."""
        note = self._deja_notes.get(mot)
        if note is None:
            # En logarithmes : un mot inconnu très long ne doit pas s'arrondir à zéro.
            note = math.log10(1 - POIDS_DICTIONNAIRE) + self._log_caracteres(mot)
            frequence = self.mots.get(mot)
            if frequence:
                note = math.log10(POIDS_DICTIONNAIRE * frequence + 10**note)
            if len(self._deja_notes) > 200_000:
                self._deja_notes.clear()
            self._deja_notes[mot] = note
        return note


def decouper(texte: str, alphabet: str) -> list[str]:
    """Les mots d'un texte normalisé : les suites maximales de lettres de l'alphabet.

    >>> decouper("L'ETE, A 10H.", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    ['L', 'ETE', 'A', 'H']
    """
    lettres = set(alphabet)
    return "".join(c if c in lettres else " " for c in texte).split()


@cache
def charger(langue: str, alphabet: str) -> Modele:
    """Charge (une seule fois) le modèle d'une langue."""
    chemin = DOSSIER_MODELES / f"{langue}.npz"
    with np.load(chemin) as fichier:
        table = fichier["table"].astype(np.float32)
        noms = bytes(fichier["mots"]).decode("utf-8").split("\n")
        comptes = fichier["comptes"]
        total = float(fichier["total"])
    if len(table) != (len(alphabet) + 1) ** 4:
        raise ValueError(f"le modèle {chemin.name} ne correspond pas à l'alphabet des règles")
    mots = dict(zip(noms, (comptes / total).tolist(), strict=True))
    return Modele(langue, alphabet, table, mots)
