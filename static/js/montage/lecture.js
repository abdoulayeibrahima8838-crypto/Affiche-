/* Montage vidéo — aperçu : lecture en direct sur un canvas réduit, synchronisation des vidéos et des sons. */
const mtVids = new Map();   // clip.id → <video> de l'aperçu
const mtSonsEl = new Map(); // audio.id → <audio>
const mtVidsIncr = new Map(); // incrustation.id → <video>
let mtBoucle = null, mtDernier = 0;

function mtVideoClip(c, carte = mtVids, muet = false) {
  let v = carte.get(c.id);
  const m = MT.medias.get(c.media);
  if (v && v._media === c.media) return v;
  if (!m) return null;
  // l'aperçu lit la copie légère si elle existe ; l'export lit toujours l'original
  const url = (carte === mtVids || carte === mtVidsIncr) && m.urlProxy ? m.urlProxy : m.url;
  v = document.createElement('video'); v.playsInline = true; v.preload = 'auto'; v.muted = muet; v.src = url; v._media = c.media;
  v.setAttribute('playsinline', ''); carte.set(c.id, v);
  return v;
}
function mtSource(c) { return c.type === 'image' ? (MT.medias.get(c.media) || {}).img : c.type === 'fond' ? null : mtVideoClip(c); }
function mtSourceIncr(x) { return x.type === 'image' ? (MT.medias.get(x.media) || {}).img : mtVideoClip(x, mtVidsIncr); }
function mtNettoyerVids() {
  const ids = new Set(MT.proj ? MT.proj.clips.map(c => c.id) : []);
  for (const [id, v] of mtVids) if (!ids.has(id)) { v.pause(); v.removeAttribute('src'); v.load(); mtVids.delete(id); }
  const aids = new Set(MT.proj ? MT.proj.audios.map(a => a.id) : []);
  for (const [id, a] of mtSonsEl) if (!aids.has(id)) { a.pause(); mtSonsEl.delete(id); }
  const iids = new Set(MT.proj ? (MT.proj.incrustations || []).map(x => x.id) : []);
  for (const [id, v] of mtVidsIncr) if (!iids.has(id)) { v.pause(); v.removeAttribute('src'); v.load(); mtVidsIncr.delete(id); }
}

function mtCanvasApercu() {
  const cv = $('mt-canvas'); if (!cv) return null;
  const [l, h] = MT_FORMATS[MT.proj.format]; const q = 540 / Math.max(l, h); // aperçu réduit pour la fluidité
  const L = Math.round(l * q), H = Math.round(h * q);
  if (cv.width !== L || cv.height !== H) { cv.width = L; cv.height = H; }
  return cv;
}
function mtDessinerApercu() {
  const cv = mtCanvasApercu(); if (!cv) return;
  MT.boites = [];
  mtDessiner(cv.getContext('2d'), cv.width, cv.height, MT.t, mtSource, { boites: MT.boites, mention: false, sourceIncr: mtSourceIncr });
  if (typeof mtCadreSelection === 'function') mtCadreSelection(cv);
}

/* place chaque vidéo à son instant (sans lecture) puis redessine quand elles sont prêtes */
let mtAttenteDessin = null;
function mtCaler() {
  const actifs = mtClipsA(MT.t); let attente = 0;
  for (const { c, local } of actifs) {
    if (c.type !== 'video') continue;
    const v = mtVideoClip(c); if (!v) continue;
    if (!v.paused) v.pause();
    if (Math.abs(v.currentTime - local) > 0.03) { attente++; v.currentTime = local; v.addEventListener('seeked', () => mtDessinerApercu(), { once: true }); }
  }
  for (const x of MT.proj.incrustations || []) {
    if (x.type !== 'video' || MT.t < x.debut || MT.t > x.fin) continue;
    const v = mtVideoClip(x, mtVidsIncr); if (!v) continue; if (!v.paused) v.pause();
    const local = (x.src_debut || 0) + MT.t - x.debut;
    if (Math.abs(v.currentTime - local) > 0.03) { v.currentTime = local; v.addEventListener('seeked', () => mtDessinerApercu(), { once: true }); }
  }
  mtDessinerApercu();
}

function mtLire() {
  if (MT.lecture) return mtPause();
  if (MT.t >= mtDuree() - 0.05) MT.t = 0;
  MT.lecture = true; mtDernier = performance.now(); $('mt-lire')?.classList.add('on');
  mtBoucle = requestAnimationFrame(mtTic);
}
function mtPause() {
  MT.lecture = false; cancelAnimationFrame(mtBoucle); $('mt-lire')?.classList.remove('on');
  for (const v of mtVids.values()) v.pause();
  for (const v of mtVidsIncr.values()) v.pause();
  for (const a of mtSonsEl.values()) a.pause();
  mtCaler();
}
function mtTic(now) {
  if (!MT.lecture) return;
  if (!$('e-montage').classList.contains('actif')) return mtPause();
  const dt = Math.min(0.1, (now - mtDernier) / 1000); mtDernier = now;
  MT.t += dt;
  const D = mtDuree();
  if (MT.t >= D) { MT.t = D; mtPause(); if (typeof mtSuivreFrise === 'function') mtSuivreFrise(); return; }
  const actifs = mtClipsA(MT.t); const ids = new Set(actifs.map(x => x.c.id));
  for (const [id, v] of mtVids) if (!ids.has(id) && !v.paused) v.pause();
  for (const { c, local } of actifs) {
    if (c.type !== 'video') continue;
    const v = mtVideoClip(c); if (!v) continue;
    v.playbackRate = c.vitesse || 1; v.muted = !!c.muet; v.volume = Math.max(0, Math.min(1, (c.volume ?? 1) * mtPiste('clips')));
    if (Math.abs(v.currentTime - local) > 0.3) v.currentTime = local;
    if (v.paused) v.play().catch(() => {});
  }
  for (const x of MT.proj.incrustations || []) {
    if (x.type !== 'video') continue;
    const v = mtVideoClip(x, mtVidsIncr); if (!v) continue;
    if (MT.t < x.debut || MT.t > x.fin) { if (!v.paused) v.pause(); continue; }
    const local = (x.src_debut || 0) + MT.t - x.debut;
    v.muted = !!x.muet; v.volume = Math.max(0, Math.min(1, (x.volume ?? 1) * mtPiste('incrustations')));
    if (Math.abs(v.currentTime - local) > 0.3) v.currentTime = local;
    if (v.paused) v.play().catch(() => {});
  }
  // sons (musique, voix off, effets)
  const iv = MT.proj.attenuation ? mtIntervallesVoix() : [];
  for (const a of MT.proj.audios) {
    const m = MT.medias.get(a.media); if (!m) continue;
    let el = mtSonsEl.get(a.id); if (!el || el._media !== a.media) { el = new Audio(m.url); el._media = a.media; mtSonsEl.set(a.id, el); }
    const r = MT.t - a.debut, d = a.src_fin - a.src_debut;
    if (r < 0 || r >= d) { if (!el.paused) el.pause(); continue; }
    let k = (a.volume ?? 1) * mtPiste(a.genre === 'voix' ? 'voix' : a.genre === 'effet' ? 'effet' : 'musique');
    if (a.fondu_in && r < a.fondu_in) k *= r / a.fondu_in;
    if (a.fondu_out && d - r < a.fondu_out) k *= (d - r) / a.fondu_out;
    if (a.genre === 'musique' && iv.length && mtVoixA(MT.t, iv)) k *= 0.25;
    el.volume = Math.max(0, Math.min(1, k));
    const local = a.src_debut + r;
    if (Math.abs(el.currentTime - local) > 0.3) el.currentTime = local;
    if (el.paused) el.play().catch(() => {});
  }
  mtDessinerApercu();
  if (typeof mtSuivreFrise === 'function') mtSuivreFrise();
  mtBoucle = requestAnimationFrame(mtTic);
}
