# -*- coding: utf-8 -*-
"""Adresse du visiteur, pour les limites d'essais (22/12/2026).

Avant, le site lisait la PREMIÈRE adresse de X-Forwarded-For. Cet en-tête est écrit par le visiteur : Render le garde et
ajoute la vraie adresse à la suite. En changeant cette valeur à chaque demande, on contournait toutes les limites (essais du
mot de passe admin, du code d'appareil, inscriptions, questions).

Render passe par Cloudflare, qui pose lui-même CF-Connecting-IP (un visiteur qui envoie cet en-tête est refusé avant
d'atteindre le site). C'est cette adresse qui compte. Si elle manque (essais locaux, hébergement changé), on garde l'ancienne
lecture : jamais tous les visiteurs sous une même adresse, ce qui les bloquerait ensemble.

ADRESSE_SURE=0 : ancienne lecture seulement."""
import ipaddress
import os

ADRESSE_SURE = os.environ.get("ADRESSE_SURE", "1") != "0"
_sources_notees = set()


def _noter(source):
    """Une seule ligne de journal par source et par démarrage (aucune adresse écrite) : permet de vérifier en production."""
    if source not in _sources_notees:
        _sources_notees.add(source)
        print(f"[adresse] source de l'adresse des visiteurs : {source}", flush=True)


def adresse(requete, defaut="?"):
    if ADRESSE_SURE:
        sure = (requete.headers.get("CF-Connecting-IP") or "").strip()
        try:
            ipaddress.ip_address(sure)
        except ValueError:
            _noter("repli (ancienne lecture)")
        else:
            _noter("CF-Connecting-IP")
            return sure
    return requete.headers.get("X-Forwarded-For", "").split(",")[0].strip() or requete.remote_addr or defaut
