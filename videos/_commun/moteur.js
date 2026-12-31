/* Moteur d'animation des vidéos modèles : tout est calculé à partir d'une seule horloge.
   window.__t(s) dessine l'image à l'instant s (rendu image par image, déterministe).
   window.__jouer() lance la lecture en boucle (aperçu dans le navigateur). */
(function () {
  const ease = {
    out: x => 1 - Math.pow(1 - x, 3),
    in: x => x * x * x,
    inout: x => (x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    back: x => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); },
    lin: x => x,
  };
  const p = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
  const lerp = (a, b, k) => a + (b - a) * k;
  const pistes = [];
  /* anim(sélecteur, fonction(t, i, el) -> {o, x, y, s, sx, sy, r, ry, flou, clip, prop:{…}}) */
  function anim(sel, fn) {
    const els = typeof sel === 'string' ? document.querySelectorAll(sel) : [sel];
    els.forEach((el, i) => el && pistes.push([el, fn, i]));
  }
  function appliquer(el, v) {
    if (!v) return;
    const st = el.style;
    if ('o' in v) st.opacity = Math.max(0, Math.min(1, v.o)).toFixed(3);
    const tr = [];
    if (v.x || v.y) tr.push(`translate(${(v.x || 0).toFixed(1)}px,${(v.y || 0).toFixed(1)}px)`);
    if (v.ry) tr.push(`perspective(1600px) rotateY(${v.ry.toFixed(2)}deg)`);
    if (v.r) tr.push(`rotate(${v.r.toFixed(2)}deg)`);
    if ('s' in v) tr.push(`scale(${v.s.toFixed(4)})`);
    if ('sx' in v || 'sy' in v) tr.push(`scale(${(v.sx ?? 1).toFixed(4)},${(v.sy ?? 1).toFixed(4)})`);
    st.transform = tr.join(' ');
    if ('flou' in v) st.filter = v.flou > 0.05 ? `blur(${v.flou.toFixed(1)}px)` : 'none';
    if ('clip' in v) st.clipPath = v.clip;
    if (v.prop) for (const k in v.prop) st.setProperty(k, v.prop[k]);
    if ('texte' in v) el.textContent = v.texte;
  }
  /* Ajuste la taille des textes marqués data-fit (une ligne, largeur de la boîte). */
  function ajuster() {
    document.querySelectorAll('[data-fit]').forEach(el => {
      el.style.whiteSpace = 'nowrap';
      let fs = parseFloat(getComputedStyle(el).fontSize), mini = fs * 0.35;
      const max = Math.min(parseFloat(el.dataset.fit) || 1e9, el.clientWidth || 1e9);
      const r = document.createRange(); r.selectNodeContents(el);
      const large = () => r.getBoundingClientRect().width;  // largeur réelle du texte (pas de la boîte)
      while (large() > max + 1 && fs > mini) { fs *= 0.96; el.style.fontSize = fs + 'px'; }
    });
    document.querySelectorAll('[data-fit-h]').forEach(el => {
      let fs = parseFloat(getComputedStyle(el).fontSize), mini = fs * 0.45;
      const max = parseFloat(el.dataset.fitH);
      while (el.scrollHeight > max + 1 && fs > mini) { fs *= 0.95; el.style.fontSize = fs + 'px'; }
    });
  }
  /* Découpe un texte en lettres (pour les apparitions lettre par lettre). */
  function lettres(sel) {
    document.querySelectorAll(sel).forEach(el => {
      const t = el.textContent; el.textContent = '';
      for (const c of t) { const s = document.createElement('span'); s.className = 'lt'; s.textContent = c === ' ' ? '\u00a0' : c; s.style.display = 'inline-block'; el.append(s); }
    });
  }
  let pret = false;
  function preparer() {
    if (pret) return; pret = true;
    ajuster();
    if (window.__scenario) window.__scenario({ anim, ease, p, lerp });
  }
  window.__t = function (t) { preparer(); for (const [el, fn, i] of pistes) appliquer(el, fn(t, i, el)); };
  window.__jouer = function () {
    preparer();
    const d = window.__duree || 30; let debut = null;
    const pas = now => { if (debut === null) debut = now; window.__t(((now - debut) / 1000) % d); requestAnimationFrame(pas); };
    requestAnimationFrame(pas);
  };
  window.__moteur = { anim, ease, p, lerp, lettres, ajuster };
})();
