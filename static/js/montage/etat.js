/* Montage vidéo — état du projet, médias, sauvegarde (IndexedDB), annuler / rétablir.
   Tout reste sur le téléphone : aucun média n'est envoyé au serveur. */
const MT = {
  proj: null,          // projet en cours (données pures, sérialisables)
  medias: new Map(),   // id → { id, type: 'video'|'image'|'audio', blob, url, duree, l, h, img, vignette }
  sel: null,           // { type: 'clip'|'texte'|'element'|'audio'|'st', id }
  t: 0,                // temps de la tête de lecture (s)
  lecture: false,
  pps: 60,             // pixels par seconde sur la frise
  histo: [], futur: [],
  regles: null,
};
const MT_FORMATS = { '9:16': [1080, 1920], '1:1': [1080, 1080], '4:5': [1080, 1350], '16:9': [1920, 1080] };
const MT_TRANSITIONS = { aucune: 'Aucune', fondu: 'Fondu', glisse: 'Glissé', pousse: 'Poussée', zoom: 'Zoom', volet: 'Volet', flou: 'Flou' };
const MT_FILTRES = {
  aucun: { nom: 'Aucun', r: {} },
  eclat: { nom: 'Éclat', r: { lum: 8, con: 12, sat: 25 } },
  chaud: { nom: 'Chaud', r: { cha: 35, sat: 10 } },
  froid: { nom: 'Froid', r: { cha: -35, lum: 4 } },
  nb: { nom: 'N et B', r: { sat: -100, con: 15 } },
  vintage: { nom: 'Vintage', r: { cha: 25, con: -10, sat: -25, lum: 5 } },
  cinema: { nom: 'Cinéma', r: { con: 22, sat: -12, lum: -6, cha: -10 } },
};
const MT_POLICES = {
  'Poppins': '/static/fonts/Poppins-Bold.ttf', 'Montserrat': '/static/fonts/Montserrat-VF.ttf', 'Anton': '/static/fonts/Anton-Regular.ttf',
  'Archivo Black': '/static/fonts/ArchivoBlack-Regular.ttf', 'Lilita One': '/static/fonts/LilitaOne.woff2',
  'Playfair': '/static/fonts/PlayfairDisplay-900.woff2', 'Caveat': '/static/fonts/Caveat-700.woff2', 'Great Vibes': '/static/fonts/GreatVibes.woff2',
};
let mtPolicesPretes = null;
function mtChargerPolices() {
  if (!mtPolicesPretes) mtPolicesPretes = Promise.all(Object.entries(MT_POLICES).map(([n, u]) => {
    const f = new FontFace('mt-' + n, `url(${u})`, n === 'Montserrat' ? { weight: '100 900' } : {});
    return f.load().then(x => document.fonts.add(x)).catch(() => {});
  }));
  return mtPolicesPretes;
}

const mtId = () => Math.random().toString(36).slice(2, 10);

/* ---------- IndexedDB ---------- */
let mtBase = null;
function mtDb() {
  if (mtBase) return mtBase;
  mtBase = new Promise((ok, ko) => {
    const r = indexedDB.open('affiche-montage', 1);
    r.onupgradeneeded = () => { r.result.createObjectStore('projets', { keyPath: 'id' }); r.result.createObjectStore('medias', { keyPath: 'id' }); };
    r.onsuccess = () => ok(r.result); r.onerror = () => ko(r.error);
  });
  return mtBase;
}
async function mtStore(nom, mode, fn) {
  const db = await mtDb();
  return new Promise((ok, ko) => {
    const tx = db.transaction(nom, mode); const st = tx.objectStore(nom); let res;
    const q = fn(st); if (q) q.onsuccess = () => { res = q.result; };
    tx.oncomplete = () => ok(res); tx.onerror = () => ko(tx.error);
  });
}
const mtLireProjets = () => mtStore('projets', 'readonly', s => s.getAll());
const mtLireMedia = id => mtStore('medias', 'readonly', s => s.get(id));
let mtMinuteurSauve = null;
function mtSauver(tout) {
  clearTimeout(mtMinuteurSauve);
  mtMinuteurSauve = setTimeout(async () => {
    if (!MT.proj) return;
    MT.proj.modifie = Date.now();
    try { await mtStore('projets', 'readwrite', s => s.put(JSON.parse(JSON.stringify(MT.proj)))); } catch (e) { console.warn('sauvegarde', e); }
  }, tout ? 0 : 600);
}
async function mtSupprimerProjet(id) {
  const p = (await mtLireProjets()).find(x => x.id === id); if (!p) return;
  await mtStore('projets', 'readwrite', s => s.delete(id));
  // médias qui ne servent plus à aucun projet
  const restants = await mtLireProjets(); const utiles = new Set(restants.flatMap(mtMediasDe));
  for (const m of mtMediasDe(p)) if (!utiles.has(m)) await mtStore('medias', 'readwrite', s => s.delete(m));
}
function mtMediasDe(p) { return [...p.clips.filter(c => c.media).map(c => c.media), ...p.elements.filter(e => e.media).map(e => e.media), ...p.audios.map(a => a.media), ...(p.incrustations || []).map(x => x.media), ...(p.graphismes || []).filter(g => g.media).map(g => g.media)]; }

function mtNouveauProjet(format) {
  return { id: mtId(), nom: 'Montage du ' + new Date().toLocaleDateString('fr-FR'), format, cree: Date.now(), modifie: Date.now(),
           clips: [], textes: [], elements: [], audios: [], sous_titres: { style: 'simple', segments: [] }, attenuation: true, fond: '#000000',
           incrustations: [], graphismes: [], pistes: { clips: 1, incrustations: 1, musique: 1, voix: 1, effet: 1 },
           son: { preset: 'aucun', passe_haut: 0, debruit: 0, eq: { bas: 0, med: 0, aigu: 0 }, compresseur: false, normaliser: true },
           versions: [], commentaires: [], statut: 'brouillon' };
}
/* projets créés avant la v2 : champs manquants */
function mtCompleterProjet(p) {
  const n = mtNouveauProjet(p.format || '9:16');
  for (const k of ['incrustations', 'graphismes', 'pistes', 'son', 'versions', 'commentaires', 'statut']) if (p[k] === undefined) p[k] = n[k];
  p.pistes = { ...n.pistes, ...p.pistes }; p.son = { ...n.son, ...p.son, eq: { ...n.son.eq, ...(p.son || {}).eq } };
  return p;
}

/* ---------- annuler / rétablir ---------- */
function mtMemo() { // à appeler AVANT une modification
  MT.histo.push(JSON.stringify(MT.proj)); if (MT.histo.length > 60) MT.histo.shift(); MT.futur = [];
}
function mtAnnuler() { if (!MT.histo.length) return; MT.futur.push(JSON.stringify(MT.proj)); MT.proj = JSON.parse(MT.histo.pop()); mtApresChangement(); }
function mtRetablir() { if (!MT.futur.length) return; MT.histo.push(JSON.stringify(MT.proj)); MT.proj = JSON.parse(MT.futur.pop()); mtApresChangement(); }
function mtApresChangement() { mtSauver(); if (typeof mtRafraichir === 'function') mtRafraichir(); }

/* ---------- temps ---------- */
function mtDureeClip(c) { return c.type === 'image' || c.type === 'fond' ? c.duree : Math.max(0.1, (c.fin - c.debut) / (c.vitesse || 1)); }
function mtDureeTransition(c, suivant) {
  if (!suivant || !c.transition || c.transition.type === 'aucune') return 0;
  return Math.min(c.transition.duree || 0.5, mtDureeClip(c) / 2, mtDureeClip(suivant) / 2);
}
/* position de chaque clip sur la frise : un clip commence pendant la transition du précédent */
function mtPlacement() {
  const P = []; let t = 0; const cl = MT.proj.clips;
  cl.forEach((c, i) => { const d = mtDureeClip(c); P.push({ c, i, debut: t, fin: t + d }); t += d - mtDureeTransition(c, cl[i + 1]); });
  return P;
}
function mtDuree() {
  const P = mtPlacement(); let d = P.length ? P[P.length - 1].fin : 0;
  for (const x of [...MT.proj.textes, ...MT.proj.elements, ...(MT.proj.incrustations || []), ...(MT.proj.graphismes || [])]) d = Math.max(d, x.fin);
  return Math.max(d, 0);
}
function mtFmt(t) { t = Math.max(0, t); const m = Math.floor(t / 60), s = t - m * 60; return `${m}:${s < 10 ? '0' : ''}${s.toFixed(1)}`; }

/* ---------- médias ---------- */
async function mtPreparerMedia(rec) { // rec : { id, type, blob, nom }
  if (MT.medias.has(rec.id)) return MT.medias.get(rec.id);
  const m = { ...rec, url: URL.createObjectURL(rec.blob) };
  if (rec.proxy) m.urlProxy = URL.createObjectURL(rec.proxy);
  if (m.type === 'image') {
    m.img = await mtBitmapImage(rec.blob); m.l = m.img.width; m.h = m.img.height; m.duree = 0;
  } else if (m.type === 'video') {
    await new Promise((ok, ko) => {
      const v = document.createElement('video'); v.preload = 'metadata'; v.muted = true; v.playsInline = true; v.src = m.url;
      v.onloadedmetadata = () => { m.duree = v.duration; m.l = v.videoWidth; m.h = v.videoHeight; ok(); };
      v.onerror = () => ko(new Error('vidéo illisible'));
    });
  } else if (m.type === 'audio') {
    await new Promise((ok, ko) => { const a = new Audio(); a.preload = 'metadata'; a.src = m.url; a.onloadedmetadata = () => { m.duree = isFinite(a.duration) ? a.duration : 0; ok(); }; a.onerror = () => ko(new Error('son illisible')); });
    if (!m.duree) { try { m.duree = (await mtDecoder(m)).duration; } catch (e) { m.duree = 0; } }
  }
  MT.medias.set(m.id, m);
  return m;
}
/* Photos : les téléphones donnent des photos de 12 à 50 mégapixels (jusqu'à 200 Mo en mémoire une fois ouvertes) et
   parfois en HEIC. Telles quelles, elles restent invisibles dans l'aperçu (limite de la carte graphique) ou font fermer
   la page. On les ouvre (HEIC converti par le serveur), on les remet à l'endroit et on les ramène à 2560 px au plus. */
const MT_IMAGE_MAX = 2560;
function mtTypeFichier(blob, nom) {
  const t = (blob.type || '').toLowerCase(), ext = ((nom || blob.name || '').split('.').pop() || '').toLowerCase();
  if (t.startsWith('video')) return 'video';
  if (t.startsWith('audio')) return 'audio';
  if (t.startsWith('image')) return 'image';
  if (['mp4', 'mov', 'm4v', '3gp', 'webm', 'mkv', 'avi'].includes(ext)) return 'video';
  if (['mp3', 'm4a', 'aac', 'wav', 'ogg', 'opus', 'amr', 'flac'].includes(ext)) return 'audio';
  return 'image';
}
async function mtOuvrirImage(blob) {
  try { return await createImageBitmap(blob, { imageOrientation: 'from-image' }); } catch (e) { /* format non lu par le navigateur */ }
  try { // repli : balise image (certains navigateurs lisent plus de formats ainsi)
    const u = URL.createObjectURL(blob), im = new Image(); im.src = u;
    await im.decode(); const b = await createImageBitmap(im); URL.revokeObjectURL(u); return b;
  } catch (e) { /* suite : conversion par le serveur */ }
  const fd = new FormData(); fd.append('image', blob, blob.name || 'photo');
  const r = await fetch('/convertir', { method: 'POST', body: fd });
  if (!r.ok) throw new Error('Ce format de photo n\'est pas lisible. Envoyez-la en JPG ou PNG.');
  const jpg = await r.blob(); jpg._converti = true;
  const b = await createImageBitmap(jpg, { imageOrientation: 'from-image' }); b._source = jpg; return b;
}
async function mtReduireBitmap(bmp) {
  const k = Math.min(1, MT_IMAGE_MAX / Math.max(bmp.width, bmp.height));
  if (k >= 1) return bmp;
  const w = Math.max(1, Math.round(bmp.width * k)), h = Math.max(1, Math.round(bmp.height * k));
  let petit = null;
  try { petit = await createImageBitmap(bmp, { resizeWidth: w, resizeHeight: h, resizeQuality: 'high' }); } catch (e) { petit = null; }
  if (!petit) { const cv = document.createElement('canvas'); cv.width = w; cv.height = h; cv.getContext('2d').drawImage(bmp, 0, 0, w, h); petit = await createImageBitmap(cv); }
  if (bmp.close) bmp.close();
  return petit;
}
async function mtBitmapImage(blob) { return mtReduireBitmap(await mtOuvrirImage(blob)); }
/* version allégée enregistrée dans le téléphone (au lieu de la photo d'origine de plusieurs Mo) */
async function mtNormaliserImage(blob, nom) {
  const bmp0 = await mtOuvrirImage(blob), src = bmp0._source || blob;
  const grande = Math.max(bmp0.width, bmp0.height) > MT_IMAGE_MAX;
  const transparent = /png|webp|gif|svg/i.test(src.type || '');
  if (!grande && !bmp0._source && src.size < 3e6) { if (bmp0.close) bmp0.close(); return blob; }
  const bmp = await mtReduireBitmap(bmp0);
  const cv = document.createElement('canvas'); cv.width = bmp.width; cv.height = bmp.height; cv.getContext('2d').drawImage(bmp, 0, 0);
  if (bmp.close) bmp.close();
  const type = transparent ? 'image/png' : 'image/jpeg';
  const sortie = await new Promise(ok => cv.toBlob(ok, type, 0.9));
  if (!sortie) return blob;
  return new File([sortie], (nom || 'photo').replace(/\.[^.]+$/, '') + (transparent ? '.png' : '.jpg'), { type });
}
async function mtAjouterMedia(blob, nom, type) {
  type = type || mtTypeFichier(blob, nom);
  if (type === 'image') blob = await mtNormaliserImage(blob, nom);
  const rec = { id: mtId(), type, blob, nom: nom || type };
  const m = await mtPreparerMedia(rec);
  await mtStore('medias', 'readwrite', s => s.put(rec));
  return m;
}
async function mtChargerMediasProjet() {
  for (const id of new Set(mtMediasDe(MT.proj))) {
    if (MT.medias.has(id)) continue;
    const rec = await mtLireMedia(id);
    if (rec) { try { await mtPreparerMedia(rec); } catch (e) { console.warn(e); } }
  }
}
/* son décodé (pour l'export et les sous-titres), gardé en cache */
const mtSons = new Map();
async function mtDecoder(m) {
  if (mtSons.has(m.id)) return mtSons.get(m.id);
  const p = (async () => {
    const ctx = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(2, 48000, 48000);
    try { return await ctx.decodeAudioData(await m.blob.arrayBuffer()); } catch (e) { return null; } // vidéo sans son
  })();
  mtSons.set(m.id, p);
  return p;
}
