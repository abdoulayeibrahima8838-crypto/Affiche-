/* Ambiance : calcul, dans le téléphone, de la place des éléments créatifs.
 * Les éléments évitent les textes (et les personnes quand ils passent devant),
 * et la disposition est fixée par une « graine » : l'aperçu et l'affiche finale sont identiques. */
(function () {
  const AMBIANCES = {
    naturel: { nom: 'Naturel', lumiere: 0, ombre: 0, sombre: 0, halo: 0, elements: 'aucun', teinte: 'chaude', desc: 'Sobre, tel quel' },
    lumineux: { nom: 'Lumineux', lumiere: 2, ombre: 1, sombre: 0, halo: 1, elements: 'etincelles', teinte: 'chaude', desc: 'Chaleureux, lumière dorée' },
    contraste: { nom: 'Contrasté', lumiere: 1, ombre: 2, sombre: 2, halo: 0, elements: 'aucun', teinte: 'froide', desc: 'Fort, bords sombres' },
    festif: { nom: 'Festif', lumiere: 1, ombre: 1, sombre: 0, halo: 1, elements: 'confettis', teinte: 'accent', desc: 'Fête, promo, confettis' },
    premium: { nom: 'Premium', lumiere: 1, ombre: 1, sombre: 1, halo: 1, elements: 'bokeh', teinte: 'or', desc: 'Haut de gamme, reflets' },
  };
  const ELEMENTS = { aucun: 'Aucun', etincelles: 'Étincelles', bokeh: 'Reflets', confettis: 'Confettis', formes: 'Formes', rayons: 'Rayons' };
  const REGLAGES = {
    etincelles: { n: 9, s: [16, 58], o: [0.75, 1] },
    bokeh: { n: 12, s: [40, 170], o: [0.5, 0.9] },
    confettis: { n: 34, s: [10, 26], o: [0.85, 1] },
    formes: { n: 5, s: [70, 200], o: [0.5, 0.8] },
  };

  function aleatoire(graine) {
    let a = graine >>> 0;
    return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  }

  function obstacles(doc) {
    const textes = [], sujets = [], petits = [];
    const racine = doc.getElementById('affiche');
    const w = doc.createTreeWalker(racine, NodeFilter.SHOW_TEXT);
    const r = doc.createRange();
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (!n.nodeValue.trim() || n.parentElement.closest('[id^="fx-"]')) continue;
      r.selectNodeContents(n);
      for (const b of r.getClientRects()) if (b.width > 2 && b.height > 2) textes.push(b);
    }
    let fondPhoto = false;
    const aire = racine.clientWidth * racine.clientHeight;
    racine.querySelectorAll('*').forEach(e => {
      if (e.closest('[id^="fx-"]')) return;
      const st = doc.defaultView.getComputedStyle(e), b = e.getBoundingClientRect();
      const image = e.tagName === 'IMG' || st.backgroundImage.includes('url(');
      if (!image || b.width < 4) return;
      const marque = (e.getAttribute('src') || '').includes('#fx-d') || st.backgroundImage.includes('#fx-d');
      if (marque) sujets.push(b);
      else if (b.width * b.height > 0.55 * aire && st.visibility !== 'hidden') fondPhoto = true;
      else if (b.width * b.height < 0.12 * aire) petits.push(b);
    });
    return { textes, sujets, petits, fondPhoto };
  }

  const touche = (x, y, s, b, marge) => x + s / 2 > b.left - marge && x - s / 2 < b.right + marge && y + s / 2 > b.top - marge && y - s / 2 < b.bottom + marge;

  /* Renvoie { couche, placements } pour un type d'élément. */
  function placer(doc, type, graine, largeur, hauteur) {
    if (!doc || !doc.getElementById('affiche') || type === 'aucun') return { couche: 'dessous', placements: [] };
    const o = obstacles(doc), rnd = aleatoire(graine);
    const couche = o.fondPhoto ? 'dessus' : 'dessous';
    if (type === 'rayons') {
      const s = o.sujets.sort((a, b) => b.width * b.height - a.width * a.height)[0];
      const x = s ? s.left + s.width / 2 : largeur * 0.72, y = s ? s.top + s.height * 0.35 : hauteur * 0.3;
      return { couche, placements: [{ x, y, s: Math.max(largeur, hauteur) * 0.55, r: rnd() * 30, c: 0, v: 0, o: couche === 'dessus' ? 0.35 : 0.7 }] };
    }
    const reg = REGLAGES[type], pts = [];
    const bloque = [...o.textes.map(b => [b, 18]), ...o.petits.map(b => [b, 10]), ...(couche === 'dessus' ? o.sujets.map(b => [b, 6]) : [])];
    for (let essai = 0; essai < 900 && pts.length < reg.n; essai++) {
      const s = reg.s[0] + (reg.s[1] - reg.s[0]) * Math.pow(rnd(), 1.6);
      const x = 20 + rnd() * (largeur - 40), y = 20 + rnd() * (hauteur - 40);
      if (bloque.some(([b, m]) => touche(x, y, s, b, m))) continue;
      if (pts.some(p => Math.hypot(p.x - x, p.y - y) < (p.s + s) * (type === 'confettis' ? 0.9 : 0.6))) continue;
      pts.push({ x: Math.round(x), y: Math.round(y), s: Math.round(s), r: Math.round(rnd() * 360), c: Math.floor(rnd() * 5), v: Math.floor(rnd() * 3), o: +(reg.o[0] + (reg.o[1] - reg.o[0]) * rnd()).toFixed(2) });
    }
    return { couche, placements: pts };
  }

  window.Effets = { AMBIANCES, ELEMENTS, placer };
})();
