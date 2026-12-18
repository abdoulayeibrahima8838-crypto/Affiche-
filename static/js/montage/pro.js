/* Montage vidéo — outils « pro » (Premiere, CapCut) : suppression avec décalage, vides, glisser le contenu,
   déplacer la coupe, coupes en J et L, son dissocié, repères, pistes (verrou, muet, solo), vumètre,
   copier/coller les attributs, arrêt sur image, lecture inversée, courbes de vitesse, groupes de clips,
   rythme de la musique, effets vidéo tendance, voix modifiée, arrière-plan de la toile, détourage de personne. */

/* ---------------------------------------------------------------- courbes de vitesse */
const MT_RAMPES = {
  montee: { nom: 'Montée', pts: [[0, 1], [0.6, 1], [1, 2.6]] },
  descente: { nom: 'Descente', pts: [[0, 2.4], [0.5, 1], [1, 0.5]] },
  flash: { nom: 'Flash', pts: [[0, 1], [0.35, 3], [0.5, 0.35], [0.7, 0.35], [1, 1]] },
  heros: { nom: 'Héros', pts: [[0, 1.6], [0.4, 0.3], [0.6, 0.3], [1, 1.6]] },
  pulsation: { nom: 'Pulsation', pts: [[0, 0.6], [0.25, 2], [0.5, 0.6], [0.75, 2], [1, 0.6]] },
};
function mtVitesseRampe(c, p) { // vitesse au point p (0..1) de la partie source
  const pts = (c.rampe && c.rampe.pts) || [[0, 1], [1, 1]];
  if (p <= pts[0][0]) return pts[0][1]; const z = pts[pts.length - 1]; if (p >= z[0]) return z[1];
  for (let i = 0; i < pts.length - 1; i++) { const a = pts[i], b = pts[i + 1]; if (p >= a[0] && p <= b[0]) { const u = (p - a[0]) / Math.max(1e-6, b[0] - a[0]), e = u * u * (3 - 2 * u); return a[1] + (b[1] - a[1]) * e; } }
  return 1;
}
const mtRampesCache = new Map();
function mtRampeTable(c) {
  const S = Math.max(0.05, c.fin - c.debut), cle = c.id + JSON.stringify(c.rampe) + S;
  const deja = mtRampesCache.get(c.id); if (deja && deja.cle === cle) return deja;
  const N = 240, ts = new Float32Array(N + 1); let t = 0;
  for (let i = 1; i <= N; i++) { const p = (i - 0.5) / N; t += (S / N) / Math.max(0.1, mtVitesseRampe(c, p)); ts[i] = t; }
  const tab = { cle, S, D: t, ts, N }; mtRampesCache.set(c.id, tab); return tab;
}
function mtSourceRampe(c, tau) { // temps de sortie tau (depuis le début du clip) → temps dans la source
  const T = mtRampeTable(c); if (tau <= 0) return c.debut; if (tau >= T.D) return c.fin;
  let a = 0, b = T.N; while (b - a > 1) { const m = (a + b) >> 1; if (T.ts[m] < tau) a = m; else b = m; }
  const u = (tau - T.ts[a]) / Math.max(1e-6, T.ts[b] - T.ts[a]);
  return c.debut + (a + u) / T.N * T.S;
}
const mtARampe = c => c && c.type === 'video' && c.rampe && c.rampe.pts && c.rampe.pts.length > 1;
const _mtDureeClipBase = mtDureeClip;
mtDureeClip = function (c) { return mtARampe(c) ? mtRampeTable(c).D : _mtDureeClipBase(c); };
const _mtClipsABase = mtClipsA;
mtClipsA = function (t) {
  return mtPlacement().filter(x => t >= x.debut && t <= x.fin).map(x => ({ c: x.c, local: x.c.type === 'image' ? 0 : mtARampe(x.c) ? mtSourceRampe(x.c, t - x.debut) : x.c.debut + (t - x.debut) * (x.c.vitesse || 1) }));
};
const _mtTicBase = mtTic;
mtTic = function (now) {
  _mtTicBase(now);
  if (!MT.lecture) return;
  for (const x of mtPlacement()) if (mtARampe(x.c) && MT.t >= x.debut && MT.t < x.fin) {
    const v = mtVids.get(x.c.id); if (v) v.playbackRate = Math.max(0.1, Math.min(4, mtVitesseRampe(x.c, (mtSourceRampe(x.c, MT.t - x.debut) - x.c.debut) / Math.max(0.05, x.c.fin - x.c.debut))));
  }
};

/* ---------------------------------------------------------------- suppression avec décalage, vides */
function mtDecalerApres(t0, d, sauf) { // recule (d > 0) tout ce qui commence après t0
  const P = MT.proj;
  for (const o of [...P.textes, ...P.elements, ...(P.incrustations || []), ...(P.graphismes || []), ...(P.effets_video || [])]) {
    if (o === sauf) continue;
    if (o.debut >= t0 - 0.001) { o.debut -= d; o.fin -= d; } else if (o.fin > t0) o.fin = Math.max(o.debut + 0.2, o.fin - Math.min(d, o.fin - t0));
  }
  for (const a of P.audios) if (a !== sauf && a.debut >= t0 - 0.001 && !a.lien) a.debut = Math.max(0, a.debut - d);
  for (const s of P.sous_titres.segments || []) if (s.debut >= t0 - 0.001) { s.debut -= d; s.fin -= d; }
  for (const m of P.marqueurs || []) if (m.t >= t0) m.t -= d;
}
function mtSupprimerDecalage() {
  const s = MT.sel, o = mtObjetSel(); if (!s || !o) return; mtMemo();
  if (s.type === 'clip') {
    const x = mtPlacement().find(p => p.c.id === o.id), d = x.fin - x.debut;
    // ce qui était posé sur ce clip disparaît avec lui ; le reste recule
    const P = MT.proj, dedans = q => q.debut >= x.debut - 0.001 && q.fin <= x.fin + 0.001;
    for (const k of ['textes', 'elements', 'incrustations', 'graphismes', 'effets_video']) if (P[k]) P[k] = P[k].filter(q => !dedans(q));
    P.audios = P.audios.filter(a => a.lien !== o.id);
    P.clips.splice(P.clips.indexOf(o), 1);
    mtDecalerApres(x.fin, d);
  } else {
    const liste = mtListe(s.type), d = (o.fin ?? (o.debut + (o.src_fin - o.src_debut))) - o.debut, t0 = o.fin ?? (o.debut + d);
    liste.splice(liste.indexOf(o), 1);
    for (const q of liste) if (q.debut >= t0 - 0.001) { q.debut -= d; if (q.fin !== undefined) q.fin -= d; }
  }
  MT.sel = null; mtFermerPanneau(); mtApresChangement(); toast('Supprimé : la suite a reculé.');
}
function mtSupprimerVides(type) { // resserre une piste : chaque élément commence à la fin du précédent
  const liste = (type === 'musique' || type === 'voix' || type === 'effet') ? MT.proj.audios.filter(a => a.genre === type) : mtListe(type);
  if (!liste || liste.length < 1) return 0; mtMemo();
  const fin = o => o.fin ?? (o.debut + (o.src_fin - o.src_debut)); let t = 0, n = 0;
  for (const o of [...liste].sort((a, b) => a.debut - b.debut)) { if (o.debut > t + 0.05) { const d = o.debut - t; o.debut -= d; if (o.fin !== undefined) o.fin -= d; n++; } t = fin(o); }
  mtApresChangement(); return n;
}

/* ---------------------------------------------------------------- glisser le contenu, déplacer la coupe */
function mtGlisserContenu(c, delta) { // garde la durée, montre une autre partie de la vidéo
  const m = MT.medias.get(c.media) || {}, d = c.fin - c.debut, max = (m.duree || c.fin) - d;
  const n = Math.max(0, Math.min(max, c.debut + delta)); c.debut = n; c.fin = n + d;
}
function mtDeplacerCoupe(c, delta) { // coupe entre c et le clip suivant (édition « roll »)
  const cl = MT.proj.clips, i = cl.indexOf(c), b = cl[i + 1]; if (!b) return false;
  const ma = MT.medias.get(c.media) || {}, mb = MT.medias.get(b.media) || {};
  let d = delta;
  if (c.type === 'image') d = Math.max(0.3 - c.duree, d); else d = Math.max(c.debut + 0.2 - c.fin, Math.min((ma.duree || c.fin) - c.fin, d));
  if (b.type === 'image') d = Math.min(b.duree - 0.3, d); else d = Math.max(-b.debut, Math.min(b.fin - 0.2 - b.debut, d));
  if (c.type === 'image') c.duree += d; else c.fin += d * (c.vitesse || 1);
  if (b.type === 'image') b.duree -= d; else b.debut += d * (b.vitesse || 1);
  return true;
}

/* ---------------------------------------------------------------- son dissocié */
function mtDissocierSon(c) {
  if (c.type !== 'video') return null; const x = mtPlacement().find(p => p.c.id === c.id); if (!x) return null;
  const a = { id: mtId(), media: c.media, nom: 'Son du clip', genre: 'voix', lien: c.id, debut: x.debut, src_debut: c.debut, src_fin: c.fin, volume: c.volume ?? 1, fondu_in: 0, fondu_out: 0 };
  MT.proj.audios.push(a); c.muet = true; c.son_dissocie = a.id; return a;
}
function mtAssocierSon(c) {
  MT.proj.audios = MT.proj.audios.filter(a => a.lien !== c.id); c.muet = false; delete c.son_dissocie;
}

/* ---------------------------------------------------------------- repères */
function mtAjouterRepere(t, nom, genre = 'repere') { MT.proj.marqueurs = MT.proj.marqueurs || []; const m = { id: mtId(), t: +t.toFixed(3), nom: nom || '', genre }; MT.proj.marqueurs.push(m); MT.proj.marqueurs.sort((a, b) => a.t - b.t); return m; }
function mtRepereVoisin(sens) { const l = (MT.proj.marqueurs || []).map(m => m.t); const r = sens > 0 ? l.find(t => t > MT.t + 0.02) : [...l].reverse().find(t => t < MT.t - 0.02); if (r !== undefined) { MT.t = r; mtSuivreFrise(); mtCaler(); } }

/* ---------------------------------------------------------------- pistes : verrou, muet, solo */
const MT_PISTES = { clips: 'Vidéo', incrustations: 'Incrustations', textes: 'Textes', elements: 'Éléments', graphismes: 'Titres', musique: 'Musique', voix: 'Voix', effet: 'Effets sonores' };
function mtEtatPiste(k) { MT.proj.etat_pistes = MT.proj.etat_pistes || {}; return MT.proj.etat_pistes[k] = MT.proj.etat_pistes[k] || { verrou: false, muet: false, solo: false }; }
const _mtPisteBase = mtPiste;
mtPiste = function (k) {
  const e = (MT.proj.etat_pistes || {});
  const solos = ['clips', 'incrustations', 'musique', 'voix', 'effet'].filter(n => e[n] && e[n].solo);
  if ((e[k] || {}).muet) return 0;
  if (solos.length && !solos.includes(k)) return 0;
  return _mtPisteBase(k);
};
function mtPisteDe(type, o) {
  if (type === 'clip') return 'clips'; if (type === 'audio') return o && o.genre === 'voix' ? 'voix' : o && o.genre === 'effet' ? 'effet' : 'musique';
  return { incrustation: 'incrustations', texte: 'textes', element: 'elements', graphisme: 'graphismes' }[type] || null;
}
function mtPisteVerrouillee(type, id) { const o = mtTrouver(type, id), k = mtPisteDe(type, o); return !!(k && ((MT.proj.etat_pistes || {})[k] || {}).verrou); }

/* ---------------------------------------------------------------- vumètre (enveloppe du mixage) */
let mtEnv = null;
async function mtCalculerEnveloppe() {
  const D = mtDuree(); if (D <= 0) return null;
  const buf = await mtMixer(D, 8000, 1), d = buf.getChannelData(0), pas = 400, n = Math.ceil(d.length / pas), env = new Float32Array(n);
  for (let i = 0; i < n; i++) { let m = 0; for (let j = i * pas; j < Math.min(d.length, (i + 1) * pas); j++) m = Math.max(m, Math.abs(d[j])); env[i] = m; }
  mtEnv = { env, pas: pas / 8000, cle: JSON.stringify([MT.proj.clips, MT.proj.audios, MT.proj.pistes, MT.proj.etat_pistes]) };
  return mtEnv;
}
function mtDessinerVu() {
  const cv = $('mt-vu'); if (!cv || !mtEnv) return;
  const x = cv.getContext('2d'), W = cv.width, H = cv.height, i = Math.floor(MT.t / mtEnv.pas), v = mtEnv.env[Math.min(mtEnv.env.length - 1, Math.max(0, i))] || 0;
  const db = 20 * Math.log10(Math.max(1e-4, v)), p = Math.max(0, Math.min(1, (db + 48) / 48));
  x.clearRect(0, 0, W, H); x.fillStyle = '#1c2230'; x.fillRect(0, 0, W, H);
  const g = x.createLinearGradient(0, 0, W, 0); g.addColorStop(0, '#3DD68C'); g.addColorStop(0.75, '#F4B740'); g.addColorStop(0.95, '#E3141F');
  x.fillStyle = g; x.fillRect(0, 0, W * p, H); x.fillStyle = 'rgba(255,255,255,.5)'; x.fillRect(W * 0.95, 0, 1, H);
  cv.title = isFinite(db) ? db.toFixed(0) + ' dB' : '';
}

/* ---------------------------------------------------------------- copier / coller les attributs */
const MT_ATTRIBUTS = ['filtre', 'reglages', 'couleur', 'kf', 'transition', 'vitesse', 'rampe', 'volume', 'voix_effet', 'masque', 'fusion', 'lueur', 'ombre_portee', 'cadrage', 'zoom', 'expr', 'flou_mvt'];
function mtCopierAttributs(o) { MT.presse = JSON.parse(JSON.stringify(Object.fromEntries(MT_ATTRIBUTS.filter(k => o[k] !== undefined).map(k => [k, o[k]])))); }
function mtCollerAttributs(cibles, choix) {
  if (!MT.presse) return 0; mtMemo(); let n = 0;
  for (const o of cibles) { for (const k of choix || Object.keys(MT.presse)) if (MT.presse[k] !== undefined) o[k] = JSON.parse(JSON.stringify(MT.presse[k])); n++; }
  mtApresChangement(); return n;
}

/* ---------------------------------------------------------------- arrêt sur image */
async function mtImageVideo(m, t, max = 1920) {
  const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.src = m.url;
  await new Promise(ok => { v.onloadeddata = ok; v.onerror = ok; setTimeout(ok, 6000); });
  await new Promise(ok => { v.onseeked = ok; v.currentTime = Math.max(0, Math.min((m.duree || t) - 0.04, t)); setTimeout(ok, 5000); });
  const k = Math.min(1, max / Math.max(v.videoWidth || 1, v.videoHeight || 1)), cv = document.createElement('canvas');
  cv.width = Math.max(2, Math.round((v.videoWidth || 2) * k)); cv.height = Math.max(2, Math.round((v.videoHeight || 2) * k)); cv.getContext('2d').drawImage(v, 0, 0, cv.width, cv.height);
  v.removeAttribute('src'); v.load();
  return await new Promise(ok => cv.toBlob(ok, 'image/jpeg', 0.92));
}
async function mtArretSurImage(duree = 2) {
  const P = mtPlacement(), x = P.find(p => MT.t >= p.debut && MT.t < p.fin && p.c.type === 'video'); if (!x) { toast('Placez la tête de lecture sur une vidéo.'); return; }
  const c = x.c, local = mtClipsA(MT.t).find(y => y.c.id === c.id).local;
  const blob = await mtImageVideo(MT.medias.get(c.media), local); const m = await mtAjouterMedia(blob, 'Arrêt sur image', 'image');
  mtMemo(); const i = MT.proj.clips.indexOf(c);
  const r = MT.t - x.debut, n = JSON.parse(JSON.stringify(c)); n.id = mtId();
  if (r > 0.15 && x.fin - MT.t > 0.15) { const coupe = c.debut + r * (c.vitesse || 1); n.debut = coupe; c.fin = coupe; n.transition = { ...c.transition }; c.transition = { type: 'aucune', duree: 0.5 }; }
  const fige = { ...mtNouveauClip(m), duree, kenburns: false, filtre: c.filtre, reglages: { ...(c.reglages || {}) }, couleur: c.couleur ? JSON.parse(JSON.stringify(c.couleur)) : undefined, cadrage: c.cadrage, zoom: c.zoom, dx: c.dx, dy: c.dy, rotation: c.rotation };
  if (r > 0.15 && x.fin - MT.t > 0.15) MT.proj.clips.splice(i + 1, 0, fige, n); else MT.proj.clips.splice(r <= 0.15 ? i : i + 1, 0, fige);
  mtDecalerApres(MT.t, -duree); MT.sel = { type: 'clip', id: fige.id }; mtApresChangement();
}

/* ---------------------------------------------------------------- lecture inversée (nouvelle vidéo fabriquée dans le téléphone) */
async function mtInverserClip(c, progres) {
  const m = MT.medias.get(c.media); if (!m || c.type !== 'video') return;
  const S = c.fin - c.debut; if (S > 30) throw new Error('Inversez un passage de 30 s au plus : scindez d\'abord le clip.');
  const k = Math.min(1, 720 / Math.min(m.l || 720, m.h || 720)), L = Math.round((m.l || 1280) * k / 2) * 2, H = Math.round((m.h || 720) * k / 2) * 2;
  const IPS = 30, vc = await mtCodecVideo(L, H, IPS); if (!vc || typeof Mp4Muxer === 'undefined') throw new Error('Ce téléphone ne sait pas fabriquer la vidéo inversée.');
  const ac = await mtCodecAudio();
  let son = null; try { son = await mtDecoder(m); } catch (e) { son = null; }
  const muxer = new Mp4Muxer.Muxer({ target: new Mp4Muxer.ArrayBufferTarget(), fastStart: 'in-memory', firstTimestampBehavior: 'offset',
    video: { codec: vc.muxe, width: L, height: H, frameRate: IPS }, ...(ac && son ? { audio: { codec: ac.muxe, numberOfChannels: 2, sampleRate: 48000 } } : {}) });
  let err = null;
  const venc = new VideoEncoder({ output: (ch, meta) => muxer.addVideoChunk(ch, meta), error: e => { err = e; } }); venc.configure(vc.cfg);
  if (ac && son) { // son à l'envers, rééchantillonné à 48 kHz stéréo
    const ctx = new OfflineAudioContext(2, Math.max(1, Math.ceil(S * 48000)), 48000), s = ctx.createBufferSource(); s.buffer = son; s.connect(ctx.destination); s.start(0, c.debut, S);
    const r = await ctx.startRendering(), g = r.getChannelData(0).slice().reverse(), d = r.getChannelData(1).slice().reverse();
    const aenc = new AudioEncoder({ output: (ch, meta) => muxer.addAudioChunk(ch, meta), error: e => { err = e; } }); aenc.configure(ac.cfg);
    for (let i = 0; i < g.length; i += 1024) { const n = Math.min(1024, g.length - i), data = new Float32Array(n * 2); data.set(g.subarray(i, i + n), 0); data.set(d.subarray(i, i + n), n);
      const ad = new AudioData({ format: 'f32-planar', sampleRate: 48000, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round(i / 48000 * 1e6), data }); aenc.encode(ad); ad.close(); }
    await aenc.flush(); aenc.close();
  }
  const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.src = m.url;
  await new Promise(ok => { v.onloadeddata = ok; setTimeout(ok, 5000); });
  const cv = document.createElement('canvas'); cv.width = L; cv.height = H; const x = cv.getContext('2d', { alpha: false });
  const N = Math.max(1, Math.round(S * IPS));
  for (let i = 0; i < N; i++) {
    if (err) throw err;
    await mtChercher(v, Math.max(0, c.fin - (i + 0.5) / IPS)); x.drawImage(v, 0, 0, L, H);
    const fr = new VideoFrame(cv, { timestamp: Math.round(i / IPS * 1e6), duration: Math.round(1e6 / IPS) }); venc.encode(fr, { keyFrame: i % 60 === 0 }); fr.close();
    while (venc.encodeQueueSize > 4) await new Promise(r => setTimeout(r, 5));
    if (progres && i % 5 === 0) progres(i / N);
  }
  await venc.flush(); venc.close(); muxer.finalize(); v.removeAttribute('src'); v.load();
  const nv = await mtAjouterMedia(new Blob([muxer.target.buffer], { type: 'video/mp4' }), (m.nom || 'vidéo') + ' (inversée)', 'video');
  mtMemo(); c.media = nv.id; c.debut = 0; c.fin = nv.duree; c.inverse = !c.inverse; delete c.rampe;
  mtVids.delete(c.id); mtApresChangement();
}

/* ---------------------------------------------------------------- groupes de clips (séquence imbriquée simplifiée) */
function mtGrouperAvecSuivant(c) {
  const cl = MT.proj.clips, i = cl.indexOf(c), b = cl[i + 1]; if (!b) return false;
  const g = c.groupe || b.groupe || mtId(); for (const x of cl) if (x.groupe && (x.groupe === c.groupe || x.groupe === b.groupe)) x.groupe = g; c.groupe = g; b.groupe = g; return true;
}
function mtDegrouper(c) { const g = c.groupe; if (!g) return; for (const x of MT.proj.clips) if (x.groupe === g) delete x.groupe; }
function mtMembresGroupe(c) { return c && c.groupe ? MT.proj.clips.filter(x => x.groupe === c.groupe) : [c]; }
/* après un déplacement, les clips d'un groupe restent ensemble et dans leur ordre */
function mtRassemblerGroupes() {
  const cl = MT.proj.clips, vus = new Set(), out = [];
  for (const c of cl) { if (c.groupe) { if (vus.has(c.groupe)) continue; vus.add(c.groupe); out.push(...cl.filter(x => x.groupe === c.groupe)); } else out.push(c); }
  MT.proj.clips = out;
}
const _mtDeplacerClipBase = mtDeplacerClip;
mtDeplacerClip = function (sens) {
  const o = mtObjetSel(); if (!o || !o.groupe) return _mtDeplacerClipBase(sens);
  const cl = MT.proj.clips, membres = mtMembresGroupe(o), i0 = cl.indexOf(membres[0]), i1 = cl.indexOf(membres[membres.length - 1]);
  const j = sens < 0 ? i0 - 1 : i1 + 1; if (j < 0 || j >= cl.length) return;
  mtMemo(); const [voisin] = cl.splice(j, 1); cl.splice(sens < 0 ? i1 : i0, 0, voisin); mtApresChangement();
};
const _mtApresChangementBase = mtApresChangement;
mtApresChangement = function () { if (MT.proj && MT.proj.clips.some(c => c.groupe)) mtRassemblerGroupes(); _mtApresChangementBase(); };

/* ---------------------------------------------------------------- rythme de la musique (temps forts) */
async function mtDetecterRythme(a) {
  const m = MT.medias.get(a.media); const buf = await mtDecoder(m); if (!buf) return [];
  const taux = buf.sampleRate, ch = buf.getChannelData(0), hop = Math.round(taux * 0.0116), deb = Math.floor(a.src_debut * taux), fin = Math.min(ch.length, Math.floor(a.src_fin * taux));
  // énergie des basses (filtre passe-bas simple) par tranche, puis montée d'énergie (flux)
  const e = []; let lp = 0;
  for (let i = deb; i < fin; i += hop) { let s = 0; for (let j = i; j < Math.min(fin, i + hop); j++) { lp += 0.08 * (ch[j] - lp); s += lp * lp; } e.push(Math.sqrt(s / hop)); }
  const flux = e.map((v, i) => Math.max(0, v - (e[i - 1] || 0)));
  const pics = []; const fen = 20;
  for (let i = 1; i < flux.length - 1; i++) {
    let moy = 0, n = 0; for (let j = Math.max(0, i - fen); j < Math.min(flux.length, i + fen); j++) { moy += flux[j]; n++; } moy /= n;
    if (flux[i] > moy * 1.6 + 1e-4 && flux[i] >= flux[i - 1] && flux[i] >= flux[i + 1]) { const t = i * hop / taux; if (!pics.length || t - pics[pics.length - 1] > 0.25) pics.push(t); }
  }
  // régularise : tempo par l'écart le plus fréquent
  if (pics.length > 4) {
    const ecarts = pics.slice(1).map((t, i) => t - pics[i]).filter(d => d > 0.25 && d < 1.5).sort((x, y) => x - y);
    const T = ecarts[Math.floor(ecarts.length / 2)] || 0.5, out = []; let t = pics[0];
    while (t < (fin - deb) / taux) { const p = pics.find(q => Math.abs(q - t) < T * 0.25); out.push(p !== undefined ? p : t); t = (p !== undefined ? p : t) + T; }
    return out.map(t => +(a.debut + t).toFixed(3));
  }
  return pics.map(t => +(a.debut + t).toFixed(3));
}
function mtCalerSurRythme() { // déplace chaque coupe vers le temps fort le plus proche
  const temps = (MT.proj.marqueurs || []).filter(m => m.genre === 'rythme').map(m => m.t); if (!temps.length) return 0;
  mtMemo(); let n = 0;
  for (let i = 0; i < MT.proj.clips.length - 1; i++) {
    const P = mtPlacement(), x = P[i]; let best = null, d = Infinity;
    for (const t of temps) if (Math.abs(t - x.fin) < d && t > x.debut + 0.3) { d = Math.abs(t - x.fin); best = t; }
    if (best === null || d < 0.02 || d > 1.2) continue;
    if (mtDeplacerCoupe(x.c, best - x.fin)) n++;
  }
  mtApresChangement(); return n;
}
function mtCouperAuRythme(c) {
  const x = mtPlacement().find(p => p.c.id === c.id); if (!x) return 0;
  const temps = (MT.proj.marqueurs || []).filter(m => m.genre === 'rythme' && m.t > x.debut + 0.3 && m.t < x.fin - 0.3).map(m => m.t);
  if (!temps.length) return 0; mtMemo();
  for (const t of temps.reverse()) if (typeof mtScinderA === 'function') mtScinderA(t);
  mtApresChangement(); return temps.length;
}

/* ---------------------------------------------------------------- effets vidéo tendance */
const MT_EFFETS_VIDEO = { zoom: 'Zoom pulsé', flash: 'Flash', glitch: 'Glitch', rvb: 'RVB décalé', vhs: 'VHS', flou: 'Flou d\'objectif', secousse: 'Secousse', nb: 'Noir et blanc', grain: 'Grain' };
const mtCvEffet = [document.createElement('canvas'), document.createElement('canvas'), document.createElement('canvas')];
function mtCopieEffet(i, src, L, H) { const c = mtCvEffet[i]; if (c.width !== L || c.height !== H) { c.width = L; c.height = H; } const x = c.getContext('2d'); x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'copy'; x.drawImage(src, 0, 0); x.globalCompositeOperation = 'source-over'; return c; }
function mtPulsation(t, f = 2) { // temps forts : repères du rythme s'il y en a, sinon f par seconde
  const r = (MT.proj.marqueurs || []).filter(m => m.genre === 'rythme').map(m => m.t);
  let dt; if (r.length) { const avant = r.filter(x => x <= t); dt = avant.length ? t - avant[avant.length - 1] : 9; } else dt = t % (1 / f);
  return Math.exp(-dt * 7);
}
function mtDessinerEffetsVideo(ctx, L, H, t) {
  const ef = (MT.proj.effets_video || []).filter(e => t >= e.debut && t < e.fin); if (!ef.length) return;
  for (const e of ef) {
    const f = e.force ?? 1, tl = t - e.debut, src = ctx.canvas;
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (e.type === 'zoom') { const k = 1 + 0.09 * f * mtPulsation(t), img = mtCopieEffet(0, src, L, H); ctx.drawImage(img, L / 2 - L * k / 2, H / 2 - H * k / 2, L * k, H * k); }
    else if (e.type === 'flash') { ctx.fillStyle = '#FFFFFF'; ctx.globalAlpha = Math.min(1, 0.85 * f) * mtPulsation(t, 1.5); ctx.fillRect(0, 0, L, H); }
    else if (e.type === 'secousse') { const img = mtCopieEffet(0, src, L, H), a = L * 0.02 * f, g = Math.floor(t * 24); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, L, H); ctx.translate(L / 2, H / 2); ctx.rotate((mtAlea(g + 5) - 0.5) * 0.03 * f); ctx.drawImage(img, -L / 2 + (mtAlea(g) - 0.5) * a * 2 - a * 0.5, -H / 2 + (mtAlea(g + 1) - 0.5) * a * 2 - a * 0.5, L + a, H + a); }
    else if (e.type === 'glitch') { const img = mtCopieEffet(0, src, L, H), g = Math.floor(t * 12);
      if (mtAlea(g + 17) < 0.6 * f) { for (let i = 0; i < 7; i++) { const y = mtAlea(i + g * 13) * H, h = H * (0.01 + 0.07 * mtAlea(i + g)), dx = (mtAlea(i + g * 7) - 0.5) * L * 0.18 * f; ctx.drawImage(img, 0, y, L, h, dx, y, L, h); }
        ctx.globalCompositeOperation = 'screen'; ctx.globalAlpha = 0.35; ctx.drawImage(img, L * 0.01 * f, 0); } }
    else if (e.type === 'rvb') { const img = mtCopieEffet(0, src, L, H), d = L * 0.006 * f * (1 + mtPulsation(t)); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, L, H);
      [['#FF0000', -d], ['#00FF00', 0], ['#0000FF', d]].forEach(([coul, dx], i) => { const c = mtCopieEffet(1 + (i % 2), img, L, H), x = c.getContext('2d'); x.globalCompositeOperation = 'multiply'; x.fillStyle = coul; x.fillRect(0, 0, L, H); x.globalCompositeOperation = 'source-over'; ctx.globalCompositeOperation = 'lighter'; ctx.drawImage(c, dx, 0); }); }
    else if (e.type === 'vhs') { const img = mtCopieEffet(0, src, L, H);
      ctx.globalCompositeOperation = 'screen'; ctx.globalAlpha = 0.25 * f; ctx.drawImage(img, L * 0.006, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
      ctx.fillStyle = 'rgba(0,0,0,.18)'; for (let y = 0; y < H; y += Math.max(2, Math.round(H / 240))) ctx.fillRect(0, y, L, Math.max(1, H / 600));
      const by = ((tl * 0.3) % 1) * H; ctx.fillStyle = 'rgba(255,255,255,.08)'; ctx.fillRect(0, by, L, H * 0.04);
      for (let i = 0; i < 120 * f; i++) { const g = Math.floor(t * 30) * 131 + i; ctx.fillStyle = `rgba(255,255,255,${0.15 * mtAlea(g + 2)})`; ctx.fillRect(mtAlea(g) * L, mtAlea(g + 1) * H, L / 300, H / 600); } }
    else if (e.type === 'flou') { const img = mtCopieEffet(0, src, L, H), r = Math.round(Math.min(L, H) / 70 * f);
      if ('filter' in ctx) { ctx.filter = `blur(${r}px)`; ctx.drawImage(img, 0, 0); ctx.filter = 'none'; } else { const p = mtCopieEffet(1, img, Math.max(2, Math.round(L / 12)), Math.max(2, Math.round(H / 12))); ctx.imageSmoothingEnabled = true; ctx.drawImage(p, 0, 0, L, H); }
      const vg = ctx.createRadialGradient(L / 2, H / 2, Math.min(L, H) * 0.2, L / 2, H / 2, Math.max(L, H) * 0.7); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, `rgba(0,0,0,${0.5 * f})`); ctx.fillStyle = vg; ctx.fillRect(0, 0, L, H); }
    else if (e.type === 'nb') { ctx.globalCompositeOperation = 'saturation'; ctx.fillStyle = '#808080'; ctx.globalAlpha = Math.min(1, f); ctx.fillRect(0, 0, L, H); }
    else if (e.type === 'grain') { const g = Math.floor(t * 24) * 977; ctx.globalAlpha = 0.5 * f; for (let i = 0; i < 400; i++) { ctx.fillStyle = mtAlea(g + i * 3) > 0.5 ? 'rgba(255,255,255,.18)' : 'rgba(0,0,0,.22)'; ctx.fillRect(mtAlea(g + i) * L, mtAlea(g + i + 1) * H, L / 400 + 1, H / 400 + 1); } }
    ctx.restore();
  }
}

/* ---------------------------------------------------------------- voix modifiée (export et écoute) */
const MT_VOIX_EFFETS = { aucune: 'Normale', aigu: 'Aiguë', grave: 'Grave', robot: 'Robot', echo: 'Écho', radio: 'Radio', mega: 'Mégaphone' };
const mtVoixCache = new Map();
function mtChangerHauteur(buf, facteur) { // hauteur changée, durée gardée (grains superposés)
  const cle = buf.length + ':' + buf.sampleRate + ':' + facteur; if (mtVoixCache.has(cle) && mtVoixCache.get(cle).src === buf) return mtVoixCache.get(cle).out;
  const sr = buf.sampleRate, G = Math.round(sr * 0.05), H = G >> 1, win = new Float32Array(G); for (let i = 0; i < G; i++) win[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (G - 1));
  const out = new AudioBuffer({ length: buf.length, numberOfChannels: buf.numberOfChannels, sampleRate: sr });
  for (let c = 0; c < buf.numberOfChannels; c++) {
    const x = buf.getChannelData(c), y = out.getChannelData(c);
    for (let p = 0; p + G < x.length; p += H) for (let i = 0; i < G; i++) { const s = p + i * facteur, k = Math.floor(s), f = s - k; if (k + 1 >= x.length) break; y[p + i] += (x[k] * (1 - f) + x[k + 1] * f) * win[i]; }
  }
  mtVoixCache.set(cle, { src: buf, out }); if (mtVoixCache.size > 8) mtVoixCache.delete(mtVoixCache.keys().next().value);
  return out;
}
/* branche l'effet de voix entre une source et la sortie (contexte hors ligne) */
function mtBrancherVoix(ctx, entree, effet, t0, duree) {
  if (!effet || effet === 'aucune' || effet === 'aigu' || effet === 'grave') return entree;
  let n = entree;
  if (effet === 'robot') { const g = ctx.createGain(); g.gain.value = 0; const o = ctx.createOscillator(); o.frequency.value = 55; o.connect(g.gain); o.start(t0); o.stop(t0 + duree + 0.1); n.connect(g); const d = ctx.createDelay(); d.delayTime.value = 0.012; const m = ctx.createGain(); m.gain.value = 0.6; g.connect(d).connect(m); const s = ctx.createGain(); g.connect(s); m.connect(s); return s; }
  if (effet === 'echo') { const s = ctx.createGain(); n.connect(s); const d = ctx.createDelay(1); d.delayTime.value = 0.28; const fb = ctx.createGain(); fb.gain.value = 0.42; n.connect(d); d.connect(fb).connect(d); d.connect(s); return s; }
  if (effet === 'radio' || effet === 'mega') {
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = effet === 'mega' ? 1500 : 1800; bp.Q.value = effet === 'mega' ? 1.4 : 0.8;
    const ws = ctx.createWaveShaper(), k = effet === 'mega' ? 18 : 6, cur = new Float32Array(1024); for (let i = 0; i < 1024; i++) { const x = i / 512 - 1; cur[i] = (1 + k) * x / (1 + k * Math.abs(x)); } ws.curve = cur;
    n.connect(bp).connect(ws); const g = ctx.createGain(); g.gain.value = 0.7; ws.connect(g); return g;
  }
  return n;
}

/* ---------------------------------------------------------------- arrière-plan de la toile */
const MT_TOILES = { flou: 'Flou', couleur: 'Couleur', motif: 'Motif' };
const MT_MOTIFS = { points: 'Points', rayures: 'Rayures', damier: 'Damier', degrade: 'Dégradé' };
function mtDessinerToile(ctx, L, H) {
  const t = MT.proj.toile || {}, a = MT.proj.fond || '#000000', b = t.couleur2 || '#F4B740', M = Math.min(L, H);
  ctx.save(); ctx.fillStyle = a; ctx.fillRect(0, 0, L, H); ctx.fillStyle = b; ctx.globalAlpha = 0.35;
  if (t.motif === 'rayures') { ctx.translate(L / 2, H / 2); ctx.rotate(-Math.PI / 4); const p = M / 14, R = Math.hypot(L, H); for (let x = -R; x < R; x += p * 2) ctx.fillRect(x, -R, p, 2 * R); }
  else if (t.motif === 'damier') { const p = M / 10; for (let y = 0; y < H; y += p) for (let x = 0; x < L; x += p) if ((Math.floor(x / p) + Math.floor(y / p)) % 2) ctx.fillRect(x, y, p, p); }
  else if (t.motif === 'degrade') { ctx.globalAlpha = 1; const g = ctx.createLinearGradient(0, 0, L, H); g.addColorStop(0, a); g.addColorStop(1, b); ctx.fillStyle = g; ctx.fillRect(0, 0, L, H); }
  else { const p = M / 18; for (let y = p / 2; y < H; y += p) for (let x = p / 2; x < L; x += p) { ctx.beginPath(); ctx.arc(x, y, p * 0.14, 0, 7); ctx.fill(); } }
  ctx.restore();
}

/* ---------------------------------------------------------------- détourage de personne en vidéo (dans le téléphone) */
const mtCvDetour = new Map();
function mtAppliquerDetourage(o, src, u) {
  const det = o.detourage, mm = det && MT.medias.get(det.media); if (!mm || !mm.masques || !mm.masques.length) return src;
  const tSrc = src.currentTime !== undefined && src.videoWidth ? src.currentTime : 0;
  const i = Math.max(0, Math.min(mm.masques.length - 1, Math.round((tSrc - (mm.t0 || 0)) * (mm.ips || 8)))), mask = mm.masques[i]; if (!mask) return src;
  const sw = src.videoWidth || src.width, sh = src.videoHeight || src.height, k = Math.min(1, 960 / Math.max(sw, sh)), w = Math.round(sw * k), h = Math.round(sh * k);
  let c = mtCvDetour.get(o.id); if (!c) { c = document.createElement('canvas'); mtCvDetour.set(o.id, c); }
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  const x = c.getContext('2d'); x.globalCompositeOperation = 'source-over'; x.clearRect(0, 0, w, h); x.drawImage(src, 0, 0, w, h);
  x.globalCompositeOperation = 'destination-in'; x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high'; x.drawImage(mask, 0, 0, w, h); x.globalCompositeOperation = 'source-over';
  return c;
}
async function mtDetourerVideo(o, progres) {
  if (!window.Detourage || !window.Detourage.masque) throw new Error('Détourage indisponible sur ce téléphone.');
  const m = MT.medias.get(o.media); if (!m) throw new Error('Vidéo introuvable.');
  const estClip = MT.proj.clips.includes(o);
  const d0 = m.type === 'image' ? 0 : estClip ? o.debut : (o.src_debut || 0), d1 = m.type === 'image' ? 0 : estClip ? o.fin : d0 + (o.fin - o.debut);
  if (d1 - d0 > 30) throw new Error('Détourez un passage de 30 s au plus : scindez d\'abord le clip.');
  const IPS = 8, frames = [];
  if (o.type === 'image' || m.type === 'image') { frames.push(await window.Detourage.masque(m.img)); }
  else {
    const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.src = m.urlProxy || m.url;
    await new Promise(ok => { v.onloadeddata = ok; setTimeout(ok, 6000); });
    const n = Math.max(1, Math.ceil((d1 - d0) * IPS));
    for (let i = 0; i <= n; i++) { await mtChercher(v, Math.min(m.duree - 0.02, d0 + i / IPS)); frames.push(await window.Detourage.masque(v)); if (progres) progres(i / n); }
    v.removeAttribute('src'); v.load();
  }
  const blobs = await Promise.all(frames.map(f => new Promise(ok => f.toBlob(ok, 'image/png'))));
  const rec = { id: mtId(), type: 'masques', blob: new Blob([]), nom: 'Masques', ips: IPS, t0: d0, frames: blobs };
  await mtStore('medias', 'readwrite', s => s.put(rec));
  const mm = { ...rec, masques: await Promise.all(blobs.map(b => createImageBitmap(b))) }; MT.medias.set(rec.id, mm);
  o.detourage = { media: rec.id };
}
/* chargement des masques d'un projet rouvert */
const _mtPreparerMediaBase = mtPreparerMedia;
mtPreparerMedia = async function (rec) {
  if (rec && rec.type === 'masques') { if (MT.medias.has(rec.id)) return MT.medias.get(rec.id); const m = { ...rec, masques: await Promise.all((rec.frames || []).map(b => createImageBitmap(b))) }; MT.medias.set(rec.id, m); return m; }
  return _mtPreparerMediaBase(rec);
};
const _mtMediasDeBase = mtMediasDe;
mtMediasDe = function (p) { return [..._mtMediasDeBase(p), ...p.clips.filter(c => c.detourage).map(c => c.detourage.media), ...(p.incrustations || []).filter(x => x.detourage).map(x => x.detourage.media)]; };
