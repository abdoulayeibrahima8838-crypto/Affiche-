/* Montage vidéo — dessin d'une image du montage à l'instant t (même code pour l'aperçu et l'export). */
const mtElemCache = new Map();
let MT_ELEMENTS = null;
async function mtElements() {
  if (!MT_ELEMENTS) { try { MT_ELEMENTS = await (await fetch('/static/elements.json')).json(); } catch (e) { MT_ELEMENTS = {}; } }
  return MT_ELEMENTS;
}
async function mtImageElement(cle, couleur) {
  const k = cle + couleur; if (mtElemCache.has(k)) return mtElemCache.get(k);
  const d = (await mtElements())[cle]; if (!d) return null;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${d.vb}" width="600" height="600" style="color:${couleur}">${d.svg.replace(/currentColor/g, couleur)}</svg>`;
  const img = new Image(); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  await img.decode().catch(() => {});
  const bmp = await createImageBitmap(img).catch(() => null);
  mtElemCache.set(k, bmp); return bmp;
}
async function mtPreparerElements() {
  for (const e of MT.proj.elements) if (e.elem) await mtImageElement(e.elem, e.couleur || '#FFFFFF');
}

function mtFiltre(c) {
  const r = { lum: 0, con: 0, sat: 0, cha: 0 };
  const f = (MT_FILTRES[c.filtre || 'aucun'] || MT_FILTRES.aucun).r;
  for (const k in r) r[k] = (f[k] || 0) + ((c.reglages || {})[k] || 0);
  const parts = [];
  if (r.lum) parts.push(`brightness(${1 + r.lum / 100})`);
  if (r.con) parts.push(`contrast(${1 + r.con / 100})`);
  if (r.sat) parts.push(`saturate(${Math.max(0, 1 + r.sat / 100)})`);
  if (r.cha > 0) parts.push(`sepia(${r.cha / 160})`, `saturate(${1 + r.cha / 300})`);
  if (r.cha < 0) parts.push(`hue-rotate(${r.cha / 4}deg)`, `saturate(${1 + r.cha / 400})`);
  return parts.join(' ') || 'none';
}

/* dessine un clip (source = vidéo ou image) dans le cadre L×H, au temps local u (0..1 du clip) */
function mtDessinerClip(ctx, L, H, c, src, u) {
  if (c.type === 'fond') { if (typeof mtDessinerFond === 'function') mtDessinerFond(ctx, L, H, c, u * mtDureeClip(c)); return; }
  if (!src) return;
  const sw = src.videoWidth || src.width, sh = src.videoHeight || src.height;
  if (!sw || !sh) return;
  const rot = ((c.rotation || 0) % 360 + 360) % 360, tourne = rot === 90 || rot === 270;
  const w0 = tourne ? sh : sw, h0 = tourne ? sw : sh;
  let zoom = c.zoom || 1;
  if (c.type === 'image' && c.kenburns) zoom *= 1 + 0.12 * u;
  let filtre = mtFiltre(c);
  // détourage de la personne (masques calculés à l'avance), puis couleurs sur la carte graphique
  if (c.detourage && typeof mtAppliquerDetourage === 'function') src = mtAppliquerDetourage(c, src, u);
  if (typeof mtUtiliserGl === 'function' && mtUtiliserGl(c)) { src = mtAppliquerCouleur(c, src, Math.max(L, H)); filtre = 'none'; }
  const poser = (echelle, flou) => {
    ctx.save();
    ctx.translate(L / 2 + (c.dx || 0) * L, H / 2 + (c.dy || 0) * H);
    ctx.rotate((rot + (flou ? 0 : (c.angle || 0))) * Math.PI / 180);
    if (!flou && (c.opacite ?? 1) < 1) ctx.globalAlpha *= Math.max(0, c.opacite);
    const w = sw * echelle, h = sh * echelle;
    ctx.filter = flou ? `blur(${Math.round(Math.max(L, H) / 40)}px) brightness(.65) ${filtre === 'none' ? '' : filtre}` : filtre;
    ctx.drawImage(src, -w / 2, -h / 2, w, h);
    ctx.restore();
  };
  const couvre = Math.max(L / w0, H / h0), contient = Math.min(L / w0, H / h0);
  if ((c.cadrage || 'remplir') === 'adapter') {
    const toile = (MT.proj.toile || {}).type || 'flou';
    if (toile === 'flou') { ctx.save(); const sauve = { dx: c.dx, dy: c.dy }; // le fond flouté reste centré
      c.dx = 0; c.dy = 0; poser(couvre * 1.08, true); c.dx = sauve.dx; c.dy = sauve.dy; ctx.restore(); }
    else if (toile === 'motif' && typeof mtDessinerToile === 'function') mtDessinerToile(ctx, L, H);
    poser(contient * zoom, false);
  } else poser(couvre * zoom, false);
  ctx.filter = 'none';
}

function mtDessinerTransition(ctx, L, H, type, p, dessinerA, dessinerB, courbe) {
  p = Math.max(0, Math.min(1, p)); const e = typeof mtCourbe === 'function' ? mtCourbe(courbe || 'douce', p) : p * p * (3 - 2 * p);
  if (type === 'pousse') { ctx.save(); ctx.translate(-L * e, 0); dessinerA(); ctx.restore(); ctx.save(); ctx.translate(L * (1 - e), 0); dessinerB(); ctx.restore(); return; }
  if (type === 'flou') { ctx.save(); ctx.filter = `blur(${Math.round(e * L / 60)}px)`; dessinerA(); ctx.restore(); ctx.save(); ctx.globalAlpha = e; ctx.filter = `blur(${Math.round((1 - e) * L / 60)}px)`; dessinerB(); ctx.restore(); ctx.filter = 'none'; return; }
  dessinerA();
  ctx.save();
  if (type === 'fondu') { ctx.globalAlpha = e; dessinerB(); }
  else if (type === 'glisse') { ctx.translate(L * (1 - e), 0); dessinerB(); }
  else if (type === 'zoom') { ctx.globalAlpha = e; ctx.translate(L / 2, H / 2); ctx.scale(1.35 - 0.35 * e, 1.35 - 0.35 * e); ctx.translate(-L / 2, -H / 2); dessinerB(); }
  else if (type === 'volet') { ctx.beginPath(); ctx.rect(0, 0, L * e, H); ctx.clip(); dessinerB(); }
  else { if (p >= 0.5) dessinerB(); }
  ctx.restore();
}

/* lignes d'un texte, coupées à la largeur max */
function mtLignes(ctx, texte, max) {
  const out = [];
  for (const par of String(texte || '').split('\n')) {
    let l = '';
    for (const mot of par.split(/\s+/)) {
      const essai = l ? l + ' ' + mot : mot;
      if (ctx.measureText(essai).width > max && l) { out.push(l); l = mot; } else l = essai;
    }
    out.push(l);
  }
  return out;
}
function mtPolice(x, px) { return `${x.police === 'Montserrat' ? 800 : 400} ${px}px "mt-${x.police || 'Poppins'}", sans-serif`; }

function mtDessinerTexte(ctx, L, H, x, t, boites, direct) {
  const d = x.fin - x.debut; if (t < x.debut || t > x.fin) return;
  if (!direct && typeof mtCalqueSpecial === 'function' && mtCalqueSpecial(x)) return mtCalque(ctx, L, H, x, t, (c2, tt, b) => mtDessinerTexte(c2, L, H, x, tt, b, true), { boites, debut: x.debut });
  x = mtAvecKf(x, t - x.debut, 'texte');
  if (x.animateur && x.animateur.type && x.animateur.type !== 'aucun' && typeof mtDessinerTexteAnime === 'function') return mtDessinerTexteAnime(ctx, L, H, x, t, boites);
  const ti = t - x.debut, to = x.fin - t, DA = Math.min(0.45, d / 3);
  let alpha = 1, dy = 0, ech = 1, nb = Infinity;
  const ain = x.anim_in || 'fondu', aout = x.anim_out || 'fondu';
  if (ti < DA) { const p = ti / DA, e = 1 - Math.pow(1 - p, 3);
    if (ain === 'fondu') alpha = p; else if (ain === 'glisse') { alpha = p; dy = (1 - e) * H * 0.05; }
    else if (ain === 'pop') { const s = p < 0.7 ? 1.15 * (p / 0.7) : 1.15 - 0.15 * ((p - 0.7) / 0.3); ech = Math.max(0.01, s); alpha = Math.min(1, p * 2); } }
  if (ain === 'machine') nb = Math.floor(String(x.texte).length * Math.min(1, ti / Math.min(d * 0.6, 0.06 * String(x.texte).length + 0.2)));
  if (to < DA) { const p = to / DA;
    if (aout === 'fondu') alpha = Math.min(alpha, p); else if (aout === 'glisse') { alpha = Math.min(alpha, p); dy -= (1 - p) * H * 0.05; } }
  const px = Math.round((x.taille || 0.06) * H);
  ctx.save();
  ctx.font = mtPolice(x, px); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  const texte = String(x.texte || '').slice(0, nb);
  const lignes = mtLignes(ctx, texte, L * 0.88), lh = px * 1.18;
  const cx = (x.x ?? 0.5) * L, cy = (x.y ?? 0.5) * H + dy;
  const largeur = Math.max(10, ...mtLignes(ctx, String(x.texte || ''), L * 0.88).map(l => ctx.measureText(l).width));
  const hauteur = lh * Math.max(1, mtLignes(ctx, String(x.texte || ''), L * 0.88).length);
  ctx.translate(cx, cy); ctx.rotate((x.rotation || 0) * Math.PI / 180); ctx.scale(ech, ech);
  ctx.globalAlpha = Math.max(0, alpha) * (x.opacite ?? 1);
  if (x.pastille) {
    ctx.fillStyle = x.pastilleCouleur || '#000000';
    const pad = px * 0.35; mtRond(ctx, -largeur / 2 - pad, -hauteur / 2 - pad * 0.6, largeur + 2 * pad, hauteur + pad * 1.2, px * 0.4); ctx.fill();
  }
  lignes.forEach((l, i) => {
    const y = -hauteur / 2 + lh * (i + 0.5);
    if (x.ombre) { ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = px * 0.25; ctx.shadowOffsetY = px * 0.06; }
    if (x.contour) { ctx.lineJoin = 'round'; ctx.lineWidth = Math.max(2, px * 0.14); ctx.strokeStyle = x.contourCouleur || '#000000'; ctx.strokeText(l, 0, y); ctx.shadowColor = 'transparent'; }
    ctx.fillStyle = x.couleur || '#FFFFFF'; ctx.fillText(l, 0, y);
  });
  ctx.restore();
  if (boites) boites.push({ type: 'texte', id: x.id, cx, cy, l: largeur + px * 0.7, h: hauteur + px * 0.5 });
}
function mtRond(ctx, x, y, w, h, r) { r = Math.min(r, w / 2, h / 2); ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }

function mtDessinerElement(ctx, L, H, e, t, boites, direct) {
  if (t < e.debut || t > e.fin) return;
  if (!direct && typeof mtCalqueSpecial === 'function' && mtCalqueSpecial(e)) return mtCalque(ctx, L, H, e, t, (c2, tt, b) => mtDessinerElement(c2, L, H, e, tt, b, true), { boites, debut: e.debut });
  e = mtAvecKf(e, t - e.debut, 'element');
  const src = e.elem ? mtElemCache.get(e.elem + (e.couleur || '#FFFFFF')) : (MT.medias.get(e.media) || {}).img;
  if (!src) return;
  const w = (e.taille || 0.3) * L, h = w * src.height / src.width;
  const cx = (e.x ?? 0.5) * L, cy = (e.y ?? 0.5) * H;
  const ti = t - e.debut, to = e.fin - t;
  ctx.save(); ctx.globalAlpha = Math.min(1, ti / 0.3, to / 0.3, e.opacite ?? 1);
  ctx.translate(cx, cy); ctx.rotate((e.rotation || 0) * Math.PI / 180);
  ctx.drawImage(src, -w / 2, -h / 2, w, h); ctx.restore();
  if (boites) boites.push({ type: 'element', id: e.id, cx, cy, l: w, h });
}

const MT_STYLES_ST = { simple: 'Simple', bande: 'Bande', pastille: 'Pastille', surligne: 'Mot surligné', karaoke: 'Karaoké', rebond: 'Rebond', grossit: 'Mot qui grossit' };
/* mot actif et avancement dans le mot : horaires par mot si la transcription les donne, sinon répartis selon la longueur des mots */
function mtMotActif(s, t, mots) {
  if (s.mots && s.mots.length === mots.length) {
    for (let i = 0; i < s.mots.length; i++) { const w = s.mots[i]; if (t < w.f || i === s.mots.length - 1) return { i, p: Math.max(0, Math.min(1, (t - w.d) / Math.max(0.05, w.f - w.d))) }; }
  }
  const lg = mots.map(m => m.length + 1), tot = lg.reduce((a, b) => a + b, 0) || 1, u = (t - s.debut) / Math.max(0.05, s.fin - s.debut) * tot;
  let acc = 0; for (let i = 0; i < mots.length; i++) { if (u < acc + lg[i] || i === mots.length - 1) return { i, p: Math.max(0, Math.min(1, (u - acc) / lg[i])) }; acc += lg[i]; }
  return { i: 0, p: 0 };
}
function mtDessinerSousTitres(ctx, L, H, t) {
  const st = MT.proj.sous_titres; if (!st) return;
  const segs = (st.langue && st.versions && st.versions[st.langue]) || st.segments; if (!segs || !segs.length) return;
  const s = segs.find(x => t >= x.debut && t < x.fin); if (!s) return;
  const rtl = st.langue === 'ar'; const imp = new Set(s.importants || []);
  const px = Math.round(Math.min(L, H) * 0.052), style = st.style || 'simple';
  ctx.save(); ctx.font = `800 ${px}px "mt-Montserrat", sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  if (rtl) ctx.direction = 'rtl';
  const lignes = mtLignes(ctx, s.texte, L * 0.84), lh = px * 1.25, y0 = H * (st.y || 0.8) - (lignes.length - 1) * lh / 2;
  const mots = s.texte.split(/\s+/), ma = mtMotActif(s, t, mots), actif = ma.i;
  if (['karaoke', 'rebond', 'grossit'].includes(style) && !rtl) { mtSousTitresMots(ctx, L, lignes, lh, y0, px, st, style, ma, t - s.debut); ctx.restore(); return; }
  let k = 0;
  if (imp.size && style !== 'surligne' && !rtl) { // mots importants en couleur
    lignes.forEach((l, i) => {
      const y = y0 + i * lh, w = ctx.measureText(l).width; let x = L / 2 - w / 2; ctx.textAlign = 'left';
      if (style === 'bande') { ctx.fillStyle = 'rgba(0,0,0,.62)'; ctx.fillRect(L / 2 - w / 2 - px * 0.4, y - lh / 2, w + px * 0.8, lh); }
      if (style === 'pastille') { ctx.fillStyle = '#FFFFFF'; mtRond(ctx, L / 2 - w / 2 - px * 0.45, y - lh / 2 + 2, w + px * 0.9, lh - 4, px * 0.35); ctx.fill(); }
      for (const mot of l.split(' ')) {
        const mw = ctx.measureText(mot).width;
        if (style === 'simple' || style === 'bande') { ctx.lineWidth = px * 0.16; ctx.strokeStyle = '#000'; ctx.lineJoin = 'round'; if (style === 'simple') ctx.strokeText(mot, x, y); }
        ctx.fillStyle = imp.has(k) ? (st.couleur || '#F4B740') : (style === 'pastille' ? '#111111' : '#FFFFFF'); ctx.fillText(mot, x, y);
        x += mw + ctx.measureText(' ').width; k++;
      }
    });
    ctx.restore(); return;
  }
  lignes.forEach((l, i) => {
    const y = y0 + i * lh, w = ctx.measureText(l).width;
    if (style === 'bande') { ctx.fillStyle = 'rgba(0,0,0,.62)'; ctx.fillRect(L / 2 - w / 2 - px * 0.4, y - lh / 2, w + px * 0.8, lh); }
    if (style === 'pastille') { ctx.fillStyle = '#FFFFFF'; mtRond(ctx, L / 2 - w / 2 - px * 0.45, y - lh / 2 + 2, w + px * 0.9, lh - 4, px * 0.35); ctx.fill(); }
    if (style === 'surligne') {
      let x = L / 2 - w / 2; ctx.textAlign = 'left';
      for (const mot of l.split(' ')) {
        const mw = ctx.measureText(mot).width;
        if (k === actif) { ctx.fillStyle = st.couleur || '#F4B740'; mtRond(ctx, x - px * 0.15, y - lh / 2 + 3, mw + px * 0.3, lh - 6, px * 0.2); ctx.fill(); }
        ctx.lineWidth = px * 0.16; ctx.strokeStyle = '#000'; ctx.lineJoin = 'round'; if (k !== actif) ctx.strokeText(mot, x, y);
        ctx.fillStyle = k === actif ? '#111111' : '#FFFFFF'; ctx.fillText(mot, x, y);
        x += mw + ctx.measureText(' ').width; k++;
      }
      ctx.textAlign = 'center'; return;
    }
    if (style === 'simple') { ctx.lineWidth = px * 0.16; ctx.strokeStyle = '#000'; ctx.lineJoin = 'round'; ctx.strokeText(l, L / 2, y); }
    ctx.fillStyle = style === 'pastille' ? '#111111' : '#FFFFFF'; ctx.fillText(l, L / 2, y);
  });
  ctx.restore();
}

/* styles mot par mot (CapCut) */
function mtSousTitresMots(ctx, L, lignes, lh, y0, px, st, style, ma, tl) {
  const coul = st.couleur || '#F4B740'; let k = 0; ctx.textAlign = 'left'; ctx.lineJoin = 'round';
  lignes.forEach((l, i) => {
    const y = y0 + i * lh, esp = ctx.measureText(' ').width, w = ctx.measureText(l).width; let x = L / 2 - w / 2;
    for (const mot of l.split(' ')) {
      const mw = ctx.measureText(mot).width, actif = k === ma.i, passe = k < ma.i;
      ctx.save();
      if (style === 'karaoke') {
        ctx.lineWidth = px * 0.16; ctx.strokeStyle = '#000'; ctx.strokeText(mot, x, y);
        ctx.fillStyle = '#FFFFFF'; ctx.fillText(mot, x, y);
        const part = passe ? 1 : actif ? ma.p : 0;
        if (part > 0) { ctx.beginPath(); ctx.rect(x - 2, y - lh / 2, (mw + 4) * part, lh); ctx.clip(); ctx.fillStyle = coul; ctx.fillText(mot, x, y); }
      } else {
        let s = 1, dy = 0; const e = Math.min(1, ma.p * 4);
        if (actif && style === 'rebond') { s = 1 + 0.18 * Math.sin(Math.min(1, ma.p * 3) * Math.PI); dy = -px * 0.25 * Math.sin(Math.min(1, ma.p * 3) * Math.PI); }
        if (actif && style === 'grossit') s = 1 + 0.25 * e;
        ctx.translate(x + mw / 2, y + dy); ctx.scale(s, s);
        ctx.lineWidth = px * 0.16; ctx.strokeStyle = '#000'; ctx.strokeText(mot, -mw / 2, 0);
        ctx.fillStyle = actif ? coul : '#FFFFFF'; ctx.fillText(mot, -mw / 2, 0);
      }
      ctx.restore(); x += mw + esp; k++;
    }
  });
}

function mtDessinerMention(ctx, L, H) {
  const px = Math.round(Math.min(L, H) * 0.026);
  ctx.save(); ctx.font = `700 ${px}px "mt-Poppins", sans-serif`; ctx.textAlign = 'right'; ctx.textBaseline = 'bottom';
  ctx.fillStyle = 'rgba(255,255,255,.85)'; ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = px * 0.4;
  ctx.fillText('Fait avec Affiche+', L - px, H - px * 0.8); ctx.restore();
}

/* image complète à t. source(clip) → élément vidéo (déjà au bon instant) ou image. */
function mtDessiner(ctx, L, H, t, source, opts = {}) {
  ctx.save(); ctx.fillStyle = MT.proj.fond || '#000'; ctx.fillRect(0, 0, L, H); ctx.restore();
  if (MT.proj.toile && MT.proj.toile.type === 'motif' && typeof mtDessinerToile === 'function') mtDessinerToile(ctx, L, H);
  const P = mtPlacement();
  const actifs = P.filter(x => t >= x.debut && t < x.fin + (x === P[P.length - 1] ? 0.001 : 0));
  // chaque clip peut être dessiné dans un autre contexte (transitions 3D) et passer par un calque (masque, fusion…)
  const dessinerP = x => c2 => {
    const cible = c2 || ctx, c = mtAvecKf(x.c, t - x.debut, 'clip'), u = (t - x.debut) / Math.max(0.01, x.fin - x.debut);
    if (typeof mtCalqueSpecial === 'function' && mtCalqueSpecial(x.c)) mtCalque(cible, L, H, x.c, t, (c3, tt) => mtDessinerClip(c3, L, H, c, source(x.c), u), { debut: x.debut, ips: opts.ips });
    else mtDessinerClip(cible, L, H, c, source(x.c), u);
  };
  if (actifs.length >= 2) {
    const A = actifs[0], B = actifs[1];
    mtDessinerTransition(ctx, L, H, (A.c.transition || {}).type, (t - B.debut) / Math.max(0.01, A.fin - B.debut), dessinerP(A), dessinerP(B), (A.c.transition || {}).courbe);
  } else if (actifs.length === 1) dessinerP(actifs[0])();
  const boites = opts.boites || null;
  if (opts.boitesClips && boites) for (const x of actifs) boites.push({ type: 'clip', id: x.c.id, fond: true });
  const caches = typeof mtIdsCaches === 'function' ? mtIdsCaches() : new Set();
  for (const x of MT.proj.incrustations || []) if (typeof mtDessinerIncrustation === 'function' && !caches.has(x.id)) mtDessinerIncrustation(ctx, L, H, x, t, (opts.sourceIncr || (() => null))(x), boites);
  // effets vidéo (glitch, VHS, flash…) : ils touchent l'image sous les textes et éléments
  if (typeof mtDessinerEffetsVideo === 'function') mtDessinerEffetsVideo(ctx, L, H, t);
  for (const e of MT.proj.elements) if (!caches.has(e.id)) mtDessinerElement(ctx, L, H, e, t, boites);
  for (const g of MT.proj.graphismes || []) if (typeof mtDessinerGraphisme === 'function' && !caches.has(g.id)) mtDessinerGraphisme(ctx, L, H, g, t, boites);
  for (const x of MT.proj.textes) if (!caches.has(x.id)) mtDessinerTexte(ctx, L, H, x, t, boites);
  mtDessinerSousTitres(ctx, L, H, t);
  if (opts.mention) mtDessinerMention(ctx, L, H);
}
/* clips (avec temps local dans la source) visibles à t */
function mtClipsA(t) {
  return mtPlacement().filter(x => t >= x.debut && t <= x.fin).map(x => ({ c: x.c, local: x.c.type === 'image' ? 0 : x.c.debut + (t - x.debut) * (x.c.vitesse || 1) }));
}
