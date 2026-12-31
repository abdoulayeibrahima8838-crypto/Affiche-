/* Montage vidéo — analyse dans le téléphone : silences, changements de plan, sujet à suivre, coupes sur la frise. */

/* ---------- retirer des passages de la frise (coupes), en gardant le reste synchronisé ---------- */
function mtCouperIntervalles(intervalles) {
  const ivs = intervalles.map(([a, b]) => [Math.max(0, +a), +b]).filter(([a, b]) => b - a > 0.04).sort((x, y) => y[0] - x[0]);
  let retire = 0;
  for (const [a, b] of ivs) { mtCouperUn(a, b); retire += b - a; }
  return retire;
}
function mtCouperUn(a, b) {
  const P = mtPlacement(), nouveaux = [];
  for (const x of P) {
    const c = x.c, oa = Math.max(a, x.debut), ob = Math.min(b, x.fin);
    if (ob - oa <= 0.001) { nouveaux.push(c); continue; }
    const v = c.vitesse || 1, la = oa - x.debut, lb = ob - x.debut, dur = x.fin - x.debut;
    if (la > 0.05) {
      const p = JSON.parse(JSON.stringify(c)); p.id = c.id;
      if (c.type === 'image' || c.type === 'fond') p.duree = la; else p.fin = c.debut + la * v;
      p.transition = { type: 'aucune', duree: 0.5 }; nouveaux.push(p);
    }
    if (dur - lb > 0.05) {
      const p = JSON.parse(JSON.stringify(c)); p.id = la > 0.05 ? mtId() : c.id;
      if (c.type === 'image' || c.type === 'fond') p.duree = dur - lb; else p.debut = c.debut + lb * v;
      if (p.kf) delete p.kf; // les clés ne suivent pas une coupe au milieu du clip
      nouveaux.push(p);
    }
  }
  MT.proj.clips = nouveaux;
  // superpositions : décalées, ou retirées si entièrement dans le passage coupé
  const d = b - a;
  const decaler = (o, cleD = 'debut', cleF = 'fin') => {
    if (o[cleD] >= b) { o[cleD] -= d; o[cleF] -= d; return true; }
    if (o[cleF] <= a) return true;
    if (o[cleD] >= a && o[cleF] <= b) return false;
    if (o[cleD] < a && o[cleF] > b) { o[cleF] -= d; return true; }
    if (o[cleD] < a) { o[cleF] = a; return true; }
    const r = o[cleF] - b; o[cleD] = a; o[cleF] = a + r; return true;
  };
  const p = MT.proj;
  p.textes = p.textes.filter(o => decaler(o)); p.elements = p.elements.filter(o => decaler(o));
  p.incrustations = (p.incrustations || []).filter(o => decaler(o)); p.graphismes = (p.graphismes || []).filter(o => decaler(o));
  p.sous_titres.segments = p.sous_titres.segments.filter(o => decaler(o));
  if (p.sous_titres.versions) for (const k in p.sous_titres.versions) p.sous_titres.versions[k] = p.sous_titres.versions[k].filter(o => decaler(o));
  p.commentaires = (p.commentaires || []).filter(o => { if (o.t >= b) o.t -= d; return !(o.t >= a && o.t < b); });
  for (const s of p.audios) {
    const dd = s.src_fin - s.src_debut, f = s.debut + dd;
    if (s.genre === 'musique') { if (s.debut >= b) s.debut -= d; continue; } // la musique continue
    if (s.debut >= b) s.debut -= d;
    else if (f > a && s.debut < a) { /* voix coupée au début du passage */ if (f <= b) s.src_fin = s.src_debut + (a - s.debut); }
  }
}
/* scinder le clip principal à un temps de la frise */
function mtScinderA(t) {
  const x = mtPlacement().find(p => t > p.debut + 0.15 && t < p.fin - 0.15); if (!x) return false;
  const c = x.c, n = JSON.parse(JSON.stringify(c)), r = t - x.debut; n.id = mtId(); delete n.kf;
  if (c.type === 'image' || c.type === 'fond') { n.duree = c.duree - r; c.duree = r; }
  else { const coupe = c.debut + r * (c.vitesse || 1); n.debut = coupe; c.fin = coupe; }
  n.transition = { ...c.transition }; c.transition = { type: 'aucune', duree: 0.5 };
  MT.proj.clips.splice(x.i + 1, 0, n); return true;
}

/* ---------- silences ---------- */
async function mtDetecterSilences(seuilDb = -38, dureeMin = 0.6, marge = 0.12) {
  const res = [];
  for (const x of mtPlacement()) {
    const c = x.c; if (c.type !== 'video' || c.muet) continue;
    const m = MT.medias.get(c.media); if (!m) continue;
    const buf = await mtDecoder(m); if (!buf) continue;
    const taux = buf.sampleRate, w = Math.floor(taux * 0.05), d0 = buf.getChannelData(0), d1 = buf.numberOfChannels > 1 ? buf.getChannelData(1) : d0;
    const v = c.vitesse || 1, i0 = Math.floor(c.debut * taux), i1 = Math.min(buf.length, Math.floor(c.fin * taux));
    let debutSil = null;
    const fermer = (finS) => {
      if (debutSil === null) return;
      // pas de marge au bord d'un clip : on coupe jusqu'au bout
      const a = debutSil <= c.debut + 0.06 ? c.debut : debutSil + marge, b = finS >= c.fin - 0.06 ? c.fin : finS - marge;
      if (b - a >= dureeMin - 2 * marge && b > a) res.push([x.debut + (a - c.debut) / v, x.debut + (b - c.debut) / v]);
      debutSil = null;
    };
    for (let i = i0; i < i1; i += w) {
      let e = 0, n = Math.min(w, i1 - i); for (let j = i; j < i + n; j++) e += (d0[j] * d0[j] + d1[j] * d1[j]) / 2;
      const db = 10 * Math.log10(e / Math.max(1, n) + 1e-12), t = i / taux;
      if (db < seuilDb) { if (debutSil === null) debutSil = t; } else fermer(t);
    }
    fermer(c.fin);
  }
  // un passage silencieux en tout début ou fin de montage est coupé sans marge
  return res.filter(([a, b]) => b - a > 0.08);
}

/* ---------- changements de plan ---------- */
async function mtDetecterPlans(seuil = 0.35, progres) {
  const coupes = [], cv = document.createElement('canvas'); cv.width = 48; cv.height = 27;
  const c2 = cv.getContext('2d', { willReadFrequently: true });
  const P = mtPlacement().filter(x => x.c.type === 'video');
  let k = 0;
  for (const x of P) {
    const c = x.c, m = MT.medias.get(c.media); if (!m) continue;
    const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.preload = 'auto'; v.src = m.url;
    await new Promise(ok => { v.onloadeddata = ok; v.onerror = ok; setTimeout(ok, 5000); });
    let prec = null, dernier = -9; const pas = 0.2;
    for (let s = c.debut; s < c.fin; s += pas) {
      await mtChercher(v, s); c2.drawImage(v, 0, 0, 48, 27);
      const d = c2.getImageData(0, 0, 48, 27).data, h = new Float32Array(48);
      for (let i = 0; i < d.length; i += 4) { h[d[i] >> 4]++; h[16 + (d[i + 1] >> 4)]++; h[32 + (d[i + 2] >> 4)]++; }
      for (let i = 0; i < 48; i++) h[i] /= 48 * 27;
      if (prec) {
        let diff = 0; for (let i = 0; i < 48; i++) diff += Math.abs(h[i] - prec[i]); diff /= 6;
        const t = x.debut + (s - c.debut) / (c.vitesse || 1);
        if (diff > seuil && t - dernier > 0.6 && t - x.debut > 0.3 && x.fin - t > 0.3) { coupes.push(+t.toFixed(2)); dernier = t; }
      }
      prec = h; k++;
      if (progres && k % 10 === 0) progres(`Analyse… ${Math.round((s - c.debut) / Math.max(0.1, c.fin - c.debut) * 100)} %`);
    }
    v.removeAttribute('src'); v.load();
  }
  return coupes;
}

/* ---------- sujet à suivre (visage, sinon zone la plus marquante) ---------- */
async function mtTrouverSujet(src, prec) {
  const sw = src.videoWidth || src.width, sh = src.videoHeight || src.height;
  if ('FaceDetector' in window) {
    try {
      const fd = new FaceDetector({ fastMode: true, maxDetectedFaces: 3 });
      const bmp = await createImageBitmap(src);
      const faces = await fd.detect(bmp); bmp.close && bmp.close();
      if (faces.length) {
        const f = faces.sort((a, b) => b.boundingBox.width * b.boundingBox.height - a.boundingBox.width * a.boundingBox.height)[0].boundingBox;
        return { x: (f.x + f.width / 2) / sw, y: (f.y + f.height / 2) / sh, methode: 'visage' };
      }
    } catch (e) { /* API absente ou refusée : repli */ }
  }
  // repli : contraste de couleur + mouvement, centre de masse pondéré
  const W = 96, H = Math.max(2, Math.round(96 * sh / sw)), cv = document.createElement('canvas'); cv.width = W; cv.height = H;
  const c = cv.getContext('2d', { willReadFrequently: true }); c.drawImage(src, 0, 0, W, H);
  const d = c.getImageData(0, 0, W, H).data; let mr = 0, mg = 0, mb = 0; const n = W * H;
  for (let i = 0; i < d.length; i += 4) { mr += d[i]; mg += d[i + 1]; mb += d[i + 2]; } mr /= n; mg /= n; mb /= n;
  let sx = 0, sy = 0, sp = 0; const gris = new Float32Array(n);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const i = (y * W + x) * 4, r = d[i], g = d[i + 1], b = d[i + 2]; gris[y * W + x] = (r + g + b) / 3;
    let p = Math.hypot(r - mr, g - mg, b - mb);
    // peau : léger bonus (personnes)
    if (r > 60 && r > g && g > b && r - b > 15 && r - b < 140) p *= 1.6;
    if (prec && prec.length === n) p += 2.5 * Math.abs(gris[y * W + x] - prec[y * W + x]);
    p = p * p; sx += p * x; sy += p * y; sp += p;
  }
  return { x: sp ? sx / sp / W : 0.5, y: sp ? sy / sp / H : 0.5, methode: 'contraste', gris };
}
async function mtRecadrerSujet(c, n = 6) {
  const m = MT.medias.get(c.media); if (!m || (m.type !== 'video' && m.type !== 'image')) return null;
  const [L, H] = MT_FORMATS[MT.proj.format];
  const sw = m.l, sh = m.h, couvre = Math.max(L / sw, H / sh), z = c.zoom || 1, w = sw * couvre * z, h = sh * couvre * z;
  const maxX = Math.max(0, (w - L) / 2 / L), maxY = Math.max(0, (h - H) / 2 / H);
  const x = mtPlacement().find(p => p.c.id === c.id); if (!x) return null;
  const dur = x.fin - x.debut, points = []; let methode = 'contraste', prec = null;
  let src = m.img;
  let v = null;
  if (m.type === 'video') { v = document.createElement('video'); v.muted = true; v.playsInline = true; v.preload = 'auto'; v.src = m.url; await new Promise(ok => { v.onloadeddata = ok; v.onerror = ok; setTimeout(ok, 5000); }); src = v; }
  for (let i = 0; i < n; i++) {
    const tl = dur * (i + 0.5) / n;
    if (v) await mtChercher(v, c.debut + tl * (c.vitesse || 1));
    const s = await mtTrouverSujet(src, prec); prec = s.gris; if (s.methode === 'visage') methode = 'visage';
    points.push([tl, s.x, s.y]);
  }
  if (v) { v.removeAttribute('src'); v.load(); }
  // lissage léger
  const lisse = points.map((p, i) => { const a = points[Math.max(0, i - 1)], b = points[Math.min(points.length - 1, i + 1)]; return [p[0], (a[1] + 2 * p[1] + b[1]) / 4, (a[2] + 2 * p[2] + b[2]) / 4]; });
  c.cadrage = 'remplir'; c.kf = c.kf || {};
  c.kf.dx = lisse.map(([tl, sx]) => [+tl.toFixed(3), +Math.max(-maxX, Math.min(maxX, -(sx - 0.5) * w / L)).toFixed(4), 'douce']);
  c.kf.dy = lisse.map(([tl, , sy]) => [+tl.toFixed(3), +Math.max(-maxY, Math.min(maxY, -(sy - 0.5) * h / H)).toFixed(4), 'douce']);
  return { methode, points: lisse.length };
}
