/* Montage vidéo — son : mixage complet (export, sous-titres), atténuation de la musique, WAV. */
function mtIntervallesVoix() {
  const iv = [];
  for (const x of mtPlacement()) if (x.c.type === 'video' && !x.c.muet && (x.c.volume ?? 1) > 0.05) iv.push([x.debut, x.fin]);
  for (const a of MT.proj.audios) if (a.genre === 'voix') iv.push([a.debut, a.debut + (a.src_fin - a.src_debut)]);
  return iv;
}
function mtVoixA(t, iv) { return (iv || mtIntervallesVoix()).some(([d, f]) => t >= d && t < f); }

/* mixage de tout le son du montage. opts.voixSeule : sans la musique (pour les sous-titres) */
async function mtMixer(duree, taux = 48000, canaux = 2, opts = {}) {
  const n = Math.max(1, Math.ceil(duree * taux));
  const ctx = new OfflineAudioContext(canaux, n, taux);
  const P = mtPlacement();
  for (const x of P) {
    const c = x.c; if (c.type !== 'video' || c.muet || (c.volume ?? 1) <= 0) continue;
    const m = MT.medias.get(c.media); if (!m) continue;
    const buf = await mtDecoder(m); if (!buf) continue;
    const s = ctx.createBufferSource(); s.buffer = buf; s.playbackRate.value = c.vitesse || 1;
    const g = ctx.createGain(); g.gain.value = c.volume ?? 1;
    // petit fondu pendant les transitions pour éviter les clics
    const d = x.fin - x.debut; g.gain.setValueAtTime(0, x.debut); g.gain.linearRampToValueAtTime(c.volume ?? 1, x.debut + Math.min(0.05, d / 4));
    g.gain.setValueAtTime(c.volume ?? 1, Math.max(x.debut, x.fin - 0.05)); g.gain.linearRampToValueAtTime(0, x.fin);
    s.connect(g).connect(ctx.destination);
    s.start(x.debut, Math.min(c.debut, buf.duration), Math.max(0, Math.min(c.fin, buf.duration) - c.debut));
  }
  const iv = MT.proj.attenuation ? mtIntervallesVoix() : [];
  for (const a of MT.proj.audios) {
    if (opts.voixSeule && a.genre !== 'voix') continue;
    const m = MT.medias.get(a.media); if (!m) continue;
    const buf = await mtDecoder(m); if (!buf) continue;
    const s = ctx.createBufferSource(); s.buffer = buf;
    const g = ctx.createGain(); const v = a.volume ?? 1, d = a.src_fin - a.src_debut;
    const fi = Math.min(a.fondu_in || 0, d / 2), fo = Math.min(a.fondu_out || 0, d / 2);
    // volume voulu à l'instant t (fondus + atténuation quand quelqu'un parle)
    const vol = t => {
      let k = v; const r = t - a.debut;
      if (fi && r < fi) k *= Math.max(0, r / fi);
      if (fo && d - r < fo) k *= Math.max(0, (d - r) / fo);
      if (a.genre === 'musique' && iv.length && mtVoixA(t, iv)) k *= 0.25;
      return k;
    };
    const pas = 0.05; g.gain.setValueAtTime(vol(a.debut), a.debut);
    for (let t = a.debut + pas; t < a.debut + d; t += pas) g.gain.linearRampToValueAtTime(vol(t), t);
    s.connect(g).connect(ctx.destination);
    s.start(a.debut, Math.min(a.src_debut, buf.duration), Math.max(0, Math.min(a.src_fin, buf.duration) - a.src_debut));
  }
  return ctx.startRendering();
}

/* WAV 16 bits mono d'un morceau [debut, fin] d'un AudioBuffer */
function mtWav(buf, debut, fin) {
  const taux = buf.sampleRate, a = Math.floor(debut * taux), b = Math.min(buf.length, Math.floor(fin * taux)), n = Math.max(0, b - a);
  const dv = new DataView(new ArrayBuffer(44 + n * 2));
  const ecr = (o, s) => { for (let i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i)); };
  ecr(0, 'RIFF'); dv.setUint32(4, 36 + n * 2, true); ecr(8, 'WAVE'); ecr(12, 'fmt '); dv.setUint32(16, 16, true);
  dv.setUint16(20, 1, true); dv.setUint16(22, 1, true); dv.setUint32(24, taux, true); dv.setUint32(28, taux * 2, true);
  dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); ecr(36, 'data'); dv.setUint32(40, n * 2, true);
  const ch = buf.getChannelData(0);
  for (let i = 0; i < n; i++) { const s = Math.max(-1, Math.min(1, ch[a + i])); dv.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7FFF, true); }
  return new Blob([dv], { type: 'audio/wav' });
}
