"""Ligne de commande.

python -m doublechiffre                          # ouvre la page (coller → résultat)
python -m doublechiffre analyser "TEXTE CHIFFRÉ"
python -m doublechiffre analyser --fichier message.txt --trace trace.json
python -m doublechiffre chiffrer -p cesar:2 -p vigenere:1 "ABC"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyse import analyser
from .procedes import chiffrer_texte
from .regles import NOMS_LANGUES, NOMS_PROCEDES


def formater_cle(nom: str, cle) -> str:
    if nom == "cesar":
        return f"+{cle}"
    if nom == "affine":
        return f"a={cle[0]}, b={cle[1]}"
    if nom == "rail":
        return f"{cle} rails"
    return "[" + ", ".join(map(str, cle)) + "]"


def formater_explication(explication: list[dict]) -> str:
    return " puis ".join(
        f"{NOMS_PROCEDES[e['procede']]} {formater_cle(e['procede'], e['cle'])}" for e in explication
    )


def lire_procede(valeur: str) -> tuple[str, object]:
    """``cesar:2``, ``vigenere:1,3,4``, ``affine:5,8``, ``rail:3``, ``colonnes:3,1,2``."""
    nom, _, cle = valeur.partition(":")
    try:
        nombres = tuple(int(x) for x in cle.split(","))
    except ValueError:
        nombres = ()
    valide = {
        "cesar": len(nombres) == 1,
        "vigenere": len(nombres) >= 1,
        "affine": len(nombres) == 2,
        "rail": len(nombres) == 1 and nombres[0] >= 2,
        "colonnes": len(nombres) >= 2 and sorted(nombres) == list(range(1, len(nombres) + 1)),
    }
    if not valide.get(nom, False):
        raise argparse.ArgumentTypeError(
            f"{valeur!r} : attendu cesar:2, vigenere:1,3,4, affine:5,8, rail:3 ou colonnes:3,1,2"
        )
    return nom, nombres[0] if nom in ("cesar", "rail") else nombres


def afficher(resultat) -> None:
    print(f"Texte clair ({NOMS_LANGUES[resultat.langue]}) :")
    print(f"  {resultat.clair}")
    print(f"Confiance : {resultat.confiance:.0%} ({resultat.niveau})")
    print(f"Mots reconnus : {resultat.couverture:.0%} des lettres")
    print(f"Procédés possibles ({len(resultat.explications)}) :")
    for explication in resultat.explications[:8]:
        print(f"  - {formater_explication(explication)}")
    if len(resultat.explications) > 8:
        print(f"  … et {len(resultat.explications) - 8} autres")
    if not resultat.ordre_prouvable:
        print("L'ordre des procédés ne peut pas être prouvé à partir de ce texte.")
    for remarque in resultat.remarques:
        print(f"Remarque : {remarque}")
    if resultat.niveau != "fiable" and resultat.alternatives:
        print("Autres candidats :")
        for autre in resultat.alternatives[:3]:
            print(f"  {autre.probabilite:6.1%}  [{autre.langue}]  {autre.clair[:100]}")
    print(
        f"{resultat.nb_hypotheses} hypothèses testées en {resultat.duree_s:.2f} s "
        f"(règles {resultat.version_regles})"
    )


def main(argv: list[str] | None = None) -> int:
    for flux in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8")

    analyseur = argparse.ArgumentParser(prog="doublechiffre", description="Double Chiffre (P1)")
    commandes = analyseur.add_subparsers(dest="commande")

    page = commandes.add_parser("page", help="ouvrir la page locale (par défaut)")
    page.add_argument("--port", type=int, default=8765)
    page.add_argument("--sans-navigateur", action="store_true")

    ana = commandes.add_parser("analyser", help="retrouver le texte clair")
    ana.add_argument("texte", nargs="?", help="texte chiffré (sinon lu sur l'entrée standard)")
    ana.add_argument("--fichier", type=Path, help="lire le texte chiffré dans un fichier UTF-8")
    ana.add_argument("--trace", type=Path, help="enregistrer le résultat complet en JSON")

    chi = commandes.add_parser("chiffrer", help="fabriquer un message d'essai")
    chi.add_argument("texte")
    chi.add_argument(
        "-p", "--procede", type=lire_procede, action="append", required=True, dest="etapes"
    )

    arguments = analyseur.parse_args(argv)

    if arguments.commande == "chiffrer":
        print(chiffrer_texte(arguments.texte, arguments.etapes))
        return 0
    if arguments.commande == "analyser":
        try:
            if arguments.fichier:
                texte = arguments.fichier.read_text(encoding="utf-8-sig")
            else:
                texte = arguments.texte if arguments.texte is not None else sys.stdin.read()
            resultat = analyser(texte.strip())
        except (OSError, ValueError) as erreur:
            print(f"Erreur : {erreur}", file=sys.stderr)
            return 2
        afficher(resultat)
        if arguments.trace:
            arguments.trace.write_text(
                json.dumps(resultat.en_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        return 0

    from .serveur import servir

    servir(
        getattr(arguments, "port", 8765),
        ouvrir=not getattr(arguments, "sans_navigateur", False),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
