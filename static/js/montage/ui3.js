/* Montage vidéo — panneaux de la v3 (mode Pro) : couleur, montage précis, courbe de vitesse, calque
   (masque, fusion, cache, lueur, ombre, flou de mouvement, parent, expression), animateur de texte, suivi de mouvement,
   courbes des clés, repères et rythme, pistes, effets vidéo, toile, voix modifiée, copier/coller, détourage, vumètre. */

/* ---------------------------------------------------------------- liste « effets vidéo » et nouveaux champs */
const _mtListeBase = mtListe;
mtListe = function (type) {
  if (type === 'effet_video') { MT.proj.effets_video = MT.proj.effets_video || []; return MT.proj.effets_video; }
  return _mtListeBase(type);
};
MT_RANGS.effet_video = 270;
MT_KF_PROPS.masque = ['x', 'y', 'l', 'h', 'angle', 'contour'];

/* ---------------------------------------------------------------- frise : repères, effets vidéo, groupes */
const _mtDessinerFriseBase = mtDessinerFrise;
mtDessinerFrise = function () {
  _mtDessinerFriseBase();
  const fr = $('mt-frise'), int = $('mt-int'); if (!fr || !MT.proj) return;
  const X = t => (fr.clientWidth || 360) / 2 + t * MT.pps;
  for (const m of MT.proj.marqueurs || []) {
    const k = el('button', { class: 'mt-repere ' + (m.genre || ''), type: 'button', title: m.nom || '', 'aria-label': 'Repère', onclick: ev => { ev.stopPropagation(); MT.t = m.t; mtSuivreFrise(); mtCaler(); } });
    k.style.left = X(m.t) + 'px'; int.append(k);
  }
  for (const e of MT.proj.effets_video || []) {
    const d = el('div', { class: 'mt-barre effet_video' + (mtEstSel('effet_video', e.id) ? ' sel' : ''), 'data-id': e.id, 'data-type': 'effet_video' }, '✶ ' + (MT_EFFETS_VIDEO[e.type] || e.type));
    d.style.left = X(e.debut) + 'px'; d.style.width = Math.max(10, (e.fin - e.debut) * MT.pps) + 'px'; d.style.top = MT_RANGS.effet_video + 'px';
    if (mtEstSel('effet_video', e.id)) mtPoignees(d, 'effet_video', e);
    int.append(d);
  }
  // groupes : une accolade au-dessus des clips groupés
  const P = mtPlacement(), vus = new Set();
  for (const x of P) { const g = x.c.groupe; if (!g || vus.has(g)) continue; vus.add(g); const mb = P.filter(y => y.c.groupe === g);
    const b = el('div', { class: 'mt-groupe' }); b.style.left = X(mb[0].debut) + 'px'; b.style.width = Math.max(8, (mb[mb.length - 1].fin - mb[0].debut) * MT.pps) + 'px'; int.append(b); }
  // pistes verrouillées : grisées
  const e = MT.proj.etat_pistes || {};
  int.querySelectorAll('.mt-clip, .mt-barre').forEach(d => { const type = d.classList.contains('mt-clip') ? 'clip' : d.dataset.type; if (type && d.dataset.id && mtPisteVerrouillee(type, d.dataset.id)) d.classList.add('verrou'); });
  if (mtPro() && $('mt-vu') && mtEnv) mtDessinerVu();
};
/* pistes verrouillées : ni geste sur la frise, ni sur l'aperçu */
function mtInstallerVerrous() {
  const fr = $('mt-frise'), cv = $('mt-canvas'); if (!fr || fr.dataset.verrous) return; fr.dataset.verrous = '1';
  fr.addEventListener('pointerdown', ev => { const c = ev.target.closest('.mt-clip, .mt-barre'); if (!c) return; const type = c.classList.contains('mt-clip') ? 'clip' : c.dataset.type;
    if (mtPisteVerrouillee(type, c.dataset.id)) { ev.stopImmediatePropagation(); toast('Piste verrouillée.'); } }, true);
  cv.addEventListener('pointerdown', ev => {
    if (MT.capture) { ev.stopImmediatePropagation(); const r = cv.getBoundingClientRect(); MT.capture((ev.clientX - r.left) / r.width, (ev.clientY - r.top) / r.height); return; }
    if (MT.sel && mtPisteVerrouillee(MT.sel.type, MT.sel.id)) { ev.stopImmediatePropagation(); toast('Piste verrouillée.'); }
  }, true);
}
const _mtConstruireBase = mtConstruire;
mtConstruire = function () {
  _mtConstruireBase(); mtInstallerVerrous();
  const tr = document.querySelector('#e-montage .mt-transport');
  if (tr && !$('mt-vu')) { const vu = el('canvas', { id: 'mt-vu', width: 90, height: 8, class: 'mt-vu', title: 'Vumètre' }); vu.onclick = () => { mtEnv = null; vu.classList.remove('vu'); }; tr.insertBefore(vu, tr.querySelector('.mt-zoom')); }
};
const _mtSuivreFriseBase = mtSuivreFrise;
mtSuivreFrise = function () { _mtSuivreFriseBase(); if (mtEnv && $('mt-vu')) mtDessinerVu(); };

/* ---------------------------------------------------------------- barre d'outils : boutons Pro */
const _mtOutilsBase = mtOutils;
mtOutils = function () {
  _mtOutilsBase();
  const z = $('mt-outils'); if (!z || !MT.proj) return;
  const o = mtObjetSel(), s = MT.sel, pro = mtPro();
  const b = (ic, txt, fn, cls = '') => { const bt = el('button', { class: 'mt-outil ' + cls, type: 'button', onclick: fn, html: mtIco(ic) + `<span>${txt}</span>` }); const sup = z.querySelector('.mt-outil.danger'); sup ? z.insertBefore(bt, sup) : z.append(bt); };
  if (s && s.type === 'effet_video' && o) { z.innerHTML = ''; b('gauche', 'Retour', () => mtSelectionner(null)); b('effet', 'Effet', () => mtPanneauEffetVideo(o)); b('duree', 'Ici', () => mtCalerSurTete(o)); b('dupliquer', 'Dupliquer', () => mtDupliquer('effet_video')); const sup = el('button', { class: 'mt-outil danger', type: 'button', onclick: mtSupprimerSel, html: mtIco('supprimer') + '<span>Supprimer</span>' }); z.append(sup); return; }
  if (!pro) return;
  if (!o) {
    b('repere', 'Repères', mtPanneauReperes); b('pistes', 'Pistes', mtPanneauPistes); b('effet', 'Effets vidéo', mtPanneauEffetsVideo); b('fond', 'Toile', mtPanneauToile);
    b('studio', 'Vumètre', mtBasculerVu, mtEnv ? 'on' : '');
    return;
  }
  if (s.type === 'clip') {
    if (o.type !== 'fond') b('couleur', 'Couleur', () => mtPanneauCouleur(o));
    b('fin', 'Montage fin', () => mtPanneauMontageFin(o));
    if (o.type === 'video') { b('vitesse', 'Courbe', () => mtPanneauRampe(o)); b('micro', 'Voix', () => mtPanneauVoixEffet(o)); }
    b('calque', 'Calque', () => mtPanneauCalque('clip', o));
    if (o.type !== 'fond') b('detour', 'Détourer', () => mtPanneauDetourage(o));
    b('copier', 'Copier', () => { mtCopierAttributs(o); toast('Attributs copiés.'); }); if (MT.presse) b('coller', 'Coller', () => mtPanneauColler(o));
    if (mtAKf(o)) b('cle', 'Courbe clés', () => mtPanneauCourbeCles('clip', o));
    b('supprimer', 'Suppr. + décaler', mtSupprimerDecalage);
  } else if (['texte', 'element', 'incrustation', 'graphisme'].includes(s.type)) {
    if (s.type === 'texte') b('anim', 'Animateur', () => mtPanneauAnimateur(o));
    b('calque', 'Calque', () => mtPanneauCalque(s.type, o)); b('suivi', 'Suivre', () => mtPanneauSuivi(s.type, o));
    if (s.type === 'incrustation') { b('detour', 'Détourer', () => mtPanneauDetourage(o)); if (o.type === 'video') b('micro', 'Voix', () => mtPanneauVoixEffet(o)); }
    if (mtAKf(o)) b('cle', 'Courbe clés', () => mtPanneauCourbeCles(s.type, o));
    b('copier', 'Copier', () => { mtCopierAttributs(o); toast('Attributs copiés.'); }); if (MT.presse) b('coller', 'Coller', () => mtPanneauColler(o));
    b('supprimer', 'Suppr. + décaler', mtSupprimerDecalage);
  } else if (s.type === 'audio') {
    b('micro', 'Voix', () => mtPanneauVoixEffet(o)); if (o.genre === 'musique') b('repere', 'Rythme', () => mtPanneauRythme(o));
    b('supprimer', 'Suppr. + décaler', mtSupprimerDecalage);
  }
};
Object.assign(MT_IC, {
  repere: '<path d="M6 3v18M6 4h11l-3 4 3 4H6"/>', pistes: '<rect x="3" y="4" width="18" height="4" rx="1"/><rect x="3" y="10" width="18" height="4" rx="1"/><rect x="3" y="16" width="18" height="4" rx="1"/>',
  couleur: '<circle cx="12" cy="12" r="9"/><path d="M12 3v18M3 12h18" opacity=".5"/><circle cx="15" cy="9" r="2"/>', fin: '<path d="M4 12h6M14 12h6M10 7v10M14 7v10"/>',
  calque: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>', detour: '<circle cx="12" cy="8" r="3.5"/><path d="M5 21c1-4 4-6 7-6s6 2 7 6"/><path d="M3 3h4M17 3h4M3 3v4M21 3v4" />',
  copier: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>', coller: '<path d="M9 4h6v3H9z"/><rect x="5" y="5" width="14" height="16" rx="2"/>', suivi: '<circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>',
});

/* ---------------------------------------------------------------- couleur (Lumetri) */
function mtPanneauCouleur(c, onglet = 'roues') {
  c.couleur = c.couleur || mtCouleurNeuve(); const k = c.couleur;
  if (!mtGlPret()) { mtPanneau('Couleur', mtNote('La carte graphique de ce téléphone n\'est pas disponible : seuls les filtres et réglages simples s\'appliquent.')); return; }
  const zone = el('div', { style: 'display:flex;flex-direction:column;gap:10px' });
  const onglets = { roues: 'Roues', courbes: 'Courbes', cible: 'Couleur ciblée', vignette: 'Vignette', lut: 'LUT', accord: 'Accorder', scopes: 'Scopes' };
  const tete = mtPucesKit(onglets, onglet, x => mtPanneauCouleur(c, x));
  const maj = () => { mtDessinerApercu(); mtSauver(); };
  if (onglet === 'roues') {
    for (const [n, nom] of [['ombres', 'Ombres'], ['tons', 'Tons moyens'], ['lumieres', 'Hautes lumières']]) {
      const r = k.roues[n]; zone.append(el('div', { class: 'mt-roue-ligne' }, mtRoue(r, () => maj(), nom),
        el('div', { style: 'flex:1' }, mtCurseur('Lumière', -1, 1, 0.01, r.l || 0, v => (v > 0 ? '+' : '') + Math.round(v * 100), v => { r.l = v; }),
          el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); Object.assign(r, { a: 0, f: 0, l: 0 }); mtApresChangement(); mtPanneauCouleur(c, 'roues'); } }, 'Remettre à zéro'))));
    }
  } else if (onglet === 'courbes') zone.append(mtEditeurCourbes(k, maj));
  else if (onglet === 'cible') {
    const t = k.tsl; const pip = el('button', { class: 'mt-puce', type: 'button', onclick: () => { toast('Touchez la couleur sur l\'image.'); MT.capture = (x, y) => { MT.capture = null; const cv = $('mt-canvas'), d = cv.getContext('2d').getImageData(Math.round(x * cv.width), Math.round(y * cv.height), 1, 1).data; const mx = Math.max(d[0], d[1], d[2]), mn = Math.min(d[0], d[1], d[2]); let h = 0; if (mx > mn) { const e = mx - mn; h = mx === d[0] ? ((d[1] - d[2]) / e + (d[1] < d[2] ? 6 : 0)) : mx === d[1] ? (d[2] - d[0]) / e + 2 : (d[0] - d[1]) / e + 4; h /= 6; } mtMemo(); t.h = h; t.actif = true; mtApresChangement(); mtPanneauCouleur(c, 'cible'); }; } }, '◎ Pipette sur l\'image');
    zone.append(mtBascule('Modifier une seule couleur', t.actif, v => { t.actif = v; }), pip,
      mtCurseur('Teinte visée', 0, 1, 0.005, t.h, v => Math.round(v * 360) + '°', v => { t.h = v; }), mtCurseur('Plage', 0.01, 0.3, 0.005, t.plage, v => Math.round(v * 360) + '°', v => { t.plage = v; }),
      mtCurseur('Douceur', 0, 0.3, 0.005, t.doux, v => Math.round(v * 100) + ' %', v => { t.doux = v; }), mtCurseur('Nouvelle teinte', -0.5, 0.5, 0.005, t.dh, v => Math.round(v * 360) + '°', v => { t.dh = v; }),
      mtCurseur('Saturation', -1, 1, 0.01, t.ds, v => Math.round(v * 100), v => { t.ds = v; }), mtCurseur('Luminosité', -1, 1, 0.01, t.dl, v => Math.round(v * 100), v => { t.dl = v; }),
      mtNote('Exemple : rendre un ciel plus bleu, une tenue plus rouge, ou tout en noir et blanc sauf une couleur (saturation −100 sur les autres avec « Plage » large et teinte décalée).'));
  } else if (onglet === 'vignette') zone.append(mtCurseur('Force', -1, 1, 0.01, k.vignette || 0, v => Math.round(v * 100), v => { k.vignette = v; }), mtCurseur('Taille', 0.1, 0.9, 0.01, k.vignette_taille ?? 0.45, v => Math.round(v * 100) + ' %', v => { k.vignette_taille = v; }), mtNote('Positive : bords sombres. Négative : bords clairs.'));
  else if (onglet === 'lut') {
    const luts = MT.proj.luts || {}, inp = el('input', { type: 'file', accept: '.cube', class: 'sr' });
    inp.onchange = async () => { const f = inp.files[0]; inp.value = ''; if (!f) return; try { mtMemo(); const id = await mtImporterLut(f); k.lut = id; mtApresChangement(); mtPanneauCouleur(c, 'lut'); toast('LUT importée.'); } catch (e) { toast(e.message); } };
    zone.append(inp, el('button', { class: 'btn', type: 'button', onclick: () => inp.click() }, 'Importer une LUT (.cube)'),
      Object.keys(luts).length ? mtPuces(Object.fromEntries([['', 'Aucune'], ...Object.entries(luts).map(([id, l]) => [id, l.nom])]), k.lut || '', x => { k.lut = x || null; }) : mtNote('Aucune LUT dans ce projet.'),
      mtCurseur('Force', 0, 1, 0.01, k.lut_force ?? 1, v => Math.round(v * 100) + ' %', v => { k.lut_force = v; }),
      mtNote('Les LUT .cube 3D (jusqu\'à 65 points) d\'autres logiciels marchent ici ; elles restent dans le projet.'));
  } else if (onglet === 'accord') {
    const autres = MT.proj.clips.filter(x => x !== c && x.type !== 'fond');
    zone.append(mtNote('Donne à ce clip les couleurs d\'un autre (luminosité, teintes) : utile quand deux caméras ou deux moments ne se ressemblent pas.'),
      autres.length ? el('div', { class: 'mt-puces' }, ...autres.map((x, i) => mtBouton('Clip ' + (MT.proj.clips.indexOf(x) + 1), async () => { mtMemo(); await mtAccorderCouleur(c, x); mtApresChangement(); toast('Couleurs accordées.'); }, 'mt-puce'))) : mtNote('Ajoutez un autre clip pour comparer.'),
      ...(k.match ? [el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); k.match = null; mtApresChangement(); mtPanneauCouleur(c, 'accord'); } }, 'Retirer l\'accord')] : []));
  } else if (onglet === 'scopes') {
    let mode = 'histo'; const cv = el('canvas', { width: 300, height: 140, class: 'mt-scope' });
    const dessiner = () => { mtDessinerApercu(); mtDessinerScopes(cv, mode); };
    zone.append(mtPucesKit({ histo: 'Histogramme', onde: 'Forme d\'onde' }, mode, x => { mode = x; dessiner(); }), cv, el('button', { class: 'mini-lien', type: 'button', onclick: dessiner }, 'Actualiser'));
    setTimeout(dessiner, 50);
  }
  mtPanneau('Couleur', tete, zone,
    el('div', { class: 'mt-puces' }, el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); for (const x of MT.proj.clips) if (x !== c && x.type !== 'fond') x.couleur = JSON.parse(JSON.stringify(k)); mtApresChangement(); toast('Appliqué à tous les clips.'); } }, 'Appliquer à tous'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); c.couleur = mtCouleurNeuve(); mtApresChangement(); mtPanneauCouleur(c, onglet); } }, 'Tout remettre')));
}
function mtRoue(r, surChange, nom) { // roue chromatique : on glisse le point (teinte, force)
  const T = 96, cv = el('canvas', { width: T * 2, height: T * 2, class: 'mt-roue', 'aria-label': nom });
  const dessiner = () => { const x = cv.getContext('2d'), R = T - 4; x.clearRect(0, 0, 2 * T, 2 * T);
    for (let a = 0; a < 360; a += 3) { x.beginPath(); x.moveTo(T, T); x.arc(T, T, R, (a - 1.5 - 90) * Math.PI / 180, (a + 1.6 - 90) * Math.PI / 180); x.closePath(); x.fillStyle = `hsl(${a},70%,55%)`; x.fill(); }
    const g = x.createRadialGradient(T, T, 0, T, T, R); g.addColorStop(0, 'rgba(40,40,40,1)'); g.addColorStop(1, 'rgba(40,40,40,0)'); x.fillStyle = g; x.beginPath(); x.arc(T, T, R, 0, 7); x.fill();
    const ang = ((r.a || 0) - 90) * Math.PI / 180, d = (r.f || 0) * R; x.strokeStyle = '#fff'; x.lineWidth = 3; x.beginPath(); x.arc(T + Math.cos(ang) * d, T + Math.sin(ang) * d, 9, 0, 7); x.stroke();
    x.fillStyle = '#fff'; x.font = '600 20px sans-serif'; x.textAlign = 'center'; x.fillText(nom, T, 2 * T - 2); };
  let memo = false;
  const poser = ev => { const b = cv.getBoundingClientRect(), x = (ev.clientX - b.left) / b.width * 2 - 1, y = (ev.clientY - b.top) / b.height * 2 - 1;
    if (!memo) { mtMemo(); memo = true; } r.f = Math.min(1, Math.hypot(x, y) / 0.96); r.a = (Math.atan2(y, x) * 180 / Math.PI + 90 + 360) % 360; dessiner(); surChange(); };
  cv.addEventListener('pointerdown', ev => { cv.setPointerCapture(ev.pointerId); poser(ev); });
  cv.addEventListener('pointermove', ev => { if (ev.buttons || ev.pointerType === 'touch') poser(ev); });
  cv.addEventListener('pointerup', () => { memo = false; mtSauver(); });
  dessiner(); return cv;
}
function mtEditeurCourbes(k, surChange) {
  let canal = 'm'; const W = 300, H = 220, cv = el('canvas', { width: W * 2, height: H * 2, class: 'mt-courbes' });
  const couleurs = { m: '#FFFFFF', r: '#FF5A5A', g: '#4CD964', b: '#4D8DFF' };
  const dessiner = () => {
    const x = cv.getContext('2d'), w = cv.width, h = cv.height; x.clearRect(0, 0, w, h); x.fillStyle = '#10141d'; x.fillRect(0, 0, w, h);
    x.strokeStyle = 'rgba(255,255,255,.1)'; x.lineWidth = 1; for (let i = 1; i < 4; i++) { x.beginPath(); x.moveTo(w * i / 4, 0); x.lineTo(w * i / 4, h); x.stroke(); x.beginPath(); x.moveTo(0, h * i / 4); x.lineTo(w, h * i / 4); x.stroke(); }
    for (const n of ['m', 'r', 'g', 'b']) { const t = mtCourbeTable(k.courbes[n]); x.strokeStyle = couleurs[n]; x.globalAlpha = n === canal ? 1 : 0.25; x.lineWidth = n === canal ? 4 : 2; x.beginPath(); for (let i = 0; i < 256; i++) { const X = i / 255 * w, Y = h - t[i] * h; i ? x.lineTo(X, Y) : x.moveTo(X, Y); } x.stroke(); }
    x.globalAlpha = 1; x.fillStyle = couleurs[canal]; for (const [px, py] of k.courbes[canal]) { x.beginPath(); x.arc(px * w, h - py * h, 12, 0, 7); x.fill(); }
  };
  let pris = -1, memo = false, dernier = 0;
  const pt = ev => { const b = cv.getBoundingClientRect(); return [Math.max(0, Math.min(1, (ev.clientX - b.left) / b.width)), Math.max(0, Math.min(1, 1 - (ev.clientY - b.top) / b.height))]; };
  cv.addEventListener('pointerdown', ev => {
    cv.setPointerCapture(ev.pointerId); const [x, y] = pt(ev), l = k.courbes[canal];
    pris = l.findIndex(p => Math.hypot(p[0] - x, (p[1] - y) * 0.75) < 0.06);
    const maintenant = Date.now();
    if (pris > 0 && pris < l.length - 1 && maintenant - dernier < 320) { mtMemo(); l.splice(pris, 1); pris = -1; dessiner(); surChange(); return; } // double toucher : retire le point
    dernier = maintenant;
    if (pris < 0) { mtMemo(); memo = true; l.push([x, y]); l.sort((a, b) => a[0] - b[0]); pris = l.findIndex(p => p[0] === x && p[1] === y); dessiner(); surChange(); }
  });
  cv.addEventListener('pointermove', ev => {
    if (pris < 0) return; const l = k.courbes[canal]; let [x, y] = pt(ev);
    if (!memo) { mtMemo(); memo = true; }
    if (pris === 0) x = 0; else if (pris === l.length - 1) x = 1; else x = Math.max(l[pris - 1][0] + 0.01, Math.min(l[pris + 1][0] - 0.01, x));
    l[pris] = [x, y]; dessiner(); surChange();
  });
  cv.addEventListener('pointerup', () => { pris = -1; memo = false; mtSauver(); });
  const puces = mtPucesKit({ m: 'Luminosité', r: 'Rouge', g: 'Vert', b: 'Bleu' }, canal, x => { canal = x; dessiner(); });
  dessiner();
  return el('div', { style: 'display:flex;flex-direction:column;gap:8px' }, puces, cv,
    el('div', { class: 'mt-puces' },
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); k.courbes[canal] = [[0, 0], [0.25, 0.2], [0.75, 0.82], [1, 1]]; dessiner(); surChange(); } }, 'Contraste en S'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); k.courbes[canal] = [[0, 0.08], [1, 0.95]]; dessiner(); surChange(); } }, 'Délavé'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); k.courbes[canal] = [[0, 0], [1, 1]]; dessiner(); surChange(); } }, 'Ligne droite')),
    mtNote('Touchez pour ajouter un point, glissez pour le déplacer, touchez deux fois pour le retirer.'));
}

/* ---------------------------------------------------------------- montage précis */
function mtPanneauMontageFin(c) {
  const z = [];
  if (c.type === 'video') {
    const m = MT.medias.get(c.media) || {}, d0 = { debut: c.debut, fin: c.fin }; let memo = false;
    const slip = el('input', { type: 'range', min: -Math.min(5, c.debut), max: Math.min(5, (m.duree || c.fin) - c.fin), step: 0.04, value: 0 }), out = el('output', {}, '0,0 s');
    slip.addEventListener('input', () => { if (!memo) { mtMemo(); memo = true; } c.debut = d0.debut; c.fin = d0.fin; mtGlisserContenu(c, +slip.value); out.textContent = (+slip.value).toFixed(1) + ' s'; mtCaler(); });
    slip.addEventListener('change', () => { memo = false; mtApresChangement(); });
    z.push(mtTitre('Glisser le contenu'), el('div', { class: 'mt-ligne' }, el('label', {}, 'Décaler'), slip, out), mtNote('La durée reste la même : on montre un autre moment de la vidéo.'));
  }
  const i = MT.proj.clips.indexOf(c);
  if (i < MT.proj.clips.length - 1) {
    let memo = false, prec = 0; const roll = el('input', { type: 'range', min: -2, max: 2, step: 0.04, value: 0 }), out = el('output', {}, '0,0 s');
    roll.addEventListener('input', () => { if (!memo) { mtMemo(); memo = true; } mtDeplacerCoupe(c, +roll.value - prec); prec = +roll.value; out.textContent = (+roll.value).toFixed(1) + ' s'; mtDessinerFrise(); mtCaler(); });
    roll.addEventListener('change', () => { memo = false; mtApresChangement(); });
    z.push(mtTitre('Déplacer la coupe avec le clip suivant'), el('div', { class: 'mt-ligne' }, el('label', {}, 'Coupe'), roll, out));
  }
  if (c.type === 'video') {
    z.push(mtTitre('Coupes en J et en L'), mtCurseur('Son avant (J)', 0, 2, 0.05, c.son_avant || 0, v => v.toFixed(2) + ' s', v => { c.son_avant = v; }),
      mtCurseur('Son après (L)', 0, 2, 0.05, c.son_apres || 0, v => v.toFixed(2) + ' s', v => { c.son_apres = v; }),
      mtBouton('Écouter la coupe', async () => { const t = MT.t; const x = mtPlacement().find(p => p.c.id === c.id); MT.t = Math.max(0, x.debut - 2.5); const d = await mtEcouterTraite(); MT.t = t; toast(`Écoute de ${Math.round(d || 0)} s.`); }, 'mt-puce'),
      mtNote('J : le son du clip commence avant son image. L : il continue sous le clip suivant. Entendu à l\'écoute et dans la vidéo exportée.'),
      mtTitre('Son et image'),
      c.son_dissocie ? el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); mtAssocierSon(c); mtApresChangement(); mtPanneauMontageFin(c); } }, 'Associer le son')
        : el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); mtDissocierSon(c); mtApresChangement(); toast('Le son est sur la piste Voix : déplacez-le, coupez-le.'); mtPanneauMontageFin(c); } }, 'Dissocier le son'),
      mtTitre('Image'),
      el('div', { class: 'mt-puces' }, mtBouton('Arrêt sur image (2 s)', () => mtArretSurImage(2), 'mt-puce'),
        mtBouton(c.inverse ? 'Remettre à l\'endroit' : 'Lecture inversée', async b => { b.textContent = '…'; await mtInverserClip(c, p => { b.textContent = Math.round(p * 100) + ' %'; }); toast('Clip inversé.'); }, 'mt-puce')));
  }
  z.push(mtTitre('Groupe'), el('div', { class: 'mt-puces' },
    ...(i < MT.proj.clips.length - 1 ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); mtGrouperAvecSuivant(c); mtApresChangement(); toast('Clips groupés : ils bougent ensemble.'); } }, 'Grouper avec le suivant')] : []),
    ...(c.groupe ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); mtDegrouper(c); mtApresChangement(); } }, 'Dégrouper'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); for (const x of mtMembresGroupe(c)) { x.filtre = c.filtre; x.reglages = { ...c.reglages }; x.couleur = c.couleur ? JSON.parse(JSON.stringify(c.couleur)) : undefined; } mtApresChangement(); toast('Couleurs appliquées au groupe.'); } }, 'Couleurs sur le groupe')] : [])),
    mtBouton('Supprimer et refermer le trou', async () => mtSupprimerDecalage(), 'btn'));
  mtPanneau('Montage fin', ...z);
}
function mtPanneauRampe(c) {
  const z = el('div', { class: 'mt-puces' });
  const choisir = k => { mtMemo(); if (k === 'aucune') delete c.rampe; else c.rampe = { nom: k, pts: JSON.parse(JSON.stringify(MT_RAMPES[k].pts)) }; mtApresChangement(); mtPanneauRampe(c); };
  z.append(el('button', { class: 'mt-puce' + (!c.rampe ? ' on' : ''), type: 'button', onclick: () => choisir('aucune') }, 'Aucune'));
  for (const [k, r] of Object.entries(MT_RAMPES)) z.append(el('button', { class: 'mt-puce' + (c.rampe && c.rampe.nom === k ? ' on' : ''), type: 'button', onclick: () => choisir(k) }, r.nom));
  const dessin = el('canvas', { width: 600, height: 160, class: 'mt-courbes' });
  if (c.rampe) { const x = dessin.getContext('2d'); x.fillStyle = '#10141d'; x.fillRect(0, 0, 600, 160); x.strokeStyle = '#F4B740'; x.lineWidth = 4; x.beginPath(); for (let i = 0; i <= 100; i++) { const v = mtVitesseRampe(c, i / 100), X = i * 6, Y = 150 - Math.min(4, v) / 4 * 140; i ? x.lineTo(X, Y) : x.moveTo(X, Y); } x.stroke(); x.fillStyle = 'rgba(255,255,255,.5)'; x.font = '20px sans-serif'; x.fillText('4×', 6, 22); x.fillText('1×', 6, 117); }
  const intensite = c.rampe ? mtCurseur('Intensité', 0.2, 2, 0.05, c.rampe.k || 1, v => v.toFixed(2) + '×', v => { const base = MT_RAMPES[c.rampe.nom].pts; c.rampe.k = v; c.rampe.pts = base.map(([p, s]) => [p, Math.max(0.15, 1 + (s - 1) * v)]); }) : null;
  mtPanneau('Courbe de vitesse', z, ...(c.rampe ? [dessin, intensite, mtNote(`Durée du clip : ${mtFmt(mtDureeClip(c))}. Le son suit la vitesse (comme sur CapCut).`)] : [mtNote('La vitesse varie dans le clip : ralenti, accélération, effet « flash ».')]));
}
function mtPanneauVoixEffet(o) {
  mtPanneau('Voix', mtPuces(MT_VOIX_EFFETS, o.voix_effet || 'aucune', k => { o.voix_effet = k === 'aucune' ? undefined : k; }),
    mtBouton('Écouter (8 s)', async () => { const d = await mtEcouterTraite(); toast(`Écoute de ${Math.round(d || 0)} s depuis la tête de lecture.`); }, 'btn'),
    mtNote('L\'effet s\'entend à l\'écoute et dans la vidéo exportée (la lecture rapide de l\'aperçu reste sans effet).'));
}

/* ---------------------------------------------------------------- calque (masque, fusion, cache, lueur, ombre, flou, parent, expression) */
function mtPanneauCalque(type, o, onglet = 'masque') {
  const zone = el('div', { style: 'display:flex;flex-direction:column;gap:8px' });
  const ong = { masque: 'Masque', fusion: 'Fusion', style: 'Lueur et ombre', ...(type !== 'clip' ? { lien: 'Parent et cache', expr: 'Expression' } : {}) };
  if (onglet === 'masque') {
    const m = o.masque = o.masque || { forme: 'aucun', x: 0.5, y: 0.5, l: 0.6, h: 0.6, angle: 0, contour: 0.02, inverse: false };
    const tl = () => MT.t - (type === 'clip' ? mtDebutObjet('clip', o) : o.debut);
    const val = p => (m.kf && m.kf[p] && m.kf[p].length) ? mtValKf({ kf: m.kf, [p]: m[p] }, p, tl()) : m[p];
    const regler = (p, v) => { if (m.kf && m.kf[p] && m.kf[p].length) { const t = +tl().toFixed(3), l = m.kf[p], i = l.findIndex(k => Math.abs(k[0] - t) < 0.04); if (i >= 0) l[i][1] = v; else { l.push([t, v, 'douce']); l.sort((a, b) => a[0] - b[0]); } } else m[p] = v; };
    zone.append(mtPuces({ aucun: 'Aucun', rectangle: 'Rectangle', ellipse: 'Ellipse', libre: 'Tracé libre' }, m.forme, k => { m.forme = k; if (k === 'libre' && !(m.points && m.points.length > 2)) mtCapturerTrace(m); }));
    if (m.forme !== 'aucun') zone.append(
      mtCurseur('Position X', 0, 1, 0.005, val('x'), v => Math.round(v * 100) + ' %', v => regler('x', v)), mtCurseur('Position Y', 0, 1, 0.005, val('y'), v => Math.round(v * 100) + ' %', v => regler('y', v)),
      mtCurseur('Largeur', 0.02, 1.5, 0.005, val('l'), v => Math.round(v * 100) + ' %', v => regler('l', v)), mtCurseur('Hauteur', 0.02, 1.5, 0.005, val('h'), v => Math.round(v * 100) + ' %', v => regler('h', v)),
      mtCurseur('Angle', -90, 90, 1, val('angle') || 0, v => v + '°', v => regler('angle', v)), mtCurseur('Contour progressif', 0, 0.2, 0.002, val('contour') || 0, v => Math.round(v * 1000) / 10 + ' %', v => regler('contour', v)),
      mtBascule('Inverser (cacher l\'intérieur)', m.inverse, v => { m.inverse = v; }),
      el('div', { class: 'mt-puces' },
        el('button', { class: 'mt-puce on', type: 'button', onclick: () => { mtMemo(); m.kf = m.kf || {}; const t = +tl().toFixed(3); for (const p of MT_KF_PROPS.masque) { const v = val(p) ?? 0, l = m.kf[p] = m.kf[p] || [], i = l.findIndex(k => Math.abs(k[0] - t) < 0.04); if (i >= 0) l[i][1] = v; else { l.push([t, v, 'douce']); l.sort((a, b) => a[0] - b[0]); } } mtApresChangement(); toast('Clé du masque posée : avancez et réglez, le masque s\'animera.'); } }, '◆ Clé du masque ici'),
        ...(m.kf ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); delete m.kf; mtApresChangement(); mtPanneauCalque(type, o, 'masque'); } }, 'Retirer l\'animation')] : []),
        ...(m.forme === 'libre' ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => mtCapturerTrace(m) }, 'Redessiner le tracé')] : [])));
  } else if (onglet === 'fusion') zone.append(mtPuces(MT_FUSIONS, o.fusion || 'normal', k => { o.fusion = k; }), mtNote('Produit : assombrit. Écran : éclaircit (idéal pour les lumières, la fumée, les éclats sur fond noir). Incrustation : renforce le contraste.'));
  else if (onglet === 'style') {
    o.lueur = o.lueur || { force: 0, couleur: '#FFFFFF' }; o.ombre_portee = o.ombre_portee || { force: 0 };
    zone.append(mtCurseur('Lueur', 0, 2, 0.05, o.lueur.force, v => Math.round(v * 100) + ' %', v => { o.lueur.force = v; }), el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancier(o.lueur.couleur, c => { o.lueur.couleur = c; })),
      mtCurseur('Ombre portée', 0, 2, 0.05, o.ombre_portee.force, v => Math.round(v * 100) + ' %', v => { o.ombre_portee.force = v; }),
      ...(type !== 'clip' ? [mtCurseur('Flou de mouvement', 0, 1, 0.05, o.flou_mvt || 0, v => Math.round(v * 100) + ' %', v => { o.flou_mvt = v; }), mtNote('Le flou de mouvement se voit quand l\'objet est animé (clés, tremblement, suivi).')] : []));
  } else if (onglet === 'lien') {
    const autres = mtObjetsSuperposes().filter(x => x.o !== o);
    zone.append(mtTitre('Suivre un autre objet (parent)'), mtPuces(Object.fromEntries([['', 'Aucun'], ...autres.map(x => [x.o.id, mtNomObjet(x)])]), o.parent || '', k => { o.parent = k || undefined; }),
      mtNote('L\'objet suit les déplacements, la rotation et la taille de son parent.'),
      mtTitre('Cache (cet objet n\'apparaît qu\'à travers un autre)'), mtPuces(Object.fromEntries([['', 'Aucun'], ...autres.map(x => [x.o.id, mtNomObjet(x)])]), (o.cache || {}).id || '', k => { o.cache = k ? { id: k, mode: (o.cache || {}).mode || 'alpha' } : undefined; }),
      ...(o.cache ? [mtPuces({ alpha: 'Forme', alpha_inv: 'Forme inversée', luma: 'Luminosité', luma_inv: 'Luminosité inversée' }, o.cache.mode, k => { o.cache.mode = k; })] : []),
      mtNote('Exemple : une vidéo visible seulement à l\'intérieur d\'un grand texte. L\'objet qui sert de cache n\'est plus affiché lui-même.'));
  } else if (onglet === 'expr') {
    const e = o.expr = o.expr || { type: 'aucune', freq: 2, ampl: 0.02 };
    zone.append(mtPuces(MT_EXPRS, e.type, k => { e.type = k; if (k === 'rebond') { e.ampl = 0.5; e.freq = 2.5; } if (k === 'tremblement') { e.ampl = 0.02; e.freq = 2; } }),
      ...(e.type === 'tremblement' ? [mtCurseur('Fréquence', 0.2, 12, 0.1, e.freq, v => v.toFixed(1) + ' /s', v => { e.freq = v; }), mtCurseur('Amplitude', 0.002, 0.15, 0.002, e.ampl, v => Math.round(v * 1000) / 10 + ' %', v => { e.ampl = v; })] : []),
      ...(e.type === 'rebond' ? [mtCurseur('Rebond', 0.1, 1.5, 0.05, e.ampl, v => Math.round(v * 100) + ' %', v => { e.ampl = v; }), mtCurseur('Vitesse', 0.5, 6, 0.1, e.freq, v => v.toFixed(1), v => { e.freq = v; })] : []),
      mtNote({ aucune: 'Mouvement automatique, sans poser de clés.', tremblement: 'Bouge tout seul, de façon naturelle (comme « wiggle »).', boucle: 'Répète les clés en boucle (comme « loopOut »).', rebond: 'Petit rebond à chaque arrivée de clé (inertie).' }[e.type]));
  }
  mtPanneau('Calque', mtPucesKit(ong, onglet, k => mtPanneauCalque(type, o, k)), zone);
}
function mtCapturerTrace(m) {
  toast('Touchez l\'image pour poser les points du masque, puis OK.'); m.points = []; m.x = 0.5; m.y = 0.5; m.l = 0.5; m.h = 0.5; // points en coordonnées 0..1 de l'image
  MT.capture = (x, y) => { m.points.push([x, y]); mtDessinerApercu(); const cv = $('mt-canvas'), c = cv.getContext('2d'); c.save(); c.fillStyle = '#F4B740'; for (const [px, py] of m.points) { c.beginPath(); c.arc(px * cv.width, py * cv.height, 4, 0, 7); c.fill(); } c.restore(); };
  const p = $('mt-panneau'); const fin = el('button', { class: 'btn or', type: 'button', onclick: () => { MT.capture = null; if (m.points.length < 3) { m.forme = 'aucun'; toast('Il faut au moins 3 points.'); } mtApresChangement(); } }, 'Terminer le tracé');
  p.append(fin);
}

/* ---------------------------------------------------------------- animateur de texte */
function mtPanneauAnimateur(x) {
  const a = x.animateur = x.animateur || { type: 'aucun', unite: 'lettre', duree: 0.5, decalage: 0.04, sens: 'debut', couleur: '#F4B740' };
  mtPanneau('Animateur de texte', mtPuces(MT_ANIMATEURS, a.type, k => { a.type = k; }),
    mtTitre('Par'), mtPuces({ lettre: 'Lettre', mot: 'Mot' }, a.unite, k => { a.unite = k; a.decalage = k === 'lettre' ? 0.04 : 0.12; }),
    mtTitre('Ordre'), mtPuces({ debut: 'Du début', fin: 'De la fin', hasard: 'Au hasard' }, a.sens || 'debut', k => { a.sens = k; }),
    mtCurseur('Durée par ' + (a.unite === 'mot' ? 'mot' : 'lettre'), 0.1, 1.5, 0.05, a.duree, v => v.toFixed(2) + ' s', v => { a.duree = v; }),
    mtCurseur('Décalage', 0, 0.4, 0.005, a.decalage, v => v.toFixed(3) + ' s', v => { a.decalage = v; }),
    ...(a.type === 'couleur' ? [el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancier(a.couleur, c => { a.couleur = c; }))] : []),
    el('button', { class: 'btn', type: 'button', onclick: () => { MT.t = x.debut; mtSuivreFrise(); mtLire(); } }, 'Voir'));
}

/* ---------------------------------------------------------------- suivi de mouvement */
function mtPanneauSuivi(type, o) {
  const etat = mtNote('1. Placez la tête de lecture au début du mouvement. 2. Touchez « Choisir le point », puis touchez sur l\'image l\'objet à suivre (un visage, un produit…). L\'objet sélectionné le suivra.');
  const go = el('button', { class: 'btn or', type: 'button', onclick: () => {
    toast('Touchez le point à suivre.'); MT.capture = async (x, y) => { MT.capture = null; go.disabled = true;
      try { mtMemo(); const n = await mtSuivrePoint(o, type, x, y, p => { etat.textContent = `Suivi… ${Math.round(p * 100)} %`; }); delete o.expr; mtApresChangement(); etat.textContent = `${n} positions posées (10 par seconde). Corrigez une clé si besoin.`; }
      catch (e) { etat.textContent = 'Suivi impossible : ' + e.message; console.error(e); } finally { go.disabled = false; } };
  } }, 'Choisir le point');
  mtPanneau('Suivre un mouvement', etat, go, ...(mtAKf(o) ? [el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); if (o.kf) { delete o.kf.x; delete o.kf.y; } mtApresChangement(); } }, 'Retirer le suivi')] : []));
}

/* ---------------------------------------------------------------- courbe des clés (éditeur de graphique) */
function mtPanneauCourbeCles(type, o) {
  const premier = Object.values(o.kf || {}).find(l => l && l.length > 1), actuelle = (premier && premier[1] && premier[1][2]) || 'douce';
  let bz = String(actuelle).startsWith('bz:') ? actuelle.slice(3).split(',').map(Number) : actuelle === 'lineaire' ? [0, 0, 1, 1] : actuelle === 'rapide' ? [0.2, 0.9, 0.3, 1] : [0.42, 0, 0.58, 1];
  const W = 300, cv = el('canvas', { width: W * 2, height: W * 2, class: 'mt-courbes' });
  const pad = 0.18, X = v => (pad + v * (1 - 2 * pad)) * cv.width, Y = v => (1 - pad - v * (1 - 2 * pad)) * cv.height;
  const dessiner = () => { const x = cv.getContext('2d'); x.fillStyle = '#10141d'; x.fillRect(0, 0, cv.width, cv.height);
    x.strokeStyle = 'rgba(255,255,255,.15)'; x.strokeRect(X(0), Y(1), X(1) - X(0), Y(0) - Y(1));
    x.strokeStyle = 'rgba(244,183,64,.6)'; x.lineWidth = 2; x.beginPath(); x.moveTo(X(0), Y(0)); x.lineTo(X(bz[0]), Y(bz[1])); x.moveTo(X(1), Y(1)); x.lineTo(X(bz[2]), Y(bz[3])); x.stroke();
    x.strokeStyle = '#FFFFFF'; x.lineWidth = 5; x.beginPath(); x.moveTo(X(0), Y(0)); x.bezierCurveTo(X(bz[0]), Y(bz[1]), X(bz[2]), Y(bz[3]), X(1), Y(1)); x.stroke();
    x.fillStyle = '#F4B740'; for (const [a, b] of [[bz[0], bz[1]], [bz[2], bz[3]]]) { x.beginPath(); x.arc(X(a), Y(b), 16, 0, 7); x.fill(); }
    x.fillStyle = 'rgba(255,255,255,.5)'; x.font = '22px sans-serif'; x.fillText('temps →', X(0.7), Y(0) + 34); x.fillText('valeur', 8, Y(1) - 10); };
  let pris = -1;
  const pos = ev => { const b = cv.getBoundingClientRect(); return [((ev.clientX - b.left) / b.width - pad) / (1 - 2 * pad), (1 - pad - (ev.clientY - b.top) / b.height) / (1 - 2 * pad)]; };
  cv.addEventListener('pointerdown', ev => { cv.setPointerCapture(ev.pointerId); const [a, b] = pos(ev); pris = Math.hypot(a - bz[0], b - bz[1]) < Math.hypot(a - bz[2], b - bz[3]) ? 0 : 2; });
  cv.addEventListener('pointermove', ev => { if (pris < 0) return; const [a, b] = pos(ev); bz[pris] = Math.max(0, Math.min(1, a)); bz[pris + 1] = Math.max(-0.6, Math.min(1.6, b)); dessiner(); });
  cv.addEventListener('pointerup', () => { if (pris < 0) return; pris = -1; mtMemo(); mtCourbeCles(o, 'bz:' + bz.map(v => +v.toFixed(3)).join(',')); mtApresChangement(); });
  dessiner();
  const presets = el('div', { class: 'mt-puces' });
  for (const [k, n] of Object.entries({ ...MT_COURBES, ...MT_COURBES_PRO })) presets.append(el('button', { class: 'mt-puce' + (k === actuelle ? ' on' : ''), type: 'button', onclick: () => { mtMemo(); mtCourbeCles(o, k); mtApresChangement(); mtPanneauCourbeCles(type, o); } }, n));
  mtPanneau('Courbe entre les clés', presets, cv, mtNote('Tirez les deux poignées : pente forte = mouvement rapide, pente douce = lent. S\'applique à toutes les clés de l\'objet.'),
    el('button', { class: 'btn', type: 'button', onclick: () => { MT.t = mtDebutObjet(type, o); mtSuivreFrise(); mtLire(); } }, 'Voir'));
}

/* ---------------------------------------------------------------- repères et rythme */
function mtPanneauReperes() {
  const l = MT.proj.marqueurs || [], liste = el('div', { style: 'display:flex;flex-direction:column;gap:6px' });
  for (const m of l.filter(x => x.genre !== 'rythme')) liste.append(el('div', { class: 'mt-seg' }, el('button', { class: 'mini-lien', type: 'button', onclick: () => { MT.t = m.t; mtSuivreFrise(); mtCaler(); } }, mtFmt(m.t)),
    mtChampTexte(m.nom, v => { m.nom = v; }, 'Nom du repère'), el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); MT.proj.marqueurs = l.filter(x => x !== m); mtApresChangement(); mtPanneauReperes(); } }, '✕')));
  const nbR = l.filter(x => x.genre === 'rythme').length;
  mtPanneau('Repères', el('div', { class: 'mt-puces' },
      el('button', { class: 'mt-puce on', type: 'button', onclick: () => { mtMemo(); mtAjouterRepere(MT.t, ''); mtApresChangement(); mtPanneauReperes(); } }, '+ Repère ici'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => mtRepereVoisin(-1) }, '‹ Précédent'), el('button', { class: 'mt-puce', type: 'button', onclick: () => mtRepereVoisin(1) }, 'Suivant ›')),
    liste, mtTitre(`Rythme de la musique${nbR ? ` (${nbR} temps forts)` : ''}`),
    el('div', { class: 'mt-puces' },
      mtBouton('Trouver les temps forts', async () => { const a = MT.proj.audios.find(x => x.genre === 'musique'); if (!a) { toast('Ajoutez d\'abord une musique.'); return; } await mtRythmeDe(a); mtPanneauReperes(); }, 'mt-puce'),
      ...(nbR ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { const n = mtCalerSurRythme(); toast(n ? `${n} coupe${n > 1 ? 's' : ''} calée${n > 1 ? 's' : ''} sur le rythme.` : 'Rien à caler.'); } }, 'Caler les coupes sur le rythme'),
        el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); MT.proj.marqueurs = l.filter(x => x.genre !== 'rythme'); mtApresChangement(); mtPanneauReperes(); } }, 'Effacer le rythme')] : [])),
    mtNote('Les temps forts servent aussi aux effets « Zoom pulsé » et « Flash » et à « Couper au rythme ».'));
}
async function mtRythmeDe(a) {
  toast('Écoute de la musique…'); const temps = await mtDetecterRythme(a);
  mtMemo(); MT.proj.marqueurs = (MT.proj.marqueurs || []).filter(x => x.genre !== 'rythme'); for (const t of temps) mtAjouterRepere(t, '', 'rythme');
  mtApresChangement(); toast(`${temps.length} temps forts trouvés.`); return temps.length;
}
function mtPanneauRythme(a) {
  const c = MT.proj.clips.find(x => x.type === 'video');
  mtPanneau('Rythme', mtBouton('Trouver les temps forts', async () => { await mtRythmeDe(a); mtPanneauRythme(a); }, 'btn or'),
    el('div', { class: 'mt-puces' }, el('button', { class: 'mt-puce', type: 'button', onclick: () => { const n = mtCalerSurRythme(); toast(n ? `${n} coupes calées.` : 'Trouvez d\'abord les temps forts.'); } }, 'Caler les coupes'),
      ...(c ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { const x = MT.sel && MT.sel.type === 'clip' ? mtObjetSel() : MT.proj.clips.find(y => y.type === 'video'); const n = mtCouperAuRythme(x); toast(n ? `Clip coupé en ${n + 1}.` : 'Aucun temps fort dans ce clip.'); } }, 'Couper le 1er clip au rythme')] : [])),
    mtNote('Comme « Auto Beat » : des repères jaunes se posent sur les temps forts, puis les coupes s\'y calent.'));
}

/* ---------------------------------------------------------------- pistes */
function mtPanneauPistes() {
  const lignes = Object.entries(MT_PISTES).map(([k, nom]) => {
    const e = mtEtatPiste(k), son = ['clips', 'incrustations', 'musique', 'voix', 'effet'].includes(k);
    const bt = (lib, cle, titre) => el('button', { class: 'mt-puce' + (e[cle] ? ' on' : ''), type: 'button', title: titre, onclick: () => { mtMemo(); e[cle] = !e[cle]; mtApresChangement(); mtPanneauPistes(); } }, lib);
    return el('div', { class: 'mt-piste' }, el('strong', {}, nom), bt('🔒', 'verrou', 'Verrouiller'), ...(son ? [bt('M', 'muet', 'Muet'), bt('S', 'solo', 'Solo')] : []),
      ...(k !== 'clips' ? [el('button', { class: 'mini-lien', type: 'button', onclick: () => { const n = mtSupprimerVides({ incrustations: 'incrustation', textes: 'texte', elements: 'element', graphismes: 'graphisme' }[k] || k); toast(n ? `${n} vide${n > 1 ? 's' : ''} refermé${n > 1 ? 's' : ''}.` : 'Aucun vide.'); } }, 'Refermer les vides')] : []));
  });
  mtPanneau('Pistes', ...lignes, mtNote('🔒 : plus de geste possible sur la piste. M : muet. S : seule piste entendue.'));
}
async function mtBasculerVu() {
  const vu = $('mt-vu'); if (!vu) return;
  if (mtEnv) { mtEnv = null; vu.classList.remove('vu'); mtOutils(); return; }
  toast('Calcul du niveau sonore…'); await mtCalculerEnveloppe(); vu.classList.add('vu'); mtDessinerVu(); mtOutils();
}

/* ---------------------------------------------------------------- effets vidéo */
function mtPanneauEffetsVideo() {
  const z = el('div', { class: 'mt-puces' });
  for (const [k, n] of Object.entries(MT_EFFETS_VIDEO)) z.append(el('button', { class: 'mt-puce', type: 'button', onclick: () => {
    mtMemo(); const x = mtPlacement().find(p => MT.t >= p.debut && MT.t < p.fin), fin = x ? Math.max(MT.t + 1, x.fin) : MT.t + 2;
    const e = { id: mtId(), type: k, debut: MT.t, fin: Math.min(fin, MT.t + 4), force: 1 }; mtListe('effet_video').push(e); MT.sel = { type: 'effet_video', id: e.id }; mtFermerPanneau(); mtApresChangement();
  } }, '✶ ' + n));
  mtPanneau('Effets vidéo', mtNote('L\'effet se pose à la tête de lecture, sur une piste à part : tirez ses poignées pour régler sa durée.'), z);
}
function mtPanneauEffetVideo(e) {
  mtPanneau('Effet vidéo', mtPuces(MT_EFFETS_VIDEO, e.type, k => { e.type = k; }), mtCurseur('Force', 0.1, 2, 0.05, e.force ?? 1, v => Math.round(v * 100) + ' %', v => { e.force = v; }),
    el('button', { class: 'btn', type: 'button', onclick: () => { MT.t = e.debut; mtSuivreFrise(); mtLire(); } }, 'Voir'));
}
function mtPanneauToile() {
  const t = MT.proj.toile = MT.proj.toile || { type: 'flou', motif: 'points', couleur2: '#F4B740' };
  mtPanneau('Arrière-plan de la toile', mtPuces(MT_TOILES, t.type, k => { t.type = k; }),
    ...(t.type === 'motif' ? [mtPuces(MT_MOTIFS, t.motif, k => { t.motif = k; }), el('div', { class: 'mt-ligne' }, el('label', {}, 'Motif'), mtNuancier(t.couleur2, c => { t.couleur2 = c; }))] : []),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Fond'), mtNuancier(MT.proj.fond, c => { MT.proj.fond = c; })),
    mtNote('Se voit derrière les clips en « Adapter », les personnes détourées et les clips masqués.'));
}

/* ---------------------------------------------------------------- copier / coller */
function mtPanneauColler(o) {
  const groupes = { couleur: ['filtre', 'reglages', 'couleur'], cles: ['kf', 'expr'], transition: ['transition'], vitesse: ['vitesse', 'rampe'], son: ['volume', 'voix_effet'], calque: ['masque', 'fusion', 'lueur', 'ombre_portee', 'flou_mvt'], cadrage: ['cadrage', 'zoom'] };
  const noms = { couleur: 'Couleur et filtres', cles: 'Clés et expression', transition: 'Transition', vitesse: 'Vitesse', son: 'Son', calque: 'Calque', cadrage: 'Cadrage' };
  const choix = new Set(Object.keys(groupes).filter(g => groupes[g].some(k => MT.presse[k] !== undefined)));
  const cases = [...choix].map(g => { const i = el('input', { type: 'checkbox' }); i.checked = true; i.onchange = () => { i.checked ? choix.add(g) : choix.delete(g); }; return el('label', { class: 'mt-ligne', style: 'gap:10px' }, i, noms[g]); });
  const cles = () => [...choix].flatMap(g => groupes[g]);
  mtPanneau('Coller les attributs', ...cases, el('div', { class: 'mt-puces' },
    el('button', { class: 'mt-puce on', type: 'button', onclick: () => { mtCollerAttributs([o], cles()); toast('Collé.'); } }, 'Sur cet objet'),
    ...(MT.sel && MT.sel.type === 'clip' ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { const n = mtCollerAttributs(MT.proj.clips.filter(c => c.type !== 'fond'), cles()); toast(`Collé sur ${n} clips.`); } }, 'Sur tous les clips')] : [])));
}

/* ---------------------------------------------------------------- détourage de personne */
function mtPanneauDetourage(o) {
  const etat = mtNote('Retire l\'arrière-plan d\'une personne, image par image (8 par seconde), dans le téléphone. Le modèle (5 Mo) se télécharge une seule fois. Comptez environ une minute pour 10 secondes de vidéo.');
  mtPanneau('Détourer la personne', etat,
    mtBouton(o.detourage ? 'Refaire le détourage' : 'Détourer', async b => { b.textContent = '…'; mtMemo(); await mtDetourerVideo(o, p => { etat.textContent = `Détourage… ${Math.round(p * 100)} %`; }); mtApresChangement(); etat.textContent = 'Fond retiré : réglez l\'arrière-plan avec « Toile », ou mettez une autre vidéo dessous.'; }, 'btn or'),
    ...(o.detourage ? [el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); delete o.detourage; mtApresChangement(); mtPanneauDetourage(o); } }, 'Remettre le fond')] : []));
}
