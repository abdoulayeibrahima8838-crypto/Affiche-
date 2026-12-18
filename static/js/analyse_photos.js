/* Analyse des photos par rapport à leur place sur l'affiche.
 *
 * Pour chaque photo, on mesure dans l'aperçu la place qu'elle occupe et la façon dont
 * le modèle la pose (remplir = « cover », entière = « contain »). On en déduit :
 *   - si elle est trop petite (elle serait floue) : on l'agrandit proprement ;
 *   - si elle est inutilement grande : on la réduit (envoi et création plus rapides) ;
 *   - si une grande partie serait coupée : on propose de la montrer en entière ;
 *   - si elle laisse beaucoup de vide dans son cadre : on propose de la recadrer.
 * Tout se fait dans le téléphone, sans frais de serveur.
 */
(function () {
  const ECHELLE = 2;            // l'affiche finale est rendue en ×2
  const SEUIL_PETITE = 1.25;    // on agrandit au-delà de 25 % d'étirement
  const SEUIL_TRES_PETITE = 2.6;
  const SEUIL_GRANDE = 0.62;    // on réduit si la photo a 60 % de pixels en trop
  const SEUIL_COUPE = 0.3;
  const SEUIL_VIDE = 0.45;

  function chargerImage(blob) {
    return new Promise((ok, ko) => {
      const img = new Image();
      img.onload = () => ok(img);
      img.onerror = ko;
      img.src = URL.createObjectURL(blob);
    });
  }

  function aTransparence(img) {
    const c = document.createElement('canvas');
    const k = Math.min(1, 200 / Math.max(img.naturalWidth, img.naturalHeight));
    c.width = Math.max(1, Math.round(img.naturalWidth * k)); c.height = Math.max(1, Math.round(img.naturalHeight * k));
    const x = c.getContext('2d'); x.drawImage(img, 0, 0, c.width, c.height);
    const d = x.getImageData(0, 0, c.width, c.height).data;
    let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] < 200) n++;
    return n > d.length / 4 * 0.02;
  }

  // Où et comment la photo est posée dans l'aperçu (iframe du modèle).
  function emplacement(doc, url) {
    let meilleur = null;
    doc.querySelectorAll('#affiche *').forEach(e => {
      const st = doc.defaultView.getComputedStyle(e);
      let fit = null;
      if (e.tagName === 'IMG' && (e.getAttribute('src') || '').startsWith(url)) fit = st.objectFit === 'contain' || st.objectFit === 'scale-down' ? 'contain' : (st.objectFit === 'cover' ? 'cover' : 'etire');
      else if (st.backgroundImage.includes(url)) fit = st.backgroundSize.includes('contain') ? 'contain' : 'cover';
      if (!fit || st.filter.includes('blur')) return;          // le fond flou n'est qu'un décor
      const r = e.getBoundingClientRect();
      let w = r.width, h = r.height;
      if (e.tagName === 'IMG' && fit === 'etire') { fit = 'contain'; }
      if (w < 8 || h < 8) return;
      if (!meilleur || w * h > meilleur.w * meilleur.h) meilleur = { w, h, fit };
    });
    return meilleur;
  }

  function mesurer(place, iw, ih, aire) {
    const s = place.fit === 'cover' ? Math.max(place.w / iw, place.h / ih) : Math.min(place.w / iw, place.h / ih);
    const etirement = s * ECHELLE;                      // pixels d'affiche par pixel de photo
    const visible = place.fit === 'cover' ? (place.w * place.h) / (iw * s * ih * s) : 1;
    const remplissage = place.fit === 'contain' ? (iw * s * ih * s) / (place.w * place.h) : 1;
    return { s, etirement, coupe: 1 - visible, vide: 1 - remplissage, part: (place.w * place.h) / aire };
  }

  function versBlob(canvas, png) {
    return new Promise(ok => canvas.toBlob(ok, png ? 'image/png' : 'image/jpeg', 0.9));
  }

  // Accentuation douce après agrandissement (masque flou simple).
  function accentuer(ctx, w, h, force) {
    const src = ctx.getImageData(0, 0, w, h), d = src.data, o = new Uint8ClampedArray(d);
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
      const i = (y * w + x) * 4;
      for (let c = 0; c < 3; c++) {
        const flou = (d[i - 4 + c] + d[i + 4 + c] + d[i - w * 4 + c] + d[i + w * 4 + c]) / 4;
        o[i + c] = d[i + c] + force * (d[i + c] - flou);
      }
    }
    src.data.set(o); ctx.putImageData(src, 0, 0);
  }

  async function redimensionner(blob, k, png) {
    const img = await chargerImage(blob);
    let w = img.naturalWidth, h = img.naturalHeight, source = img;
    const W = Math.round(w * k), H = Math.round(h * k);
    // par paliers : plus net qu'un seul grand saut
    while (true) {
      const nw = k > 1 ? Math.min(W, Math.round(w * 1.6)) : Math.max(W, Math.round(w / 2));
      const nh = k > 1 ? Math.min(H, Math.round(h * 1.6)) : Math.max(H, Math.round(h / 2));
      const c = document.createElement('canvas'); c.width = nw; c.height = nh;
      const x = c.getContext('2d'); x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high';
      x.drawImage(source, 0, 0, nw, nh);
      source = c; w = nw; h = nh;
      if (w === W && h === H) break;
    }
    if (k > 1) accentuer(source.getContext('2d'), W, H, Math.min(0.7, 0.25 * k));
    URL.revokeObjectURL(img.src);
    return versBlob(source, png);
  }

  // Met la photo au format de son cadre : entière sur un fond flou, ou recadrée au centre.
  async function ajusterAuCadre(blob, ratio, mode, png) {
    const img = await chargerImage(blob);
    const iw = img.naturalWidth, ih = img.naturalHeight;
    const c = document.createElement('canvas'), x = c.getContext('2d');
    x.imageSmoothingQuality = 'high';
    if (mode === 'entier') {
      if (iw / ih > ratio) { c.width = iw; c.height = Math.round(iw / ratio); } else { c.height = ih; c.width = Math.round(ih * ratio); }
      if (!png) {
        x.filter = 'blur(28px) brightness(0.8)';
        const s = Math.max(c.width / iw, c.height / ih) * 1.1;
        x.drawImage(img, (c.width - iw * s) / 2, (c.height - ih * s) / 2, iw * s, ih * s);
        x.filter = 'none';
      }
      x.drawImage(img, (c.width - iw) / 2, (c.height - ih) / 2);
    } else {
      let sw = iw, sh = ih;
      if (iw / ih > ratio) sw = Math.round(ih * ratio); else sh = Math.round(iw / ratio);
      c.width = sw; c.height = sh;
      x.drawImage(img, (iw - sw) / 2, Math.max(0, (ih - sh) * 0.3), sw, sh, 0, 0, sw, sh);  // garde plutôt le haut (visages)
    }
    URL.revokeObjectURL(img.src);
    return versBlob(c, png);
  }

  /* Analyse toutes les photos posées. Retourne pour chacune :
   *   { cle, place, mesure, transparente, auto: 'agrandie'|'reduite'|null, proposition: 'entier'|'remplir'|null, tresPetite }
   * et applique tout de suite les corrections sans risque (agrandir, réduire) via poser(cle, blob). */
  async function analyser({ doc, photos, urls, largeur, hauteur, poser }) {
    const res = [];
    for (const [cle, blob] of Object.entries(photos)) {
      const place = emplacement(doc, urls[cle]);
      if (!place) continue;
      let img;
      try { img = await chargerImage(blob); } catch (e) { continue; }
      const iw = img.naturalWidth, ih = img.naturalHeight;
      const transparente = /png/i.test(blob.type) && aTransparence(img);
      URL.revokeObjectURL(img.src);
      const m = mesurer(place, iw, ih, largeur * hauteur);
      const r = { cle, place, mesure: m, transparente, auto: null, proposition: null, tresPetite: false, taille: [iw, ih] };
      if (m.etirement > SEUIL_PETITE) {
        const k = Math.min(m.etirement, 3);
        try { poser(cle, await redimensionner(blob, k, transparente || /png/i.test(blob.type))); r.auto = 'agrandie'; r.facteur = k; } catch (e) {}
        r.tresPetite = m.etirement > SEUIL_TRES_PETITE;
      } else if (m.etirement < SEUIL_GRANDE) {
        try { poser(cle, await redimensionner(blob, m.etirement / 0.95, transparente || /png/i.test(blob.type))); r.auto = 'reduite'; } catch (e) {}
      }
      // une photo de fond (plus de la moitié de l'affiche) peut être coupée sans souci
      if (m.coupe > SEUIL_COUPE && m.part < 0.5) r.proposition = 'entier';
      else if (m.vide > SEUIL_VIDE && !transparente) r.proposition = 'remplir';
      res.push(r);
    }
    return res;
  }

  window.AnalysePhotos = { analyser, ajusterAuCadre, emplacement };
})();
