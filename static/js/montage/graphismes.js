/* Montage vidéo — incrustations (image dans l'image, fond vert), fonds animés et motion design.
   Tout est dessiné sur le canvas : aucune ressource externe, libre d'usage. */

/* ------------------------------------------------------------ fonds animés (clips « fond ») */
const MT_FONDS = { degrade: 'Dégradé', particules: 'Particules', formes: 'Formes', vagues: 'Vagues', rayons: 'Rayons', grille: 'Grille' };
function mtDessinerFond(ctx, L, H, c, t) {
  const a = c.couleur || '#1F3C88', b = c.couleur2 || '#F4B740', g = c.genre || 'degrade';
  ctx.save();
  if (g === 'degrade') {
    const ang = t * 0.4, cx = L / 2 + Math.cos(ang) * L * 0.4, cy = H / 2 + Math.sin(ang) * H * 0.4;
    const gr = ctx.createRadialGradient(cx, cy, 0, L / 2, H / 2, Math.max(L, H) * 0.9);
    gr.addColorStop(0, b); gr.addColorStop(1, a); ctx.fillStyle = gr; ctx.fillRect(0, 0, L, H);
  } else {
    ctx.fillStyle = a; ctx.fillRect(0, 0, L, H);
    const lg = ctx.createLinearGradient(0, 0, 0, H); lg.addColorStop(0, 'rgba(255,255,255,.08)'); lg.addColorStop(1, 'rgba(0,0,0,.25)'); ctx.fillStyle = lg; ctx.fillRect(0, 0, L, H);
    if (g === 'particules') {
      ctx.fillStyle = b;
      for (let i = 0; i < 60; i++) {
        const r = mtAlea(i), x = (r * L + t * 20 * (0.5 + mtAlea(i + 99))) % L, y = (mtAlea(i + 7) * H - t * 35 * (0.4 + mtAlea(i + 3)) % H + H) % H;
        ctx.globalAlpha = 0.25 + 0.6 * mtAlea(i + 5); ctx.beginPath(); ctx.arc(x, y, Math.min(L, H) * (0.004 + 0.01 * mtAlea(i + 11)), 0, 7); ctx.fill();
      }
    } else if (g === 'formes') {
      for (let i = 0; i < 9; i++) {
        const x = mtAlea(i) * L, y = mtAlea(i + 20) * H, s = Math.min(L, H) * (0.08 + 0.18 * mtAlea(i + 40));
        ctx.save(); ctx.translate(x + Math.sin(t * 0.7 + i) * 30, y + Math.cos(t * 0.6 + i) * 30); ctx.rotate(t * 0.3 * (i % 2 ? 1 : -1) + i);
        ctx.globalAlpha = 0.18; ctx.fillStyle = b; if (i % 3 === 0) { ctx.beginPath(); ctx.arc(0, 0, s / 2, 0, 7); ctx.fill(); } else if (i % 3 === 1) ctx.fillRect(-s / 2, -s / 2, s, s); else { ctx.beginPath(); ctx.moveTo(0, -s / 2); ctx.lineTo(s / 2, s / 2); ctx.lineTo(-s / 2, s / 2); ctx.fill(); }
        ctx.restore();
      }
    } else if (g === 'vagues') {
      for (let k = 0; k < 4; k++) {
        ctx.beginPath(); ctx.moveTo(0, H);
        for (let x = 0; x <= L; x += L / 40) ctx.lineTo(x, H * (0.55 + k * 0.1) + Math.sin(x / L * 6 + t * (1 + k * 0.3) + k) * H * 0.04);
        ctx.lineTo(L, H); ctx.closePath(); ctx.globalAlpha = 0.18 + k * 0.08; ctx.fillStyle = b; ctx.fill();
      }
    } else if (g === 'rayons') {
      ctx.translate(L / 2, H / 2); ctx.rotate(t * 0.15); ctx.fillStyle = b; ctx.globalAlpha = 0.16;
      const R = Math.hypot(L, H);
      for (let i = 0; i < 16; i++) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, R, i * Math.PI / 8, i * Math.PI / 8 + Math.PI / 16); ctx.closePath(); ctx.fill(); }
    } else if (g === 'grille') {
      ctx.strokeStyle = b; ctx.globalAlpha = 0.22; ctx.lineWidth = Math.max(1, L / 540);
      const pas = Math.min(L, H) / 9, dec = (t * pas * 0.5) % pas;
      for (let x = -pas + dec; x < L + pas; x += pas) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
      for (let y = -pas + dec; y < H + pas; y += pas) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(L, y); ctx.stroke(); }
    }
  }
  ctx.restore();
}
function mtAlea(i) { const x = Math.sin(i * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x); }

/* ------------------------------------------------------------ fond vert (incrustation chroma) */
const mtChromaCv = document.createElement('canvas');
function mtCouleurRgb(h) { h = String(h || '#00FF00').replace('#', ''); return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]; }
/* renvoie un canvas où la couleur choisie est devenue transparente (traitement à 640 px au plus) */
function mtChroma(src, couleur, tolerance, adoucir) {
  const sw = src.videoWidth || src.width, sh = src.videoHeight || src.height; if (!sw || !sh) return src;
  const k = Math.min(1, 640 / Math.max(sw, sh)), w = Math.max(2, Math.round(sw * k)), h = Math.max(2, Math.round(sh * k));
  const cv = mtChromaCv; if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  const c = cv.getContext('2d', { willReadFrequently: true }); c.clearRect(0, 0, w, h); c.drawImage(src, 0, 0, w, h);
  const im = c.getImageData(0, 0, w, h), d = im.data;
  const [kr, kg, kb] = mtCouleurRgb(couleur);
  // distance en chrominance (YCbCr) : robuste aux variations de lumière
  const cb0 = -0.1687 * kr - 0.3313 * kg + 0.5 * kb, cr0 = 0.5 * kr - 0.4187 * kg - 0.0813 * kb;
  const t1 = 10 + (tolerance ?? 0.4) * 90, t2 = t1 + 10 + (adoucir ?? 0.5) * 40;
  for (let i = 0; i < d.length; i += 4) {
    const r = d[i], g = d[i + 1], b = d[i + 2];
    const cb = -0.1687 * r - 0.3313 * g + 0.5 * b, cr = 0.5 * r - 0.4187 * g - 0.0813 * b;
    const dist = Math.hypot(cb - cb0, cr - cr0);
    if (dist < t1) d[i + 3] = 0;
    else if (dist < t2) {
      const a = (dist - t1) / (t2 - t1); d[i + 3] = Math.round(d[i + 3] * a);
      if (kg > kr && kg > kb) d[i + 1] = Math.min(g, (r + b) / 2 + 20); // retire le reflet vert
    }
  }
  c.putImageData(im, 0, 0);
  return cv;
}

/* ------------------------------------------------------------ incrustation (image dans l'image) */
function mtDessinerIncrustation(ctx, L, H, x, t, src, boites, direct) {
  if (t < x.debut || t > x.fin) return;
  if (!direct && typeof mtCalqueSpecial === 'function' && mtCalqueSpecial(x)) return mtCalque(ctx, L, H, x, t, (c2, tt, b) => mtDessinerIncrustation(c2, L, H, x, tt, src, b, true), { boites, debut: x.debut });
  x = mtAvecKf(x, t - x.debut, 'incrustation');
  if (x.detourage && typeof mtAppliquerDetourage === 'function' && src) src = mtAppliquerDetourage(x, src, (t - x.debut) / Math.max(0.01, x.fin - x.debut));
  if (!src) return;
  let s = src; const sw0 = s.videoWidth || s.width, sh0 = s.videoHeight || s.height; if (!sw0 || !sh0) return;
  if (x.chroma && x.chroma.actif) s = mtChroma(src, x.chroma.couleur, x.chroma.tolerance, x.chroma.adoucir);
  const w = (x.taille || 0.4) * L, h = w * sh0 / sw0, cx = (x.x ?? 0.7) * L, cy = (x.y ?? 0.3) * H;
  const ti = t - x.debut, to = x.fin - t, entree = Math.min(1, ti / 0.25, to / 0.25);
  ctx.save(); ctx.globalAlpha = Math.max(0, Math.min(1, entree)) * (x.opacite ?? 1);
  ctx.translate(cx, cy); ctx.rotate((x.rotation || 0) * Math.PI / 180);
  const r = (x.arrondi || 0) * Math.min(w, h) / 2;
  if (x.ombre && !(x.chroma && x.chroma.actif)) { ctx.shadowColor = 'rgba(0,0,0,.5)'; ctx.shadowBlur = w * 0.06; ctx.shadowOffsetY = w * 0.02; ctx.fillStyle = '#000'; mtRond(ctx, -w / 2, -h / 2, w, h, r); ctx.fill(); ctx.shadowColor = 'transparent'; }
  if (r > 0 || x.cercle) { ctx.save(); if (x.cercle) { ctx.beginPath(); ctx.ellipse(0, 0, Math.min(w, h) / 2, Math.min(w, h) / 2, 0, 0, 7); } else mtRond(ctx, -w / 2, -h / 2, w, h, r); ctx.clip(); }
  if (x.cercle) { const m = Math.min(w, h); const q = Math.max(m / w, m / h); ctx.drawImage(s, -w * q / 2, -h * q / 2, w * q, h * q); } else ctx.drawImage(s, -w / 2, -h / 2, w, h);
  if (r > 0 || x.cercle) ctx.restore();
  if (x.bord) { ctx.lineWidth = Math.max(2, w * 0.015); ctx.strokeStyle = x.bordCouleur || '#FFFFFF'; if (x.cercle) { ctx.beginPath(); ctx.ellipse(0, 0, Math.min(w, h) / 2, Math.min(w, h) / 2, 0, 0, 7); } else mtRond(ctx, -w / 2, -h / 2, w, h, r); ctx.stroke(); }
  ctx.restore();
  if (boites) boites.push({ type: 'incrustation', id: x.id, cx, cy, l: x.cercle ? Math.min(w, h) : w, h: x.cercle ? Math.min(w, h) : h });
}

/* ------------------------------------------------------------ motion design */
const MT_GRAPHISMES = {
  bandeau: { nom: 'Bandeau', styles: { net: 'Net', barre: 'Barre', pastille: 'Pastille', info: 'Info' } },
  titre: { nom: 'Titre animé', styles: { impact: 'Impact', elegant: 'Élégant', cadre: 'Cadre', revele: 'Révélé', lettres: 'Lettre à lettre', generique: 'Générique' } },
  fleche: { nom: 'Flèche', styles: { droite: 'Droite', courbe: 'Courbe' } },
  forme: { nom: 'Forme', styles: { cercle: 'Cercle', rectangle: 'Rectangle', souligne: 'Soulignement' } },
  compteur: { nom: 'Compteur', styles: { simple: 'Simple', rond: 'Rond' } },
  barres: { nom: 'Graphique', styles: { barres: 'Barres' } },
};
function mtNouveauGraphisme(genre, style, debut) {
  const kit = (typeof mtKit === 'function' && mtKit()) || {};
  const p = kit.principale || '#F4B740', a = kit.accent || '#1F3C88';
  const g = { id: mtId(), genre, style, debut, fin: debut + 4, x: 0.5, y: 0.5, taille: 0.8, rotation: 0, opacite: 1, couleur: p, couleur2: a, police: kit.police || 'Montserrat' };
  if (genre === 'bandeau') Object.assign(g, { titre: 'Prénom Nom', sous: 'Fonction', x: 0.06, y: 0.78, taille: 0.6 });
  if (genre === 'titre') Object.assign(g, { titre: 'Votre titre', sous: 'Sous-titre', y: 0.45, fin: debut + 3.5 });
  if (genre === 'fleche') Object.assign(g, { x: 0.5, y: 0.5, taille: 0.35, rotation: 0 });
  if (genre === 'forme') Object.assign(g, { x: 0.5, y: 0.5, taille: 0.4 });
  if (genre === 'compteur') Object.assign(g, { valeur: 1000, prefixe: '', suffixe: ' clients', y: 0.45, taille: 0.6 });
  if (genre === 'barres') Object.assign(g, { titre: 'Résultats', donnees: [['A', 40], ['B', 65], ['C', 90]], y: 0.5, taille: 0.8 });
  return g;
}
function mtEaseOut(p) { p = Math.max(0, Math.min(1, p)); return 1 - Math.pow(1 - p, 3); }
function mtDessinerGraphisme(ctx, L, H, g, t, boites) {
  if (t < g.debut || t > g.fin) return;
  const tl = t - g.debut, d = g.fin - g.debut; g = mtAvecKf(g, tl, 'graphisme');
  const pin = mtEaseOut(tl / Math.min(0.7, d / 3)), pout = mtEaseOut((g.fin - t) / Math.min(0.5, d / 4));
  const vis = Math.min(pin, pout), M = Math.min(L, H), S = (g.taille || 0.6);
  const police = (px, gras = 800) => `${gras} ${px}px "mt-${g.police || 'Montserrat'}", sans-serif`;
  ctx.save(); ctx.globalAlpha = (g.opacite ?? 1);
  let boite = null;
  if (g.genre === 'bandeau') {
    const px = M * 0.05 * S / 0.6, x0 = g.x * L, y0 = g.y * H;
    ctx.font = police(px); const w1 = ctx.measureText(g.titre || '').width; ctx.font = police(px * 0.62, 500); const w2 = ctx.measureText(g.sous || '').width;
    const W = Math.max(w1, w2) + px * 1.4, Hh = px * 2.5, larg = W * vis;
    ctx.save(); ctx.beginPath(); ctx.rect(x0, y0 - Hh, larg + px * 0.6, Hh * 1.3); ctx.clip();
    if (g.style === 'barre') { ctx.fillStyle = g.couleur; ctx.fillRect(x0, y0 - Hh, px * 0.35, Hh); ctx.fillStyle = 'rgba(0,0,0,.7)'; ctx.fillRect(x0 + px * 0.35, y0 - Hh, W, Hh); }
    else if (g.style === 'pastille') { ctx.fillStyle = g.couleur; mtRond(ctx, x0, y0 - Hh, W, Hh, Hh / 2); ctx.fill(); }
    else if (g.style === 'info') { ctx.fillStyle = g.couleur2; ctx.fillRect(x0, y0 - Hh, W, Hh * 0.62); ctx.fillStyle = g.couleur; ctx.fillRect(x0, y0 - Hh * 0.38, W * 0.75, Hh * 0.38); }
    else { ctx.fillStyle = g.couleur; ctx.fillRect(x0, y0 - Hh, W, Hh * 0.6); ctx.fillStyle = '#FFFFFF'; ctx.fillRect(x0, y0 - Hh * 0.4, W * 0.82, Hh * 0.4); }
    const clair = g.style === 'pastille' || g.style === 'net' ? '#111111' : '#FFFFFF';
    ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
    ctx.font = police(px); ctx.fillStyle = g.style === 'net' ? '#111111' : (g.style === 'pastille' ? '#111111' : '#FFFFFF');
    const tx = x0 + px * (g.style === 'pastille' ? 0.9 : 0.7);
    ctx.fillText(g.titre || '', tx, y0 - Hh * (g.style === 'pastille' ? 0.62 : 0.7));
    ctx.font = police(px * 0.62, 500); ctx.fillStyle = g.style === 'net' ? '#111111' : (g.style === 'info' ? '#111111' : clair === '#111111' ? '#333333' : 'rgba(255,255,255,.85)');
    ctx.fillText(g.sous || '', tx, y0 - Hh * (g.style === 'pastille' ? 0.3 : 0.2));
    ctx.restore(); boite = { cx: x0 + W / 2, cy: y0 - Hh / 2, l: W, h: Hh };
  } else if (g.genre === 'titre') {
    const px = M * 0.11 * S / 0.8, cx = g.x * L, cy = g.y * H;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const titre = String(g.titre || ''), sous = String(g.sous || '');
    ctx.font = police(px, 900); const w = Math.min(L * 0.9, ctx.measureText(titre).width);
    if (g.style === 'impact') { const k = 0.6 + 0.4 * pin; ctx.translate(cx, cy); ctx.scale(k, k); ctx.globalAlpha *= vis; ctx.fillStyle = g.couleur; ctx.fillRect(-w / 2 - px * 0.4, -px * 0.75, w + px * 0.8, px * 1.5); ctx.fillStyle = '#111111'; ctx.fillText(titre, 0, 0, L * 0.9); ctx.font = police(px * 0.38, 600); ctx.fillStyle = '#FFFFFF'; ctx.fillText(sous, 0, px * 1.25, L * 0.9); }
    else if (g.style === 'elegant') { ctx.globalAlpha *= vis; ctx.font = police(px * 0.85, 400); ctx.fillStyle = '#FFFFFF'; ctx.fillText(titre, cx, cy - (1 - pin) * px * 0.4, L * 0.9); ctx.strokeStyle = g.couleur; ctx.lineWidth = Math.max(2, px * 0.05); const lw = w * 0.5 * pin; ctx.beginPath(); ctx.moveTo(cx - lw / 2, cy + px * 0.6); ctx.lineTo(cx + lw / 2, cy + px * 0.6); ctx.stroke(); ctx.font = police(px * 0.34, 500); ctx.fillStyle = g.couleur; ctx.fillText(sous.toUpperCase(), cx, cy + px * 1.05, L * 0.9); }
    else if (g.style === 'cadre') { ctx.globalAlpha *= vis; ctx.strokeStyle = g.couleur; ctx.lineWidth = Math.max(3, px * 0.08); const W = (w + px) * pin, Hh = px * 2.1; ctx.strokeRect(cx - W / 2, cy - Hh / 2, W, Hh); ctx.fillStyle = '#FFFFFF'; ctx.fillText(titre, cx, cy - px * 0.15, L * 0.88); ctx.font = police(px * 0.32, 600); ctx.fillStyle = g.couleur; ctx.fillText(sous, cx, cy + px * 0.6, L * 0.88); }
    else if (g.style === 'revele') { ctx.save(); ctx.beginPath(); ctx.rect(cx - w / 2 - px, cy - px, (w + 2 * px) * pin, px * 2); ctx.clip(); ctx.globalAlpha *= pout; ctx.fillStyle = '#FFFFFF'; ctx.fillText(titre, cx, cy, L * 0.9); ctx.restore(); ctx.globalAlpha *= vis; ctx.fillStyle = g.couleur; ctx.fillRect(cx - w / 2, cy + px * 0.62, w * pin, px * 0.12); ctx.font = police(px * 0.34, 600); ctx.fillStyle = '#FFFFFF'; ctx.fillText(sous, cx, cy + px * 1.15, L * 0.9); }
    else if (g.style === 'lettres') { ctx.globalAlpha *= pout; const n = Math.floor(titre.length * Math.min(1, tl / Math.max(0.3, Math.min(d * 0.6, titre.length * 0.07)))); ctx.fillStyle = '#FFFFFF'; ctx.lineWidth = px * 0.12; ctx.strokeStyle = '#000'; ctx.lineJoin = 'round'; ctx.strokeText(titre.slice(0, n), cx, cy, L * 0.9); ctx.fillText(titre.slice(0, n), cx, cy, L * 0.9); ctx.font = police(px * 0.34, 600); ctx.fillStyle = g.couleur; ctx.globalAlpha *= mtEaseOut((tl - 0.6) / 0.4); ctx.fillText(sous, cx, cy + px * 0.9, L * 0.9); }
    else { // générique : plein écran
      ctx.globalAlpha *= vis; ctx.fillStyle = g.couleur2; ctx.fillRect(0, 0, L, H);
      ctx.fillStyle = g.couleur; ctx.beginPath(); ctx.arc(L / 2, H / 2, Math.hypot(L, H) * 0.55 * (1 - pin * 0.35), 0, 7); ctx.globalAlpha *= 0.25; ctx.fill(); ctx.globalAlpha = (g.opacite ?? 1) * vis;
      if (g.logo) { const m = MT.medias.get(g.logo); if (m && m.img) { const lw = M * 0.28, lh = lw * m.img.height / m.img.width; ctx.drawImage(m.img, cx - lw / 2, cy - lh - px * 0.6, lw, lh); } }
      ctx.fillStyle = '#FFFFFF'; ctx.fillText(titre, cx, cy, L * 0.9); ctx.font = police(px * 0.36, 600); ctx.fillStyle = g.couleur; ctx.fillText(sous, cx, cy + px * 0.95, L * 0.9);
    }
    boite = { cx, cy: cy + px * 0.3, l: Math.max(w, px * 3) + px, h: px * 2.4 };
  } else if (g.genre === 'fleche' || g.genre === 'forme') {
    const cx = g.x * L, cy = g.y * H, T = M * S;
    ctx.translate(cx, cy); ctx.rotate((g.rotation || 0) * Math.PI / 180); ctx.strokeStyle = g.couleur; ctx.fillStyle = g.couleur;
    ctx.lineWidth = Math.max(3, T * 0.05); ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.globalAlpha *= pout;
    if (g.genre === 'fleche') {
      const p = pin; ctx.beginPath();
      if (g.style === 'courbe') { const n = 30; for (let i = 0; i <= n * p; i++) { const u = i / n, x = -T / 2 + T * u, y = -Math.sin(u * Math.PI) * T * 0.3; i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); } ctx.stroke(); if (p > 0.95) { ctx.beginPath(); ctx.moveTo(T / 2, 0); ctx.lineTo(T / 2 - T * 0.14, -T * 0.12); ctx.lineTo(T / 2 - T * 0.02, -T * 0.16); ctx.closePath(); ctx.fill(); } }
      else { ctx.moveTo(-T / 2, 0); ctx.lineTo(-T / 2 + T * p, 0); ctx.stroke(); if (p > 0.9) { ctx.beginPath(); ctx.moveTo(T / 2 + T * 0.02, 0); ctx.lineTo(T / 2 - T * 0.15, -T * 0.12); ctx.lineTo(T / 2 - T * 0.15, T * 0.12); ctx.closePath(); ctx.fill(); } }
    } else if (g.style === 'cercle') { ctx.beginPath(); ctx.ellipse(0, 0, T / 2, T / 2.6, 0, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * pin); ctx.stroke(); }
    else if (g.style === 'souligne') { ctx.beginPath(); ctx.moveTo(-T / 2, 0); ctx.quadraticCurveTo(0, T * 0.06, -T / 2 + T * pin, -T * 0.02); ctx.stroke(); }
    else { const w = T, h = T * 0.6; let reste = 2 * (w + h) * pin, px0 = -w / 2, py0 = -h / 2; ctx.beginPath(); ctx.moveTo(px0, py0);
      for (const [dx, dy, l] of [[1, 0, w], [0, 1, h], [-1, 0, w], [0, -1, h]]) { const k = Math.min(reste, l); px0 += dx * k; py0 += dy * k; ctx.lineTo(px0, py0); reste -= k; if (reste <= 0) break; }
      ctx.stroke(); }
    boite = { cx, cy, l: T, h: g.genre === 'forme' && g.style === 'souligne' ? T * 0.2 : T * 0.7 };
  } else if (g.genre === 'compteur') {
    const px = M * 0.13 * S / 0.6, cx = g.x * L, cy = g.y * H, p = mtEaseOut(tl / Math.max(0.5, Math.min(2.2, d * 0.6)));
    const v = Math.round((+g.valeur || 0) * p), txt = (g.prefixe || '') + v.toLocaleString('fr-FR') + (g.suffixe || '');
    ctx.globalAlpha *= pout; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if (g.style === 'rond') { ctx.strokeStyle = 'rgba(255,255,255,.2)'; ctx.lineWidth = px * 0.12; ctx.beginPath(); ctx.arc(cx, cy, px * 1.6, 0, 7); ctx.stroke(); ctx.strokeStyle = g.couleur; ctx.beginPath(); ctx.arc(cx, cy, px * 1.6, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * p); ctx.stroke(); }
    ctx.font = police(px, 900); ctx.fillStyle = '#FFFFFF'; ctx.lineWidth = px * 0.1; ctx.strokeStyle = 'rgba(0,0,0,.6)'; ctx.lineJoin = 'round';
    const num = (g.prefixe || '') + v.toLocaleString('fr-FR'); ctx.strokeText(num, cx, cy, L * 0.9); ctx.fillText(num, cx, cy, L * 0.9);
    ctx.font = police(px * 0.36, 700); ctx.fillStyle = g.couleur; ctx.fillText((g.suffixe || '').trim(), cx, cy + px * 0.85, L * 0.9);
    boite = { cx, cy, l: Math.min(L * 0.9, ctx.measureText(txt).width + px * 2), h: px * 2.2 };
  } else if (g.genre === 'barres') {
    const W = L * 0.8 * S / 0.8, Hh = H * 0.32 * S / 0.8, cx = g.x * L, cy = g.y * H, don = (g.donnees || []).slice(0, 6), max = Math.max(1, ...don.map(x => +x[1] || 0));
    const px = M * 0.035; ctx.globalAlpha *= pout; ctx.font = police(px * 1.3, 800); ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'center'; ctx.fillText(g.titre || '', cx, cy - Hh / 2 - px * 1.2, L * 0.9);
    const bw = W / Math.max(1, don.length), base = cy + Hh / 2;
    ctx.strokeStyle = 'rgba(255,255,255,.4)'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(cx - W / 2, base); ctx.lineTo(cx + W / 2, base); ctx.stroke();
    don.forEach(([nom, v], i) => {
      const p = mtEaseOut((tl - i * 0.15) / 0.8), h = Hh * (+v || 0) / max * p, x = cx - W / 2 + bw * i + bw * 0.18;
      ctx.fillStyle = i % 2 ? g.couleur2 : g.couleur; ctx.fillRect(x, base - h, bw * 0.64, h);
      ctx.fillStyle = '#FFFFFF'; ctx.font = police(px, 700); ctx.fillText(String(Math.round((+v || 0) * p)), x + bw * 0.32, base - h - px * 0.7);
      ctx.font = police(px * 0.9, 500); ctx.fillText(String(nom), x + bw * 0.32, base + px * 1.1, bw);
    });
    boite = { cx, cy, l: W, h: Hh + px * 4 };
  }
  ctx.restore();
  if (boites && boite) boites.push({ type: 'graphisme', id: g.id, ...boite });
}
