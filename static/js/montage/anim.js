/* Montage vidéo — animation « façon After Effects », en léger :
   courbes de vitesse des clés (Bézier), expressions (tremblement, boucle, rebond), parentage, masques animables,
   modes de fusion, caches (alpha, luminance), lueur, ombre portée, flou de mouvement, animateurs de texte
   par lettre ou par mot, tracés qui se dessinent, particules, transitions 3D et suivi de mouvement.
   Tout est dessiné sur le canvas, à l'aperçu comme à l'export. */

/* ---------------------------------------------------------------- courbes des clés */
const MT_COURBES_PRO = {
  'bz:.42,0,1,1': 'Entrée douce', 'bz:0,0,.58,1': 'Sortie douce', 'bz:.42,0,.58,1': 'Les deux',
  'bz:.7,0,.3,1': 'Forte', 'bz:.34,1.56,.64,1': 'Élastique', maintien: 'Maintien',
};
function mtBezier(x1, y1, x2, y2, x) {
  // résout t pour x (Newton puis dichotomie), renvoie y
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx, cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const X = t => ((ax * t + bx) * t + cx) * t, dX = t => (3 * ax * t + 2 * bx) * t + cx;
  let t = x;
  for (let i = 0; i < 6; i++) { const e = X(t) - x, d = dX(t); if (Math.abs(e) < 1e-5 || Math.abs(d) < 1e-6) break; t -= e / d; }
  if (t < 0 || t > 1 || Math.abs(X(t) - x) > 1e-3) { let a = 0, b = 1; t = x; for (let i = 0; i < 20; i++) { if (X(t) < x) a = t; else b = t; t = (a + b) / 2; } }
  return ((ay * t + by) * t + cy) * t;
}
const _mtCourbeBase = mtCourbe;
mtCourbe = function (nom, p) {
  if (nom === 'maintien') return p >= 1 ? 1 : 0;
  if (typeof nom === 'string' && nom.startsWith('bz:')) { const [a, b, c, d] = nom.slice(3).split(',').map(Number); p = Math.max(0, Math.min(1, p)); return mtBezier(a, b, c, d, p); }
  return _mtCourbeBase(nom, p);
};

/* ---------------------------------------------------------------- bruit doux (tremblement) */
function mtBruit(x, graine) { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); const a = mtAlea(i * 7.31 + graine) * 2 - 1, b = mtAlea((i + 1) * 7.31 + graine) * 2 - 1; return a + (b - a) * u; }

/* ---------------------------------------------------------------- expressions et parentage (dans mtAvecKf) */
const MT_EXPRS = { aucune: 'Aucune', tremblement: 'Tremblement', boucle: 'Boucle', rebond: 'Rebond' };
const _mtAvecKfBase = mtAvecKf;
mtAvecKf = function (o, tl, genre, profondeur = 0) {
  if (!o) return o;
  const ex = o.expr && o.expr.type && o.expr.type !== 'aucune' ? o.expr : null;
  // boucle : les clés se répètent
  if (ex && ex.type === 'boucle' && mtAKf(o)) { const tc = mtTempsCles(o), fin = tc[tc.length - 1]; if (fin > 0.05 && tl > fin) tl = tl % fin; }
  let r = _mtAvecKfBase(o, tl, genre);
  if (ex && ex.type === 'tremblement') {
    r = r === o ? { ...o } : r; const f = ex.freq || 2, a = ex.ampl ?? 0.02, g = (o.id || 'x').charCodeAt(0);
    if ('x' in MT_KF_DEFAUT && genre !== 'clip') { r.x = (r.x ?? 0.5) + a * mtBruit(tl * f, g); r.y = (r.y ?? 0.5) + a * mtBruit(tl * f, g + 50); }
    else { r.dx = (r.dx || 0) + a * mtBruit(tl * f, g); r.dy = (r.dy || 0) + a * mtBruit(tl * f, g + 50); }
    r.rotation = (r.rotation || 0) + a * 60 * mtBruit(tl * f * 0.7, g + 99);
  }
  if (ex && ex.type === 'rebond' && mtAKf(o)) { // inertie après chaque clé
    r = r === o ? { ...o } : r; const amp = ex.ampl ?? 0.5, fr = ex.freq || 2.5, amort = 5;
    for (const p of MT_KF_PROPS[genre] || []) {
      const l = o.kf && o.kf[p]; if (!l || l.length < 2) continue;
      let k = -1; for (let i = 0; i < l.length; i++) if (l[i][0] <= tl) k = i;
      if (k < 1) continue; const tk = l[k][0], dt = tl - tk; if (dt <= 0 || dt > 2) continue;
      const v = (l[k][1] - _mtAvecKfBase(o, tk - 0.04, genre)[p]) / 0.04; // vitesse à l'arrivée
      r[p] = (r[p] ?? MT_KF_DEFAUT[p]) + v * amp * 0.1 * Math.sin(fr * dt * 2 * Math.PI) / Math.exp(amort * dt);
    }
  }
  // parentage : l'objet suit le déplacement, la rotation et l'échelle de son parent
  if (o.parent && genre !== 'clip' && profondeur < 3) {
    const P = mtTrouverObjet(o.parent);
    if (P && P.o !== o) {
      const tAbs = tl + (o.debut || 0), pn = mtAvecKf(P.o, tAbs - (P.o.debut || 0), P.genre, profondeur + 1), pb = P.o;
      const [Lr, Hr] = MT_FORMATS[MT.proj.format] || [1, 1];
      const k = (pn.taille || 0.3) / (pb.taille || 0.3), dr = ((pn.rotation || 0) - (pb.rotation || 0)) * Math.PI / 180;
      r = r === o ? { ...o } : r;
      const rx = ((r.x ?? 0.5) - (pb.x ?? 0.5)) * Lr, ry = ((r.y ?? 0.5) - (pb.y ?? 0.5)) * Hr;
      r.x = (pn.x ?? 0.5) + (rx * Math.cos(dr) - ry * Math.sin(dr)) * k / Lr;
      r.y = (pn.y ?? 0.5) + (rx * Math.sin(dr) + ry * Math.cos(dr)) * k / Hr;
      r.rotation = (r.rotation || 0) + (pn.rotation || 0) - (pb.rotation || 0);
      if (genre === 'texte' || genre === 'element' || genre === 'incrustation' || genre === 'graphisme') r.taille = (r.taille || MT_KF_DEFAUT.taille) * k;
    }
  }
  return r;
};
/* objets superposés qui peuvent servir de parent ou de cache */
function mtObjetsSuperposes() {
  const p = MT.proj; return [...(p.incrustations || []).map(o => ({ o, genre: 'incrustation' })), ...p.elements.map(o => ({ o, genre: 'element' })),
    ...(p.graphismes || []).map(o => ({ o, genre: 'graphisme' })), ...p.textes.map(o => ({ o, genre: 'texte' }))];
}
function mtTrouverObjet(id) { return mtObjetsSuperposes().find(x => x.o.id === id) || null; }
function mtNomObjet(x) {
  const o = x.o; if (x.genre === 'texte') return 'Texte « ' + String(o.texte || '').slice(0, 18) + ' »';
  if (x.genre === 'graphisme') return ((MT_GRAPHISMES[o.genre] || {}).nom || 'Graphisme') + (o.titre ? ' · ' + o.titre : '');
  if (x.genre === 'incrustation') return 'Incrustation'; return o.elem ? 'Élément' : 'Image';
}
/* ids des objets qui servent de cache à un autre (ils ne sont pas dessinés eux-mêmes) */
function mtIdsCaches() { const s = new Set(); for (const x of mtObjetsSuperposes()) if (x.o.cache && x.o.cache.id) s.add(x.o.cache.id); for (const c of MT.proj.clips) if (c.cache && c.cache.id) s.add(c.cache.id); return s; }

/* ---------------------------------------------------------------- calques (masque, fusion, cache, lueur, ombre, flou de mouvement) */
const MT_FUSIONS = { normal: 'Normal', multiply: 'Produit', screen: 'Écran', overlay: 'Incrustation', darken: 'Obscurcir', lighten: 'Éclaircir',
  'color-dodge': 'Densité −', 'color-burn': 'Densité +', 'soft-light': 'Lumière douce', 'hard-light': 'Lumière crue', difference: 'Différence', color: 'Couleur', luminosity: 'Luminosité' };
const mtPoolCv = [];
function mtCalqueCv(L, H, i) { let c = mtPoolCv[i]; if (!c) { c = document.createElement('canvas'); mtPoolCv[i] = c; } if (c.width !== L || c.height !== H) { c.width = L; c.height = H; } const x = c.getContext('2d'); x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.filter = 'none'; x.clearRect(0, 0, L, H); return c; }
function mtCalqueSpecial(o) {
  return !!(o && ((o.masque && o.masque.forme && o.masque.forme !== 'aucun') || (o.fusion && o.fusion !== 'normal') || (o.cache && o.cache.id) || (o.lueur && o.lueur.force) || (o.ombre_portee && o.ombre_portee.force) || (o.flou_mvt && o.flou_mvt > 0)));
}
/* masque animable : valeurs à l'instant local tl */
function mtMasqueA(m, tl) {
  const r = { ...m };
  if (m.kf) for (const p of ['x', 'y', 'l', 'h', 'angle', 'contour']) { const l = m.kf[p]; if (l && l.length) r[p] = mtValKf({ kf: m.kf, [p]: m[p] }, p, tl); }
  return r;
}
function mtTracerMasque(x, m, L, H) {
  const cx = (m.x ?? 0.5) * L, cy = (m.y ?? 0.5) * H, w = (m.l ?? 0.6) * L, h = (m.h ?? 0.6) * H;
  x.beginPath();
  if (m.forme === 'ellipse') x.ellipse(cx, cy, Math.max(1, w / 2), Math.max(1, h / 2), (m.angle || 0) * Math.PI / 180, 0, Math.PI * 2);
  else if (m.forme === 'libre' && m.points && m.points.length > 2) { m.points.forEach(([px, py], i) => { const X = cx + (px - 0.5) * w * 2, Y = cy + (py - 0.5) * h * 2; i ? x.lineTo(X, Y) : x.moveTo(X, Y); }); x.closePath(); }
  else { x.save(); x.translate(cx, cy); x.rotate((m.angle || 0) * Math.PI / 180); x.rect(-w / 2, -h / 2, w, h); x.restore(); }
}
function mtAppliquerMasque(layer, m, L, H, tl) {
  const mm = mtMasqueA(m, tl), cvM = mtCalqueCv(L, H, 3), x = cvM.getContext('2d'), f = Math.max(0, (mm.contour || 0) * Math.min(L, H));
  x.fillStyle = '#fff';
  if (f > 0.5) { x.save(); x.shadowColor = '#fff'; x.shadowBlur = f; x.shadowOffsetX = L * 3; x.translate(-L * 3, 0); mtTracerMasque(x, mm, L, H); x.fill(); x.restore(); }
  else { mtTracerMasque(x, mm, L, H); x.fill(); }
  const lx = layer.getContext('2d'); lx.save(); lx.setTransform(1, 0, 0, 1, 0, 0); lx.globalCompositeOperation = mm.inverse ? 'destination-out' : 'destination-in'; lx.drawImage(cvM, 0, 0); lx.restore();
}
function mtAppliquerCache(layer, o, L, H, t, dessinerObjet) {
  const c = o.cache, x = mtTrouverObjet(c.id); if (!x) return;
  const cvM = mtCalqueCv(L, H, 4); const mx = cvM.getContext('2d');
  dessinerObjet(x, mx, t);
  if (c.mode === 'luma' || c.mode === 'luma_inv') { // luminance → transparence (à taille réduite)
    const k = Math.min(1, 360 / Math.max(L, H)), w = Math.max(2, Math.round(L * k)), h = Math.max(2, Math.round(H * k));
    const t2 = mtCalqueCv(w, h, 5), tx = t2.getContext('2d', { willReadFrequently: true }); tx.drawImage(cvM, 0, 0, w, h);
    const im = tx.getImageData(0, 0, w, h), d = im.data, inv = c.mode === 'luma_inv';
    for (let i = 0; i < d.length; i += 4) { const lu = (0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]) * d[i + 3] / 255; d[i] = d[i + 1] = d[i + 2] = 255; d[i + 3] = inv ? 255 - lu : lu; }
    tx.putImageData(im, 0, 0); mx.clearRect(0, 0, L, H); mx.imageSmoothingEnabled = true; mx.drawImage(t2, 0, 0, L, H);
  }
  const lx = layer.getContext('2d'); lx.save(); lx.setTransform(1, 0, 0, 1, 0, 0);
  lx.globalCompositeOperation = c.mode === 'alpha_inv' ? 'destination-out' : 'destination-in'; lx.drawImage(cvM, 0, 0); lx.restore();
}
/* dessine un objet superposé (texte, élément, incrustation, graphisme) sur un contexte donné */
function mtDessinerObjetSur(x, ctx, t, boites, sourceIncr) {
  const [L, H] = [ctx.canvas.width, ctx.canvas.height];
  if (x.genre === 'texte') mtDessinerTexte(ctx, L, H, x.o, t, boites, true);
  else if (x.genre === 'element') mtDessinerElement(ctx, L, H, x.o, t, boites, true);
  else if (x.genre === 'graphisme') mtDessinerGraphisme(ctx, L, H, x.o, t, boites, true);
  else if (x.genre === 'incrustation') mtDessinerIncrustation(ctx, L, H, x.o, t, (sourceIncr || (() => null))(x.o), boites, true);
}
/* pipeline d'un calque : dessin (avec flou de mouvement) → masque → cache → fusion, lueur, ombre */
function mtCalque(ctx, L, H, o, t, dessiner, opts = {}) {
  if (!mtCalqueSpecial(o)) return dessiner(ctx, t, opts.boites);
  const layer = mtCalqueCv(L, H, 0), lx = layer.getContext('2d');
  const n = Math.min(8, Math.round((o.flou_mvt || 0) * 8));
  if (n > 1) { // flou de mouvement : moyenne de plusieurs instants (obturateur 1/2 image)
    const acc = mtCalqueCv(L, H, 1), ax = acc.getContext('2d'), tmp = mtCalqueCv(L, H, 2), tx = tmp.getContext('2d'), pas = 0.5 / (opts.ips || 30) / n;
    for (let i = 0; i < n; i++) { tx.setTransform(1, 0, 0, 1, 0, 0); tx.globalAlpha = 1; tx.globalCompositeOperation = 'source-over'; tx.clearRect(0, 0, L, H); dessiner(tx, t - (n - 1 - i) * pas, i === n - 1 ? opts.boites : null); ax.globalAlpha = 1 / (i + 1); ax.drawImage(tmp, 0, 0); }
    lx.drawImage(acc, 0, 0);
  } else dessiner(lx, t, opts.boites);
  if (o.masque && o.masque.forme && o.masque.forme !== 'aucun') mtAppliquerMasque(layer, o.masque, L, H, t - (opts.debut ?? o.debut ?? 0));
  if (o.cache && o.cache.id) mtAppliquerCache(layer, o, L, H, t, (x, c2, tt) => mtDessinerObjetSur(x, c2, tt, null, opts.sourceIncr));
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
  if (o.ombre_portee && o.ombre_portee.force) { const f = o.ombre_portee.force, M = Math.min(L, H); ctx.save(); ctx.shadowColor = o.ombre_portee.couleur ? o.ombre_portee.couleur + 'CC' : 'rgba(0,0,0,.7)'; ctx.shadowBlur = M * 0.03 * f; ctx.shadowOffsetX = M * 0.012 * f; ctx.shadowOffsetY = M * 0.018 * f; ctx.drawImage(layer, 0, 0); ctx.restore(); }
  if (o.lueur && o.lueur.force) { const f = o.lueur.force, M = Math.min(L, H); ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.shadowColor = o.lueur.couleur || '#FFFFFF'; ctx.shadowBlur = M * 0.04 * f; ctx.globalAlpha = Math.min(1, 0.6 * f); ctx.drawImage(layer, 0, 0); ctx.restore(); }
  ctx.globalCompositeOperation = o.fusion && o.fusion !== 'normal' ? o.fusion : 'source-over';
  ctx.drawImage(layer, 0, 0); ctx.restore();
}

/* ---------------------------------------------------------------- animateurs de texte (par lettre ou par mot) */
const MT_ANIMATEURS = { aucun: 'Aucun', monte: 'Monte', tombe: 'Tombe', apparait: 'Apparaît', grossit: 'Grossit', flou: 'Flou → net', couleur: 'Couleur', vague: 'Vague' };
function mtDessinerTexteAnime(ctx, L, H, x, t, boites) {
  const d = x.fin - x.debut, tl = t - x.debut, an = x.animateur || {};
  const unite = an.unite === 'mot' ? 'mot' : 'lettre', type = an.type || 'monte', dur = an.duree || 0.5, dec = an.decalage ?? (unite === 'lettre' ? 0.04 : 0.12);
  const px = Math.round((x.taille || 0.06) * H);
  ctx.save(); ctx.font = mtPolice(x, px); ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
  const lignes = mtLignes(ctx, String(x.texte || ''), L * 0.88), lh = px * 1.18, cx = (x.x ?? 0.5) * L, cy = (x.y ?? 0.5) * H;
  const largeur = Math.max(10, ...lignes.map(l => ctx.measureText(l).width)), hauteur = lh * Math.max(1, lignes.length);
  ctx.translate(cx, cy); ctx.rotate((x.rotation || 0) * Math.PI / 180);
  const sortie = Math.max(0, Math.min(1, (x.fin - t) / 0.35));
  if (x.pastille) { ctx.save(); ctx.fillStyle = x.pastilleCouleur || '#000'; ctx.globalAlpha = (x.opacite ?? 1) * Math.min(1, tl / 0.3) * sortie; const pad = px * 0.35; mtRond(ctx, -largeur / 2 - pad, -hauteur / 2 - pad * 0.6, largeur + 2 * pad, hauteur + pad * 1.2, px * 0.4); ctx.fill(); ctx.restore(); }
  let k = 0; const total = String(x.texte || '').replace(/\s+/g, unite === 'mot' ? ' ' : '').split(unite === 'mot' ? ' ' : '').length;
  lignes.forEach((l, i) => {
    const y = -hauteur / 2 + lh * (i + 0.5); let X = -ctx.measureText(l).width / 2;
    const morceaux = unite === 'mot' ? l.split(' ').map((m, j, a) => j < a.length - 1 ? m + ' ' : m) : [...l];
    for (const mo of morceaux) {
      const w = ctx.measureText(mo).width, ordre = an.sens === 'fin' ? total - 1 - k : an.sens === 'hasard' ? Math.floor(mtAlea(k + 3) * total) : k;
      const p = Math.max(0, Math.min(1, (tl - ordre * dec) / dur)), e = 1 - Math.pow(1 - p, 3);
      if (mo.trim()) {
        ctx.save(); let alpha = (x.opacite ?? 1) * sortie, dy = 0, s = 1, coul = x.couleur || '#FFFFFF';
        if (type === 'monte') { alpha *= p; dy = (1 - e) * px * 0.9; }
        else if (type === 'tombe') { alpha *= p; dy = -(1 - e) * px * 1.2; }
        else if (type === 'apparait') alpha *= p > 0 ? 1 : 0;
        else if (type === 'grossit') { alpha *= Math.min(1, p * 2); s = p < 0.7 ? 1.25 * (p / 0.7) : 1.25 - 0.25 * ((p - 0.7) / 0.3); }
        else if (type === 'flou') { alpha *= p; if ('filter' in ctx) ctx.filter = `blur(${((1 - e) * px * 0.25).toFixed(1)}px)`; }
        else if (type === 'couleur') coul = p >= 1 ? (an.couleur || '#F4B740') : coul;
        else if (type === 'vague') dy = Math.sin((tl * 6) - k * 0.5) * px * 0.15;
        ctx.globalAlpha = Math.max(0, alpha);
        ctx.translate(X + w / 2, y + dy); ctx.scale(Math.max(0.01, s), Math.max(0.01, s));
        if (x.ombre) { ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = px * 0.25; ctx.shadowOffsetY = px * 0.06; }
        if (x.contour) { ctx.lineJoin = 'round'; ctx.lineWidth = Math.max(2, px * 0.14); ctx.strokeStyle = x.contourCouleur || '#000'; ctx.strokeText(mo, -w / 2, 0); ctx.shadowColor = 'transparent'; }
        ctx.fillStyle = coul; ctx.fillText(mo, -w / 2, 0); ctx.restore();
      }
      X += w; if (mo.trim()) k++;
    }
  });
  ctx.restore();
  if (boites) boites.push({ type: 'texte', id: x.id, cx, cy, l: largeur + px * 0.7, h: hauteur + px * 0.5 });
}

/* ---------------------------------------------------------------- tracés qui se dessinent (trim paths) et particules */
const MT_TRACES = { souligne: 'Soulignement', cercle: 'Cercle', coche: 'Coche', fleche: 'Flèche courbe', cadre: 'Cadre', vague: 'Vague', etoile: 'Étoile' };
function mtPointsTrace(style, T) {
  const P = [];
  if (style === 'cercle') for (let i = 0; i <= 64; i++) { const a = -Math.PI / 2 + i / 64 * Math.PI * 2.08; P.push([Math.cos(a) * T / 2, Math.sin(a) * T / 2.6]); }
  else if (style === 'coche') { P.push([-T * 0.4, 0], [-T * 0.1, T * 0.28], [T * 0.45, -T * 0.32]); }
  else if (style === 'fleche') { for (let i = 0; i <= 30; i++) { const u = i / 30; P.push([-T / 2 + T * u, -Math.sin(u * Math.PI) * T * 0.3]); } P.push([T / 2 - T * 0.13, -T * 0.11], [T / 2, 0], [T / 2 - T * 0.03, -T * 0.16]); }
  else if (style === 'cadre') { const w = T, h = T * 0.6; P.push([-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2], [-w / 2, -h / 2]); }
  else if (style === 'vague') for (let i = 0; i <= 48; i++) { const u = i / 48; P.push([-T / 2 + T * u, Math.sin(u * Math.PI * 4) * T * 0.06]); }
  else if (style === 'etoile') for (let i = 0; i <= 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? T * 0.2 : T * 0.5; P.push([Math.cos(a) * r, Math.sin(a) * r]); }
  else for (let i = 0; i <= 24; i++) { const u = i / 24; P.push([-T / 2 + T * u, Math.sin(u * Math.PI) * T * 0.04]); }
  return P;
}
function mtTracerPartiel(ctx, P, debut, fin) { // portion [debut, fin] (0..1) de la ligne brisée
  const lg = [0]; for (let i = 1; i < P.length; i++) lg.push(lg[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]));
  const tot = lg[lg.length - 1] || 1, a = debut * tot, b = fin * tot; if (b <= a) return;
  const pt = s => { let i = 1; while (i < P.length - 1 && lg[i] < s) i++; const u = (s - lg[i - 1]) / Math.max(1e-6, lg[i] - lg[i - 1]); return [P[i - 1][0] + (P[i][0] - P[i - 1][0]) * u, P[i - 1][1] + (P[i][1] - P[i - 1][1]) * u]; };
  ctx.beginPath(); const p0 = pt(a); ctx.moveTo(p0[0], p0[1]);
  for (let i = 1; i < P.length; i++) if (lg[i] > a && lg[i] < b) ctx.lineTo(P[i][0], P[i][1]);
  const p1 = pt(b); ctx.lineTo(p1[0], p1[1]); ctx.stroke();
}
const MT_PARTICULES = { confettis: 'Confettis', etincelles: 'Étincelles', bulles: 'Bulles', neige: 'Neige', coeurs: 'Cœurs', etoiles: 'Étoiles' };
function mtDessinerParticules(ctx, L, H, g, tl) {
  const n = 70, M = Math.min(L, H), cols = [g.couleur || '#F4B740', g.couleur2 || '#FFFFFF', '#FF4FA3', '#3DD68C', '#1F6BFF'];
  for (let i = 0; i < n; i++) {
    const r = mtAlea(i + 1), vit = 0.15 + 0.35 * mtAlea(i + 31), taille = M * (0.008 + 0.02 * mtAlea(i + 61)), ph = mtAlea(i + 91) * 6.28;
    let x = r * L, y;
    if (g.style === 'bulles') { y = H - ((tl * vit * H * 0.6 + mtAlea(i + 7) * H) % (H * 1.1)); x += Math.sin(tl * 2 + ph) * M * 0.02; }
    else if (g.style === 'etincelles') { const a = mtAlea(i + 5) * 6.28, dist = ((tl * (0.6 + vit) + mtAlea(i + 9)) % 1); x = L / 2 + Math.cos(a) * dist * M * 0.6; y = H / 2 + Math.sin(a) * dist * M * 0.6; ctx.globalAlpha = (1 - dist) * (g.opacite ?? 1); }
    else { y = ((tl * vit * H * 0.5 + mtAlea(i + 7) * H * 1.2) % (H * 1.2)) - H * 0.1; x += Math.sin(tl * 1.5 + ph) * M * 0.03; }
    ctx.save(); ctx.translate(x, y); ctx.rotate(tl * 3 * (mtAlea(i + 13) - 0.5) + ph); ctx.fillStyle = cols[i % cols.length];
    if (g.style === 'confettis') ctx.fillRect(-taille / 2, -taille / 4, taille, taille / 2);
    else if (g.style === 'neige') { ctx.fillStyle = '#FFFFFF'; ctx.globalAlpha *= 0.85; ctx.beginPath(); ctx.arc(0, 0, taille / 2, 0, 7); ctx.fill(); }
    else if (g.style === 'bulles') { ctx.strokeStyle = 'rgba(255,255,255,.8)'; ctx.lineWidth = Math.max(1, taille * 0.12); ctx.beginPath(); ctx.arc(0, 0, taille, 0, 7); ctx.stroke(); }
    else if (g.style === 'coeurs') { const s = taille * 0.9; ctx.beginPath(); ctx.moveTo(0, s * 0.3); ctx.bezierCurveTo(-s, -s * 0.4, -s * 0.4, -s, 0, -s * 0.4); ctx.bezierCurveTo(s * 0.4, -s, s, -s * 0.4, 0, s * 0.3); ctx.fill(); }
    else { const s = taille; ctx.beginPath(); for (let k = 0; k < 10; k++) { const a = k * Math.PI / 5, rr = k % 2 ? s * 0.4 : s; ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); } ctx.closePath(); ctx.fill(); }
    ctx.restore();
  }
}
/* nouveaux graphismes : tracé et particules */
MT_GRAPHISMES.trace = { nom: 'Tracé', styles: MT_TRACES };
MT_GRAPHISMES.particules = { nom: 'Particules', styles: MT_PARTICULES };
const _mtNouveauGraphismeBase = mtNouveauGraphisme;
mtNouveauGraphisme = function (genre, style, debut) {
  const g = _mtNouveauGraphismeBase(genre, style, debut);
  if (genre === 'trace') Object.assign(g, { taille: 0.45, epaisseur: 0.035, trace_debut: 0, trace_fin: 1, remplir: false });
  if (genre === 'particules') Object.assign(g, { taille: 1, fin: debut + 5 });
  return g;
};
const _mtDessinerGraphismeBase = mtDessinerGraphisme;
mtDessinerGraphisme = function (ctx, L, H, g, t, boites, direct) {
  if (!direct && mtCalqueSpecial(g)) return mtCalque(ctx, L, H, g, t, (c2, tt, b) => mtDessinerGraphisme(c2, L, H, g, tt, b, true), { boites, debut: g.debut });
  if (g.genre !== 'trace' && g.genre !== 'particules') return _mtDessinerGraphismeBase(ctx, L, H, g, t, boites);
  if (t < g.debut || t > g.fin) return;
  const tl = t - g.debut, d = g.fin - g.debut; g = mtAvecKf(g, tl, 'graphisme');
  ctx.save(); ctx.globalAlpha = g.opacite ?? 1;
  if (g.genre === 'particules') { mtDessinerParticules(ctx, L, H, g, tl); ctx.restore(); if (boites) boites.push({ type: 'graphisme', id: g.id, cx: L / 2, cy: H / 2, l: L * 0.3, h: H * 0.2 }); return; }
  const M = Math.min(L, H), T = M * (g.taille || 0.45), cx = (g.x ?? 0.5) * L, cy = (g.y ?? 0.5) * H;
  const pin = mtEaseOut(tl / Math.min(0.9, d / 2)), pout = mtEaseOut((g.fin - t) / Math.min(0.5, d / 4));
  ctx.translate(cx, cy); ctx.rotate((g.rotation || 0) * Math.PI / 180);
  ctx.strokeStyle = g.couleur; ctx.lineWidth = Math.max(2, M * (g.epaisseur || 0.035)); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  const P = mtPointsTrace(g.style, T), a = g.trace_debut ?? 0, b = g.trace_fin ?? 1;
  // dessiné à l'entrée, effacé à la sortie (début qui avance)
  mtTracerPartiel(ctx, P, a + (b - a) * (1 - pout), a + (b - a) * pin);
  ctx.restore();
  if (boites) boites.push({ type: 'graphisme', id: g.id, cx, cy, l: T, h: T * 0.7 });
};

/* ---------------------------------------------------------------- transitions 3D (par tranches : marchent partout) */
MT_TRANSITIONS.cube = 'Cube 3D'; MT_TRANSITIONS.retourne = 'Retournement'; MT_TRANSITIONS.glitch = 'Glitch'; MT_TRANSITIONS.flash = 'Flash';
const mtCvTrans = [document.createElement('canvas'), document.createElement('canvas')];
/* les fonctions de dessin des clips acceptent un contexte : on capture A et B dans deux canvas */
function mtCaptureDessin(i, L, H, dessiner) {
  const c = mtCvTrans[i]; if (c.width !== L || c.height !== H) { c.width = L; c.height = H; }
  const x = c.getContext('2d'); x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.clearRect(0, 0, L, H); dessiner(x); return c;
}
function mtFace(ctx, img, L, H, ang, face) { // face 0 : devant (z = R) ; face 1 : côté droit (x = R) ; rotation autour de l'axe vertical
  const n = 48, R = L / 2, d = L * 1.8;
  const pos = u => {
    const x = face === 0 ? -R + 2 * R * u : R, z = face === 0 ? R : R - 2 * R * u;
    const xr = x * Math.cos(ang) + z * Math.sin(ang), zr = -x * Math.sin(ang) + z * Math.cos(ang), k = d / (d + R - zr);
    return [L / 2 + xr * k, k];
  };
  for (let i = 0; i < n; i++) {
    const u0 = i / n, u1 = (i + 1) / n, [x0, k0] = pos(u0), [x1, k1] = pos(u1); if (x1 - x0 <= 0.2) continue;
    const hh = H * (k0 + k1) / 2;
    ctx.drawImage(img, u0 * img.width, 0, (u1 - u0) * img.width + 0.5, img.height, x0, H / 2 - hh / 2, x1 - x0 + 0.6, hh);
  }
}
const _mtDessinerTransitionBase = mtDessinerTransition;
mtDessinerTransition = function (ctx, L, H, type, p, dessinerA, dessinerB, courbe) {
  if (!['cube', 'retourne', 'glitch', 'flash'].includes(type)) return _mtDessinerTransitionBase(ctx, L, H, type, p, dessinerA, dessinerB, courbe);
  p = Math.max(0, Math.min(1, p)); const e = mtCourbe(courbe || 'douce', p);
  if (type === 'flash') { (e < 0.5 ? dessinerA : dessinerB)(); ctx.save(); ctx.fillStyle = '#FFFFFF'; ctx.globalAlpha = 1 - Math.abs(e - 0.5) * 2; ctx.fillRect(0, 0, L, H); ctx.restore(); return; }
  if (type === 'glitch') {
    const img = mtCaptureDessin(0, L, H, e < 0.5 ? dessinerA : dessinerB); ctx.drawImage(img, 0, 0);
    const f = 1 - Math.abs(e - 0.5) * 2; if (f <= 0.02) return;
    for (let i = 0; i < 9; i++) { const y = mtAlea(i + Math.floor(e * 20) * 13) * H, h = H * (0.02 + 0.08 * mtAlea(i + 3)), dx = (mtAlea(i + 7 + Math.floor(e * 30)) - 0.5) * L * 0.2 * f; ctx.drawImage(img, 0, y, L, h, dx, y, L, h); }
    ctx.save(); ctx.globalCompositeOperation = 'screen'; ctx.globalAlpha = 0.5 * f; ctx.drawImage(img, L * 0.012 * f, 0); ctx.restore(); return;
  }
  const A = mtCaptureDessin(0, L, H, dessinerA), B = mtCaptureDessin(1, L, H, dessinerB);
  ctx.save(); ctx.fillStyle = MT.proj.fond || '#000'; ctx.fillRect(0, 0, L, H);
  if (type === 'cube') { const ang = -e * Math.PI / 2; mtFace(ctx, A, L, H, ang, 0); mtFace(ctx, B, L, H, ang, 1); }
  else { const k = Math.cos(e * Math.PI), img = k >= 0 ? A : B, w = Math.abs(k) * L; ctx.drawImage(img, L / 2 - w / 2, H * 0.03 * (1 - Math.abs(k)), w, H * (1 - 0.06 * (1 - Math.abs(k)))); }
  ctx.restore();
};

/* ---------------------------------------------------------------- suivi de mouvement (comparaison de blocs) */
async function mtSuivrePoint(o, genre, px, py, progres) {
  // px, py : point de départ (0..1 de l'image) à la tête de lecture ; suit jusqu'à la fin de l'objet, 10 images/s
  const debut = Math.max(MT.t, o.debut || 0), fin = o.fin || mtDuree(), pas = 0.1, W = 240;
  const [l0, h0] = MT_FORMATS[MT.proj.format], Hh = Math.round(W * h0 / l0);
  const cv = document.createElement('canvas'); cv.width = W; cv.height = Hh; const cx = cv.getContext('2d', { willReadFrequently: true });
  const vids = new Map();
  const image = async t => {
    for (const { c, local } of mtClipsA(t)) if (c.type === 'video') { const v = mtVideoClip(c, vids, true); if (v.readyState < 1) await new Promise(ok => { v.addEventListener('loadeddata', ok, { once: true }); setTimeout(ok, 4000); }); await mtChercher(v, local); }
    cx.fillStyle = '#000'; cx.fillRect(0, 0, W, Hh);
    const P = mtPlacement(), act = P.filter(x => t >= x.debut && t < x.fin);
    if (act.length) mtDessinerClip(cx, W, Hh, mtAvecKf(act[0].c, t - act[0].debut, 'clip'), act[0].c.type === 'image' ? (MT.medias.get(act[0].c.media) || {}).img : vids.get(act[0].c.id), (t - act[0].debut) / Math.max(0.01, act[0].fin - act[0].debut));
    const d = cx.getImageData(0, 0, W, Hh).data, g = new Float32Array(W * Hh);
    for (let i = 0, j = 0; i < d.length; i += 4, j++) g[j] = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    return g;
  };
  const B = 10, R = 14; let x = Math.round(px * W), y = Math.round(py * Hh);
  let ref = await image(debut); const bloc = (g, X, Y) => { const b = new Float32Array((2 * B + 1) ** 2); let k = 0; for (let j = -B; j <= B; j++) for (let i = -B; i <= B; i++) b[k++] = g[Math.min(Hh - 1, Math.max(0, Y + j)) * W + Math.min(W - 1, Math.max(0, X + i))]; return b; };
  let modele = bloc(ref, x, y); const pts = [[debut, x / W, y / Hh]];
  const n = Math.floor((fin - debut) / pas);
  for (let s = 1; s <= n; s++) {
    const t = debut + s * pas, g = await image(t); let best = Infinity, bx = x, by = y;
    for (let dy = -R; dy <= R; dy += 1) for (let dx = -R; dx <= R; dx += 1) {
      const X = x + dx, Y = y + dy; if (X < B || Y < B || X >= W - B || Y >= Hh - B) continue;
      let sad = 0, k = 0; for (let j = -B; j <= B; j += 2) { for (let i = -B; i <= B; i += 2) { sad += Math.abs(g[(Y + j) * W + X + i] - modele[(j + B) * (2 * B + 1) + i + B]); k++; } if (sad > best) break; }
      if (sad < best) { best = sad; bx = X; by = Y; }
    }
    x = bx; y = by; pts.push([t, x / W, y / Hh]);
    modele = bloc(g, x, y).map((v, i) => v * 0.3 + modele[i] * 0.7); // modèle qui suit les changements de lumière
    if (progres) progres(s / n);
    if (s % 4 === 0) await new Promise(r => setTimeout(r, 0));
  }
  for (const v of vids.values()) { v.removeAttribute('src'); v.load(); }
  // clés x, y de l'objet (décalage gardé entre le point suivi et l'objet)
  const vue = mtAvecKf(o, debut - (o.debut || 0), genre), ox = (vue.x ?? 0.5) - pts[0][1], oy = (vue.y ?? 0.5) - pts[0][2];
  o.kf = o.kf || {}; o.kf.x = []; o.kf.y = [];
  for (const [t, a, b] of pts) { o.kf.x.push([+(t - (o.debut || 0)).toFixed(3), a + ox, 'lineaire']); o.kf.y.push([+(t - (o.debut || 0)).toFixed(3), b + oy, 'lineaire']); }
  return pts.length;
}
