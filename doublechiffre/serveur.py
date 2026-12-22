"""Page locale « coller → résultat », avec la bibliothèque standard de Python.

Le serveur n'écoute que sur la machine (127.0.0.1) et refuse les requêtes venant d'un
autre site : une page web ouverte dans le même navigateur ne peut pas l'interroger.
"""

from __future__ import annotations

import json
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .analyse import analyser

PAGE = Path(__file__).resolve().parent / "page.html"
TAILLE_MAX = 100_000
PORT = 8765


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "DoubleChiffre"

    def _hote_local(self) -> bool:
        # Protège contre une page distante qui ferait pointer son nom de domaine sur nous.
        port = self.server.server_address[1]
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _repondre(self, code: int, corps: bytes, genre: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", f"{genre}; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(corps)

    def _json(self, code: int, donnees: dict) -> None:
        corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
        self._repondre(code, corps, "application/json")

    def do_GET(self) -> None:  # noqa: N802 - nom imposé par http.server
        if not self._hote_local():
            self._json(HTTPStatus.FORBIDDEN, {"erreur": "hôte non autorisé"})
        elif self.path in ("/", "/index.html"):
            self._repondre(HTTPStatus.OK, PAGE.read_bytes(), "text/html")
        else:
            self._json(HTTPStatus.NOT_FOUND, {"erreur": "introuvable"})

    def do_POST(self) -> None:  # noqa: N802
        origine = self.headers.get("Origin")
        if not self._hote_local() or (origine and origine != f"http://{self.headers['Host']}"):
            self._json(HTTPStatus.FORBIDDEN, {"erreur": "origine non autorisée"})
            return
        if self.path != "/api/analyser":
            self._json(HTTPStatus.NOT_FOUND, {"erreur": "introuvable"})
            return
        if self.headers.get_content_type() != "application/json":
            self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"erreur": "JSON attendu"})
            return
        try:
            longueur = int(self.headers.get("Content-Length", "0"))
            if not 0 < longueur <= TAILLE_MAX:
                raise ValueError("texte vide ou trop long")
            texte = json.loads(self.rfile.read(longueur))["texte"]
            if not isinstance(texte, str):
                raise ValueError("le champ « texte » doit être une chaîne")
            resultat = analyser(texte)
        except (ValueError, KeyError, TypeError) as erreur:
            self._json(HTTPStatus.BAD_REQUEST, {"erreur": str(erreur)})
            return
        self._json(HTTPStatus.OK, resultat.en_dict())

    def log_message(self, *_args) -> None:
        """Pas de journal des requêtes dans le terminal."""


def creer_serveur(port: int = PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Gestionnaire)


def prechauffer() -> None:
    """Charge les modèles une fois, pour que la première analyse soit aussi rapide."""
    analyser("ABC DEF")
    analyser("ابت ثجح")


def servir(port: int = PORT, ouvrir: bool = True) -> None:
    prechauffer()
    try:
        serveur = creer_serveur(port)
    except OSError:
        serveur = creer_serveur(0)  # port déjà pris : on en choisit un libre
    adresse = f"http://127.0.0.1:{serveur.server_address[1]}/"
    print(f"Double Chiffre : {adresse}   (Ctrl+C pour arrêter)")
    if ouvrir:
        webbrowser.open(adresse)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        serveur.server_close()
