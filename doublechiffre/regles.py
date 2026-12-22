"""Les règles publiées sur Studrz, rassemblées à un seul endroit.

Si le professeur change les règles (annoncé pour le 24 décembre 2026), ce fichier est le
premier à modifier, puis il faut relancer les tests et les exemples publiés.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Regles:
    """Alphabets, procédés et plages de clés d'une version des règles."""

    version: str
    alphabet_latin: str
    alphabet_arabe: str
    procedes: tuple[str, ...]
    vigenere_decalages: tuple[int, ...]
    vigenere_longueurs: tuple[int, ...]
    affine_a: tuple[int, ...]
    rails: tuple[int, ...]
    largeurs_colonnes: tuple[int, ...]

    def alphabet(self, nom: str) -> str:
        """``nom`` vaut ``"latin"`` (français et anglais) ou ``"arabe"``."""
        return {"latin": self.alphabet_latin, "arabe": self.alphabet_arabe}[nom]


REGLES = Regles(
    version="2026.1",
    alphabet_latin="ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    # 36 lettres, dans l'ordre publié : l'index d'une lettre est sa position ici.
    alphabet_arabe="ابتثجحخدذرزسشصضطظعغفقكلمنهويءأإآؤئةى",
    procedes=("cesar", "vigenere", "affine", "rail", "colonnes"),
    vigenere_decalages=(1, 2, 3, 4),
    vigenere_longueurs=(2, 3),
    affine_a=(5, 7, 11),
    rails=(2, 3, 4, 5),
    largeurs_colonnes=(3, 4),
)

LANGUES_PAR_ALPHABET = {"latin": ("fr", "en"), "arabe": ("ar",)}
NOMS_LANGUES = {"fr": "français", "en": "anglais", "ar": "arabe"}
NOMS_PROCEDES = {
    "cesar": "César",
    "vigenere": "Vigenère",
    "affine": "Affine",
    "rail": "Rail Fence",
    "colonnes": "Transposition par colonnes",
}
