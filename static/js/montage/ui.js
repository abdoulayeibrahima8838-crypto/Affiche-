/* Montage vidéo — écrans, frise, outils, panneaux et gestes. */
const MT_IC = {
  ajouter: '<path d="M12 5v14M5 12h14"/>', texte: '<path d="M5 6h14M12 6v13"/>', element: '<path d="m12 3 2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.4 6.8 19.1l1-5.8L3.5 9.2l5.9-.8z"/>',
  musique: '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>', micro: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  st: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 15h4M13 15h4M7 11h10"/>', format: '<rect x="6" y="3" width="12" height="18" rx="2"/>',
  scinder: '<path d="M12 3v18M7 8l-4 4 4 4M17 8l4 4-4 4"/>', vitesse: '<path d="M12 13 16 8"/><path d="M4 18a9 9 0 1 1 16 0"/>', volume: '<path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M17 9a4 4 0 0 1 0 6"/>',
  filtre: '<circle cx="9" cy="9" r="6"/><circle cx="15" cy="15" r="6"/>', reglage: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  cadrage: '<path d="M7 3v14h14"/><path d="M3 7h14v14"/>', dupliquer: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>', supprimer: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  gauche: '<path d="m15 18-6-6 6-6"/>', droite: '<path d="m9 18 6-6-6-6"/>', modifier: '<path d="M4 20h4L19 9l-4-4L4 16z"/>', anim: '<path d="M4 12h3l3-7 4 14 3-7h3"/>',
  duree: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 2h6"/>', fondu: '<path d="M3 20 21 4"/><path d="M3 20h18"/>', transition: '<rect x="3" y="6" width="8" height="12" rx="1"/><rect x="13" y="6" width="8" height="12" rx="1"/>',
};
const mtIco = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${MT_IC[n] || ''}</svg>`;
const MT_COULEURS = ['#FFFFFF', '#111111', '#F4B740', '#FF7657', '#E3141F', '#3DD68C', '#1F6BFF', '#8B5CF6', '#FF4FA3', '#0B2DA6'];

/* ---------------------------------------------------------------- liste des montages */
async function ouvrirMontages() {
  aller('e-montages');
  mtChargerPolices();
  try { MT.regles = await (await fetch('/montage/regles')).json(); } catch (e) { MT.regles = { comptes: false, cout_sans_mention: 20 }; }
  const zone = $('mt-liste'); zone.innerHTML = '';
  let projets = [];
  try { projets = (await mtLireProjets()).sort((a, b) => b.modifie - a.modifie); } catch (e) {}
  if (!projets.length) zone.append(el('p', { class: 'sous' }, 'Aucun montage pour le moment.'));
  for (const p of projets) {
    const d = p.clips.reduce((s, c) => s + (c.type === 'image' ? c.duree : (c.fin - c.debut) / (c.vitesse || 1)), 0);
    zone.append(el('div', { class: 'mt-projet' },
      el('div', { class: 'tx' }, el('strong', {}, p.nom), el('span', {}, `${p.format} · ${mtFmt(d)} · ${p.clips.length} clip${p.clips.length > 1 ? 's' : ''} · ${new Date(p.modifie).toLocaleDateString('fr-FR')}`)),
      el('button', { class: 'mt-b or', type: 'button', onclick: () => mtOuvrir(p) }, 'Ouvrir'),
      el('button', { class: 'mt-b', type: 'button', 'aria-label': 'Supprimer', html: mtIco('supprimer'), onclick: async () => { if (confirm('Supprimer ce montage de votre téléphone ?')) { await mtSupprimerProjet(p.id); ouvrirMontages(); } } })));
  }
}
async function mtCreer(format) { await mtOuvrir(mtNouveauProjet(format)); mtSauver(true); }

async function mtOuvrir(p) {
  MT.proj = JSON.parse(JSON.stringify(p)); MT.t = 0; MT.sel = null; MT.histo = []; MT.futur = [];
  mtConstruire();
  aller('e-montage');
  await mtChargerPolices();
  await mtChargerMediasProjet(); await mtPreparerElements();
  mtRafraichir(); mtCaler();
}

/* ---------------------------------------------------------------- éditeur */
function mtConstruire() {
  const e = $('e-montage'); if (e.dataset.pret) return; e.dataset.pret = '1';
  e.innerHTML = `
  <div class="mt-haut">
    <button class="mt-b" type="button" aria-label="Retour" onclick="mtQuitter()">${mtIco('gauche')}</button>
    <input id="mt-nom" aria-label="Nom du montage" maxlength="60">
    <button class="mt-b" id="mt-annuler" type="button" aria-label="Annuler" onclick="mtAnnuler()"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/></svg></button>
    <button class="mt-b" id="mt-retablir" type="button" aria-label="Rétablir" onclick="mtRetablir()"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m15 14 5-5-5-5"/><path d="M20 9H10a6 6 0 0 0 0 12h3"/></svg></button>
    <button class="mt-b or" type="button" onclick="mtPanneauExport()">Exporter</button>
  </div>
  <div class="mt-scene" id="mt-scene"><canvas id="mt-canvas" width="304" height="540"></canvas><div class="mt-vide" id="mt-vide">Touchez « Ajouter » pour mettre vos vidéos et vos photos.</div></div>
  <div class="mt-transport"><span id="mt-temps">0:00.0 / 0:00.0</span>
    <button id="mt-lire" type="button" aria-label="Lecture" onclick="mtLire()"><svg class="play" width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4v16l13-8z"/></svg><svg class="pause" width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg></button>
    <span class="mt-zoom"><button class="mt-b" type="button" aria-label="Réduire la frise" onclick="mtZoomFrise(0.7)">−</button><button class="mt-b" type="button" aria-label="Agrandir la frise" onclick="mtZoomFrise(1.4)">+</button></span></div>
  <div style="position:relative"><div class="mt-tete"></div><div class="mt-frise" id="mt-frise"><div class="mt-int" id="mt-int"></div></div></div>
  <div class="mt-outils" id="mt-outils"></div>
  <div class="mt-panneau" id="mt-panneau"></div>
  <input type="file" id="mt-fichier" accept="video/*,image/*" multiple class="sr">
  <input type="file" id="mt-fichier-son" accept="audio/*" class="sr">
  <input type="file" id="mt-fichier-img" accept="image/*" class="sr">`;
  $('mt-nom').addEventListener('change', ev => { mtMemo(); MT.proj.nom = ev.target.value.trim() || MT.proj.nom; mtSauver(); });
  $('mt-fichier').addEventListener('change', ev => mtImporterFichiers([...ev.target.files]).finally(() => { ev.target.value = ''; }));
  $('mt-fichier-son').addEventListener('change', ev => { const f = ev.target.files[0]; ev.target.value = ''; if (f) mtAjouterSon(f, f.name, 'musique'); });
  $('mt-fichier-img').addEventListener('change', ev => { const f = ev.target.files[0]; ev.target.value = ''; if (f) mtAjouterImageSuperposee(f); });
  const fr = $('mt-frise');
  fr.addEventListener('scroll', () => { if (MT.lecture || mtDefilementAuto) return; MT.t = Math.max(0, Math.min(mtDuree(), fr.scrollLeft / MT.pps)); mtMajTemps(); mtCaler(); }, { passive: true });
  mtGestesFrise(fr); mtGestesScene($('mt-canvas'));
  window.addEventListener('resize', () => { if ($('e-montage').classList.contains('actif')) mtRafraichir(); });
}
function mtQuitter() { mtPause(); mtSauver(true); mtFermerPanneau(); retour(); }

let mtDefilementAuto = false;
function mtSuivreFrise() {
  const fr = $('mt-frise'); if (!fr) return;
  mtDefilementAuto = true; fr.scrollLeft = MT.t * MT.pps; mtMajTemps();
  requestAnimationFrame(() => { mtDefilementAuto = false; });
}
function mtMajTemps() { const x = $('mt-temps'); if (x) x.textContent = `${mtFmt(MT.t)} / ${mtFmt(mtDuree())}`; }
function mtZoomFrise(k) { MT.pps = Math.max(8, Math.min(400, MT.pps * k)); mtDessinerFrise(); mtSuivreFrise(); }

function mtRafraichir() {
  if (!MT.proj) return;
  mtNettoyerVids();
  if (MT.sel && !mtObjetSel()) MT.sel = null;
  $('mt-nom').value = MT.proj.nom;
  $('mt-annuler').disabled = !MT.histo.length; $('mt-retablir').disabled = !MT.futur.length;
  $('mt-vide').style.display = MT.proj.clips.length ? 'none' : 'grid';
  MT.t = Math.min(MT.t, mtDuree());
  // taille de l'aperçu dans la scène
  const sc = $('mt-scene'), cv = $('mt-canvas'), [l, h] = MT_FORMATS[MT.proj.format];
  const k = Math.min((sc.clientWidth - 20) / l, (sc.clientHeight - 8) / h);
  if (k > 0) { cv.style.width = Math.floor(l * k) + 'px'; cv.style.height = Math.floor(h * k) + 'px'; }
  mtDessinerFrise(); mtOutils(); mtSuivreFrise(); mtCaler();
}

/* ---------------------------------------------------------------- frise */
const MT_RANGS = { regle: 0, clips: 22, textes: 82, elements: 110, st: 138, audios: 162 };
function mtDessinerFrise() {
  const fr = $('mt-frise'), int = $('mt-int'); if (!fr) return;
  const W = fr.clientWidth || 360, demi = W / 2, D = mtDuree(), pps = MT.pps;
  int.style.width = (D * pps + W) + 'px';
  int.innerHTML = '';
  const X = t => demi + t * pps;
  // règle
  const regle = el('div', { class: 'mt-regle' }); const pas = pps > 120 ? 0.5 : pps > 50 ? 1 : pps > 20 ? 2 : 5;
  for (let t = 0; t <= D + 0.001; t += pas) { const s = el('span', {}, mtFmt(t).replace(/\.0$/, '')); s.style.left = X(t) + 'px'; regle.append(s); }
  int.append(regle);
  // clips
  const P = mtPlacement();
  P.forEach((x, i) => {
    const c = x.c, m = MT.medias.get(c.media) || {};
    const d = el('div', { class: 'mt-clip' + (mtEstSel('clip', c.id) ? ' sel' : ''), 'data-id': c.id }, el('span', { class: 'dur' }, mtFmt(x.fin - x.debut)));
    d.style.left = X(x.debut) + 'px'; d.style.width = Math.max(6, (x.fin - x.debut) * pps - 2) + 'px'; d.style.top = MT_RANGS.clips + 'px';
    if (m.vignette) d.style.backgroundImage = `url(${m.vignette})`; else mtVignette(m).then(u => { if (u) d.style.backgroundImage = `url(${u})`; });
    if (mtEstSel('clip', c.id)) mtPoignees(d, 'clip', c);
    int.append(d);
    if (i < P.length - 1) {
      const tr = (c.transition || {}).type || 'aucune';
      const b = el('button', { class: 'mt-trans' + (tr === 'aucune' ? ' vide' : ''), type: 'button', 'aria-label': 'Transition', onclick: ev => { ev.stopPropagation(); MT.sel = { type: 'clip', id: c.id }; mtRafraichir(); mtPanneauTransition(c); } }, tr === 'aucune' ? '|' : '◇');
      b.style.left = X(P[i + 1].debut + (x.fin - P[i + 1].debut) / 2) + 'px'; b.style.top = (MT_RANGS.clips + 15) + 'px';
      int.append(b);
    }
  });
  const barre = (type, o, rang, texte, cls = '') => {
    const d = el('div', { class: `mt-barre ${type} ${cls}` + (mtEstSel(type, o.id) ? ' sel' : ''), 'data-id': o.id, 'data-type': type }, texte);
    d.style.left = X(o.debut) + 'px'; d.style.width = Math.max(10, (o.fin - o.debut) * pps) + 'px'; d.style.top = rang + 'px';
    if (mtEstSel(type, o.id)) mtPoignees(d, type, o);
    int.append(d);
  };
  for (const x of MT.proj.textes) barre('texte', x, MT_RANGS.textes, 'T  ' + x.texte.replace(/\n/g, ' '));
  for (const e of MT.proj.elements) barre('element', e, MT_RANGS.elements, e.elem ? '★ ' + ((MT_ELEMENTS || {})[e.elem] || {}).nom : '▣ Image');
  for (const s of MT.proj.sous_titres.segments) barre('st', s, MT_RANGS.st, s.texte);
  for (const a of MT.proj.audios) barre('audio', { ...a, fin: a.debut + (a.src_fin - a.src_debut) }, MT_RANGS.audios, (a.genre === 'voix' ? '🎙 ' : '♪ ') + (a.nom || 'Son'), a.genre === 'voix' ? 'voix' : '');
  mtMajTemps();
}
async function mtVignette(m) {
  if (!m || m.vignette) return m && m.vignette;
  if (m.type === 'image' && m.img) { const c = document.createElement('canvas'); c.height = 54; c.width = Math.round(54 * m.l / m.h); c.getContext('2d').drawImage(m.img, 0, 0, c.width, c.height); m.vignette = c.toDataURL('image/jpeg', 0.7); return m.vignette; }
  if (m.type !== 'video') return null;
  if (m._vg) return m._vg;
  m._vg = new Promise(ok => {
    const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.preload = 'auto'; v.src = m.url;
    v.onloadeddata = () => { v.currentTime = Math.min(0.5, (m.duree || 1) / 2); };
    v.onseeked = () => { const c = document.createElement('canvas'); c.height = 54; c.width = Math.round(54 * v.videoWidth / v.videoHeight) || 54; c.getContext('2d').drawImage(v, 0, 0, c.width, c.height); m.vignette = c.toDataURL('image/jpeg', 0.7); v.removeAttribute('src'); v.load(); ok(m.vignette); };
    v.onerror = () => ok(null); setTimeout(() => ok(null), 6000);
  });
  return m._vg;
}
function mtPoignees(d, type, o) {
  d.append(el('div', { class: 'mt-poignee g', 'data-bord': 'g' }), el('div', { class: 'mt-poignee d', 'data-bord': 'd' }));
}
function mtEstSel(type, id) { return MT.sel && MT.sel.type === type && MT.sel.id === id; }
function mtObjetSel() {
  if (!MT.sel) return null; const s = MT.sel, p = MT.proj;
  const liste = { clip: p.clips, texte: p.textes, element: p.elements, audio: p.audios, st: p.sous_titres.segments }[s.type];
  return liste ? liste.find(x => x.id === s.id) : null;
}
function mtSelectionner(type, id) { MT.sel = type ? { type, id } : null; mtFermerPanneau(); mtDessinerFrise(); mtOutils(); mtDessinerApercu(); }

/* points d'aimantation : tête de lecture, bords des clips, début */
function mtAimanter(t, sauf) {
  const pts = [0, MT.t, ...mtPlacement().flatMap(x => [x.debut, x.fin]), ...MT.proj.textes.concat(MT.proj.elements).filter(o => o.id !== sauf).flatMap(o => [o.debut, o.fin])];
  const seuil = 10 / MT.pps; let best = t, d = seuil;
  for (const p of pts) if (Math.abs(p - t) < d) { d = Math.abs(p - t); best = p; }
  return best;
}

function mtGestesFrise(fr) {
  let geste = null, appui = null;
  // pincer pour zoomer
  let pinceD = 0, ppsDepart = 0;
  fr.addEventListener('touchstart', ev => { if (ev.touches.length === 2) { pinceD = Math.hypot(ev.touches[0].clientX - ev.touches[1].clientX, ev.touches[0].clientY - ev.touches[1].clientY); ppsDepart = MT.pps; } }, { passive: true });
  fr.addEventListener('touchmove', ev => {
    if (ev.touches.length === 2 && pinceD) { ev.preventDefault(); const d = Math.hypot(ev.touches[0].clientX - ev.touches[1].clientX, ev.touches[0].clientY - ev.touches[1].clientY); MT.pps = Math.max(8, Math.min(400, ppsDepart * d / pinceD)); mtDessinerFrise(); mtSuivreFrise(); }
  }, { passive: false });
  fr.addEventListener('touchend', () => { pinceD = 0; });

  fr.addEventListener('pointerdown', ev => {
    const cible = ev.target.closest('.mt-clip, .mt-barre'); if (!cible || ev.target.closest('.mt-trans')) return;
    const poignee = ev.target.closest('.mt-poignee');
    const type = cible.classList.contains('mt-clip') ? 'clip' : cible.dataset.type, id = cible.dataset.id;
    geste = { type, id, x0: ev.clientX, y0: ev.clientY, bord: poignee ? poignee.dataset.bord : null, bouge: false, memo: false, el: cible, pid: ev.pointerId, deplace: false };
    if (poignee || (mtEstSel(type, id) && type !== 'clip')) { fr.style.overflowX = 'hidden'; try { fr.setPointerCapture(ev.pointerId); } catch (e) {} }
    if (type === 'clip' && !poignee) appui = setTimeout(() => { geste.deplace = true; fr.style.overflowX = 'hidden'; cible.classList.add('deplace'); try { fr.setPointerCapture(geste.pid); } catch (e) {} navigator.vibrate && navigator.vibrate(20); }, 380);
    const o = mtTrouver(type, id); geste.o0 = o ? JSON.parse(JSON.stringify(o)) : null;
  });
  fr.addEventListener('pointermove', ev => {
    if (!geste || ev.pointerId !== geste.pid) return;
    const dx = ev.clientX - geste.x0;
    if (Math.abs(dx) > 6 || Math.abs(ev.clientY - geste.y0) > 6) { geste.bouge = true; if (!geste.deplace) clearTimeout(appui); }
    const actif = geste.bord || geste.deplace || (mtEstSel(geste.type, geste.id) && geste.type !== 'clip');
    if (!actif || !geste.bouge) return;
    if (!geste.memo) { mtMemo(); geste.memo = true; }
    const o = mtTrouver(geste.type, geste.id), o0 = geste.o0, dt = dx / MT.pps; if (!o) return;
    if (geste.deplace) { geste.el.style.transform = `translateX(${dx}px)`; return; }
    if (geste.type === 'clip') {
      const m = MT.medias.get(o.media) || {}, v = o.vitesse || 1;
      if (o.type === 'image') { if (geste.bord === 'd') o.duree = Math.max(0.3, o0.duree + dt); else o.duree = Math.max(0.3, o0.duree - dt); }
      else if (geste.bord === 'g') o.debut = Math.max(0, Math.min(o.fin - 0.2, o0.debut + dt * v));
      else o.fin = Math.min(m.duree || o0.fin, Math.max(o.debut + 0.2, o0.fin + dt * v));
    } else if (geste.type === 'audio') {
      const m = MT.medias.get(o.media) || {};
      if (geste.bord === 'g') { const n = Math.max(0, Math.min(o.src_fin - 0.2, o0.src_debut + dt)); o.debut = o0.debut + (n - o0.src_debut); o.src_debut = n; }
      else if (geste.bord === 'd') o.src_fin = Math.min(m.duree || o0.src_fin, Math.max(o.src_debut + 0.2, o0.src_fin + dt));
      else o.debut = Math.max(0, mtAimanter(o0.debut + dt, o.id));
    } else {
      if (geste.bord === 'g') o.debut = Math.max(0, Math.min(o.fin - 0.2, mtAimanter(o0.debut + dt, o.id)));
      else if (geste.bord === 'd') o.fin = Math.max(o.debut + 0.2, mtAimanter(o0.fin + dt, o.id));
      else { const n = Math.max(0, mtAimanter(o0.debut + dt, o.id)); o.fin = n + (o0.fin - o0.debut); o.debut = n; }
    }
    mtDessinerFrise(); mtCaler();
  });
  const fin = ev => {
    if (!geste || ev.pointerId !== geste.pid) return;
    clearTimeout(appui); fr.style.overflowX = 'auto';
    const g = geste; geste = null;
    if (g.deplace) { // réordonner le clip
      const dx = ev.clientX - g.x0, P = mtPlacement(), i = P.findIndex(x => x.c.id === g.id);
      if (i >= 0 && Math.abs(dx) > 10) {
        const centre = (P[i].debut + P[i].fin) / 2 + dx / MT.pps;
        let j = P.filter(x => (x.debut + x.fin) / 2 < centre && x.c.id !== g.id).length;
        mtMemo(); const [c] = MT.proj.clips.splice(i, 1); MT.proj.clips.splice(j, 0, c);
      }
      mtApresChangement(); return;
    }
    if (!g.bouge) { mtSelectionner(mtEstSel(g.type, g.id) && g.type === 'clip' ? null : g.type, mtEstSel(g.type, g.id) && g.type === 'clip' ? null : g.id); return; }
    if (g.memo) mtApresChangement();
  };
  fr.addEventListener('pointerup', fin); fr.addEventListener('pointercancel', fin);
  // toucher le vide de la frise : désélectionner
  fr.addEventListener('click', ev => { if (!ev.target.closest('.mt-clip, .mt-barre, .mt-trans') && MT.sel) mtSelectionner(null); });
}
function mtTrouver(type, id) {
  const p = MT.proj; return ({ clip: p.clips, texte: p.textes, element: p.elements, audio: p.audios, st: p.sous_titres.segments }[type] || []).find(x => x.id === id);
}

/* ---------------------------------------------------------------- gestes sur l'aperçu */
function mtGestesScene(cv) {
  const doigts = new Map(); let g = null;
  const pos = ev => { const r = cv.getBoundingClientRect(); return { x: (ev.clientX - r.left) / r.width * cv.width, y: (ev.clientY - r.top) / r.height * cv.height }; };
  cv.addEventListener('pointerdown', ev => {
    cv.setPointerCapture(ev.pointerId); doigts.set(ev.pointerId, pos(ev));
    if (MT.lecture) mtPause();
    if (doigts.size === 1) {
      const p = pos(ev), b = [...(MT.boites || [])].reverse().find(b => Math.abs(p.x - b.cx) < b.l / 2 && Math.abs(p.y - b.cy) < b.h / 2);
      let cible = b ? { type: b.type, id: b.id } : null;
      if (!cible) { const a = mtClipsA(MT.t); if (MT.sel && MT.sel.type === 'clip' && a.some(x => x.c.id === MT.sel.id)) cible = MT.sel; }
      if (cible && !mtEstSel(cible.type, cible.id)) mtSelectionner(cible.type, cible.id);
      if (!cible && MT.sel && MT.sel.type !== 'clip') mtSelectionner(null);
      const o = cible ? mtTrouver(cible.type, cible.id) : null;
      g = o ? { cible, p0: p, o0: JSON.parse(JSON.stringify(o)), memo: false } : null;
    } else if (g && doigts.size === 2) {
      const [a, b] = [...doigts.values()]; g.d0 = Math.hypot(a.x - b.x, a.y - b.y); g.o0 = JSON.parse(JSON.stringify(mtTrouver(g.cible.type, g.cible.id)));
    }
  });
  cv.addEventListener('pointermove', ev => {
    if (!doigts.has(ev.pointerId) || !g) return;
    doigts.set(ev.pointerId, pos(ev));
    const o = mtTrouver(g.cible.type, g.cible.id); if (!o) return;
    if (!g.memo) { mtMemo(); g.memo = true; }
    const L = cv.width, H = cv.height;
    if (doigts.size >= 2 && g.d0) {
      const [a, b] = [...doigts.values()], k = Math.hypot(a.x - b.x, a.y - b.y) / g.d0;
      if (g.cible.type === 'clip') o.zoom = Math.max(0.3, Math.min(5, (g.o0.zoom || 1) * k));
      else if (g.cible.type === 'texte') o.taille = Math.max(0.02, Math.min(0.3, (g.o0.taille || 0.06) * k));
      else o.taille = Math.max(0.05, Math.min(1.5, (g.o0.taille || 0.3) * k));
    } else {
      const p = pos(ev), dx = (p.x - g.p0.x) / L, dy = (p.y - g.p0.y) / H;
      if (g.cible.type === 'clip') { o.dx = (g.o0.dx || 0) + dx; o.dy = (g.o0.dy || 0) + dy; }
      else { let x = (g.o0.x ?? 0.5) + dx, y = (g.o0.y ?? 0.5) + dy; if (Math.abs(x - 0.5) < 0.02) x = 0.5; if (Math.abs(y - 0.5) < 0.02) y = 0.5; o.x = x; o.y = y; }
    }
    mtDessinerApercu();
  });
  const fin = ev => { doigts.delete(ev.pointerId); if (!doigts.size) { if (g && g.memo) mtSauver(); g = null; mtOutils(); } else if (g) g.d0 = 0; };
  cv.addEventListener('pointerup', fin); cv.addEventListener('pointercancel', fin);
}
function mtCadreSelection(cv) {
  if (!MT.sel || !['texte', 'element'].includes(MT.sel.type)) return;
  const b = (MT.boites || []).find(b => b.id === MT.sel.id); if (!b) return;
  const ctx = cv.getContext('2d'); ctx.save(); ctx.strokeStyle = '#F4B740'; ctx.lineWidth = 2; ctx.setLineDash([6, 4]);
  ctx.strokeRect(b.cx - b.l / 2, b.cy - b.h / 2, b.l, b.h); ctx.restore();
}

/* ---------------------------------------------------------------- barre d'outils */
function mtOutils() {
  const z = $('mt-outils'); if (!z) return; z.innerHTML = '';
  const b = (ic, txt, fn, cls = '') => z.append(el('button', { class: 'mt-outil ' + cls, type: 'button', onclick: fn, html: mtIco(ic) + `<span>${txt}</span>` }));
  const o = mtObjetSel(), s = MT.sel;
  if (!o) {
    b('ajouter', 'Ajouter', mtPanneauAjouter); b('texte', 'Texte', mtAjouterTexte); b('element', 'Élément', mtPanneauElements);
    b('musique', 'Musique', mtPanneauMusique); b('micro', 'Voix off', mtPanneauVoix); b('st', 'Sous-titres', mtPanneauSousTitres); b('format', 'Format', mtPanneauFormat);
    return;
  }
  if (s.type === 'clip') {
    b('gauche', 'Retour', () => mtSelectionner(null));
    if (o.type === 'video') { b('scinder', 'Scinder', mtScinder); b('vitesse', 'Vitesse', () => mtPanneauVitesse(o)); b('volume', 'Volume', () => mtPanneauVolume(o)); }
    else { b('scinder', 'Scinder', mtScinder); b('duree', 'Durée', () => mtPanneauDureePhoto(o)); }
    b('filtre', 'Filtres', () => mtPanneauFiltres(o)); b('reglage', 'Réglages', () => mtPanneauReglages(o)); b('cadrage', 'Cadrage', () => mtPanneauCadrage(o));
    b('transition', 'Transition', () => mtPanneauTransition(o)); b('dupliquer', 'Dupliquer', () => mtDupliquer('clip'));
    b('gauche', 'Avancer', () => mtDeplacerClip(-1)); b('droite', 'Reculer', () => mtDeplacerClip(1)); b('supprimer', 'Supprimer', mtSupprimerSel, 'danger');
  } else if (s.type === 'texte') {
    b('gauche', 'Retour', () => mtSelectionner(null)); b('modifier', 'Modifier', () => mtPanneauTexte(o)); b('anim', 'Animation', () => mtPanneauAnimTexte(o));
    b('duree', 'Ici', () => mtCalerSurTete(o)); b('dupliquer', 'Dupliquer', () => mtDupliquer('texte')); b('supprimer', 'Supprimer', mtSupprimerSel, 'danger');
  } else if (s.type === 'element') {
    b('gauche', 'Retour', () => mtSelectionner(null)); b('reglage', 'Opacité', () => mtPanneauElementReglages(o)); b('duree', 'Ici', () => mtCalerSurTete(o));
    b('dupliquer', 'Dupliquer', () => mtDupliquer('element')); b('supprimer', 'Supprimer', mtSupprimerSel, 'danger');
  } else if (s.type === 'audio') {
    b('gauche', 'Retour', () => mtSelectionner(null)); b('volume', 'Volume', () => mtPanneauSon(o)); b('fondu', 'Fondus', () => mtPanneauSon(o));
    b('duree', 'Ici', () => { mtMemo(); o.debut = MT.t; mtApresChangement(); }); b('supprimer', 'Supprimer', mtSupprimerSel, 'danger');
  } else if (s.type === 'st') {
    b('gauche', 'Retour', () => mtSelectionner(null)); b('modifier', 'Modifier', mtPanneauSousTitres); b('supprimer', 'Supprimer', mtSupprimerSel, 'danger');
  }
}
function mtCalerSurTete(o) { mtMemo(); const d = o.fin - o.debut; o.debut = MT.t; o.fin = MT.t + d; mtApresChangement(); }

/* ---------------------------------------------------------------- actions */
async function mtImporterFichiers(fichiers) {
  if (!fichiers.length) return;
  toast(`Import de ${fichiers.length} fichier${fichiers.length > 1 ? 's' : ''}…`);
  // insérer après le clip sous la tête de lecture
  const P = mtPlacement(); let pos = P.findIndex(x => MT.t < x.fin); pos = pos < 0 ? MT.proj.clips.length : pos + 1;
  if (!P.length) pos = 0;
  mtMemo();
  for (const f of fichiers) {
    try {
      const m = await mtAjouterMedia(f, f.name);
      if (m.type === 'audio') { mtAjouterSonPrepare(m, 'musique'); continue; }
      MT.proj.clips.splice(pos++, 0, mtNouveauClip(m));
    } catch (e) { toast('Fichier illisible : ' + f.name); }
  }
  mtFermerPanneau(); mtApresChangement();
}
function mtNouveauClip(m) {
  return { id: mtId(), media: m.id, type: m.type, debut: 0, fin: m.type === 'video' ? m.duree : 0, duree: m.type === 'image' ? 3 : 0,
           vitesse: 1, volume: 1, muet: false, cadrage: 'remplir', rotation: 0, zoom: 1, dx: 0, dy: 0, kenburns: m.type === 'image',
           filtre: 'aucun', reglages: { lum: 0, con: 0, sat: 0, cha: 0 }, transition: { type: 'aucune', duree: 0.5 } };
}
async function mtImporterBlob(blob, nom) { await mtImporterFichiers([new File([blob], nom, { type: blob.type })]); }

function mtScinder() {
  const s = MT.sel; if (!s || s.type !== 'clip') return;
  const P = mtPlacement(), x = P.find(p => p.c.id === s.id); if (!x) return;
  const r = MT.t - x.debut;
  if (r < 0.15 || x.fin - MT.t < 0.15) { toast('Placez la tête de lecture à l\'intérieur du clip.'); return; }
  mtMemo();
  const c = x.c, n = JSON.parse(JSON.stringify(c)); n.id = mtId();
  if (c.type === 'image') { n.duree = c.duree - r; c.duree = r; }
  else { const coupe = c.debut + r * (c.vitesse || 1); n.debut = coupe; c.fin = coupe; }
  n.transition = { ...c.transition }; c.transition = { type: 'aucune', duree: 0.5 };
  MT.proj.clips.splice(x.i + 1, 0, n);
  MT.sel = { type: 'clip', id: n.id }; mtApresChangement();
}
function mtDupliquer(type) {
  const o = mtObjetSel(); if (!o) return; mtMemo();
  const n = JSON.parse(JSON.stringify(o)); n.id = mtId();
  if (type === 'clip') MT.proj.clips.splice(MT.proj.clips.indexOf(o) + 1, 0, n);
  else { const d = o.fin - o.debut; n.debut = o.fin; n.fin = o.fin + d; (type === 'texte' ? MT.proj.textes : MT.proj.elements).push(n); }
  MT.sel = { type, id: n.id }; mtApresChangement();
}
function mtDeplacerClip(sens) {
  const cl = MT.proj.clips, i = cl.findIndex(c => c.id === MT.sel.id), j = i + sens;
  if (i < 0 || j < 0 || j >= cl.length) return; mtMemo(); [cl[i], cl[j]] = [cl[j], cl[i]]; mtApresChangement();
}
function mtSupprimerSel() {
  const s = MT.sel; if (!s) return; mtMemo();
  const p = MT.proj, liste = { clip: p.clips, texte: p.textes, element: p.elements, audio: p.audios, st: p.sous_titres.segments }[s.type];
  const i = liste.findIndex(x => x.id === s.id); if (i >= 0) liste.splice(i, 1);
  MT.sel = null; mtFermerPanneau(); mtApresChangement();
}
function mtAjouterTexte() {
  mtMemo();
  const x = { id: mtId(), texte: 'Votre texte', debut: MT.t, fin: MT.t + 3, x: 0.5, y: 0.5, taille: 0.06, police: 'Poppins', couleur: '#FFFFFF',
              contour: true, contourCouleur: '#000000', pastille: false, pastilleCouleur: '#000000', ombre: false, anim_in: 'pop', anim_out: 'fondu', rotation: 0 };
  MT.proj.textes.push(x); MT.sel = { type: 'texte', id: x.id }; mtApresChangement(); mtPanneauTexte(x);
}
async function mtAjouterImageSuperposee(f) {
  let blob = f;
  if (window.Detourage && confirm('Retirer le fond de cette image (logo, produit) ?')) { toast('Détourage…'); try { blob = await window.Detourage.detourer(f, { modele: 'rapide' }) || f; } catch (e) { toast('Fond gardé.'); } }
  const m = await mtAjouterMedia(blob, f.name || 'image', 'image');
  mtMemo();
  const e = { id: mtId(), media: m.id, debut: MT.t, fin: MT.t + 3, x: 0.5, y: 0.35, taille: 0.35, rotation: 0, opacite: 1 };
  MT.proj.elements.push(e); MT.sel = { type: 'element', id: e.id }; mtFermerPanneau(); mtApresChangement();
}
async function mtAjouterElement(cle, couleur) {
  await mtImageElement(cle, couleur); mtMemo();
  const e = { id: mtId(), elem: cle, couleur, debut: MT.t, fin: MT.t + 3, x: 0.5, y: 0.3, taille: 0.25, rotation: 0, opacite: 1 };
  MT.proj.elements.push(e); MT.sel = { type: 'element', id: e.id }; mtFermerPanneau(); mtApresChangement();
}
async function mtAjouterSon(blob, nom, genre) {
  try { const m = await mtAjouterMedia(blob, nom, 'audio'); mtMemo(); mtAjouterSonPrepare(m, genre); mtFermerPanneau(); mtApresChangement(); }
  catch (e) { toast('Son illisible.'); }
}
function mtAjouterSonPrepare(m, genre) {
  const debut = genre === 'voix' ? MT.t : 0, D = mtDuree();
  const fin = genre === 'musique' && D > 0 ? Math.min(m.duree, D - debut) : m.duree;
  const a = { id: mtId(), media: m.id, nom: m.nom, genre, debut, src_debut: 0, src_fin: Math.max(0.5, fin), volume: genre === 'musique' ? 0.6 : 1, fondu_in: genre === 'musique' ? 0.5 : 0, fondu_out: genre === 'musique' ? 1.5 : 0 };
  MT.proj.audios.push(a); MT.sel = { type: 'audio', id: a.id };
}

/* ---------------------------------------------------------------- panneaux */
function mtPanneau(titre, ...contenu) {
  const p = $('mt-panneau'); p.innerHTML = '';
  p.append(el('h3', {}, titre, el('button', { class: 'mini-lien', type: 'button', onclick: mtFermerPanneau }, 'OK')), ...contenu);
  p.classList.add('ouvert'); return p;
}
function mtFermerPanneau() { const p = $('mt-panneau'); if (p) p.classList.remove('ouvert'); }
function mtCurseur(label, min, max, pas, val, fmt, surChange) {
  const out = el('output', {}, fmt(val)); let memo = false;
  const i = el('input', { type: 'range', min, max, step: pas, value: val });
  i.addEventListener('input', () => { if (!memo) { mtMemo(); memo = true; } out.textContent = fmt(+i.value); surChange(+i.value); mtDessinerFrise(); mtCaler(); });
  i.addEventListener('change', () => { memo = false; mtSauver(); });
  return el('div', { class: 'mt-ligne' }, el('label', {}, label), i, out);
}
function mtPuces(options, actuel, surChoix) {
  const z = el('div', { class: 'mt-puces' });
  for (const [k, v] of Object.entries(options)) z.append(el('button', { class: 'mt-puce' + (k === actuel ? ' on' : ''), type: 'button', onclick: () => { mtMemo(); surChoix(k); z.querySelectorAll('.mt-puce').forEach(b => b.classList.toggle('on', b.textContent === v)); mtApresChangement(); } }, v));
  return z;
}
function mtNuancier(actuel, surChoix) {
  const z = el('div', { class: 'mt-couleurs' });
  for (const c of MT_COULEURS) { const b = el('button', { type: 'button', 'aria-label': c, class: c === actuel ? 'on' : '', onclick: () => { mtMemo(); surChoix(c); z.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); mtApresChangement(); } }); b.style.background = c; z.append(b); }
  return z;
}
function mtBascule(label, val, surChange) {
  const i = el('input', { type: 'checkbox' }); i.checked = !!val;
  i.addEventListener('change', () => { mtMemo(); surChange(i.checked); mtApresChangement(); });
  return el('label', { class: 'mt-ligne', style: 'gap:10px' }, i, label);
}

function mtPanneauAjouter() {
  const z = [el('button', { class: 'btn or', type: 'button', onclick: () => $('mt-fichier').click() }, 'Vidéos et photos du téléphone')];
  if (typeof S !== 'undefined' && S && S.resultat) z.push(el('button', { class: 'btn', type: 'button', onclick: async () => { try { const b = await (await fetch(S.resultat)).blob(); await mtImporterBlob(b, 'affiche.png'); } catch (e) { toast('Affiche indisponible.'); } } }, 'Ma dernière affiche'));
  if (typeof VIDEO !== 'undefined' && VIDEO && VIDEO.blob) z.push(el('button', { class: 'btn', type: 'button', onclick: () => mtImporterBlob(VIDEO.blob, VIDEO.nom || 'video.mp4') }, 'Ma dernière vidéo Affiche+'));
  z.push(el('p', { class: 'mt-note' }, 'Vos fichiers restent dans votre téléphone : rien n\'est envoyé.'));
  mtPanneau('Ajouter', ...z);
}
function mtPanneauFormat() {
  mtPanneau('Format', mtPuces({ '9:16': '9:16 Statut, TikTok', '1:1': '1:1 Carré', '16:9': '16:9 YouTube' }, MT.proj.format, k => { MT.proj.format = k; }),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Fond'), mtNuancier(MT.proj.fond, c => { MT.proj.fond = c; })));
}
function mtPanneauVitesse(c) {
  mtPanneau('Vitesse', mtCurseur('Vitesse', 0.5, 2, 0.05, c.vitesse || 1, v => v.toFixed(2) + '×', v => { c.vitesse = v; }),
    el('p', { class: 'mt-note' }, 'En dessous de 1× : ralenti. Au-dessus : accéléré.'));
}
function mtPanneauVolume(c) {
  mtPanneau('Volume', mtCurseur('Volume', 0, 2, 0.05, c.volume ?? 1, v => Math.round(v * 100) + ' %', v => { c.volume = v; }),
    mtBascule('Couper le son de ce clip', c.muet, v => { c.muet = v; }));
}
function mtPanneauDureePhoto(c) { mtPanneau('Durée de la photo', mtCurseur('Durée', 0.5, 15, 0.1, c.duree, v => v.toFixed(1) + ' s', v => { c.duree = v; })); }
function mtPanneauFiltres(c) {
  mtPanneau('Filtres', mtPuces(Object.fromEntries(Object.entries(MT_FILTRES).map(([k, v]) => [k, v.nom])), c.filtre || 'aucun', k => { c.filtre = k; }),
    el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); for (const x of MT.proj.clips) { x.filtre = c.filtre; x.reglages = { ...c.reglages }; } mtApresChangement(); toast('Appliqué à tous les clips.'); } }, 'Appliquer à tous les clips'));
}
function mtPanneauReglages(c) {
  c.reglages = c.reglages || { lum: 0, con: 0, sat: 0, cha: 0 }; const f = v => (v > 0 ? '+' : '') + v;
  mtPanneau('Réglages', mtCurseur('Luminosité', -50, 50, 1, c.reglages.lum, f, v => { c.reglages.lum = v; }), mtCurseur('Contraste', -50, 50, 1, c.reglages.con, f, v => { c.reglages.con = v; }),
    mtCurseur('Saturation', -100, 100, 1, c.reglages.sat, f, v => { c.reglages.sat = v; }), mtCurseur('Chaleur', -60, 60, 1, c.reglages.cha, f, v => { c.reglages.cha = v; }));
}
function mtPanneauCadrage(c) {
  const z = [mtPuces({ remplir: 'Remplir', adapter: 'Adapter (fond flouté)' }, c.cadrage || 'remplir', k => { c.cadrage = k; }),
    mtCurseur('Zoom', 0.3, 4, 0.01, c.zoom || 1, v => v.toFixed(2) + '×', v => { c.zoom = v; }),
    el('div', { class: 'mt-puces' },
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); c.rotation = ((c.rotation || 0) + 90) % 360; mtApresChangement(); } }, 'Tourner 90°'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); c.dx = 0; c.dy = 0; c.zoom = 1; mtApresChangement(); mtPanneauCadrage(c); } }, 'Recentrer'))];
  if (c.type === 'image') z.push(mtBascule('Léger zoom animé (Ken Burns)', c.kenburns, v => { c.kenburns = v; }));
  z.push(el('p', { class: 'mt-note' }, 'Astuce : glissez et pincez directement sur l\'image.'));
  mtPanneau('Cadrage', ...z);
}
function mtPanneauTransition(c) {
  const i = MT.proj.clips.indexOf(c);
  if (i === MT.proj.clips.length - 1) { mtPanneau('Transition', el('p', { class: 'mt-note' }, 'La transition se place entre ce clip et le suivant. Ajoutez un autre clip après celui-ci.')); return; }
  c.transition = c.transition || { type: 'aucune', duree: 0.5 };
  mtPanneau('Transition vers le clip suivant', mtPuces(MT_TRANSITIONS, c.transition.type, k => { c.transition.type = k; }),
    mtCurseur('Durée', 0.2, 1.5, 0.05, c.transition.duree, v => v.toFixed(2) + ' s', v => { c.transition.duree = v; }),
    el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); for (const x of MT.proj.clips) x.transition = { ...c.transition }; mtApresChangement(); toast('Appliqué à tous les clips.'); } }, 'Appliquer partout'));
}
function mtPanneauTexte(x) {
  const ta = el('textarea', { 'aria-label': 'Texte' }); ta.value = x.texte; let memo = false;
  ta.addEventListener('input', () => { if (!memo) { mtMemo(); memo = true; } x.texte = ta.value; mtDessinerApercu(); mtDessinerFrise(); });
  ta.addEventListener('change', () => { memo = false; mtSauver(); });
  mtPanneau('Texte', ta,
    mtPuces(Object.fromEntries(Object.keys(MT_POLICES).map(k => [k, k])), x.police, k => { x.police = k; }),
    mtCurseur('Taille', 0.02, 0.2, 0.002, x.taille, v => Math.round(v * 1000) / 10 + ' %', v => { x.taille = v; }),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancier(x.couleur, c => { x.couleur = c; })),
    mtBascule('Contour', x.contour, v => { x.contour = v; }), el('div', { class: 'mt-ligne' }, el('label', {}, 'Contour'), mtNuancier(x.contourCouleur, c => { x.contourCouleur = c; })),
    mtBascule('Fond en pastille', x.pastille, v => { x.pastille = v; }), el('div', { class: 'mt-ligne' }, el('label', {}, 'Pastille'), mtNuancier(x.pastilleCouleur, c => { x.pastilleCouleur = c; })),
    mtBascule('Ombre', x.ombre, v => { x.ombre = v; }),
    mtCurseur('Rotation', -45, 45, 1, x.rotation || 0, v => v + '°', v => { x.rotation = v; }));
  setTimeout(() => { ta.focus(); ta.select(); }, 250);
}
function mtPanneauAnimTexte(x) {
  mtPanneau('Animation du texte', el('strong', { style: 'font-size:13px' }, 'Entrée'), mtPuces({ aucune: 'Aucune', fondu: 'Fondu', glisse: 'Glissé', pop: 'Pop', machine: 'Machine à écrire' }, x.anim_in, k => { x.anim_in = k; }),
    el('strong', { style: 'font-size:13px' }, 'Sortie'), mtPuces({ aucune: 'Aucune', fondu: 'Fondu', glisse: 'Glissé' }, x.anim_out, k => { x.anim_out = k; }),
    el('button', { class: 'btn', type: 'button', onclick: () => { MT.t = x.debut; mtSuivreFrise(); mtLire(); } }, 'Voir'));
}
function mtPanneauElementReglages(e) {
  mtPanneau('Élément', mtCurseur('Opacité', 0.1, 1, 0.05, e.opacite ?? 1, v => Math.round(v * 100) + ' %', v => { e.opacite = v; }),
    mtCurseur('Rotation', -180, 180, 1, e.rotation || 0, v => v + '°', v => { e.rotation = v; }),
    ...(e.elem ? [el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancier(e.couleur, async c => { e.couleur = c; await mtImageElement(e.elem, c); mtDessinerApercu(); }))] : []));
}
async function mtPanneauElements() {
  const els = await mtElements(); let couleur = '#F4B740';
  const grille = el('div', { class: 'mt-grille-el' });
  for (const [k, d] of Object.entries(els)) grille.append(el('button', { type: 'button', 'aria-label': d.nom, onclick: () => mtAjouterElement(k, couleur), html: `<svg viewBox="${d.vb}" style="color:${couleur}">${d.svg}</svg>` }));
  const nu = el('div', { class: 'mt-couleurs' });
  for (const c of MT_COULEURS) { const b = el('button', { type: 'button', class: c === couleur ? 'on' : '', onclick: () => { couleur = c; nu.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); grille.querySelectorAll('svg').forEach(s => { s.style.color = c; }); } }); b.style.background = c; nu.append(b); }
  mtPanneau('Éléments', el('button', { class: 'btn', type: 'button', onclick: () => $('mt-fichier-img').click() }, 'Mon logo ou une image'), nu, grille);
}
function mtPanneauMusique() {
  const musiques = { lancement: 'Énergique', message: 'Douce', guide: 'Calme', appli: 'Moderne', explication: 'Légère' };
  const z = el('div', { class: 'mt-puces' });
  for (const [k, n] of Object.entries(musiques)) z.append(el('button', { class: 'mt-puce', type: 'button', onclick: async () => {
    try { toast('Chargement…'); const b = await (await fetch(`/static/videos/musique_${k}.m4a`)).blob(); await mtAjouterSon(b, 'Musique ' + n.toLowerCase(), 'musique'); } catch (e) { toast('Musique indisponible.'); } } }, '♪ ' + n));
  mtPanneau('Musique', el('p', { class: 'mt-note' }, 'Musiques d\'Affiche+, libres de droits :'), z,
    el('button', { class: 'btn', type: 'button', onclick: () => $('mt-fichier-son').click() }, 'Un son du téléphone'),
    mtBascule('Baisser la musique quand quelqu\'un parle', MT.proj.attenuation, v => { MT.proj.attenuation = v; }));
}
function mtPanneauSon(a) {
  mtPanneau(a.genre === 'voix' ? 'Voix off' : 'Musique', mtCurseur('Volume', 0, 2, 0.05, a.volume ?? 1, v => Math.round(v * 100) + ' %', v => { a.volume = v; }),
    mtCurseur('Fondu début', 0, 5, 0.1, a.fondu_in || 0, v => v.toFixed(1) + ' s', v => { a.fondu_in = v; }),
    mtCurseur('Fondu fin', 0, 5, 0.1, a.fondu_out || 0, v => v.toFixed(1) + ' s', v => { a.fondu_out = v; }),
    el('p', { class: 'mt-note' }, 'Pour couper le son, tirez ses poignées jaunes sur la frise.'));
}
let mtEnreg = null;
function mtPanneauVoix() {
  const rond = el('button', { class: 'mt-voix-rond', type: 'button' }, 'REC'), info = el('p', { class: 'mt-note', style: 'text-align:center' }, 'La voix se place à la tête de lecture. Le montage se joue sans son pendant l\'enregistrement.');
  rond.onclick = async () => {
    if (mtEnreg) { mtEnreg.stop(); return; }
    try {
      const flux = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      const morceaux = [], debut = MT.t; mtEnreg = new MediaRecorder(flux);
      mtEnreg.ondataavailable = e => e.data.size && morceaux.push(e.data);
      mtEnreg.onstop = async () => {
        flux.getTracks().forEach(t => t.stop()); mtEnreg = null; rond.classList.remove('on'); rond.textContent = 'REC'; mtPause();
        for (const v of mtVids.values()) v.muted = false;
        MT.t = debut; await mtAjouterSon(new Blob(morceaux, { type: morceaux[0] ? morceaux[0].type : 'audio/webm' }), 'Voix off', 'voix');
      };
      mtEnreg.start(); rond.classList.add('on'); rond.textContent = 'STOP';
      for (const v of mtVids.values()) v.muted = true;
      if (!MT.lecture && MT.proj.clips.length) mtLire();
    } catch (e) { toast('Micro refusé : autorisez-le dans le navigateur.'); }
  };
  mtPanneau('Voix off', rond, info);
}
function mtPanneauSousTitres() {
  const st = MT.proj.sous_titres;
  const liste = el('div', { style: 'display:flex;flex-direction:column;gap:6px' });
  for (const s of st.segments) {
    const i = el('input', { value: s.texte, 'aria-label': 'Sous-titre' }); let memo = false;
    i.addEventListener('input', () => { if (!memo) { mtMemo(); memo = true; } s.texte = i.value; mtDessinerApercu(); });
    i.addEventListener('change', () => { memo = false; mtSauver(); mtDessinerFrise(); });
    i.addEventListener('focus', () => { MT.t = s.debut + 0.01; mtSuivreFrise(); mtCaler(); });
    liste.append(el('div', { class: 'mt-seg' }, el('span', {}, `${mtFmt(s.debut)}`), i));
  }
  const etat = el('p', { class: 'mt-note' });
  const gen = el('button', { class: 'btn or', type: 'button' }, st.segments.length ? 'Refaire les sous-titres automatiques' : 'Créer les sous-titres automatiques');
  gen.onclick = async () => {
    gen.disabled = true;
    try {
      const r = await mtGenererSousTitres(t => { etat.textContent = t; });
      mtMemo(); st.segments = r.segments; mtApresChangement();
      etat.textContent = r.segments.length ? `${r.segments.length} sous-titres créés.${r.estime ? ' Horaires estimés : vérifiez-les.' : ''}` : 'Aucune parole entendue.';
      mtPanneauSousTitres(); if (r.estime) toast('Horaires estimés : vérifiez les sous-titres.');
    } catch (e) { etat.textContent = e.message; } finally { gen.disabled = false; }
  };
  const ajout = el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); const s = { id: mtId(), debut: MT.t, fin: MT.t + 2, texte: 'Sous-titre' }; st.segments.push(s); st.segments.sort((a, b) => a.debut - b.debut); mtApresChangement(); mtPanneauSousTitres(); } }, '+ Ajouter un sous-titre ici');
  mtPanneau('Sous-titres', gen, etat, el('p', { class: 'mt-note' }, 'Seul le son est envoyé pour être écouté (1 point par tranche de 90 s), puis effacé.'),
    mtPuces(MT_STYLES_ST, st.style, k => { st.style = k; }), mtCurseur('Hauteur', 0.1, 0.92, 0.01, st.y || 0.8, v => Math.round(v * 100) + ' %', v => { st.y = v; }),
    ajout, liste);
}

/* ---------------------------------------------------------------- export */
function mtPanneauExport() {
  mtPause();
  if (!MT.proj.clips.length) { toast('Ajoutez d\'abord une vidéo ou une photo.'); return; }
  let hauteur = 720, sansMention = false;
  const comptes = MT.regles && MT.regles.comptes;
  const barre = el('div', { class: 'mt-progres' }, el('div', {})), etat = el('p', { class: 'mt-note' }, `Durée : ${mtFmt(mtDuree())}. La vidéo est fabriquée dans votre téléphone : gardez cet écran ouvert.`);
  const go = el('button', { class: 'btn or', type: 'button' }, 'Fabriquer la vidéo');
  let annule = false;
  go.onclick = async () => {
    if (go.dataset.encours) { annule = true; return; }
    if (comptes && sansMention) {
      const r = await fetch('/montage/sans_mention', { method: 'POST' }); if (!r.ok) return;
    }
    go.dataset.encours = '1'; go.textContent = 'Annuler'; annule = false;
    try {
      const res = await mtExporter({ hauteur, mention: comptes && !sansMention, annule: () => annule, progres: (p, t) => { barre.firstChild.style.width = Math.round(p * 100) + '%'; etat.textContent = t; } });
      mtMontrerResultat(res);
      etat.textContent = res.type === 'video/webm' ? 'Vidéo WebM (téléphone sans encodeur MP4).' : `MP4 prêt (${(res.blob.size / 1e6).toFixed(1)} Mo).`;
    } catch (e) { etat.textContent = e.message === 'annulé' ? 'Fabrication annulée.' : 'Échec : ' + e.message; console.error(e); }
    finally { delete go.dataset.encours; go.textContent = 'Fabriquer la vidéo'; }
  };
  const z = [mtPuces({ 720: '720p (rapide)', 1080: '1080p (net)' }, String(hauteur), k => { hauteur = +k; })];
  if (comptes) { const i = el('input', { type: 'checkbox' }); i.onchange = () => { sansMention = i.checked; }; z.push(el('label', { class: 'mt-ligne', style: 'gap:10px' }, i, `Sans la mention « Fait avec Affiche+ » (${MT.regles.cout_sans_mention} points)`)); }
  mtPanneau('Exporter', ...z, go, barre, etat);
}
function mtMontrerResultat(res) {
  VIDEO = { blob: res.blob, url: URL.createObjectURL(res.blob), nom: res.nom };
  $('video-titre').textContent = 'Votre montage';
  const v = $('video-apercu'); v.src = VIDEO.url; v.muted = false; v.play().catch(() => {});
  const a = $('video-dl'); a.href = VIDEO.url; a.download = res.nom;
  $('video-note').textContent = `${mtFmt(mtDuree())} · ${MT.proj.format}. Dans WhatsApp : Statut → choisir la vidéo.`;
  $('feuille-video').classList.add('ouverte');
}
