"""Construit les modèles de langue à partir de Wikipédia et Tatoeba.

Utilisation (depuis la racine du dépôt) ::

    python -m outils.construire_modeles                  # télécharge puis construit
    python -m outils.construire_modeles --sources DOSSIER # réutilise des fichiers déjà là

Sources :

* extraits (les 60 premiers Mo) des dumps ``arwiki``, ``frwiki`` et ``enwiki`` de
  https://dumps.wikimedia.org — texte sous licence CC BY-SA 4.0 ;
* phrases de https://tatoeba.org — licence CC BY 2.0 FR.

Chaque article (ou phrase Tatoeba) va entièrement dans un seul lot : apprentissage,
calibration ou test. Les modèles ne voient donc jamais les phrases de test.
"""

from __future__ import annotations

import argparse
import bz2
import html
import random
import re
import sys
import urllib.request
import zlib
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from doublechiffre.langues import DOSSIER_MODELES, decouper  # noqa: E402
from doublechiffre.regles import REGLES  # noqa: E402
from doublechiffre.texte import normaliser  # noqa: E402

DOSSIER_DONNEES = Path(__file__).resolve().parent / "donnees"
TAILLE_EXTRAIT = 60 * 1024 * 1024
LANGUES = {
    "fr": {"wiki": "frwiki", "tatoeba": "fra", "alphabet": "latin", "mots_max": 80_000},
    "en": {"wiki": "enwiki", "tatoeba": "eng", "alphabet": "latin", "mots_max": 80_000},
    "ar": {"wiki": "arwiki", "tatoeba": "ara", "alphabet": "arabe", "mots_max": 160_000},
}
LETTRES_WIKI_MAX = 30_000_000
PHRASES_TATOEBA_MAX = 400_000
PHRASES_PAR_LOT = 1500


def nom_wiki(langue: str) -> str:
    return f"{LANGUES[langue]['wiki'][:2]}wiki-part.xml.bz2"


def telecharger(dossier: Path, langue: str) -> None:
    """Télécharge les fichiers manquants (début du dump Wikipédia + phrases Tatoeba)."""
    dossier.mkdir(parents=True, exist_ok=True)
    wiki = LANGUES[langue]["wiki"]
    code = LANGUES[langue]["tatoeba"]
    fichiers = {
        nom_wiki(langue): (
            f"https://dumps.wikimedia.org/{wiki}/latest/"
            f"{wiki}-latest-pages-articles-multistream.xml.bz2",
            {"Range": f"bytes=0-{TAILLE_EXTRAIT - 1}"},
        ),
        f"tatoeba_{code}.tsv.bz2": (
            f"https://downloads.tatoeba.org/exports/per_language/{code}/{code}_sentences.tsv.bz2",
            {},
        ),
    }
    for nom, (adresse, entetes) in fichiers.items():
        cible = dossier / nom
        if cible.exists() and cible.stat().st_size > 0:
            continue
        print(f"téléchargement de {adresse}")
        requete = urllib.request.Request(
            adresse, headers={"User-Agent": "double-chiffre-student/1.0", **entetes}
        )
        with urllib.request.urlopen(requete, timeout=120) as reponse:
            contenu = reponse.read()
        cible.write_bytes(contenu)


def pages_wikipedia(chemin: Path):
    """Parcourt les articles d'un extrait de dump « multistream » (bz2 concaténés)."""
    donnees = chemin.read_bytes()
    reste = ""
    while donnees:
        decompresseur = bz2.BZ2Decompressor()
        try:
            bloc = decompresseur.decompress(donnees)
        except OSError:
            break
        donnees = decompresseur.unused_data
        reste += bloc.decode("utf-8", errors="ignore")
        *pages, reste = reste.split("</page>")
        for page in pages:
            if "<ns>0</ns>" not in page or "<redirect " in page:
                continue
            titre = re.search(r"<title>(.*?)</title>", page)
            texte = re.search(r"<text[^>]*>(.*?)</text>", page, flags=re.S)
            if titre and texte:
                yield titre.group(1), html.unescape(texte.group(1))


def _lien(correspondance: re.Match) -> str:
    morceaux = correspondance.group(1).split("|")
    return " " if ":" in morceaux[0] else morceaux[-1]


def nettoyer_wiki(source: str) -> list[str]:
    """Retire la syntaxe wiki et renvoie les phrases de prose."""
    t = re.sub(r"<!--.*?-->", " ", source, flags=re.S)
    t = re.sub(r"<ref[^>]*/>", " ", t)
    t = re.sub(r"<ref[^>]*>.*?</ref>", " ", t, flags=re.S)
    t = re.sub(r"<(math|gallery|code|source|syntaxhighlight)[^>]*>.*?</\1>", " ", t, flags=re.S)
    for motif in (r"\{\{[^{}]*\}\}", r"\{\|(?:(?!\{\|).)*?\|\}"):
        for _ in range(8):
            t, n = re.subn(motif, " ", t, flags=re.S)
            if not n:
                break
    for _ in range(4):
        t, n = re.subn(r"\[\[([^\[\]]*)\]\]", _lien, t)
        if not n:
            break
    t = re.sub(r"\[https?://[^\s\]]*\s*([^\]]*)\]", r"\1", t)
    t = re.sub(r"<[^>]*>", " ", t)
    t = html.unescape(t).replace("'''", "").replace("''", "").replace("\xa0", " ")
    phrases: list[str] = []
    for ligne in t.split("\n"):
        ligne = ligne.strip()
        if len(ligne) < 60 or ligne[0] in "|{}!*#:;=<_[" or "|" in ligne:
            continue
        for phrase in re.split(r"(?<=[.!?؟])\s+", ligne):
            phrase = re.sub(r"\(\s*[,;:]?\s*\)", "", phrase)
            phrase = re.sub(r"\s+", " ", phrase).strip()
            if 20 <= len(phrase) <= 300:
                phrases.append(phrase)
    return phrases


def lot_de(cle: str) -> str:
    """Affecte un document à un lot, de façon stable d'une exécution à l'autre."""
    reste = zlib.crc32(cle.encode("utf-8")) % 20
    return "test" if reste == 0 else "calibration" if reste == 1 else "apprentissage"


def phrases_sources(dossier: Path, langue: str):
    """Produit des triplets ``(source, lot, phrase normalisée)``."""
    reglage = LANGUES[langue]
    alphabet = REGLES.alphabet(reglage["alphabet"])
    autre = REGLES.alphabet("latin" if reglage["alphabet"] == "arabe" else "arabe")
    interdits = set(autre)

    def retenir(phrase: str) -> str | None:
        normale = normaliser(phrase)
        lettres = sum(c in alphabet for c in normale)
        visibles = sum(not c.isspace() for c in normale)
        if lettres < 15 or lettres < 0.75 * visibles or interdits.intersection(normale):
            return None
        return normale

    total = 0
    for titre, source in pages_wikipedia(dossier / nom_wiki(langue)):
        lot = lot_de(f"wiki:{titre}")
        for phrase in nettoyer_wiki(source):
            normale = retenir(phrase)
            if normale:
                total += len(normale)
                yield "wikipedia", lot, normale
        if total > LETTRES_WIKI_MAX:
            break

    with bz2.open(dossier / f"tatoeba_{reglage['tatoeba']}.tsv.bz2", "rt", encoding="utf-8") as f:
        lignes = f.read().splitlines()
    random.Random(1).shuffle(lignes)
    for ligne in lignes[:PHRASES_TATOEBA_MAX]:
        champs = ligne.split("\t")
        if len(champs) >= 3:
            normale = retenir(champs[2])
            if normale:
                yield "tatoeba", lot_de(f"tatoeba:{champs[0]}"), normale


def table_4grammes(phrases: list[str], alphabet: str) -> np.ndarray:
    """log10 P(d | a b c) avec lissage de Witten-Bell (repli sur les 3, 2 et 1-grammes)."""
    v = len(alphabet) + 1
    sep = v - 1
    index = {c: i for i, c in enumerate(alphabet)}
    suite: list[int] = [sep, sep, sep]
    for phrase in phrases:
        for mot in decouper(phrase, alphabet):
            suite.extend(index[c] for c in mot)
            suite.append(sep)
    s = np.array(suite, dtype=np.int64)
    codes = ((s[:-3] * v + s[1:-2]) * v + s[2:-1]) * v + s[3:]
    comptes4 = np.bincount(codes, minlength=v**4).reshape(v, v, v, v).astype(np.float64)

    comptes3 = comptes4.sum(axis=0)  # (b, c, d)
    comptes2 = comptes3.sum(axis=0)  # (c, d)
    comptes1 = comptes2.sum(axis=0)  # (d,)

    proba = (comptes1 + 1) / (comptes1.sum() + v)
    for comptes in (comptes2, comptes3, comptes4):
        total = comptes.sum(axis=-1, keepdims=True)
        types = (comptes > 0).sum(axis=-1, keepdims=True)
        inferieur = np.broadcast_to(proba, comptes.shape)
        lisse = (comptes + types * inferieur) / np.maximum(total + types, 1)
        proba = np.where(total > 0, lisse, inferieur)
    return np.log10(proba).reshape(-1).astype(np.float16)


def construire(dossier: Path, langue: str) -> None:
    reglage = LANGUES[langue]
    alphabet = REGLES.alphabet(reglage["alphabet"])
    apprentissage: list[str] = []
    reserves: dict[str, dict[str, list[str]]] = {
        lot: {"wikipedia": [], "tatoeba": []} for lot in ("calibration", "test")
    }
    for source, lot, phrase in phrases_sources(dossier, langue):
        if lot == "apprentissage":
            apprentissage.append(phrase)
        elif 25 <= len(phrase) <= 200:
            reserves[lot][source].append(phrase)

    mots = Counter(m for phrase in apprentissage for m in decouper(phrase, alphabet))
    retenus = [
        (mot, n)
        for mot, n in mots.most_common()
        if len(mot) <= 30 and n >= (20 if len(mot) <= 2 else 3)
    ][: reglage["mots_max"]]

    DOSSIER_MODELES.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        DOSSIER_MODELES / f"{langue}.npz",
        table=table_4grammes(apprentissage, alphabet),
        mots=np.frombuffer("\n".join(m for m, _ in retenus).encode("utf-8"), dtype=np.uint8),
        comptes=np.array([n for _, n in retenus], dtype=np.int64),
        total=np.array(sum(mots.values()), dtype=np.int64),
    )

    DOSSIER_DONNEES.mkdir(parents=True, exist_ok=True)
    for lot, par_source in reserves.items():
        lignes = []
        for source, phrases in par_source.items():
            uniques = sorted(set(phrases))
            random.Random(2).shuffle(uniques)
            lignes += [f"{source}\t{p}" for p in uniques[: PHRASES_PAR_LOT // 2]]
        (DOSSIER_DONNEES / f"{langue}_{lot}.tsv").write_text(
            "\n".join(lignes) + "\n", encoding="utf-8", newline="\n"
        )
    lettres = sum(len(p) for p in apprentissage)
    print(
        f"{langue}: {len(apprentissage)} phrases d'apprentissage ({lettres:,} caractères), "
        f"{len(retenus)} mots retenus"
    )


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyseur.add_argument(
        "--sources", type=Path, default=Path(__file__).resolve().parent.parent / "corpus"
    )
    analyseur.add_argument("--langues", nargs="+", default=list(LANGUES), choices=list(LANGUES))
    arguments = analyseur.parse_args()
    for langue in arguments.langues:
        telecharger(arguments.sources, langue)
        construire(arguments.sources, langue)


if __name__ == "__main__":
    main()
