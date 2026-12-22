"""Bout en bout : vrais tours Studrz, cas du sujet, page locale et ligne de commande."""

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from doublechiffre.__main__ import main
from doublechiffre.analyse import analyser
from doublechiffre.procedes import chiffrer_texte
from doublechiffre.serveur import creer_serveur

TOURS = json.loads((Path(__file__).parent / "tours_studrz.json").read_text(encoding="utf-8"))
CLAIR_AR = "ذهبنا إلى المكتبة في الصباح وقرأنا كتابا عن تاريخ المدينة القديمة."


@pytest.mark.parametrize("tour", TOURS, ids=[t["round"] for t in TOURS])
def test_tours_reels(tour):
    resultat = analyser(tour["chiffre"])
    assert resultat.clair == tour["clair"]
    assert resultat.langue == tour["langue"]
    assert resultat.niveau == "fiable"
    assert resultat.duree_s < 15


@pytest.mark.parametrize(
    "etapes",
    [
        [("cesar", 17), ("colonnes", (4, 2, 1, 3))],
        [("vigenere", (4, 1, 3)), ("rail", 4)],
        [("affine", (7, 30)), ("vigenere", (2, 3))],
    ],
)
def test_message_arabe(etapes):
    resultat = analyser(chiffrer_texte(CLAIR_AR, etapes))
    assert (resultat.clair, resultat.langue) == (CLAIR_AR, "ar")


def test_exercice_du_sujet_abc():
    """ABC, César +2 puis Vigenère B : trois lettres ne suffisent pas pour conclure."""
    resultat = analyser("DEF")
    assert resultat.niveau == "incertain"
    assert resultat.alternatives


def test_cesar_et_vigenere_ordre_non_prouvable():
    clair = "THE TEACHER ASKED US TO READ THE WHOLE CHAPTER BEFORE THE NEXT LESSON."
    resultat = analyser(chiffrer_texte(clair, [("cesar", 2), ("vigenere", (1, 4))]))
    assert resultat.clair == clair
    assert not resultat.ordre_prouvable
    ordres = {tuple(e["procede"] for e in ex) for ex in resultat.explications}
    assert ordres == {("cesar", "vigenere"), ("vigenere", "cesar")}
    assert any("[3, 6]" in remarque for remarque in resultat.remarques)


def test_long_message_note_sur_le_debut_dechiffre_en_entier():
    """Au-delà de 600 lettres seul le début est noté, mais tout le texte est rendu."""
    clair = " ".join([TOURS[0]["clair"]] * 6)
    resultat = analyser(chiffrer_texte(clair, [("affine", (7, 3)), ("colonnes", (2, 4, 1, 3))]))
    assert resultat.nb_lettres > 600
    assert resultat.clair == clair


def test_message_hors_regles_jamais_fiable():
    clair = "THE TEACHER ASKED US TO READ THE WHOLE CHAPTER BEFORE THE NEXT LESSON."
    table = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "QWERTYUIOPASDFGHJKLZXCVBNM")
    assert analyser(clair.translate(table)).niveau != "fiable"


@pytest.mark.parametrize("texte", ["", "  ", "123 !?"])
def test_sans_lettre(texte):
    with pytest.raises(ValueError, match="aucune lettre"):
        analyser(texte)


def test_message_trop_long():
    with pytest.raises(ValueError, match="trop long"):
        analyser("A" * 5001)


def test_ligne_de_commande(capsys, tmp_path):
    assert main(["chiffrer", "-p", "cesar:2", "-p", "vigenere:1", "ABC"]) == 0
    assert capsys.readouterr().out.strip() == "DEF"
    trace = tmp_path / "trace.json"
    assert main(["analyser", TOURS[0]["chiffre"], "--trace", str(trace)]) == 0
    assert TOURS[0]["clair"] in capsys.readouterr().out
    assert json.loads(trace.read_text(encoding="utf-8"))["clair"] == TOURS[0]["clair"]
    assert main(["analyser", "123"]) == 2


@pytest.fixture(scope="module")
def serveur():
    instance = creer_serveur(0)
    fil = threading.Thread(target=instance.serve_forever, daemon=True)
    fil.start()
    yield f"http://127.0.0.1:{instance.server_address[1]}"
    instance.shutdown()
    instance.server_close()


def _poster(url, corps, entetes):
    requete = urllib.request.Request(url, data=corps, headers=entetes, method="POST")
    try:
        with urllib.request.urlopen(requete, timeout=30) as reponse:
            return reponse.status, json.loads(reponse.read())
    except urllib.error.HTTPError as erreur:
        return erreur.code, json.loads(erreur.read())


def test_page_et_api(serveur):
    with urllib.request.urlopen(serveur + "/", timeout=30) as reponse:
        assert "Double Chiffre" in reponse.read().decode("utf-8")
    corps = json.dumps({"texte": TOURS[1]["chiffre"]}).encode()
    entetes = {"Content-Type": "application/json", "Origin": serveur}
    code, donnees = _poster(serveur + "/api/analyser", corps, entetes)
    assert (code, donnees["clair"]) == (200, TOURS[1]["clair"])


@pytest.mark.parametrize(
    ("entetes", "corps", "code"),
    [
        ({"Content-Type": "application/json", "Origin": "http://exemple.invalid"}, b"{}", 403),
        ({"Content-Type": "application/json", "Host": "exemple.invalid"}, b"{}", 403),
        ({"Content-Type": "text/plain"}, b"{}", 415),
        ({"Content-Type": "application/json"}, b"{}", 400),
        ({"Content-Type": "application/json"}, b'{"texte": 3}', 400),
    ],
)
def test_api_refuse(serveur, entetes, corps, code):
    assert _poster(serveur + "/api/analyser", corps, entetes)[0] == code
