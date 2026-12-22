"""Recherche exhaustive : essayer toutes les paires de procédés et toutes les clés.

Les plages de clés publiées sont petites (environ 20 000 hypothèses en français et en
anglais, 30 000 en arabe). On peut donc tout essayer : aucune hypothèse n'est oubliée,
le résultat est reproductible, et on connaît *toutes* les clés qui donnent un même texte.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations

import numpy as np

from . import procedes
from .regles import REGLES, Regles

NB_PROCEDES = 2


@dataclass(frozen=True)
class Bloc:
    """Les hypothèses d'un même couple ordonné (premier procédé, second procédé)."""

    noms: tuple[str, ...]
    """Procédés dans l'ordre du **chiffrement**."""
    cles: tuple[list, ...]
    debut: int
    taille: int


@dataclass
class Hypotheses:
    """Tous les textes clairs possibles (une ligne par hypothèse)."""

    clairs: np.ndarray
    """Tableau (nombre d'hypothèses × nombre de lettres) d'index."""
    blocs: list[Bloc]

    def __len__(self) -> int:
        return len(self.clairs)

    def explication(self, ligne: int) -> list[tuple[str, object]]:
        """Procédés et clés d'une hypothèse, dans l'ordre du chiffrement."""
        for bloc in self.blocs:
            if bloc.debut <= ligne < bloc.debut + bloc.taille:
                reste = ligne - bloc.debut
                indices = []
                # La clé du premier procédé varie le plus lentement (déchiffré en dernier).
                pas = bloc.taille
                for liste in bloc.cles:
                    pas //= len(liste)
                    indices.append(reste // pas)
                    reste %= pas
                return [
                    (nom, liste[i])
                    for nom, liste, i in zip(bloc.noms, bloc.cles, indices, strict=True)
                ]
        raise IndexError(ligne)


def enumerer(lettres: np.ndarray, m: int, regles: Regles = REGLES) -> Hypotheses:
    """Déchiffre ``lettres`` de toutes les façons permises par les règles.

    Pour chiffrer, on a appliqué ``premier`` puis ``second``. Pour déchiffrer, on défait
    donc ``second`` d'abord, puis ``premier``.
    """
    toutes_cles = {nom: procedes.cles(nom, m, regles) for nom in regles.procedes}
    morceaux: list[np.ndarray] = []
    blocs: list[Bloc] = []
    debut = 0
    for noms in permutations(regles.procedes, NB_PROCEDES):
        lot = lettres[None, :]
        for nom in reversed(noms):
            resultat = procedes.dechiffrer_toutes(nom, toutes_cles[nom], lot, m)
            lot = resultat.reshape(-1, len(lettres))
        morceaux.append(lot)
        blocs.append(Bloc(noms, tuple(toutes_cles[n] for n in noms), debut, len(lot)))
        debut += len(lot)
    return Hypotheses(np.concatenate(morceaux), blocs)
