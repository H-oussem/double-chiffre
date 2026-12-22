"""Mesure l'outil sur le lot de test (phrases jamais vues) et écrit docs/RESULTATS.md.

    python -m outils.evaluer

* messages « dans les règles » : 3 langues × 20 couples ordonnés × 4 longueurs × 3 ;
* messages « hors règles » : substitution quelconque et lettres au hasard ;
* temps mesuré par :func:`doublechiffre.analyse.analyser`, modèles déjà chargés.
"""

from __future__ import annotations

import platform
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from doublechiffre.analyse import SEUIL_FIABLE, analyser, charger_calibration  # noqa: E402
from doublechiffre.procedes import chiffrer_texte  # noqa: E402
from doublechiffre.regles import NOMS_LANGUES, NOMS_PROCEDES, REGLES  # noqa: E402
from doublechiffre.serveur import prechauffer  # noqa: E402
from outils.calibrer import hors_regles  # noqa: E402
from outils.generer import PAIRES, etapes, texte_clair  # noqa: E402

LONGUEURS = (12, 30, 70, 160)
ESSAIS = 3
NB_HORS_REGLES = 40
SORTIE = Path(__file__).resolve().parent.parent / "docs" / "RESULTATS.md"


def mesurer(graine: int = 2026) -> tuple[list[dict], list[dict]]:
    rng = random.Random(graine)
    dedans, dehors = [], []
    for langue in ("fr", "en", "ar"):
        for longueur in LONGUEURS:
            for noms in PAIRES:
                for _ in range(ESSAIS):
                    clair = texte_clair(rng, langue, "test", longueur)
                    chiffre = chiffrer_texte(clair, etapes(rng, langue, noms))
                    r = analyser(chiffre)
                    dedans.append(
                        {
                            "langue": langue,
                            "longueur": longueur,
                            "noms": noms,
                            "exact": r.clair == clair,
                            "bonne_langue": r.langue == langue,
                            "confiance": r.confiance,
                            "dans_top5": clair in [r.clair] + [a.clair for a in r.alternatives],
                            "duree": r.duree_s,
                        }
                    )
        for i in range(NB_HORS_REGLES):
            clair = texte_clair(rng, langue, "test", rng.choice(LONGUEURS[1:]))
            genre = ("substitution", "hasard")[i % 2]
            r = analyser(hors_regles(rng, clair, langue, genre))
            dehors.append({"genre": genre, "confiance": r.confiance, "duree": r.duree_s})
        print(f"{langue}: terminé")
    return dedans, dehors


def part(lignes: list[dict], cle: str) -> str:
    return f"{sum(x[cle] for x in lignes) / len(lignes):.1%}" if lignes else "–"


def rapport(dedans: list[dict], dehors: list[dict]) -> str:
    durees = sorted(x["duree"] for x in dedans + dehors)
    fiables = [x for x in dedans if x["confiance"] >= SEUIL_FIABLE]
    lignes = [
        "# Résultats mesurés",
        "",
        f"Produit par `python -m outils.evaluer` (règles {REGLES.version}). Les textes viennent "
        "d'articles Wikipédia et de phrases Tatoeba qui n'ont pas servi à construire les modèles.",
        "",
        f"Machine : {platform.system()} {platform.release()}, Python {platform.python_version()}. "
        f"Temps d'analyse (modèles chargés) : médiane {statistics.median(durees):.2f} s, "
        f"95 % sous {durees[int(0.95 * len(durees))]:.2f} s, maximum {durees[-1]:.2f} s.",
        "",
        "## Texte clair exact, ponctuation comprise",
        "",
        "| Longueur (lettres) | "
        + " | ".join(NOMS_LANGUES[lg] for lg in ("fr", "en", "ar"))
        + " |",
        "|---|---|---|---|",
    ]
    for longueur in LONGUEURS:
        cellules = [
            part([x for x in dedans if x["langue"] == lg and x["longueur"] == longueur], "exact")
            for lg in ("fr", "en", "ar")
        ]
        lignes.append(f"| environ {longueur} | " + " | ".join(cellules) + " |")
    lignes += [
        "",
        f"Sur les {len(dedans)} messages : texte exact {part(dedans, 'exact')}, "
        f"bon texte parmi les 5 premiers {part(dedans, 'dans_top5')}, "
        f"bonne langue {part(dedans, 'bonne_langue')}.",
        "",
        "## Par couple de procédés (toutes langues et longueurs)",
        "",
        "| Premier puis second | Exact |",
        "|---|---|",
    ]
    for noms in PAIRES:
        groupe = [x for x in dedans if x["noms"] == noms]
        lignes.append(
            f"| {NOMS_PROCEDES[noms[0]]} puis {NOMS_PROCEDES[noms[1]]} | {part(groupe, 'exact')} |"
        )
    lignes += [
        "",
        "## La confiance affichée dit-elle vrai ?",
        "",
        "| Confiance affichée | Messages | Texte exact |",
        "|---|---|---|",
    ]
    for bas, haut, nom in (
        (0.9, 1.01, "fiable (90 % et plus)"),
        (0.5, 0.9, "à vérifier (50 à 90 %)"),
        (0.0, 0.5, "incertain (moins de 50 %)"),
    ):
        groupe = [x for x in dedans if bas <= x["confiance"] < haut]
        lignes.append(f"| {nom} | {len(groupe)} | {part(groupe, 'exact')} |")
    faux_fiables = sum(not x["exact"] for x in fiables)
    hors_fiables = sum(x["confiance"] >= SEUIL_FIABLE for x in dehors)
    lignes += [
        "",
        f"Réponses fausses annoncées « fiables » : {faux_fiables} sur {len(fiables)} réponses "
        "fiables.",
        "",
        "## Messages hors règles (l'outil doit douter)",
        "",
        f"{len(dehors)} messages : substitution quelconque ou lettres tirées au hasard. "
        f"Annoncés « fiables » : {hors_fiables}. "
        f"Annoncés « incertains » : {sum(x['confiance'] < 0.5 for x in dehors)}.",
        "",
        "## Limites de cette mesure",
        "",
        "* Les textes d'essai viennent du même genre de sources que l'apprentissage "
        "(encyclopédie, phrases courantes) ; un texte très différent (noms propres, "
        "abréviations, listes) sera plus difficile.",
        "* Les clés sont tirées uniformément : la façon dont Studrz les choisit n'est pas publiée.",
        f"* Réglages de confiance : {charger_calibration()}.",
        "",
    ]
    return "\n".join(lignes)


def main() -> None:
    prechauffer()
    dedans, dehors = mesurer()
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(rapport(dedans, dehors), encoding="utf-8", newline="\n")
    print(f"écrit : {SORTIE}")


if __name__ == "__main__":
    main()
