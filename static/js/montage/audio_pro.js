/* Montage vidéo — studio audio : préréglages, réduction de bruit, normalisation, effets sonores, voix de synthèse. */
const MT_PRESETS_SON = {
  aucun: { nom: 'Aucun', r: { passe_haut: 0, debruit: 0, eq: { bas: 0, med: 0, aigu: 0 }, compresseur: false } },
  interview: { nom: 'Interview', r: { passe_haut: 80, debruit: 0.6, eq: { bas: -2, med: 2, aigu: 2 }, compresseur: true } },
  reportage: { nom: 'Reportage', r: { passe_haut: 100, debruit: 0.7, eq: { bas: -3, med: 3, aigu: 1 }, compresseur: true } },
  podcast: { nom: 'Podcast', r: { passe_haut: 70, debruit: 0.5, eq: { bas: 2, med: 1, aigu: 2 }, compresseur: true } },
  discours: { nom: 'Discours', r: { passe_haut: 90, debruit: 0.6, eq: { bas: -1, med: 3, aigu: 2 }, compresseur: true } },
  publicite: { nom: 'Publicité', r: { passe_haut: 60, debruit: 0.3, eq: { bas: 3, med: 0, aigu: 3 }, compresseur: true } },
};

/* ---------- FFT (radix 2, en place) ---------- */
function mtFft(re, im, inverse) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) { let bit = n >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit; if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
  for (let len = 2; len <= n; len <<= 1) {
    const ang = 2 * Math.PI / len * (inverse ? 1 : -1), wr = Math.cos(ang), wi = Math.sin(ang);
    for (let i = 0; i < n; i += len) {
      let cr = 1, ci = 0;
      for (let k = 0; k < len / 2; k++) {
        const a = i + k, b = a + len / 2, xr = re[b] * cr - im[b] * ci, xi = re[b] * ci + im[b] * cr;
        re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi;
        const t = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = t;
      }
    }
  }
  if (inverse) for (let i = 0; i < n; i++) { re[i] /= n; im[i] /= n; }
}

/* Réduction de bruit par soustraction spectrale (profil du bruit pris dans les passages les plus calmes).
   Alternative légère à RNNoise : tout se fait dans le téléphone, sans fichier à télécharger. */
function mtDebruiter(buf, force) {
  force = Math.max(0, Math.min(1, force || 0)); if (!force) return buf;
  const N = 1024, hop = N / 2, taux = buf.sampleRate, L = buf.length, C = buf.numberOfChannels;
  const mono = new Float32Array(L); for (let c = 0; c < C; c++) { const d = buf.getChannelData(c); for (let i = 0; i < L; i++) mono[i] += d[i] / C; }
  const fen = new Float32Array(N); for (let i = 0; i < N; i++) fen[i] = Math.sqrt(0.5 - 0.5 * Math.cos(2 * Math.PI * i / N));
  const nF = Math.max(1, Math.floor((L - N) / hop) + 1), demi = N / 2 + 1;
  const mags = []; const energie = new Float32Array(nF);
  const re = new Float32Array(N), im = new Float32Array(N);
  for (let f = 0; f < nF; f++) {
    const o = f * hop; re.fill(0); im.fill(0);
    for (let i = 0; i < N; i++) re[i] = (mono[o + i] || 0) * fen[i];
    mtFft(re, im, false);
    const m = new Float32Array(demi); let e = 0;
    for (let k = 0; k < demi; k++) { m[k] = Math.hypot(re[k], im[k]); e += m[k]; }
    mags.push(m); energie[f] = e;
  }
  // profil du bruit : moyenne des 10 % de trames les plus calmes (mais pas le silence numérique)
  const ordre = [...energie.keys()].filter(i => energie[i] > 1e-6).sort((a, b) => energie[a] - energie[b]);
  const nb = Math.max(1, Math.floor(ordre.length * 0.1)), bruit = new Float32Array(demi);
  for (let j = 0; j < nb && j < ordre.length; j++) { const m = mags[ordre[j]]; for (let k = 0; k < demi; k++) bruit[k] += m[k] / nb; }
  const alpha = 1 + 2.5 * force, plancher = 0.05 + (1 - force) * 0.25;
  const out = new Float32Array(L), gPrec = new Float32Array(demi).fill(1);
  for (let f = 0; f < nF; f++) {
    const o = f * hop; re.fill(0); im.fill(0);
    for (let i = 0; i < N; i++) re[i] = (mono[o + i] || 0) * fen[i];
    mtFft(re, im, false);
    for (let k = 0; k < demi; k++) {
      const m = mags[f][k] || 1e-9; let g = Math.max(plancher, 1 - alpha * bruit[k] / m);
      g = 0.55 * gPrec[k] + 0.45 * g; gPrec[k] = g;
      re[k] *= g; im[k] *= g; if (k > 0 && k < N / 2) { re[N - k] = re[k]; im[N - k] = -im[k]; }
    }
    mtFft(re, im, true);
    for (let i = 0; i < N; i++) out[o + i] += re[i] * fen[i];
  }
  const res = new AudioBuffer({ length: L, numberOfChannels: C, sampleRate: taux });
  for (let c = 0; c < C; c++) res.copyToChannel(out, c);
  return res;
}

/* Normalisation : volume moyen visé ≈ -16 dBFS RMS (proche de -14 LUFS), crêtes adoucies sous -1 dBFS. */
function mtNormaliser(buf) {
  const C = buf.numberOfChannels, L = buf.length, taux = buf.sampleRate, w = Math.floor(taux * 0.05);
  const ch = []; for (let c = 0; c < C; c++) ch.push(buf.getChannelData(c));
  let somme = 0, nb = 0;
  for (let i = 0; i + w <= L; i += w) {
    let e = 0; for (let c = 0; c < C; c++) for (let j = i; j < i + w; j++) e += ch[c][j] * ch[c][j];
    e /= w * C; if (e > 1e-5) { somme += e; nb++; } // ignore le silence (< -50 dB)
  }
  if (!nb) return buf;
  const rms = Math.sqrt(somme / nb), cible = Math.pow(10, -16 / 20);
  const gain = Math.max(0.25, Math.min(6, cible / rms)), seuil = 0.89;
  for (let c = 0; c < C; c++) {
    const d = ch[c];
    for (let i = 0; i < L; i++) {
      let x = d[i] * gain; const a = Math.abs(x);
      if (a > seuil) x = Math.sign(x) * (seuil + (1 - seuil) * Math.tanh((a - seuil) / (1 - seuil)));
      d[i] = x;
    }
  }
  return buf;
}

/* ---------- effets sonores créés par Affiche+ (libres d'usage) ---------- */
const MT_EFFETS = { whoosh: 'Whoosh', clic: 'Clic', pop: 'Pop', ding: 'Ding', transition: 'Montée', tambour: 'Tambour', succes: 'Succès' };
async function mtSynthEffet(nom) {
  const taux = 48000, D = { whoosh: 0.9, clic: 0.12, pop: 0.3, ding: 1.4, transition: 1.6, tambour: 0.5, succes: 1.2 }[nom] || 1;
  const ctx = new OfflineAudioContext(2, Math.ceil(D * taux), taux);
  const bruit = () => { const b = ctx.createBuffer(1, Math.ceil(D * taux), taux), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; const s = ctx.createBufferSource(); s.buffer = b; return s; };
  const env = (g, a, h, r, v = 1) => { g.gain.setValueAtTime(0, 0); g.gain.linearRampToValueAtTime(v, a); g.gain.setValueAtTime(v, a + h); g.gain.exponentialRampToValueAtTime(0.0008, Math.min(D, a + h + r)); };
  if (nom === 'whoosh' || nom === 'transition') {
    const s = bruit(), f = ctx.createBiquadFilter(), g = ctx.createGain(); f.type = 'bandpass'; f.Q.value = 1.2;
    f.frequency.setValueAtTime(nom === 'whoosh' ? 300 : 200, 0); f.frequency.exponentialRampToValueAtTime(nom === 'whoosh' ? 4000 : 6000, D * 0.85);
    g.gain.setValueAtTime(0, 0); g.gain.linearRampToValueAtTime(0.9, D * (nom === 'whoosh' ? 0.45 : 0.8)); g.gain.linearRampToValueAtTime(0, D);
    s.connect(f).connect(g).connect(ctx.destination); s.start();
  } else if (nom === 'clic') {
    const s = bruit(), f = ctx.createBiquadFilter(), g = ctx.createGain(); f.type = 'highpass'; f.frequency.value = 2500; env(g, 0.002, 0.005, 0.08, 0.9);
    s.connect(f).connect(g).connect(ctx.destination); s.start();
  } else if (nom === 'pop') {
    const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.setValueAtTime(900, 0); o.frequency.exponentialRampToValueAtTime(180, 0.12); env(g, 0.005, 0.03, 0.2, 0.9);
    o.connect(g).connect(ctx.destination); o.start();
  } else if (nom === 'ding' || nom === 'succes') {
    const notes = nom === 'ding' ? [[880, 0]] : [[659, 0], [784, 0.14], [1047, 0.28]];
    for (const [fq, t0] of notes) for (const [mult, v] of [[1, 0.5], [2.01, 0.18], [3.0, 0.08]]) {
      const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.value = fq * mult;
      g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(v, t0 + 0.01); g.gain.exponentialRampToValueAtTime(0.0008, Math.min(D, t0 + D * 0.9));
      o.connect(g).connect(ctx.destination); o.start(t0);
    }
  } else if (nom === 'tambour') {
    const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.setValueAtTime(140, 0); o.frequency.exponentialRampToValueAtTime(45, 0.35); env(g, 0.003, 0.02, 0.45, 1);
    o.connect(g).connect(ctx.destination); o.start();
    const s = bruit(), f = ctx.createBiquadFilter(), g2 = ctx.createGain(); f.type = 'lowpass'; f.frequency.value = 900; env(g2, 0.002, 0.01, 0.1, 0.4); s.connect(f).connect(g2).connect(ctx.destination); s.start();
  }
  const buf = await ctx.startRendering();
  return mtWavStereo(buf);
}
function mtWavStereo(buf) {
  const C = buf.numberOfChannels, n = buf.length, taux = buf.sampleRate;
  const dv = new DataView(new ArrayBuffer(44 + n * 2 * C));
  const ecr = (o, s) => { for (let i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i)); };
  ecr(0, 'RIFF'); dv.setUint32(4, 36 + n * 2 * C, true); ecr(8, 'WAVE'); ecr(12, 'fmt '); dv.setUint32(16, 16, true);
  dv.setUint16(20, 1, true); dv.setUint16(22, C, true); dv.setUint32(24, taux, true); dv.setUint32(28, taux * 2 * C, true);
  dv.setUint16(32, 2 * C, true); dv.setUint16(34, 16, true); ecr(36, 'data'); dv.setUint32(40, n * 2 * C, true);
  const ch = []; for (let c = 0; c < C; c++) ch.push(buf.getChannelData(c));
  let o = 44; for (let i = 0; i < n; i++) for (let c = 0; c < C; c++) { const s = Math.max(-1, Math.min(1, ch[c][i])); dv.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7FFF, true); o += 2; }
  return new Blob([dv], { type: 'audio/wav' });
}

/* écoute du résultat traité : 8 s à partir de la tête de lecture */
let mtEcouteCtx = null;
async function mtEcouterTraite() {
  const D = mtDuree(); if (D <= 0) return;
  const debut = Math.min(MT.t, Math.max(0, D - 1)), duree = Math.min(8, D - debut);
  const buf = await mtMixer(D, 48000, 2, { debut, duree });
  if (mtEcouteCtx) { try { mtEcouteCtx.close(); } catch (e) {} }
  mtEcouteCtx = new AudioContext(); const s = mtEcouteCtx.createBufferSource(); s.buffer = buf; s.connect(mtEcouteCtx.destination); s.start();
  return duree;
}

/* ---------- voix de synthèse (serveur : synthèse vocale Gemini, en points) ---------- */
const MT_VOIX_TTS = { Kore: 'Voix féminine posée', Aoede: 'Voix féminine chaleureuse', Charon: 'Voix masculine grave', Puck: 'Voix masculine dynamique' };
async function mtSyntheseVocale(texte, voix) {
  const r = await fetch('/montage/voix_synthese', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ texte, voix }) });
  if (!r.ok || !(r.headers.get('content-type') || '').includes('audio')) {
    const j = await r.json().catch(() => ({})); throw Object.assign(new Error(j.error || 'Voix indisponible pour le moment.'), { reponse: j, statut: r.status });
  }
  return r.blob();
}
