"""Serveur « renforcé » : traitements lourds du montage, actifs seulement sur une offre Render payante.

Activation : automatiquement si le serveur a au moins 1,8 Go de mémoire (offre Standard ou plus),
ou de force avec SERVEUR_RENFORCE=1 (SERVEUR_RENFORCE=0 les coupe). Sur l'offre gratuite (512 Mo),
rien n'est chargé : les bibliothèques lourdes ne sont importées qu'au premier usage.

- mots exacts : transcription mot à mot avec faster-whisper (MIT), modèle Whisper (MIT) en int8 ;
- stabilisation : ffmpeg vidstab (deux passes), sinon deshake ;
- débruitage de la voix : ffmpeg afftdn + filtres passe-haut/passe-bas + niveau EBU R128.
Un seul traitement à la fois ; chaque traitement a une limite de temps.
"""
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unicodedata
from functools import lru_cache
from importlib.util import find_spec

GO = 1024 ** 3


def memoire_serveur():
    """Mémoire réellement disponible pour le service (limite du conteneur d'abord, sinon celle de la machine)."""
    for chemin in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            v = open(chemin).read().strip()
            if v and v != "max" and int(v) < 1 << 50:
                return int(v)
        except (OSError, ValueError):
            pass
    try:
        for ligne in open("/proc/meminfo"):
            if ligne.startswith("MemTotal:"):
                return int(ligne.split()[1]) * 1024
    except (OSError, ValueError):
        pass
    return 0


MEMOIRE = memoire_serveur()
_choix = os.environ.get("SERVEUR_RENFORCE", "").strip()
RENFORCE = _choix == "1" or (_choix != "0" and MEMOIRE >= 1.8 * GO)
# base (~145 Mo) sur 2 Go ; small (~480 Mo, plus juste) à partir de 3,5 Go ; WHISPER_MODELE pour imposer
WHISPER_MODELE = os.environ.get("WHISPER_MODELE") or ("small" if MEMOIRE >= 3.5 * GO else "base")
WHISPER_CACHE = os.environ.get("WHISPER_CACHE", os.path.join(os.path.dirname(os.path.abspath(__file__)), ".whisper"))
LIMITE_MOTS = float(os.environ.get("LIMITE_MOTS_S", "100"))
LIMITE_VIDEO = float(os.environ.get("LIMITE_VIDEO_S", "110"))
FILS = max(1, os.cpu_count() or 1)
LANGUES = {"fr": "fr", "en": "en", "ha": "ha", "ar": "ar", "auto": None}

_verrou = threading.Lock()   # un seul traitement lourd à la fois
_verrou_modele = threading.Lock()
_modele = {}


def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


@lru_cache(maxsize=1)
def _filtres_ffmpeg():
    exe = _ffmpeg()
    if not exe:
        return set()
    try:
        sortie = subprocess.run([exe, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return set()
    return {l.split()[1] for l in sortie.splitlines() if len(l.split()) > 2 and l.startswith(" ")}


def capacites():
    whisper = find_spec("faster_whisper") is not None
    filtres = _filtres_ffmpeg() if RENFORCE else set()
    stab = "vidstabdetect" in filtres or "deshake" in filtres
    return {"renforce": RENFORCE, "memoire_mo": MEMOIRE // (1024 * 1024),
            "mots": RENFORCE and whisper, "modele_mots": WHISPER_MODELE if RENFORCE and whisper else None,
            "stabiliser": RENFORCE and stab, "stabilisation": "vidstab" if "vidstabdetect" in filtres else ("deshake" if stab else None),
            "debruiter": RENFORCE and "afftdn" in filtres, "langues_mots": sorted(k for k in LANGUES if k != "auto")}


class Occupe(Exception):
    pass


class Indisponible(Exception):
    pass


def _prendre():
    if not _verrou.acquire(timeout=25):
        raise Occupe("Le serveur termine un autre traitement : réessayez dans une minute.")


# ------------------------------------------------------------------ mots exacts (faster-whisper)
def modele_mots():
    """Charge le modèle une fois (téléchargé au premier usage dans WHISPER_CACHE)."""
    if "m" in _modele:
        return _modele["m"]
    with _verrou_modele:
        if "m" not in _modele:
            from faster_whisper import WhisperModel  # import paresseux : rien n'est chargé sur l'offre gratuite
            debut = time.time()
            _modele["m"] = WhisperModel(WHISPER_MODELE, device="cpu", compute_type="int8", cpu_threads=FILS, download_root=WHISPER_CACHE)
            _modele["charge_s"] = round(time.time() - debut, 1)
    return _modele["m"]


def prechauffer():
    """Au démarrage d'un serveur renforcé : télécharge et charge le modèle en arrière-plan."""
    if RENFORCE and find_spec("faster_whisper") is not None:
        threading.Thread(target=lambda: _essayer(modele_mots), daemon=True).start()


def _essayer(f):
    try:
        f()
    except Exception:
        pass


HESITATIONS = {"euh", "euhh", "euhm", "heu", "hum", "hmm", "mmh", "mh", "bah", "ben", "beh", "uh", "um", "umm", "erm", "eh"}
INVITE = {"fr": "Euh… alors, hum, bon, ben voilà, euh, on commence.", "en": "Um, so, uh, well, let's start."}


def _norme(mot):
    m = unicodedata.normalize("NFKD", mot.lower())
    return re.sub(r"[^\w']", "", "".join(c for c in m if not unicodedata.combining(c)))


def reperer_hesitations(mots):
    """Mots d'hésitation (euh, hum…) et répétitions immédiates (« le le », « je je ») : passages à couper."""
    out = []
    for i, m in enumerate(mots):
        n = _norme(m["m"])
        if not n:
            continue
        if n in HESITATIONS:
            out.append({"debut": m["d"], "fin": m["f"], "mot": m["m"].strip(), "genre": "hesitation", "i": i})
        elif i + 1 < len(mots) and _norme(mots[i + 1]["m"]) == n and len(n) <= 12:
            out.append({"debut": m["d"], "fin": mots[i + 1]["d"], "mot": m["m"].strip(), "genre": "repetition", "i": i})
    return out


def lire_wav(chemin):
    """WAV PCM 16 bits → tableau float32 mono 16 kHz (sans passer par PyAV, dont l'interface change selon les versions)."""
    import wave
    import numpy as np
    with wave.open(chemin, "rb") as w:
        n, taux, larg, canaux = w.getnframes(), w.getframerate(), w.getsampwidth(), w.getnchannels()
        brut = w.readframes(n)
    if larg != 2:
        raise ValueError("WAV 16 bits attendu")
    x = np.frombuffer(brut, dtype="<i2").astype(np.float32) / 32768.0
    if canaux > 1:
        x = x.reshape(-1, canaux).mean(axis=1)
    if taux != 16000:
        t = np.arange(0, len(x) / taux, 1 / 16000)
        x = np.interp(t, np.arange(len(x)) / taux, x).astype(np.float32)
    return x


def transcrire_mots(chemin_wav, langue="fr", duree=90.0):
    """→ {segments: [{debut, fin, texte, mots: [{m, d, f, p}]}], hesitations, langue, partiel, secondes}"""
    if not capacites()["mots"]:
        raise Indisponible("Les mots exacts demandent le serveur renforcé.")
    _prendre()
    try:
        debut = time.time()
        modele = modele_mots()
        code = LANGUES.get(langue, "fr")
        segs, info = modele.transcribe(lire_wav(chemin_wav), language=code, word_timestamps=True, vad_filter=True, beam_size=int(os.environ.get("WHISPER_BEAM", "2")),
                                       temperature=(0.0, 0.4, 0.8), condition_on_previous_text=False, initial_prompt=INVITE.get(code))
        segments, tous, partiel = [], [], False
        for s in segs:
            mots = [{"m": w.word, "d": round(w.start, 2), "f": round(w.end, 2), "p": round(w.probability, 2)} for w in (s.words or []) if w.word.strip()]
            if mots:
                segments.append({"debut": mots[0]["d"], "fin": mots[-1]["f"], "texte": "".join(w["m"] for w in mots).strip()[:200], "mots": mots})
                tous.extend(mots)
            if time.time() - debut > LIMITE_MOTS:
                partiel = True
                break
        segments = [_couper_segment(s) for s in segments]
        segments = [x for s in segments for x in s]
        return {"segments": segments, "hesitations": [{k: v for k, v in h.items() if k != "i"} for h in reperer_hesitations(tous)],
                "langue": info.language, "partiel": partiel, "secondes": round(time.time() - debut, 1)}
    finally:
        _verrou.release()


def _couper_segment(s, maxi=7):
    """Sous-titres courts : 7 mots au plus par ligne, coupés aux silences et à la ponctuation."""
    mots, out, cour = s["mots"], [], []
    for i, w in enumerate(mots):
        cour.append(w)
        fin_phrase = w["m"].rstrip().endswith((".", "?", "!", ","))
        pause = i + 1 < len(mots) and mots[i + 1]["d"] - w["f"] > 0.45
        if len(cour) >= maxi or (fin_phrase and len(cour) >= 3) or pause:
            out.append(cour)
            cour = []
    if cour:
        out.append(cour)
    return [{"debut": c[0]["d"], "fin": c[-1]["f"], "texte": "".join(w["m"] for w in c).strip(), "mots": c} for c in out]


# ------------------------------------------------------------------ vidéo et son (ffmpeg)
def _lancer(cmd, limite):
    r = subprocess.run(cmd, capture_output=True, timeout=limite)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or b"")[-600:].decode("utf-8", "replace"))


def stabiliser(entree, sortie, force="normale", debut=0.0, fin=None):
    """Stabilise un passage (60 s au plus) : vidstab en deux passes, sinon deshake. Garde le son."""
    caps = capacites()
    if not caps["stabiliser"]:
        raise Indisponible("La stabilisation demande le serveur renforcé.")
    _prendre()
    try:
        exe, t0 = _ffmpeg(), time.time()
        lissage = {"douce": 8, "normale": 16, "forte": 30}.get(force, 16)
        coupe = ["-ss", f"{max(0.0, debut):.3f}"] + (["-t", f"{fin - debut:.3f}"] if fin else [])
        echelle = "scale='if(gt(iw,ih),min(1280,iw),-2)':'if(gt(iw,ih),-2,min(1280,ih))'"
        with tempfile.TemporaryDirectory() as tmp:
            if caps["stabilisation"] == "vidstab":
                trf = os.path.join(tmp, "mouvements.trf")
                _lancer([exe, "-y", "-loglevel", "error", *coupe, "-i", entree, "-vf", f"{echelle},vidstabdetect=shakiness=6:accuracy=9:result={trf}",
                         "-threads", str(FILS), "-f", "null", "-"], LIMITE_VIDEO / 2)
                filtre = f"{echelle},vidstabtransform=input={trf}:smoothing={lissage}:optzoom=1:zoomspeed=0.2:interpol=bilinear,format=yuv420p"
            else:
                filtre = f"{echelle},deshake=rx=32:ry=32:edge=mirror,format=yuv420p"
            reste = max(10, LIMITE_VIDEO - (time.time() - t0))
            _lancer([exe, "-y", "-loglevel", "error", *coupe, "-i", entree, "-vf", filtre, "-c:v", "libx264", "-preset", "superfast", "-crf", "21",
                     "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-threads", str(FILS), sortie], reste)
        return {"methode": caps["stabilisation"], "secondes": round(time.time() - t0, 1)}
    finally:
        _verrou.release()


def debruiter(entree, sortie, force="normale"):
    """Voix plus propre : bruit de fond réduit (afftdn), grondements et souffle coupés, niveau égalisé (−16 LUFS)."""
    if not capacites()["debruiter"]:
        raise Indisponible("Le débruitage serveur demande le serveur renforcé.")
    _prendre()
    try:
        t0 = time.time()
        nr = {"douce": 8, "normale": 14, "forte": 22}.get(force, 14)
        filtre = f"highpass=f=80,lowpass=f=12000,afftdn=nr={nr}:nf=-38:tn=1,loudnorm=I=-16:TP=-1.5:LRA=11"
        _lancer([_ffmpeg(), "-y", "-loglevel", "error", "-i", entree, "-af", filtre, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", sortie], LIMITE_VIDEO)
        return {"secondes": round(time.time() - t0, 1)}
    finally:
        _verrou.release()
