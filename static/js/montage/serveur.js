/* Montage vidéo — fonctions du serveur « renforcé » (offre Render payante) :
   mots exacts (sous-titres mot à mot, montage par les mots, euh et répétitions), stabilisation, voix nette.
   Le navigateur reste le moteur du montage : seuls le son ou le passage concerné sont envoyés, puis effacés.
   Plus l'export 2K / 4K quand l'encodeur du téléphone ou de l'ordinateur le permet. */
let mtServeurP = null;
const MT_RENFORCE = 'Disponible avec le serveur renforcé (offre Render Standard ou plus).';
function mtServeur() {
  if (!mtServeurP) mtServeurP = fetch('/capacites').then(r => r.json()).then(j => (MT.serveur = j.serveur || {})).catch(() => (MT.serveur = {}));
  return mtServeurP;
}
async function mtEnvoyer(url, fd) {
  const r = await fetch(url, { method: 'POST', body: fd });
  const json = (r.headers.get('content-type') || '').includes('json');
  if (r.ok && !json) return r;
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.ok === false) throw Object.assign(new Error(j.error || 'Traitement impossible pour le moment.'), { reponse: j, statut: r.status });
  return j;
}

/* ---------------------------------------------------------------- mots exacts */
const MT_LANGUES_MOTS = { fr: 'Français', en: 'Anglais', ha: 'Haoussa', ar: 'Arabe', auto: 'Auto' };
async function mtMotsExacts(langue, progres) {
  const D = mtDuree(); if (D <= 0) throw new Error('Ajoutez d\'abord une vidéo avec du son.');
  progres && progres('Préparation du son…');
  const son = await mtMixer(D, 16000, 1, { voixSeule: true });
  const ch = son.getChannelData(0); let max = 0; for (let i = 0; i < ch.length; i += 64) max = Math.max(max, Math.abs(ch[i]));
  if (max < 0.01) throw new Error('Je n\'entends aucune voix dans ce montage.');
  const MORCEAU = 90, segments = [], hesitations = []; let partiel = false;
  for (let d = 0, k = 0; d < D; d += MORCEAU, k++) {
    const f = Math.min(D, d + MORCEAU);
    progres && progres(`Écoute mot à mot ${k + 1} / ${Math.ceil(D / MORCEAU)}…`);
    const fd = new FormData(); fd.append('audio', mtWav(son, d, f), 'son.wav'); fd.append('duree', String(f - d)); fd.append('langue', langue || 'fr');
    const j = await mtEnvoyer('/montage/mots', fd);
    if (j.partiel) partiel = true;
    const dec = x => +(x + d).toFixed(2);
    for (const s of j.segments || []) segments.push({ id: mtId(), debut: dec(s.debut), fin: dec(s.fin), texte: s.texte, mots: s.mots.map(w => ({ m: w.m, d: dec(w.d), f: dec(w.f), p: w.p })) });
    for (const h of j.hesitations || []) hesitations.push({ ...h, debut: dec(h.debut), fin: dec(h.fin) });
  }
  return { segments, hesitations, partiel };
}
/* intervalles fusionnés (mots voisins coupés ensemble) */
function mtFusionner(ivs, ecart = 0.12) {
  const t = ivs.map(([a, b]) => [+a, +b]).filter(([a, b]) => b > a).sort((x, y) => x[0] - y[0]), out = [];
  for (const iv of t) { const p = out[out.length - 1]; if (p && iv[0] - p[1] <= ecart) p[1] = Math.max(p[1], iv[1]); else out.push(iv); }
  return out;
}
/* coupe des passages et garde les sous-titres mot à mot synchronisés */
function mtCouperMots(intervalles) {
  const ivs = mtFusionner(intervalles); if (!ivs.length) return 0;
  const st = MT.proj.sous_titres, avant = JSON.parse(JSON.stringify(st.segments));
  const dec = t => ivs.reduce((acc, [a, b]) => acc + (t >= b ? b - a : t > a ? t - a : 0), 0);
  const coupe = (d, f) => ivs.some(([a, b]) => d >= a - 0.02 && f <= b + 0.02);
  mtMemo();
  const retire = mtCouperIntervalles(ivs);
  const segs = [];
  for (const s of avant) {
    if (s.mots && s.mots.length) {
      const mots = s.mots.filter(w => !coupe(w.d, w.f)).map(w => ({ ...w, d: +(w.d - dec(w.d)).toFixed(2), f: +(w.f - dec(w.f)).toFixed(2) }));
      if (mots.length) segs.push({ ...s, mots, debut: mots[0].d, fin: mots[mots.length - 1].f, texte: mots.map(w => w.m).join('').replace(/\s+/g, ' ').trim() });
    } else if (!coupe(s.debut, s.fin)) segs.push({ ...s, debut: +(s.debut - dec(s.debut)).toFixed(2), fin: +(s.fin - dec(s.fin)).toFixed(2) });
  }
  st.segments = segs;
  st.hesitations = (st.hesitations || []).filter(h => !coupe(h.debut, h.fin)).map(h => ({ ...h, debut: +(h.debut - dec(h.debut)).toFixed(2), fin: +(h.fin - dec(h.fin)).toFixed(2) }));
  mtApresChangement();
  return retire;
}
function mtPanneauMots() {
  const st = MT.proj.sous_titres, srv = MT.serveur || {};
  const etat = el('p', { class: 'mt-note' }), z = [];
  if (!srv.mots) {
    z.push(mtNote(MT_RENFORCE), mtNote('En attendant : Sous-titres (horaires par phrase) puis Outils IA › « Montage par le texte ».'));
    mtPanneau('Par les mots', ...z); if (!MT.serveur) mtServeur().then(() => { if (MT.serveur.mots) mtPanneauMots(); }); return;
  }
  st.langue_mots = st.langue_mots || 'fr';
  z.push(mtTitre('Langue parlée'), mtPuces(MT_LANGUES_MOTS, st.langue_mots, k => { st.langue_mots = k; }));
  const avecMots = st.segments.some(s => s.mots && s.mots.length);
  const go = mtBouton(avecMots ? 'Réécouter mot à mot' : 'Écouter mot à mot', async () => {
    const r = await mtMotsExacts(st.langue_mots, t => { etat.textContent = t; });
    mtMemo(); st.segments = r.segments; st.hesitations = r.hesitations; if (!['karaoke', 'rebond', 'grossit'].includes(st.style)) st.style = 'karaoke';
    mtApresChangement(); mtPanneauMots();
    toast(r.segments.length ? `${r.segments.reduce((n, s) => n + s.mots.length, 0)} mots placés${r.partiel ? ' (passage trop long : fin non écoutée)' : ''}.` : 'Aucune parole entendue.');
  }, 'btn or');
  z.push(go, etat, mtNote('Seul le son part au serveur (1 point par tranche de 90 s), puis il est effacé. Sous-titres karaoké exacts, au mot près.'));
  if (avecMots) {
    const choisis = new Set(), zone = el('div', { class: 'mt-mots' }), info = el('p', { class: 'mt-note' });
    const tous = st.segments.flatMap(s => (s.mots || []).map(w => ({ w, s })));
    const hes = new Map((st.hesitations || []).map(h => [h.debut.toFixed(2), h]));
    const maj = () => { const ivs = mtFusionner([...choisis].map(i => [tous[i].w.d, tous[i].w.f])); const d = ivs.reduce((a, [x, y]) => a + y - x, 0); info.textContent = choisis.size ? `${choisis.size} mot(s) choisi(s) : ${d.toFixed(1)} s à couper.` : 'Touchez les mots à retirer de la vidéo.'; coupe.disabled = !choisis.size; };
    tous.slice(0, 2000).forEach(({ w }, i) => {
      const h = hes.get(w.d.toFixed(2));
      const b = el('button', { type: 'button', class: 'mt-mot' + (w.p < 0.5 ? ' doute' : '') + (h ? ' hesite' : ''), title: `${mtFmt(w.d)}${h ? ' — ' + (h.genre === 'repetition' ? 'répétition' : 'hésitation') : ''}` }, w.m.trim());
      b.onclick = () => { choisis.has(i) ? choisis.delete(i) : choisis.add(i); b.classList.toggle('on', choisis.has(i)); MT.t = w.d + 0.01; mtSuivreFrise(); mtCaler(); maj(); };
      zone.append(b);
    });
    const nbH = (st.hesitations || []).length;
    const choisirH = el('button', { class: 'mt-puce', type: 'button', onclick: () => {
      tous.forEach(({ w }, i) => { if ((st.hesitations || []).some(h => w.d >= h.debut - 0.02 && w.f <= h.fin + 0.3 && w.d < h.fin)) choisis.add(i); });
      zone.querySelectorAll('.mt-mot').forEach((b, i) => b.classList.toggle('on', choisis.has(i))); maj();
    } }, `Choisir les euh et répétitions (${nbH})`);
    const coupe = mtBouton('Couper les mots choisis', async () => {
      const ivs = [...choisis].map(i => [tous[i].w.d, tous[i].w.f]);
      const d = mtCouperMots(ivs); toast(`${d.toFixed(1)} s retirées ; sous-titres recalés.`); mtPanneauMots();
    }, 'btn or');
    z.push(mtTitre('Montage par les mots'), info, el('div', { class: 'mt-puces' }, choisirH), zone, coupe,
      mtNote('Mots pâles : entendus avec doute, à vérifier. Mots soulignés : hésitations ou répétitions repérées.'));
    maj();
  }
  mtPanneau('Par les mots', ...z);
}

/* ---------------------------------------------------------------- passage vidéo réduit à 720p (avec son) pour l'envoi */
async function mtEncoderPassage(m, debut, fin, hauteur = 720, progres) {
  const S = fin - debut, k = Math.min(1, hauteur / Math.min(m.l || hauteur, m.h || hauteur));
  const L = Math.round((m.l || 1280) * k / 2) * 2, H = Math.round((m.h || 720) * k / 2) * 2, IPS = 30;
  const vc = await mtCodecVideo(L, H, IPS, 2.5e6); if (!vc || typeof Mp4Muxer === 'undefined') throw new Error('Encodeur indisponible.');
  const ac = await mtCodecAudio(); let son = null; try { son = await mtDecoder(m); } catch (e) { son = null; }
  const muxer = new Mp4Muxer.Muxer({ target: new Mp4Muxer.ArrayBufferTarget(), fastStart: 'in-memory', firstTimestampBehavior: 'offset',
    video: { codec: vc.muxe, width: L, height: H, frameRate: IPS }, ...(ac && son ? { audio: { codec: ac.muxe, numberOfChannels: 2, sampleRate: 48000 } } : {}) });
  let err = null;
  const venc = new VideoEncoder({ output: (c, meta) => muxer.addVideoChunk(c, meta), error: e => { err = e; } }); venc.configure(vc.cfg);
  if (ac && son) {
    const ctx = new OfflineAudioContext(2, Math.max(1, Math.ceil(S * 48000)), 48000), s = ctx.createBufferSource(); s.buffer = son; s.connect(ctx.destination); s.start(0, debut, S);
    const r = await ctx.startRendering(), g = r.getChannelData(0), d = r.getChannelData(1);
    const aenc = new AudioEncoder({ output: (c, meta) => muxer.addAudioChunk(c, meta), error: e => { err = e; } }); aenc.configure(ac.cfg);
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
    await mtChercher(v, Math.min(fin - 0.01, debut + i / IPS)); x.drawImage(v, 0, 0, L, H);
    const fr = new VideoFrame(cv, { timestamp: Math.round(i / IPS * 1e6), duration: Math.round(1e6 / IPS) }); venc.encode(fr, { keyFrame: i % 60 === 0 }); fr.close();
    while (venc.encodeQueueSize > 4) await new Promise(r => setTimeout(r, 5));
    if (progres && i % 10 === 0) progres(i / N);
  }
  await venc.flush(); venc.close(); muxer.finalize(); v.removeAttribute('src'); v.load();
  return new Blob([muxer.target.buffer], { type: 'video/mp4' });
}

/* ---------------------------------------------------------------- stabilisation */
const MT_FORCES = { douce: 'Douce', normale: 'Normale', forte: 'Forte' };
/* puces de choix sans effet sur le projet (pas d'entrée dans Annuler) */
function mtChoix(options, actuel, f) {
  const z = el('div', { class: 'mt-puces' });
  for (const [k, v] of Object.entries(options)) z.append(el('button', { class: 'mt-puce' + (k === actuel ? ' on' : ''), type: 'button', onclick: e => { f(k); z.querySelectorAll('.mt-puce').forEach(b => b.classList.toggle('on', b === e.currentTarget)); } }, v));
  return z;
}
async function mtStabiliserClip(c, force, progres) {
  const m = MT.medias.get(c.media); if (!m || c.type !== 'video') throw new Error('Choisissez un clip vidéo.');
  const S = c.fin - c.debut; if (S > 60) throw new Error('Stabilisez un passage de 60 s au plus : scindez d\'abord le clip.');
  let envoi = m.blob, debut = c.debut, fin = c.fin;
  if (!envoi || envoi.size > 24e6) { // vidéo lourde : le passage seul, réduit à 720p dans le téléphone
    try { envoi = await mtEncoderPassage(m, c.debut, c.fin, 720, p => progres && progres(`Préparation ${Math.round(p * 100)} %`)); debut = 0; fin = S; }
    catch (e) { throw new Error('Ce téléphone ne sait pas réduire la vidéo, et elle dépasse 25 Mo : raccourcissez-la ou utilisez un ordinateur.'); }
  }
  if (envoi.size > 24.5e6) throw new Error('Passage trop lourd à envoyer (25 Mo au plus) : raccourcissez-le.');
  progres && progres('Stabilisation sur le serveur…');
  const fd = new FormData(); fd.append('video', envoi, 'passage.mp4'); fd.append('debut', String(debut)); fd.append('fin', String(fin)); fd.append('force', force || 'normale');
  const r = await mtEnvoyer('/montage/stabiliser', fd);
  const nv = await mtAjouterMedia(new Blob([await r.blob()], { type: 'video/mp4' }), (m.nom || 'vidéo') + ' (stabilisée)', 'video');
  mtMemo(); c.media = nv.id; c.debut = 0; c.fin = Math.min(nv.duree, S); c.stabilise = force || 'normale';
  if (c.detourage) delete c.detourage; // les masques suivaient l'ancienne image : à refaire
  mtVids.delete(c.id); mtApresChangement();
  return nv;
}
function mtPanneauStabiliser(c) {
  const srv = MT.serveur || {}, etat = el('p', { class: 'mt-note' });
  if (!srv.stabiliser) { mtPanneau('Stabiliser', mtNote(MT_RENFORCE)); if (!MT.serveur) mtServeur().then(() => { if (MT.serveur.stabiliser) mtPanneauStabiliser(c); }); return; }
  let force = 'normale';
  mtPanneau('Stabiliser', mtTitre('Force'), mtChoix(MT_FORCES, force, k => { force = k; }),
    mtBouton(c.stabilise ? 'Stabiliser à nouveau' : 'Stabiliser ce clip', async () => { await mtStabiliserClip(c, force, t => { etat.textContent = t; }); etat.textContent = ''; toast('Clip stabilisé.'); }, 'btn or'), etat,
    mtNote(`Le passage (60 s au plus) est envoyé (réduit à 720p dans le téléphone si la vidéo dépasse 25 Mo), stabilisé par le serveur (${srv.stabilisation === 'vidstab' ? 'analyse du mouvement en deux passes' : 'stabilisation simple'}) puis remplacé ; Annuler revient à l'original. 2 points.`));
}

/* ---------------------------------------------------------------- voix nette (débruitage serveur) */
async function mtVoixNette(c, force, progres) {
  const m = MT.medias.get(c.media); if (!m || c.type !== 'video') throw new Error('Choisissez un clip vidéo.');
  if ((c.vitesse || 1) !== 1 || c.rampe) throw new Error('Remettez la vitesse à 1× avant de nettoyer la voix.');
  const S = c.fin - c.debut; if (S > 120) throw new Error('Nettoyez un passage de 2 min au plus : scindez d\'abord le clip.');
  progres && progres('Préparation du son…');
  const son = await mtDecoder(m); if (!son) throw new Error('Ce clip n\'a pas de son.');
  const ctx = new OfflineAudioContext(1, Math.max(1, Math.ceil(S * 48000)), 48000), s = ctx.createBufferSource(); s.buffer = son; s.connect(ctx.destination); s.start(0, c.debut, S);
  const brut = await ctx.startRendering();
  progres && progres('Nettoyage sur le serveur…');
  const fd = new FormData(); fd.append('audio', mtWav(brut, 0, S), 'voix.wav'); fd.append('force', force || 'normale');
  const r = await mtEnvoyer('/montage/debruiter', fd);
  const nv = await mtAjouterMedia(new Blob([await r.blob()], { type: 'audio/wav' }), 'Voix nette', 'audio');
  mtMemo(); if (c.son_dissocie) mtAssocierSon(c);
  const x = mtPlacement().find(p => p.c.id === c.id);
  const a = { id: mtId(), media: nv.id, nom: 'Voix nette', genre: 'voix', lien: c.id, debut: x ? x.debut : 0, src_debut: 0, src_fin: Math.min(nv.duree, S), volume: c.volume ?? 1, fondu_in: 0, fondu_out: 0, nette: force || 'normale' };
  MT.proj.audios.push(a); c.muet = true; c.son_dissocie = a.id; mtApresChangement();
  return a;
}
function mtPanneauVoixNette(c) {
  const srv = MT.serveur || {}, etat = el('p', { class: 'mt-note' });
  if (!srv.debruiter) { mtPanneau('Voix nette', mtNote(MT_RENFORCE), mtNote('En attendant : Studio son (réduction de bruit dans le téléphone).')); if (!MT.serveur) mtServeur().then(() => { if (MT.serveur.debruiter) mtPanneauVoixNette(c); }); return; }
  let force = 'normale';
  const nette = c.son_dissocie && (MT.proj.audios.find(a => a.id === c.son_dissocie) || {}).nette;
  mtPanneau('Voix nette', mtTitre('Force'), mtChoix(MT_FORCES, force, k => { force = k; }),
    mtBouton(nette ? 'Nettoyer à nouveau' : 'Nettoyer la voix du clip', async () => { await mtVoixNette(c, force, t => { etat.textContent = t; }); etat.textContent = ''; toast('Voix nettoyée : elle est sur la piste Voix, liée au clip.'); mtPanneauVoixNette(c); }, 'btn or'), etat,
    ...(nette ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); mtAssocierSon(c); mtApresChangement(); mtPanneauVoixNette(c); } }, 'Revenir au son d\'origine')] : []),
    mtNote('Bruit de fond, souffle et grondements réduits, niveau égalisé (−16 LUFS, norme des réseaux). Seul le son du clip (2 min au plus) part au serveur. 1 point.'));
}

/* ---------------------------------------------------------------- export 2K / 4K (dans le navigateur) */
let MT_HAUTES = null;
async function mtVerifierHautesResos() {
  if (MT_HAUTES) return MT_HAUTES; MT_HAUTES = {};
  for (const h of [1440, 2160]) { try { MT_HAUTES[h] = !!(await mtCodecVideo(Math.round(h * 16 / 9 / 2) * 2, h, 30)); } catch (e) { MT_HAUTES[h] = false; } }
  return MT_HAUTES;
}
function mtResolutions() {
  const r = { 480: '480p', 720: '720p (rapide)', 1080: '1080p (net)' };
  if (MT_HAUTES && MT_HAUTES[1440]) r[1440] = '1440p (2K)';
  if (MT_HAUTES && MT_HAUTES[2160]) r[2160] = '2160p (4K, lent)';
  return r;
}

/* ---------------------------------------------------------------- outils */
const _mtOutilsV3 = mtOutils;
mtOutils = function () {
  _mtOutilsV3();
  const z = $('mt-outils'); if (!z || !MT.proj || !mtPro()) return;
  const o = mtObjetSel(), s = MT.sel;
  const b = (ic, txt, fn) => { const bt = el('button', { class: 'mt-outil', type: 'button', onclick: fn, html: mtIco(ic) + `<span>${txt}</span>` }); const sup = z.querySelector('.mt-outil.danger'); sup ? z.insertBefore(bt, sup) : z.append(bt); };
  if (!o) b('mots', 'Par les mots', mtPanneauMots);
  else if (s && s.type === 'clip' && o.type === 'video') { b('stab', 'Stabiliser', () => mtPanneauStabiliser(o)); b('nette', 'Voix nette', () => mtPanneauVoixNette(o)); }
};
const _mtConstruireV3 = mtConstruire;
mtConstruire = function () { _mtConstruireV3(); mtServeur(); mtVerifierHautesResos(); };
Object.assign(MT_IC, {
  mots: '<path d="M4 7h10M4 12h16M4 17h7"/><path d="m16 15 4 4M20 15l-4 4"/>',
  stab: '<rect x="6" y="7" width="12" height="10" rx="2"/><path d="M3 10v4M21 10v4M9 4h6M9 20h6"/>',
  nette: '<path d="M4 12h2l2-5 3 10 3-8 2 3h4"/>',
});
