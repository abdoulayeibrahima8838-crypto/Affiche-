/* Montage vidéo — images clés (keyframes) : position, échelle, rotation, opacité.
   o.kf = { prop: [[tLocal, valeur, courbe], …] } ; tLocal = secondes depuis le début de l'objet sur la frise. */
const MT_KF_PROPS = {
  clip: ['dx', 'dy', 'zoom', 'angle', 'opacite'],
  texte: ['x', 'y', 'taille', 'rotation', 'opacite'],
  element: ['x', 'y', 'taille', 'rotation', 'opacite'],
  incrustation: ['x', 'y', 'taille', 'rotation', 'opacite'],
  graphisme: ['x', 'y', 'taille', 'rotation', 'opacite'],
};
const MT_KF_DEFAUT = { dx: 0, dy: 0, zoom: 1, angle: 0, opacite: 1, x: 0.5, y: 0.5, taille: 0.3, rotation: 0 };
const MT_COURBES = { douce: 'Douce', lineaire: 'Linéaire', rapide: 'Rapide', rebond: 'Rebond' };
function mtCourbe(nom, p) {
  p = Math.max(0, Math.min(1, p));
  if (nom === 'lineaire') return p;
  if (nom === 'rapide') return 1 - Math.pow(1 - p, 3);
  if (nom === 'rebond') { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2); }
  return p * p * (3 - 2 * p); // douce
}
function mtAKf(o) { return o && o.kf && Object.values(o.kf).some(l => l && l.length); }
function mtValKf(o, p, tl) {
  const l = o.kf && o.kf[p];
  const base = o[p] ?? MT_KF_DEFAUT[p];
  if (!l || !l.length) return base;
  if (tl <= l[0][0]) return l[0][1];
  const z = l[l.length - 1]; if (tl >= z[0]) return z[1];
  for (let i = 0; i < l.length - 1; i++) {
    const a = l[i], b = l[i + 1];
    if (tl >= a[0] && tl <= b[0]) { const e = mtCourbe(b[2] || 'douce', (tl - a[0]) / Math.max(1e-6, b[0] - a[0])); return a[1] + (b[1] - a[1]) * e; }
  }
  return base;
}
/* copie de l'objet avec les valeurs animées à l'instant local tl */
function mtAvecKf(o, tl, genre) {
  if (!mtAKf(o)) return o;
  const r = { ...o };
  for (const p of MT_KF_PROPS[genre] || []) if (o.kf[p] && o.kf[p].length) r[p] = mtValKf(o, p, tl);
  return r;
}
/* début de l'objet sur la frise (pour le temps local) */
function mtDebutObjet(type, o) {
  if (type === 'clip') { const x = mtPlacement().find(p => p.c.id === o.id); return x ? x.debut : 0; }
  return o.debut || 0;
}
/* pose (ou met à jour) une clé à la tête de lecture avec les valeurs actuelles affichées */
function mtPoserCle(type, o, valeurs) {
  const genre = type; const props = MT_KF_PROPS[genre]; if (!props) return;
  const tl = +(MT.t - mtDebutObjet(type, o)).toFixed(3);
  o.kf = o.kf || {};
  const vue = valeurs || mtAvecKf(o, tl, genre);
  for (const p of props) {
    const v = vue[p] ?? MT_KF_DEFAUT[p];
    const l = o.kf[p] = o.kf[p] || [];
    const i = l.findIndex(k => Math.abs(k[0] - tl) < 0.04);
    if (i >= 0) l[i][1] = v; else { l.push([tl, v, 'douce']); l.sort((a, b) => a[0] - b[0]); }
  }
}
function mtCleIci(type, o) {
  if (!mtAKf(o)) return false;
  const tl = MT.t - mtDebutObjet(type, o);
  return Object.values(o.kf).some(l => l.some(k => Math.abs(k[0] - tl) < 0.04));
}
function mtRetirerCle(type, o) {
  if (!o.kf) return;
  const tl = MT.t - mtDebutObjet(type, o);
  for (const p in o.kf) o.kf[p] = o.kf[p].filter(k => Math.abs(k[0] - tl) >= 0.04);
  if (!mtAKf(o)) delete o.kf;
}
function mtTempsCles(o) { // temps locaux distincts
  if (!mtAKf(o)) return [];
  const s = new Set(); for (const l of Object.values(o.kf)) for (const k of l) s.add(+k[0].toFixed(2));
  return [...s].sort((a, b) => a - b);
}
function mtCourbeCles(o, courbe) { if (o.kf) for (const l of Object.values(o.kf)) for (const k of l) k[2] = courbe; }
