/* Vidéos modèles : galerie, formulaire par étapes, aperçu animé en direct, fabrication du MP4. */
const VID = { liste: [], points: 40, comptes: false, m: null, textes: {}, photos: {}, mini: {}, couleurs: {}, options: {}, format: '', etape: 0, minuteur: null, travail: null };
function vidDims(m, f) { const fs = m.formats || {}; const d = fs[f || VID.format] || fs[m.format] || [m.largeur, m.hauteur]; return { l: d[0], h: d[1] }; }
function vidSens(d) { return d.l > d.h ? 'horizontal' : d.l === d.h ? 'carré' : 'vertical'; }

function vidStock(id) { try { return JSON.parse(localStorage.getItem('video_' + id) || 'null'); } catch (e) { return null; } }
function vidGarder() {
  if (!VID.m) return;
  try { localStorage.setItem('video_' + VID.m.id, JSON.stringify({ textes: VID.textes, couleurs: VID.couleurs, options: VID.options, format: VID.format })); } catch (e) {}
}

async function ouvrirVideos() {
  aller('e-videos');
  const g = $('vid-grille');
  if (!VID.liste.length) {
    g.innerHTML = '<p class="sous">Chargement…</p>';
    try {
      const r = await fetch('/videos'); const j = await r.json();
      VID.liste = j.videos || []; VID.points = j.points || 40; VID.comptes = !!j.comptes;
    } catch (e) { g.innerHTML = '<p class="sous">Impossible de charger les vidéos. Vérifiez la connexion.</p>'; return; }
  }
  g.innerHTML = '';
  for (const m of VID.liste) {
    const v = el('video', { src: m.apercu_video, muted: '', loop: '', autoplay: '', playsinline: '', preload: 'metadata' });
    v.muted = true;
    if (vidSens(vidDims(m, m.format)) === 'horizontal') v.style.objectFit = 'contain';
    g.append(el('button', { class: 'vid-carte', type: 'button', onclick: () => choisirVideo(m.id) },
      el('div', { class: 'vid-cadre' }, v),
      el('strong', {}, m.nom),
      el('span', {}, `${m.duree} s · ${m.formats ? Object.keys(m.formats).join(' ou ') : vidSens(vidDims(m))}`)));
  }
}

async function photoDepuisBlob(blob, max) {
  const b = await reduirePhoto(blob, max);
  return await new Promise(ok => { const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.readAsDataURL(b || blob); });
}

async function choisirVideo(id) {
  const m = VID.liste.find(x => x.id === id); if (!m) return;
  const st = vidStock(id);
  VID.m = m; VID.etape = 0; VID.photos = {}; VID.mini = {};
  VID.textes = {}; for (const c of m.champs) VID.textes[c.cle] = c.exemple;
  VID.couleurs = { ...m.couleurs };
  VID.options = {}; for (const o of m.options || []) VID.options[o.cle] = o.defaut;
  VID.format = m.format || Object.keys(m.formats || {})[0] || '';
  // infos enregistrées dans « Mes infos » : numéro, nom, logo, photo, couleurs
  try {
    if (typeof COMPTE !== 'undefined' && COMPTE) {
      const i = COMPTE.infos || {};
      if (i.telephone && 'telephone' in VID.textes) VID.textes.telephone = i.telephone;
      if (COMPTE.utiliserCouleurs && COMPTE.couleurs) Object.assign(VID.couleurs, COMPTE.couleurs);
      if (COMPTE.logo && m.photos.some(p => p.cle === 'logo')) { VID.photos.logo = await photoDepuisBlob(COMPTE.logo, 900); VID.mini.logo = VID.photos.logo; }
    }
  } catch (e) {}
  if (st) { Object.assign(VID.textes, st.textes || {}); Object.assign(VID.couleurs, st.couleurs || {}); Object.assign(VID.options, st.options || {}); if (st.format && (m.formats || {})[st.format]) VID.format = st.format; }
  $('vid-nom').textContent = m.nom;
  $('vid-progres').style.display = 'none';
  aller('e-video');
  requestAnimationFrame(vidRedimensionner);
  dessinerEtapeVideo();
  apercuVideo(true);
}

function dessinerEtapeVideo() {
  const m = VID.m, etapes = m.etapes, e = etapes[VID.etape];
  $('vid-etape').textContent = `Étape ${VID.etape + 1} sur ${etapes.length + 1}`;
  const z = $('vid-form'); z.innerHTML = '';
  if (VID.etape === 0) z.append(vidBoutonIA());
  if (!e) {  // dernière étape : format, couleurs et fabrication
    if (m.formats && Object.keys(m.formats).length > 1) {
      z.append(el('h2', { class: 'vid-h' }, 'Format'));
      const ligne = el('div', { class: 'deux' });
      for (const f of Object.keys(m.formats)) {
        ligne.append(el('button', { class: 'btn' + (VID.format === f ? ' or' : ''), type: 'button', onclick: () => { VID.format = f; vidGarder(); dessinerEtapeVideo(); vidRedimensionner(); apercuVideo(true); } }, f[0].toUpperCase() + f.slice(1)));
      }
      z.append(ligne);
    }
    z.append(el('h2', { class: 'vid-h' }, 'Couleurs'));
    const coul = el('div', { class: 'compte-couleurs' });
    for (const [cle, lib] of [['principale', 'Couleur principale'], ['accent', "Couleur d'accent"]]) {
      const i = el('input', { type: 'color', value: VID.couleurs[cle] });
      i.addEventListener('input', () => { VID.couleurs[cle] = i.value; vidGarder(); apercuVideo(); });
      coul.append(el('label', {}, i, lib));
    }
    z.append(coul, el('button', { class: 'mini-lien', type: 'button', onclick: () => { VID.couleurs = { ...m.couleurs }; vidGarder(); dessinerEtapeVideo(); apercuVideo(); } }, 'Couleurs d\'origine'));
    const cout = VID.comptes ? ` (${VID.points} points)` : '';
    z.append(el('button', { class: 'btn or plein', type: 'button', id: 'vid-fabriquer', onclick: fabriquerVideo }, 'Fabriquer la vidéo' + cout),
      el('p', { class: 'sous', style: 'font-size:12.5px;margin:0' }, `${m.duree} secondes, format ${vidSens(vidDims(m))}, avec musique. La fabrication prend quelques minutes : vous pouvez rester sur cette page.`));
  } else {
    z.append(el('h2', { class: 'vid-h' }, e.titre));
    for (const cle of e.photos || []) {
      const ph = m.photos.find(p => p.cle === cle); if (!ph) continue;
      const inp = el('input', { type: 'file', accept: 'image/*', class: 'sr' });
      const img = el('img', { alt: '', src: VID.mini[cle] || '' }); img.style.display = VID.mini[cle] ? '' : 'none';
      const etat = el('span', {}, VID.mini[cle] ? 'Changer' : 'Choisir une photo');
      const retirer = el('button', { class: 'mini-lien', type: 'button', style: VID.mini[cle] ? '' : 'display:none', onclick: () => { delete VID.photos[cle]; delete VID.mini[cle]; dessinerEtapeVideo(); apercuVideo(); } }, 'Retirer');
      inp.addEventListener('change', async () => {
        const f = inp.files[0]; if (!f) return;
        etat.textContent = 'Préparation…';
        let blob = f;
        if (ph.detourer && window.Detourage) {
          try { etat.textContent = 'Fond en cours de retrait…'; blob = await Detourage.detourer(f, { modele: 'rapide' }) || f; }
          catch (e) { toast('Fond non retiré : la photo est utilisée telle quelle.'); blob = f; }
        }
        VID.photos[cle] = await photoDepuisBlob(blob, 1400);
        VID.mini[cle] = await photoDepuisBlob(blob, 700);
        dessinerEtapeVideo(); apercuVideo();
      });
      z.append(el('div', { class: 'champ' }, el('label', {}, ph.label),
        el('label', { class: 'vid-photo' }, inp, img, etat), retirer,
        el('p', { class: 'aide' }, ph.aide || '')));
    }
    for (const cle of e.options || []) {
      const o = (m.options || []).find(x => x.cle === cle); if (!o) continue;
      const sel = el('select', { id: 'v-' + cle });
      for (const ch of o.choix) { const op = el('option', { value: ch.valeur }, ch.label); if (VID.options[cle] === ch.valeur) op.selected = true; sel.append(op); }
      sel.addEventListener('change', () => { VID.options[cle] = sel.value; vidGarder(); apercuVideo(); });
      z.append(el('div', { class: 'champ' }, el('label', { for: 'v-' + cle }, o.label), sel));
    }
    for (const cle of e.champs) {
      const c = m.champs.find(x => x.cle === cle); if (!c) continue;
      const id = 'v-' + cle;
      const inp = el('input', { id, maxlength: String(c.max), autocomplete: 'off', placeholder: c.exemple, inputmode: /telephone/.test(cle) ? 'tel' : null });
      inp.value = VID.textes[cle] || '';
      inp.addEventListener('input', () => { VID.textes[cle] = inp.value; vidGarder(); apercuVideo(); });
      z.append(el('div', { class: 'champ' }, el('label', { for: id }, c.label + (c.requis ? ' *' : '')), inp, el('p', { class: 'aide' }, c.aide || '')));
    }
  }
  const nav = el('div', { class: 'deux' });
  nav.append(el('button', { class: 'btn', type: 'button', onclick: () => { if (VID.etape > 0) { VID.etape--; dessinerEtapeVideo(); } else history.back(); } }, VID.etape > 0 ? 'Précédent' : 'Retour'));
  if (e) nav.append(el('button', { class: 'btn or', type: 'button', onclick: () => { VID.etape++; dessinerEtapeVideo(); window.scrollTo({ top: 0 }); } }, 'Suivant'));
  z.append(nav);
}

function apercuVideo(tout_de_suite) {
  clearTimeout(VID.minuteur);
  VID.minuteur = setTimeout(async () => {
    try {
      const r = await fetch('/video/apercu', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: VID.m.id, textes: VID.textes, couleurs: VID.couleurs, photos: VID.mini, options: VID.options, format: VID.format }) });
      if (r.ok) $('vid-iframe').srcdoc = await r.text();
    } catch (e) {}
  }, tout_de_suite ? 0 : 700);
}

function vidRedimensionner() {
  const c = $('vid-apercu'), f = $('vid-iframe'); if (!c || !f) return;
  const d = VID.m ? vidDims(VID.m) : { l: 1080, h: 1920 };
  c.style.aspectRatio = `${d.l} / ${d.h}`; c.style.width = d.l > d.h ? 'min(92vw, 460px)' : '';
  f.style.width = d.l + 'px'; f.style.height = d.h + 'px';
  f.style.transform = `scale(${c.clientWidth / d.l})`;
}
window.addEventListener('resize', vidRedimensionner);
document.getElementById('vid-iframe')?.addEventListener('load', vidRedimensionner);

async function fabriquerVideo() {
  const m = VID.m;
  const absents = m.champs.filter(c => c.requis && !String(VID.textes[c.cle] || '').trim()).map(c => c.label);
  if (absents.length) { toast('À remplir : ' + absents.join(', ')); return; }
  if (VID.comptes && !confirm(`Fabriquer la vidéo pour ${VID.points} points ?`)) return;
  const b = $('vid-fabriquer'); b.disabled = true;
  $('vid-progres').style.display = ''; $('vid-barre').style.width = '2%'; $('vid-progres-tx').textContent = 'Envoi…';
  try {
    const r = await fetch('/video/fabriquer', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: m.id, textes: VID.textes, couleurs: VID.couleurs, photos: VID.photos, options: VID.options, format: VID.format }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok || !j.ok) throw new Error(j.error || 'Fabrication impossible.');
    if (typeof rechargerPoints === 'function') rechargerPoints();
    VID.travail = j.travail;
    for (;;) {
      await new Promise(ok => setTimeout(ok, 3000));
      const e = await (await fetch('/video/etat/' + VID.travail)).json();
      if (e.etat === 'erreur') throw new Error(e.erreur || 'La vidéo n\'a pas abouti.');
      $('vid-barre').style.width = Math.max(3, e.avance || 0) + '%';
      $('vid-progres-tx').textContent = e.etat === 'attente' ? 'En file d\'attente…' : `Fabrication… ${e.avance || 0} %`;
      if (e.etat === 'fini') {
        const blob = await (await fetch(e.url)).blob();
        if (typeof VIDEO !== 'undefined' && VIDEO) URL.revokeObjectURL(VIDEO.url);
        VIDEO = { blob, url: URL.createObjectURL(blob), nom: `video-${m.id}.mp4` };
        const v = $('video-apercu'); v.src = VIDEO.url; v.muted = false; v.play().catch(() => {});
        $('video-dl').href = VIDEO.url; $('video-dl').download = VIDEO.nom;
        $('video-titre').textContent = 'Votre vidéo';
        $('video-note').textContent = `${m.duree} secondes, format ${vidSens(vidDims(m))}, avec musique.`;
        $('feuille-video').classList.add('ouverte');
        $('vid-progres-tx').textContent = 'Vidéo prête.';
        break;
      }
    }
  } catch (e) { toast(e.message || 'Fabrication impossible. Réessayez.'); $('vid-progres').style.display = 'none'; }
  finally { b.disabled = false; }
}

/* Proposer les textes avec l'IA (consignes cachées du modèle) */
function vidBoutonIA() {
  const zone = el('div', { class: 'champ' });
  const ta = el('textarea', { rows: '2', maxlength: '600', placeholder: 'Ex. : je lance mon livre de cuisine, 5 000 F, au 90 00 00 00' });
  const b = el('button', { class: 'btn', type: 'button' }, 'Proposer les textes (IA)' + (VID.comptes ? ' · 2 points' : ''));
  b.addEventListener('click', async () => {
    const demande = ta.value.trim();
    if (demande.length < 8) { toast('Décrivez en une phrase ce que la vidéo doit annoncer.'); return; }
    b.disabled = true; b.textContent = 'Proposition en cours…';
    try {
      const r = await fetch('/video/proposer', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: VID.m.id, demande, textes: VID.textes }) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok || !j.ok) throw new Error(j.error || 'Proposition impossible.');
      Object.assign(VID.textes, j.textes || {});
      if (typeof rechargerPoints === 'function') rechargerPoints();
      vidGarder(); dessinerEtapeVideo(); apercuVideo(true);
      toast('Textes proposés : relisez-les, surtout les prix et numéros.');
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = 'Proposer les textes (IA)'; }
  });
  zone.append(el('label', {}, 'Décrivez votre vidéo en une phrase'), ta, b);
  return zone;
}
