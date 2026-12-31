/* Montage vidéo — son : mixage complet (export, sous-titres), atténuation de la musique, WAV. */
function mtIntervallesVoix() {
  const iv = [];
  for (const x of mtPlacement()) if (x.c.type === 'video' && !x.c.muet && (x.c.volume ?? 1) > 0.05) iv.push([x.debut, x.fin]);
  for (const x of MT.proj.incrustations || []) if (x.type === 'video' && !x.muet && (x.volume ?? 1) > 0.05) iv.push([x.debut, x.fin]);
  for (const a of MT.proj.audios) if (a.genre === 'voix') iv.push([a.debut, a.debut + (a.src_fin - a.src_debut)]);
  return iv;
}
function mtVoixA(t, iv) { return (iv || mtIntervallesVoix()).some(([d, f]) => t >= d && t < f); }

/* mixage de tout le son du montage. opts.voixSeule : sans la musique ni les effets (pour les sous-titres) ;
   opts.brut : sans le traitement du son (studio audio) ; opts.debut/opts.duree : un passage seulement (écoute). */
function mtPiste(k) { return ((MT.proj.pistes || {})[k] ?? 1); }
async function mtRendreBusVoix(duree, taux, canaux, decal = 0) {
  const n = Math.max(1, Math.ceil(duree * taux));
  const ctx = new OfflineAudioContext(canaux, n, taux);
  // o : { media, debut, fin (temps du montage), srcDebut, srcFin, vitesse, volume, effet, rampe (clip à courbe de vitesse) }
  const poser = async o => {
    const m = MT.medias.get(o.media); if (!m) return;
    let buf = await mtDecoder(m); if (!buf) return;
    if ((o.effet === 'aigu' || o.effet === 'grave') && typeof mtChangerHauteur === 'function') buf = mtChangerHauteur(buf, o.effet === 'aigu' ? 1.45 : 0.72);
    const a = o.debut - decal, b = o.fin - decal; if (b <= 0 || a >= duree) return;
    const s = ctx.createBufferSource(); s.buffer = buf; const vitesse = o.vitesse || 1; s.playbackRate.value = vitesse;
    const g = ctx.createGain(); const d = o.fin - o.debut, t0 = Math.max(0, a), vol = o.volume;
    g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(vol, t0 + Math.min(0.05, d / 4));
    g.gain.setValueAtTime(vol, Math.max(t0, b - 0.05)); g.gain.linearRampToValueAtTime(0, Math.max(t0 + 0.01, b));
    let offset = Math.min(o.srcDebut + Math.max(0, -a) * vitesse, buf.duration);
    if (o.rampe && typeof mtSourceRampe === 'function') { // courbe de vitesse : la vitesse de lecture suit la courbe
      const c = o.rampe, pas = 0.05, vals = [];
      for (let t = t0; t <= Math.min(b, duree) + pas; t += pas) vals.push(Math.max(0.1, mtVitesseRampe(c, (mtSourceRampe(c, t + decal - o.debutClip) - c.debut) / Math.max(0.05, c.fin - c.debut))));
      if (vals.length > 1) s.playbackRate.setValueCurveAtTime(Float32Array.from(vals), t0, Math.max(0.05, Math.min(b, duree) - t0));
      offset = Math.min(mtSourceRampe(c, Math.max(0, t0 + decal - o.debutClip)), buf.duration);
    }
    let sortie = s.connect(g);
    if (o.effet && typeof mtBrancherVoix === 'function') sortie = mtBrancherVoix(ctx, g, o.effet, t0, b - t0);
    sortie.connect(ctx.destination);
    s.start(t0, offset, o.rampe ? undefined : Math.max(0, Math.min(o.srcFin, buf.duration) - offset));
    if (o.rampe) s.stop(Math.min(duree, b) + 0.02);
  };
  // clips : coupes en J (le son arrive avant l'image) et en L (le son continue après)
  const P = mtPlacement(), iv = P.map(x => ({ x, debut: x.debut - (x.c.son_avant || 0), fin: x.fin + (x.c.son_apres || 0) }));
  for (let i = 0; i < iv.length - 1; i++) {
    const A = iv[i], B = iv[i + 1];
    if (A.x.c.son_apres > 0) B.debut = Math.max(B.debut, A.fin);
    if (B.x.c.son_avant > 0) A.fin = Math.min(A.fin, B.debut);
  }
  for (const { x, debut, fin } of iv) {
    const c = x.c; if (c.type !== 'video' || c.muet || (c.volume ?? 1) <= 0 || fin - debut < 0.05) continue;
    const v = c.vitesse || 1, m = MT.medias.get(c.media) || {};
    let srcDebut = c.debut - (x.debut - debut) * v, deb = debut; if (srcDebut < 0) { deb -= srcDebut / v; srcDebut = 0; }
    const srcFin = Math.min(m.duree || Infinity, c.fin + (fin - x.fin) * v);
    await poser({ media: c.media, debut: deb, fin, srcDebut, srcFin, vitesse: v, volume: (c.volume ?? 1) * mtPiste('clips'), effet: c.voix_effet, rampe: typeof mtARampe === 'function' && mtARampe(c) ? c : null, debutClip: x.debut });
  }
  for (const x of MT.proj.incrustations || []) {
    if (x.type !== 'video' || x.muet || (x.volume ?? 1) <= 0) continue;
    await poser({ media: x.media, debut: x.debut, fin: x.fin, srcDebut: x.src_debut || 0, srcFin: (x.src_debut || 0) + (x.fin - x.debut), vitesse: 1, volume: (x.volume ?? 1) * mtPiste('incrustations'), effet: x.voix_effet });
  }
  for (const a of MT.proj.audios) {
    if (a.genre !== 'voix') continue;
    const d = a.src_fin - a.src_debut;
    await poser({ media: a.media, debut: a.debut, fin: a.debut + d, srcDebut: a.src_debut, srcFin: a.src_fin, vitesse: 1, volume: (a.volume ?? 1) * mtPiste('voix'), effet: a.voix_effet });
  }
  return ctx.startRendering();
}
async function mtMixer(duree, taux = 48000, canaux = 2, opts = {}) {
  const decal = opts.debut || 0; duree = opts.duree || duree;
  let voix = await mtRendreBusVoix(duree, taux, canaux, decal);
  if (opts.voixSeule) return voix;
  const son = MT.proj.son || {}, traiter = !opts.brut;
  if (traiter && son.debruit > 0 && typeof mtDebruiter === 'function') voix = mtDebruiter(voix, son.debruit);
  const n = Math.max(1, Math.ceil(duree * taux));
  const ctx = new OfflineAudioContext(canaux, n, taux);
  // bus voix : passe-haut → égaliseur 3 bandes → compresseur
  const sv = ctx.createBufferSource(); sv.buffer = voix; let noeud = sv;
  if (traiter) {
    if (son.passe_haut > 0) { const f = ctx.createBiquadFilter(); f.type = 'highpass'; f.frequency.value = son.passe_haut; f.Q.value = 0.7; noeud.connect(f); noeud = f; }
    const eq = son.eq || {};
    for (const [type, freq, gain] of [['lowshelf', 160, eq.bas], ['peaking', 2200, eq.med], ['highshelf', 7000, eq.aigu]]) {
      if (!gain) continue; const f = ctx.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.gain.value = gain; if (type === 'peaking') f.Q.value = 0.9; noeud.connect(f); noeud = f;
    }
    if (son.compresseur) { const c = ctx.createDynamicsCompressor(); c.threshold.value = -24; c.knee.value = 12; c.ratio.value = 3.5; c.attack.value = 0.005; c.release.value = 0.2; const mk = ctx.createGain(); mk.gain.value = 1.6; noeud.connect(c).connect(mk); noeud = mk; }
  }
  noeud.connect(ctx.destination); sv.start(0);
  // musique et effets (la musique baisse quand quelqu'un parle)
  const iv = MT.proj.attenuation ? mtIntervallesVoix() : [];
  for (const a of MT.proj.audios) {
    if (a.genre === 'voix') continue;
    const m = MT.medias.get(a.media); if (!m) continue;
    const buf = await mtDecoder(m); if (!buf) continue;
    const v = (a.volume ?? 1) * mtPiste(a.genre === 'effet' ? 'effet' : 'musique'), d = a.src_fin - a.src_debut;
    const a0 = a.debut - decal, a1 = a0 + d; if (a1 <= 0 || a0 >= duree) continue;
    const s = ctx.createBufferSource(); s.buffer = buf;
    const g = ctx.createGain();
    const fi = Math.min(a.fondu_in || 0, d / 2), fo = Math.min(a.fondu_out || 0, d / 2);
    const vol = t => { // t : temps du montage
      let k = v; const r = t - a.debut;
      if (fi && r < fi) k *= Math.max(0, r / fi);
      if (fo && d - r < fo) k *= Math.max(0, (d - r) / fo);
      if (a.genre === 'musique' && iv.length && mtVoixA(t, iv)) k *= 0.25;
      return k;
    };
    const t0 = Math.max(0, a0), pas = 0.05; g.gain.setValueAtTime(vol(t0 + decal), t0);
    for (let t = t0 + pas; t < Math.min(a1, duree); t += pas) g.gain.linearRampToValueAtTime(vol(t + decal), t);
    s.connect(g).connect(ctx.destination);
    const off = Math.min(a.src_debut + Math.max(0, -a0), buf.duration);
    s.start(t0, off, Math.max(0, Math.min(a.src_fin, buf.duration) - off));
  }
  let out = await ctx.startRendering();
  if (traiter && son.normaliser && typeof mtNormaliser === 'function') out = mtNormaliser(out);
  return out;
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
