"""Les exemples publiés sur Studrz, la normalisation et les cinq procédés."""

import numpy as np
import pytest

from doublechiffre import procedes
from doublechiffre.moteur import enumerer
from doublechiffre.procedes import chiffrer_texte
from doublechiffre.regles import REGLES
from doublechiffre.texte import lire_message, normaliser

EXEMPLES = [
    ("ABC", [("cesar", 2), ("vigenere", (1,))], "DEF"),
    ("ABC", [("vigenere", (1,)), ("cesar", 2)], "DEF"),
    ("AB CD!", [("vigenere", (1, 2, 3))], "BD FE!"),
    ("AFFINE CIPHER", [("affine", (5, 8))], "IHHWVC SWFRCP"),
    ("ABCDEFGHIJ", [("rail", 3)], "AEIBDFHJCG"),
    ("ABCDEFGHIJ", [("colonnes", (3, 1, 2))], "CFIADGJBEH"),
    ("أ ب ت، ى", [("cesar", 2)], "آ ث ج، ب"),
]


@pytest.mark.parametrize(("clair", "etapes", "chiffre"), EXEMPLES)
def test_exemples_publies(clair, etapes, chiffre):
    assert chiffrer_texte(clair, etapes) == chiffre


def test_alphabet_arabe_dans_l_ordre_publie():
    attendu = [
        0x0627, 0x0628, 0x062A, 0x062B, 0x062C, 0x062D, 0x062E, 0x062F, 0x0630, 0x0631,
        0x0632, 0x0633, 0x0634, 0x0635, 0x0636, 0x0637, 0x0638, 0x0639, 0x063A, 0x0641,
        0x0642, 0x0643, 0x0644, 0x0645, 0x0646, 0x0647, 0x0648, 0x064A, 0x0621, 0x0623,
        0x0625, 0x0622, 0x0624, 0x0626, 0x0629, 0x0649,
    ]  # fmt: skip
    assert [ord(c) for c in REGLES.alphabet_arabe] == attendu
    assert len(REGLES.alphabet_latin) == 26


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("L'été à l'école", "L'ETE A L'ECOLE"),
        ("œuvre, Æther ! 42", "OEUVRE, AETHER ! 42"),
        ("e\u0301cole", "ECOLE"),  # accent saisi séparément (NFD)
        ("مَرْحَبًا", "مرحبا"),  # voyelles brèves retirées
        ("مـــرحبا", "مرحبا"),  # tatweel retiré
        ("أإآؤئةىء", "أإآؤئةىء"),  # hamza, ta marbuta et alif maqsura conservés
        ("\u200fABC\u202c", "ABC"),  # marques invisibles d'un copier-coller
        ("\ufefb", "لا"),  # ligature lam-alef
        ("\ufd3eA\ufd3f", "\ufd3eA\ufd3f"),  # ornements : laissés tels quels
        ("a\ud800b", "AB"),  # demi-caractère isolé : impossible à encoder, retiré
    ],
)
def test_normalisation(brut, attendu):
    assert normaliser(brut) == attendu


def test_les_non_lettres_ne_font_pas_avancer_la_cle():
    assert chiffrer_texte("A, A 1 A!", [("vigenere", (1, 2, 3))]) == "B, C 1 D!"


@pytest.mark.parametrize("m", [26, 36])
@pytest.mark.parametrize("nom", REGLES.procedes)
def test_dechiffrer_annule_chiffrer_pour_toutes_les_cles(nom, m):
    rng = np.random.default_rng(0)
    for longueur in (1, 2, 7, 23):
        clair = rng.integers(0, m, longueur).astype(np.uint8)
        liste = procedes.cles(nom, m)
        chiffres = np.stack([procedes.chiffrer(nom, cle, clair, m) for cle in liste])
        retrouves = procedes.dechiffrer_toutes(nom, liste, chiffres, m)
        for k, cle in enumerate(liste):
            assert np.array_equal(retrouves[k, k], clair), (nom, cle, longueur)
            assert np.array_equal(procedes.dechiffrer(nom, cle, chiffres[k], m), clair)


def test_nombre_de_cles_publiees():
    assert [len(procedes.cles(n, 26)) for n in REGLES.procedes] == [25, 36, 78, 4, 28]
    assert [len(procedes.cles(n, 36)) for n in REGLES.procedes] == [35, 36, 108, 4, 28]


@pytest.mark.parametrize(("texte", "total"), [("ABCDEFGHIJK", 20436), ("ابتثجحخدذرز", 29536)])
def test_toutes_les_hypotheses_sont_essayees_et_expliquees(texte, total):
    message = lire_message(texte)
    hypotheses = enumerer(message.lettres, message.m)
    assert len(hypotheses) == total
    rng = np.random.default_rng(1)
    for ligne in rng.integers(0, total, 200):
        # Rechiffrer le clair avec les clés annoncées doit redonner le message.
        lettres = hypotheses.clairs[ligne]
        for nom, cle in hypotheses.explication(int(ligne)):
            lettres = procedes.chiffrer(nom, cle, lettres, message.m)
        assert np.array_equal(lettres, message.lettres)
