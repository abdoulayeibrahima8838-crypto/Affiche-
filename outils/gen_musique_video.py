"""Petite musique d'accompagnement originale (synthèse), libre de droits.
Usage : python outils/gen_musique_video.py sortie.m4a [ambiance] [durée]
Ambiances : lancement (110 bpm, majeur, énergique) ; message (100 bpm, majeur, chaleureux) ;
guide (92 bpm, doux, sans grosse caisse) ; appli (118 bpm, mineur, moderne) ; explication (96 bpm, mineur, posé)."""
import subprocess, sys, tempfile, wave
import numpy as np
import imageio_ffmpeg

AMBIANCES = {
    "lancement": dict(bpm=110, accords=[[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]], basses=[36, 31, 33, 29], rythme=1.0, arpege=0.22, graine=7),
    "message": dict(bpm=100, accords=[[62, 66, 69], [59, 62, 66], [55, 59, 62], [57, 61, 64]], basses=[38, 35, 31, 33], rythme=0.8, arpege=0.2, graine=11),
    "guide": dict(bpm=92, accords=[[65, 69, 72], [62, 65, 69], [58, 62, 65], [60, 64, 67]], basses=[41, 38, 34, 36], rythme=0.0, arpege=0.24, graine=3),
    "appli": dict(bpm=118, accords=[[57, 60, 64], [53, 57, 60], [60, 64, 67], [55, 59, 62]], basses=[33, 29, 36, 31], rythme=1.0, arpege=0.18, graine=21),
    "explication": dict(bpm=96, accords=[[62, 65, 69], [58, 62, 65], [60, 64, 67], [57, 61, 64]], basses=[38, 34, 36, 33], rythme=0.55, arpege=0.2, graine=5),
}
AMB = AMBIANCES[sys.argv[2] if len(sys.argv) > 2 else "lancement"]
SR = 44100
BPM = AMB["bpm"]
DUREE = float(sys.argv[3]) + 1 if len(sys.argv) > 3 else 31.0
battement = 60 / BPM
n = int(SR * DUREE)
t = np.arange(n) / SR
gauche = np.zeros(n); droite = np.zeros(n)


def note(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def ajouter(sig, debut, pan=0.0, gain=1.0):
    i = int(debut * SR)
    if i >= n:
        return
    sig = sig[: n - i] * gain
    gauche[i:i + len(sig)] += sig * (1 - pan) / 2 * 2 ** 0.5 / 1.41
    droite[i:i + len(sig)] += sig * (1 + pan) / 2 * 2 ** 0.5 / 1.41


def pad(freqs, duree):
    tt = np.arange(int(SR * duree)) / SR
    s = np.zeros_like(tt)
    for f in freqs:
        for d in (-0.12, 0.0, 0.12):  # léger désaccord : son chaud
            ff = f * 2 ** (d / 12)
            s += np.sin(2 * np.pi * ff * tt) + 0.25 * np.sin(4 * np.pi * ff * tt) + 0.08 * np.sin(6 * np.pi * ff * tt)
    env = np.minimum(1, tt / 0.6) * np.minimum(1, (duree - tt) / 0.5)
    return s * env / (len(freqs) * 3)


def pincee(f, duree=0.5):
    tt = np.arange(int(SR * duree)) / SR
    env = np.exp(-tt * 7)
    return (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) * np.exp(-tt * 12)) * env


def basse(f, duree):
    tt = np.arange(int(SR * duree)) / SR
    env = np.minimum(1, tt / 0.01) * np.exp(-tt * 2.2)
    return (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * env


def grosse_caisse():
    tt = np.arange(int(SR * 0.35)) / SR
    f = 55 + 90 * np.exp(-tt * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)


def charleston(rng):
    tt = np.arange(int(SR * 0.06)) / SR
    bruit = rng.standard_normal(len(tt))
    bruit = np.diff(np.concatenate([[0], bruit]))  # aigus seulement
    return bruit * np.exp(-tt * 70) * 0.25


rng = np.random.default_rng(AMB["graine"])
# grille de 4 accords, 2 mesures par accord
accords = AMB["accords"]
basses = AMB["basses"]
mesure = 4 * battement
pos, k = 0.0, 0
while pos < DUREE:
    a = accords[k % 4]
    duree = 2 * mesure
    ajouter(pad([note(m) for m in a], duree + 0.4), pos, 0, 0.55)
    for b in range(8):
        ajouter(basse(note(basses[k % 4]), battement * 0.95), pos + b * battement, 0, 0.5)
    motif = [a[0] + 12, a[1] + 12, a[2] + 12, a[1] + 12]
    if pos >= 2 * mesure:  # l'arpège entre après l'intro
        for c in range(16):
            ajouter(pincee(note(motif[c % 4])), pos + c * battement / 2, (-0.5 if c % 2 else 0.5), AMB["arpege"])
    pos += duree
    k += 1
# rythme : entre après 1 mesure
for b in range(int(DUREE / battement)):
    tb = b * battement
    if tb >= mesure and AMB["rythme"] > 0:
        ajouter(grosse_caisse(), tb, 0, 0.55 * AMB["rythme"])
        ajouter(charleston(rng), tb + battement / 2, 0.3, AMB["rythme"])
    elif tb >= mesure and b % 2 == 0:  # ambiance douce : simple battement feutré
        ajouter(charleston(rng), tb + battement / 2, 0.3, 0.35)

mix = np.stack([gauche, droite], 1)
fondu = np.minimum(1, t / 1.0) * np.minimum(1, (DUREE - t) / 2.5)
mix *= fondu[:, None]
mix = np.tanh(mix * 1.2)
mix *= 0.8 / np.abs(mix).max()
pcm = (mix * 32767).astype(np.int16)
tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False); tmp.close()
with wave.open(tmp.name, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", tmp.name, "-c:a", "aac", "-b:a", "128k", sys.argv[1]], check=True)
print("ok", sys.argv[1])
