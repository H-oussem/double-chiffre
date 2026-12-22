"""Fabrique des messages d'essai à partir de phrases jamais vues par les modèles."""

from __future__ import annotations

import random
import sys
from functools import cache
from itertools import permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from doublechiffre import procedes  # noqa: E402
from doublechiffre.regles import REGLES  # noqa: E402

DONNEES = Path(__file__).resolve().parent / "donnees"
PAIRES = list(permutations(REGLES.procedes, 2))
"""Les 20 couples ordonnés (premier procédé, second procédé)."""


@cache
def phrases(langue: str, lot: str) -> tuple[tuple[str, str], ...]:
    """``(source, phrase)`` du lot ``calibration`` ou ``test``."""
    lignes = (DONNEES / f"{langue}_{lot}.tsv").read_text(encoding="utf-8").splitlines()
    return tuple(tuple(ligne.split("\t", 1)) for ligne in lignes if "\t" in ligne)


def texte_clair(rng: random.Random, langue: str, lot: str, lettres: int) -> str:
    """Un texte d'environ ``lettres`` lettres, coupé entre deux mots."""
    alphabet = set(REGLES.alphabet("arabe" if langue == "ar" else "latin"))
    mots: list[str] = []
    total = 0
    while total < lettres:
        for mot in rng.choice(phrases(langue, lot))[1].split():
            mots.append(mot)
            total += sum(c in alphabet for c in mot)
            if total >= lettres:
                break
    return " ".join(mots)


def etapes(rng: random.Random, langue: str, noms: tuple[str, str]) -> list[tuple[str, object]]:
    """Tire une clé pour chacun des deux procédés."""
    m = len(REGLES.alphabet("arabe" if langue == "ar" else "latin"))
    return [(nom, rng.choice(procedes.cles(nom, m))) for nom in noms]
