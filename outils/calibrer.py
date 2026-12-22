"""Choisit les réglages de la confiance sur le lot de calibration.

    python -m outils.calibrer        # écrit doublechiffre/modeles/calibration.json

1. ``poids_mots`` : celui qui retrouve le plus souvent le texte exact ;
2. ``temperature``, les deux seuils de couverture et la longueur pleine : ceux qui
   minimisent l'erreur entre la confiance affichée et la réalité (score de Brier), y compris
   sur des messages hors règles (substitution quelconque, lettres au hasard) où la confiance
   doit être basse.
"""

from __future__ import annotations

import json
import random
import sys
from dataclasses import asdict
from itertools import product
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from doublechiffre.analyse import (  # noqa: E402
    Calibration,
    Classement,
    classer,
    confiance_de,
    regrouper,
)
from doublechiffre.langues import DOSSIER_MODELES  # noqa: E402
from doublechiffre.procedes import chiffrer_texte  # noqa: E402
from doublechiffre.regles import REGLES  # noqa: E402
from outils.generer import PAIRES, etapes, texte_clair  # noqa: E402

LONGUEURS = (3, 5, 8, 15, 25, 45, 80, 160)
PAR_LONGUEUR = 30
NB_HORS_REGLES = 60


def hors_regles(rng: random.Random, clair: str, langue: str, genre: str) -> str:
    """Un chiffré que l'outil ne peut pas résoudre."""
    alphabet = REGLES.alphabet("arabe" if langue == "ar" else "latin")
    if genre == "substitution":
        table = str.maketrans(alphabet, "".join(rng.sample(alphabet, len(alphabet))))
        return clair.translate(table)
    return "".join(rng.choice(alphabet) if c in alphabet else c for c in clair)


def exemples(lot: str, graine: int) -> list[tuple[Classement, str | None]]:
    """Messages classés une fois pour toutes, avec la bonne réponse (``None`` = hors règles)."""
    rng = random.Random(graine)
    liste = []
    for langue in ("fr", "en", "ar"):
        for longueur in LONGUEURS:
            for i in range(PAR_LONGUEUR):
                clair = texte_clair(rng, langue, lot, longueur)
                chiffre = chiffrer_texte(clair, etapes(rng, langue, PAIRES[i % len(PAIRES)]))
                liste.append((classer(chiffre), clair))
        for i in range(NB_HORS_REGLES):
            clair = texte_clair(rng, langue, lot, rng.choice(LONGUEURS[1:]))
            genre = ("substitution", "hasard")[i % 2]
            liste.append((classer(hors_regles(rng, clair, langue, genre)), None))
        print(f"{langue}: exemples prêts")
    return liste


def premiers(liste, calibration: Calibration) -> list[tuple[float, float, int, bool, bool]]:
    """Pour chaque message : (probabilité, couverture, lettres, juste ?, dans les règles ?)."""
    resultat = []
    for classement, clair in liste:
        probabilite, i = regrouper(classement.textes, classement.probabilites(calibration))[0]
        resultat.append(
            (
                min(1.0, probabilite),
                float(classement.couvertures[i]),
                len(classement.message.lettres),
                classement.textes[i] == clair,
                clair is not None,
            )
        )
    return resultat


def brier(lignes, calibration: Calibration) -> float:
    """Écart quadratique moyen entre la confiance affichée et le résultat (0 ou 1)."""
    erreurs = [(confiance_de(p, c, n, calibration) - juste) ** 2 for p, c, n, juste, _ in lignes]
    return float(np.mean(erreurs))


def main() -> None:
    liste = exemples("calibration", graine=11)
    nb_dans_les_regles = sum(clair is not None for _, clair in liste)

    precisions = {
        w: sum(x[3] for x in premiers(liste, Calibration(poids_mots=w))) / nb_dans_les_regles
        for w in (0, 0.25, 0.5, 0.75, 1)
    }
    print("textes exacts selon poids_mots :", {w: f"{p:.1%}" for w, p in precisions.items()})
    poids = max(precisions, key=lambda w: (precisions[w], -abs(w - 0.5)))

    meilleur, choix = float("inf"), None
    for temperature in (0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0):
        lignes = premiers(liste, Calibration(temperature, poids))
        for bas, haut, longueur in product(
            (0.2, 0.3, 0.4, 0.5), (0.6, 0.7, 0.8, 0.9), (1, 8, 12, 16, 24)
        ):
            essai = Calibration(temperature, poids, bas, haut, longueur)
            erreur = brier(lignes, essai)
            if erreur < meilleur:
                meilleur, choix = erreur, essai
    print(f"réglages retenus : {choix} (Brier {meilleur:.4f})")

    (DOSSIER_MODELES / "calibration.json").write_text(
        json.dumps(
            {**asdict(choix), "nb_messages": len(liste), "brier": round(meilleur, 5)}, indent=2
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
