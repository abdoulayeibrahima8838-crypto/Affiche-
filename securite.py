# -*- coding: utf-8 -*-
"""Protections communes : débit par adresse, taille des images, navigateur de rendu isolé, en-têtes."""
import os
import re
import secrets
import signal
import threading
import time
from collections import deque

from PIL import Image

# ---------------------------------------------------------------- débit par adresse
_registre = {}
_verrou = threading.Lock()


def trop(cle, limite, fenetre, noter=True):
    """Vrai si « cle » a déjà atteint « limite » appels dans la fenêtre (secondes) ; sinon compte l'appel (si noter)."""
    maintenant = time.time()
    with _verrou:
        if len(_registre) > 5000:  # ménage : les adresses parties
            for k in [k for k, (f, d) in _registre.items() if not f or maintenant - f[-1] > d]:
                _registre.pop(k, None)
        file, _ = _registre.setdefault(cle, (deque(), fenetre))
        while file and maintenant - file[0] > fenetre:
            file.popleft()
        if len(file) >= limite:
            return True
        if noter:
            file.append(maintenant)
        return False


# ---------------------------------------------------------------- images : la taille est lue AVANT le décodage
PIXELS_MAX = int(os.environ.get("IMAGE_MAX_PIXELS", "51000000"))  # une photo de téléphone de 50 millions de points passe


def ouvrir_image(flux):
    """Comme Image.open, mais refuse une image démesurée d'après son en-tête (rien n'est encore décodé)."""
    try:
        im = Image.open(flux)
    except Image.DecompressionBombError:
        raise ValueError("Image trop grande.") from None
    if im.width * im.height > PIXELS_MAX and im.format in ("JPEG", "MPO"):
        # très grande photo de téléphone (108 ou 200 millions de points) : le JPEG se lit directement en réduit
        im.draft(None, (max(1, im.width // 4), max(1, im.height // 4)))
    if im.width * im.height > PIXELS_MAX:
        raise ValueError("Image trop grande.")
    return im


# ---------------------------------------------------------------- navigateur de rendu
RENDU_MAX_S = float(os.environ.get("RENDU_MAX_S", "120"))
# Aucune sortie possible, même si du code s'exécutait : tout passe par un mandataire inexistant (adresses internes comprises)
ARGS_NAVIGATEUR = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--no-zygote",
                   "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
                   "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]


def _filtrer(route):
    if route.request.url.startswith(("data:", "about:")):
        route.continue_()
    else:
        route.abort()


def nouvelle_page(nav, largeur, hauteur, echelle):
    """Page de rendu dans son propre contexte : réseau coupé pour la page ET pour toute fenêtre qu'elle ouvrirait.
    À refermer avec page.context.close()."""
    ctx = nav.new_context(viewport={"width": largeur, "height": hauteur}, device_scale_factor=echelle,
                          offline=True, service_workers="block", accept_downloads=False)
    ctx.route("**/*", _filtrer)
    page = ctx.new_page()
    ctx.on("page", lambda autre: autre.close() if autre != page else None)
    return page


class ChienDeGarde:
    """Tue le navigateur de rendu si une page le bloque : la file repart avec un navigateur neuf."""

    def __init__(self):
        self.marque = "--affiche-rendu=" + secrets.token_hex(8)

    def tuer(self):
        for pid in filter(str.isdigit, os.listdir("/proc")) if os.path.isdir("/proc") else ():
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    if self.marque.encode() in f.read():
                        os.kill(int(pid), signal.SIGKILL)
            except (OSError, ValueError):
                pass

    def surveiller(self, delai=None):
        minuteur = threading.Timer(delai or RENDU_MAX_S, self.tuer)
        minuteur.daemon = True
        minuteur.start()
        return minuteur


def verrouiller_scripts(html):
    """Modèle fourni par un visiteur, au rendu : seuls nos propres scripts (marqués d'un code tiré au hasard) s'exécutent.
    Le HTML du visiteur est déjà nettoyé : il ne contient plus aucune balise <script>."""
    code = secrets.token_urlsafe(16)
    html = re.sub(r"<script(?=[\s>])", f'<script nonce="{code}"', html)
    regle = f"default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; script-src 'nonce-{code}'"
    return html.replace('<meta charset="UTF-8">', f'<meta charset="UTF-8"><meta http-equiv="Content-Security-Policy" content="{regle}">', 1)


# ---------------------------------------------------------------- en-têtes
def entetes(reponse, https):
    h = reponse.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("X-Frame-Options", "SAMEORIGIN")
    h.setdefault("Content-Security-Policy", "frame-ancestors 'self'")
    if https:
        h.setdefault("Strict-Transport-Security", "max-age=31536000")
    return reponse
