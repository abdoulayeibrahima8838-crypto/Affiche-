# -*- coding: utf-8 -*-
"""Les essais de sécurité portent sur le site ouvert ; la phase pilote a ses propres essais (test_pilote.py)."""
import os

os.environ.setdefault("PILOTE", "0")
os.environ.setdefault("VIDEO_OUVERTE", "1")
