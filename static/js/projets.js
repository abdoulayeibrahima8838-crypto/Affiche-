/* Mes affiches : chaque affiche commencée est gardée sur l'appareil ; avec un compte, elle suit aussi le client sur ses autres appareils. */
const PROJETS_MAX = 12, PROJET_OCTETS = 5.8e6;
let PROJETS_LIGNE = [], minuteurLigne = null, enAttente = null;

const titreProjet = (b, m) => String(Object.values(b.textes || {}).find(v => String(v || '').trim()) || (m && m.nom) || 'Affiche').replace(/\*/g, '').slice(0, 60);
async function projetsLocaux() {
  try {
    const cles = (await baseFaire('readonly', st => st.getAllKeys())) || [];
    const l = [];
    for (const k of cles) if (String(k).startsWith('p:')) { const b = await baseFaire('readonly', st => st.get(k)); if (b) l.push(b); }
    return l.sort((a, b) => b.quand - a.quand);
  } catch (e) { return []; }
}
async function garderProjet(b) {
  try {
    await baseFaire('readwrite', st => st.put(b, 'p:' + b.projet));
    for (const v of (await projetsLocaux()).slice(PROJETS_MAX)) await baseFaire('readwrite', st => st.delete('p:' + v.projet));
  } catch (e) {}
  if (!POINTS.compte) return;
  // un autre projet attendait : il part tout de suite, sans être remplacé
  if (enAttente && enAttente.projet !== b.projet) envoyerProjet(enAttente);
  enAttente = b; clearTimeout(minuteurLigne); minuteurLigne = setTimeout(() => { const x = enAttente; enAttente = null; if (x) envoyerProjet(x); }, 15000);
}

/* ---- un seul fichier par affiche : etat.json + les photos ---- */
async function emballerProjet(b, sansOriginaux) {
  const fichiers = {}; let n = 0;
  const src = sansOriginaux ? { ...b, originaux: {} } : b;
  const parcourir = async v => {
    if (v instanceof Blob) { const nom = 'f' + n++; fichiers[nom] = [new Uint8Array(await v.arrayBuffer()), { level: 0 }]; return { __blob: nom, type: v.type }; }
    if (Array.isArray(v)) { const r = []; for (const x of v) r.push(await parcourir(x)); return r; }
    if (v && typeof v === 'object') { const r = {}; for (const [k, x] of Object.entries(v)) r[k] = await parcourir(x); return r; }
    return v;
  };
  fichiers['etat.json'] = fflate.strToU8(JSON.stringify(await parcourir(src)));
  return fflate.zipSync(fichiers);
}
function deballerProjet(octets) {
  const f = fflate.unzipSync(new Uint8Array(octets));
  const parcourir = v => {
    if (Array.isArray(v)) return v.map(parcourir);
    if (v && typeof v === 'object') return v.__blob ? new Blob([f[v.__blob]], { type: v.type }) : Object.fromEntries(Object.entries(v).map(([k, x]) => [k, parcourir(x)]));
    return v;
  };
  return parcourir(JSON.parse(fflate.strFromU8(f['etat.json'])));
}
async function envoyerProjet(b) {
  try {
    let z = await emballerProjet(b);
    if (z.length > PROJET_OCTETS) z = await emballerProjet(b, true);
    if (z.length > PROJET_OCTETS) return;  // reste sur l'appareil
    const m = b.m.perso ? b.m : modeles.find(x => x.id === b.m.id);
    const q = new URLSearchParams({ quand: b.quand, titre: titreProjet(b, m), modele: b.m.id });
    await fetch(`/projets/${b.projet}?${q}`, { method: 'PUT', headers: { 'Content-Type': 'application/zip' }, body: z });
  } catch (e) {}  // hors connexion : la prochaine modification repartira
}

/* ---- accueil ---- */
async function afficherProjets() {
  const z = $('mes-affiches'); if (!z) return;
  const locaux = await projetsLocaux(), courant = await lireBrouillon();
  if (POINTS.compte) {
    try { const r = await (await fetch('/projets')).json(); if (r.ok) PROJETS_LIGNE = r.projets; } catch (e) {}
  } else PROJETS_LIGNE = [];
  const tout = new Map();
  locaux.forEach(b => tout.set(b.projet, { id: b.projet, quand: b.quand, b, m: b.m.perso ? b.m : modeles.find(x => x.id === b.m.id) }));
  PROJETS_LIGNE.forEach(p => {
    const l = tout.get(p.id);
    if (l) { l.ligne = true; if (p.quand > l.quand) { l.quand = p.quand; l.b = null; l.titre = p.titre; } }
    else tout.set(p.id, { id: p.id, quand: p.quand, titre: p.titre, ligne: true, m: modeles.find(x => x.id === p.modele) || { nom: 'Mon modèle', apercu: '' } });
  });
  const liste = [...tout.values()].filter(p => p.m && !(courant && courant.projet === p.id && courant.quand >= p.quand)).sort((a, b) => b.quand - a.quand);
  z.innerHTML = '';
  if (!liste.length) return;
  const rang = el('div', { class: 'recentes-rang' });
  liste.forEach(p => {
    const titre = p.b ? titreProjet(p.b, p.m) : p.titre || p.m.nom;
    rang.append(el('div', { class: 'recente mm' },
      el('button', { class: 'mm-ouvrir', type: 'button', 'aria-label': 'Ouvrir ' + titre, onclick: () => ouvrirProjet(p) }, p.m.apercu ? el('img', { src: p.m.vignette || p.m.apercu, alt: '', loading: 'lazy' }) : null, el('span', {}, titre)),
      el('small', {}, new Date(p.quand).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }) + (p.ligne ? ' · en ligne' : '')),
      el('button', { class: 'mini-lien', type: 'button', 'aria-label': 'Supprimer ' + titre, onclick: () => supprimerProjet(p) }, 'Supprimer')));
  });
  z.append(el('div', { class: 'recentes-tete' }, el('span', { class: 'surtitre' }, 'Mes affiches')), rang);
}
async function ouvrirProjet(p) {
  let b = p.b;
  if (!b) {
    try {
      const r = await fetch('/projets/' + p.id); if (!r.ok) throw 0;
      b = deballerProjet(await r.arrayBuffer());
      try { await baseFaire('readwrite', st => st.put(b, 'p:' + p.id)); } catch (e) {}
    } catch (e) { toast('Impossible d\'ouvrir cette affiche. Vérifiez votre connexion.'); return; }
  }
  const m = b.m.perso ? b.m : modeles.find(x => x.id === b.m.id);
  if (!m) { toast('Le modèle de cette affiche n\'existe plus.'); return; }
  reprendreBrouillon(b, m);
}
async function effacerProjet(id) {
  if (enAttente && enAttente.projet === id) enAttente = null;
  try { await baseFaire('readwrite', st => st.delete('p:' + id)); } catch (e) {}
  if (POINTS.compte) { try { await fetch('/projets/' + id, { method: 'DELETE' }); } catch (e) {} }
}
async function supprimerProjet(p) {
  if (!confirm('Supprimer cette affiche ?')) return;
  if (enAttente && enAttente.projet === p.id) enAttente = null;
  if (p.ligne) {
    try { const r = await fetch('/projets/' + p.id, { method: 'DELETE' }); if (!r.ok) throw 0; }
    catch (e) { toast('Suppression impossible sans connexion.'); return; }
  }
  try { await baseFaire('readwrite', st => st.delete('p:' + p.id)); } catch (e) {}
  afficherProjets();
}
(function () {
  const avant = window.afficherReprise;
  window.afficherReprise = async function () { await avant(); await afficherProjets(); };
  const points = window.chargerPoints; let vu;
  window.chargerPoints = async function () {
    await points(); const id = POINTS.compte ? POINTS.compte.telephone : null;
    if (id !== vu) { vu = id; if (modeles.length) afficherProjets(); }
  };
  // en quittant la page, l'affiche en attente part tout de suite
  document.addEventListener('visibilitychange', () => { if (document.hidden && enAttente) { const x = enAttente; enAttente = null; clearTimeout(minuteurLigne); envoyerProjet(x); } });
})();
