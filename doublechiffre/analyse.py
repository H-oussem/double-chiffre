"""De l'entrée collée au résultat affiché : recherche, classement et confiance.

1. normaliser le message et repérer son alphabet ;
2. essayer toutes les paires de procédés (:mod:`.moteur`) ;
3. trier les textes clairs sur leurs premières lettres, puis noter en entier les meilleurs
   avec les 4-grammes de chaque langue possible ;
4. départager les meilleurs avec le dictionnaire ;
5. calculer la confiance et lister toutes les clés qui donnent le même texte.
"""

from __future__ import annotations

import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from functools import cache

import numpy as np

from .langues import DOSSIER_MODELES, Modele, charger
from .moteur import Hypotheses, enumerer
from .procedes import chiffrer, dechiffrer
from .regles import LANGUES_PAR_ALPHABET, REGLES, Regles
from .texte import Message, lire_message

LETTRES_MAX = 5000
NB_FINALISTES = 300
LETTRES_NOTEES = 600
"""Nombre de lettres lues pour noter un candidat (le texte est toujours déchiffré en entier)."""
LETTRES_TRI = 32
"""Premier tri : nombre de lettres lues sur *tous* les candidats."""
NB_RETENUS = 5000
"""Premier tri : nombre de candidats par langue notés ensuite en entier."""
TAILLE_PAQUET = 65_536
"""Premier tri : nombre de candidats confiés à un fil d'exécution à la fois."""
EXPLICATIONS_DETAILLEES = 8
"""Nombre de couples de clés dont on calcule le texte intermédiaire pour l'affichage."""
SEUIL_FIABLE = 0.90
SEUIL_A_VERIFIER = 0.50

LETTRES_UNICITE = 6
"""En dessous, le résultat reste « incertain ».

Distance d'unicité (Shannon) : environ 20 000 clés valent 14 bits, et une lettre de texte
apporte environ 3 bits de redondance. Avec moins de 5 lettres environ, plusieurs clés donnent
forcément d'autres mots plausibles, quel que soit le score."""
PLAFOND_TEXTE_COURT = 0.45


@dataclass(frozen=True)
class Calibration:
    """Réglages appris sur le lot de calibration (``outils/calibrer.py``)."""

    temperature: float = 1.0
    """Plus elle est grande, plus les probabilités sont prudentes."""
    poids_mots: float = 0.5
    """Part du score « mots » face au score « 4-grammes » dans le classement final."""
    couverture_basse: float = 0.35
    """Sous cette part de lettres dans des mots connus, la confiance tombe à 0."""
    couverture_haute: float = 0.75
    """Au-dessus, le dictionnaire ne réduit plus la confiance."""


@cache
def charger_calibration() -> Calibration:
    chemin = DOSSIER_MODELES / "calibration.json"
    if not chemin.exists():
        return Calibration()
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    return Calibration(**{k: donnees[k] for k in Calibration.__dataclass_fields__})


@dataclass
class Candidat:
    clair: str
    langue: str
    probabilite: float
    couverture: float


@dataclass
class Resultat:
    """Tout ce que l'outil affiche (et enregistre dans la trace)."""

    chiffre: str
    alphabet: str
    clair: str
    langue: str
    confiance: float
    niveau: str
    """``"fiable"``, ``"à vérifier"`` ou ``"incertain"``."""
    probabilite: float
    """Poids de ce texte parmi les meilleurs candidats (0 à 1)."""
    couverture: float
    """Part des lettres appartenant à des mots connus."""
    explications: list[list[dict]] = field(default_factory=list)
    """Toutes les paires (procédé, clé), dans l'ordre du chiffrement, qui donnent ce texte."""
    ordre_prouvable: bool = False
    intermediaires: list[str] = field(default_factory=list)
    """Pour les premières explications : le texte une fois le second procédé retiré."""
    rechiffrement_identique: bool = False
    """Rechiffrer le clair avec la première explication redonne-t-il le message collé ?"""
    remarques: list[str] = field(default_factory=list)
    alternatives: list[Candidat] = field(default_factory=list)
    nb_lettres: int = 0
    nb_hypotheses: int = 0
    duree_s: float = 0.0
    version_regles: str = REGLES.version

    def en_dict(self) -> dict:
        return asdict(self)


def niveau_de(confiance: float) -> str:
    if confiance >= SEUIL_FIABLE:
        return "fiable"
    if confiance >= SEUIL_A_VERIFIER:
        return "à vérifier"
    return "incertain"


def noter(
    clairs: np.ndarray, message: Message, modele: Modele, nb_lettres: int = LETTRES_NOTEES
) -> np.ndarray:
    """Score 4-grammes de chaque ligne de ``clairs``, espaces du message à leur place.

    Seules les ``nb_lettres`` premières lettres sont notées : :data:`LETTRES_NOTEES` suffisent
    largement pour reconnaître le bon texte, et un très long message reste rapide.
    """
    gabarit, cases = message.gabarit()
    if len(cases) > nb_lettres:
        cases = cases[:nb_lettres]
        # On garde le séparateur qui suit s'il y en a un, pas une case de lettre vide.
        fin = cases[-1] + 1
        gabarit = gabarit[: fin + int(gabarit[fin] == message.m)]
    suites = np.tile(gabarit, (len(clairs), 1))
    suites[:, cases] = clairs[:, : len(cases)]
    return modele.scores(suites)


def trier(clairs: np.ndarray, message: Message, modeles: dict[str, Modele]) -> np.ndarray:
    """Premier tri : les lignes à noter en entier.

    La plupart des mauvaises clés donnent du charabia dès les premières lettres. On note donc
    :data:`LETTRES_TRI` lettres de tous les candidats, et on garde les :data:`NB_RETENUS`
    meilleurs de chaque langue. Le temps de calcul dépend alors peu de la longueur du message.
    """
    if len(clairs) <= NB_RETENUS or len(message.lettres) <= LETTRES_TRI:
        return np.arange(len(clairs))
    paquets = [clairs[i : i + TAILLE_PAQUET] for i in range(0, len(clairs), TAILLE_PAQUET)]
    gardees = []
    # NumPy relâche le verrou de Python pendant le calcul : plusieurs fils avancent ensemble.
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as fils:
        for modele in modeles.values():
            notes = fils.map(lambda p, md=modele: noter(p, message, md, LETTRES_TRI), paquets)
            scores = np.concatenate(list(notes))
            gardees.append(np.argpartition(-scores, NB_RETENUS)[:NB_RETENUS])
    return np.unique(np.concatenate(gardees))


def finalistes(
    clairs: np.ndarray, scores: dict[str, np.ndarray], nombre: int = NB_FINALISTES
) -> list[tuple[int, str]]:
    """Les meilleures paires (ligne, langue), sans répéter un même texte clair."""
    langues = list(scores)
    tous = np.concatenate([scores[lg] for lg in langues])
    total = len(clairs)
    vus: set[tuple[bytes, str]] = set()
    choisis: list[tuple[int, str]] = []
    for position in np.argsort(-tous, kind="stable"):
        ligne, langue = int(position % total), langues[int(position // total)]
        cle = (clairs[ligne].tobytes(), langue)
        if cle in vus:
            continue
        vus.add(cle)
        choisis.append((ligne, langue))
        if len(choisis) == nombre:
            break
    return choisis


@dataclass
class Classement:
    """Résultat intermédiaire : les finalistes avec leurs deux scores."""

    message: Message
    hypotheses: Hypotheses
    finalistes: list[tuple[int, str]]
    score_caracteres: np.ndarray
    score_mots: np.ndarray
    couvertures: np.ndarray
    textes: list[str]

    def probabilites(self, calibration: Calibration) -> np.ndarray:
        """Softmax des scores combinés : quelle part revient à chaque finaliste."""
        w = calibration.poids_mots
        score = (1 - w) * self.score_caracteres + w * self.score_mots
        logits = score * math.log(10) / calibration.temperature
        poids = np.exp(logits - logits.max())
        return poids / poids.sum()


def classer(brut: str, regles: Regles = REGLES, alphabet: str | None = None) -> Classement:
    """Étapes 1 à 4 : tout essayer et noter les meilleurs candidats."""
    message = lire_message(brut, regles, alphabet)
    n = len(message.lettres)
    if n == 0:
        raise ValueError("aucune lettre latine ou arabe dans le texte collé")
    if n > LETTRES_MAX:
        raise ValueError(f"message trop long : {n} lettres (maximum {LETTRES_MAX})")

    hypotheses = enumerer(message.lettres, message.m, regles)
    modeles = {lg: charger(lg, message.symboles) for lg in LANGUES_PAR_ALPHABET[message.alphabet]}
    lignes = trier(hypotheses.clairs, message, modeles)
    clairs = hypotheses.clairs[lignes]
    scores = {lg: noter(clairs, message, modele) for lg, modele in modeles.items()}
    retenus = finalistes(clairs, scores)
    choisis = [(int(lignes[i]), lg) for i, lg in retenus]

    textes = [message.reconstruire(hypotheses.clairs[ligne]) for ligne, _ in choisis]
    coupe = message.positions[min(n, LETTRES_NOTEES) - 1] + 1
    mots = [modeles[lg].analyse_mots(t[:coupe]) for t, (_, lg) in zip(textes, choisis, strict=True)]
    return Classement(
        message=message,
        hypotheses=hypotheses,
        finalistes=choisis,
        score_caracteres=np.array([scores[lg][i] for i, lg in retenus]),
        score_mots=np.array([s for s, _ in mots]),
        couvertures=np.array([c for _, c in mots]),
        textes=textes,
    )


def confiance_de(
    probabilite: float, couverture: float, nb_lettres: int, calibration: Calibration
) -> float:
    """Confiance affichée = probabilité relative × vraisemblance absolue du texte.

    * La probabilité compare les candidats entre eux ; si aucun n'est du vrai texte (autre
      procédé, autre langue), l'un d'eux gagne quand même.
    * La part de mots connus corrige cela.
    * Un message plus court que la distance d'unicité ne peut pas être sûr.
    """
    ecart = calibration.couverture_haute - calibration.couverture_basse
    mots = min(1.0, max(0.0, (couverture - calibration.couverture_basse) / ecart))
    confiance = probabilite * mots
    if nb_lettres < LETTRES_UNICITE:
        confiance = min(confiance, PLAFOND_TEXTE_COURT)
    return confiance


def regrouper(textes: list[str], probabilites: np.ndarray) -> list[tuple[float, int]]:
    """Additionne les probabilités d'un même texte (noté dans deux langues).

    Returns:
        ``(probabilité totale, indice du meilleur finaliste)``, du plus probable au moins.
    """
    groupes: dict[str, list[int]] = {}
    for i, texte in enumerate(textes):
        groupes.setdefault(texte, []).append(i)
    return sorted(
        (
            (float(probabilites[g].sum()), max(g, key=lambda i: probabilites[i]))
            for g in groupes.values()
        ),
        key=lambda paire: -paire[0],
    )


def _explications(hypotheses: Hypotheses, ligne: int) -> list[list[tuple[str, object]]]:
    identiques = np.flatnonzero((hypotheses.clairs == hypotheses.clairs[ligne]).all(axis=1))
    return [hypotheses.explication(int(i)) for i in identiques]


def _rechiffre(clair: np.ndarray, explication: list, message: Message) -> bool:
    """Vérification indépendante du classement : on refait le chiffrement."""
    lettres = clair
    for nom, cle in explication:
        lettres = chiffrer(nom, cle, lettres, message.m)
    return bool(np.array_equal(lettres, message.lettres))


def _remarques(message: Message, clair: np.ndarray, explications: list) -> list[str]:
    """Explique les combinaisons qui se réduisent à un seul procédé."""
    remarques: list[str] = []
    if len(message.lettres) < LETTRES_UNICITE:
        remarques.append(
            f"Moins de {LETTRES_UNICITE} lettres : d'autres clés donnent d'autres mots "
            "plausibles, aucun résultat ne peut être sûr."
        )
    familles = {frozenset(nom for nom, _ in e) for e in explications}
    m = message.m
    if frozenset({"cesar", "vigenere"}) in familles:
        decalages = ((message.lettres.astype(int) - clair.astype(int)) % m).tolist()
        periode = next(
            p
            for p in range(1, len(decalages) + 1)
            if all(d == decalages[i % p] for i, d in enumerate(decalages))
        )
        remarques.append(
            "César puis Vigenère (ou l'inverse) équivaut à un seul Vigenère de décalages "
            f"{decalages[:periode]} : le texte clair ne permet pas de retrouver l'ordre."
        )
    if frozenset({"cesar", "affine"}) in familles:
        remarques.append(
            "César combiné à un affine donne encore un affine : plusieurs couples de clés "
            "produisent exactement le même chiffré."
        )
    transpositions = {"rail", "colonnes"}
    if any(f & transpositions and f & {"cesar", "affine"} for f in familles):
        remarques.append(
            "César et affine ne dépendent pas de la position : ils commutent avec une "
            "transposition, donc l'ordre ne change pas le résultat."
        )
    return remarques


def analyser(
    brut: str, regles: Regles = REGLES, calibration: Calibration | None = None
) -> Resultat:
    """Analyse complète d'un message chiffré collé par l'utilisateur."""
    depart = time.perf_counter()
    calibration = calibration or charger_calibration()
    classement = classer(brut, regles)
    message, hypotheses = classement.message, classement.hypotheses
    probabilites = classement.probabilites(calibration)

    rangs = regrouper(classement.textes, probabilites)

    def candidat(rang: tuple[float, int]) -> Candidat:
        probabilite, i = rang
        return Candidat(
            clair=classement.textes[i],
            langue=classement.finalistes[i][1],
            probabilite=min(1.0, probabilite),
            couverture=float(classement.couvertures[i]),
        )

    premier = candidat(rangs[0])
    ligne = classement.finalistes[rangs[0][1]][0]
    explications = _explications(hypotheses, ligne)
    confiance = confiance_de(
        premier.probabilite, premier.couverture, len(message.lettres), calibration
    )
    ordres = {tuple(nom for nom, _ in e) for e in explications}

    resultat = Resultat(
        chiffre=message.texte,
        alphabet=message.alphabet,
        clair=premier.clair,
        langue=premier.langue,
        confiance=confiance,
        niveau=niveau_de(confiance),
        probabilite=premier.probabilite,
        couverture=premier.couverture,
        explications=[
            [{"procede": nom, "cle": _cle_json(cle)} for nom, cle in e] for e in explications
        ],
        ordre_prouvable=len(ordres) == 1,
        intermediaires=[
            message.reconstruire(dechiffrer(*e[1], message.lettres, message.m))
            for e in explications[:EXPLICATIONS_DETAILLEES]
        ],
        rechiffrement_identique=_rechiffre(
            hypotheses.clairs[ligne], explications[0], message
        ),
        remarques=_remarques(message, hypotheses.clairs[ligne], explications),
        alternatives=[candidat(r) for r in rangs[1:5]],
        nb_lettres=len(message.lettres),
        nb_hypotheses=len(hypotheses),
        version_regles=regles.version,
    )
    resultat.duree_s = time.perf_counter() - depart
    return resultat


def _cle_json(cle):
    return list(cle) if isinstance(cle, tuple) else cle
