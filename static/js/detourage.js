/*
 * Détourage dans le navigateur du client (aucun coût serveur).
 * Modèles open source (Apache-2.0) exécutés avec onnxruntime-web (MIT) :
 *   - « precis » : ISNet réduit en 8 bits, ~46 Mo, bon sur les cheveux ;
 *   - « rapide » : U2Net-p, ~5 Mo, moins fin.
 * Le modèle est téléchargé une seule fois puis gardé dans le cache du téléphone.
 */
(function () {
  const ORT_VERSION = '1.20.1';
  const ORT_BASE = window.ORT_BASE || `https://cdn.jsdelivr.net/npm/onnxruntime-web@${ORT_VERSION}/dist/`;
  const MODELES = {
    precis: { url: '/static/ia/isnet_q8.onnx', taille: 1024, moy: [0.5, 0.5, 0.5], ecart: [1, 1, 1], mo: 46 },
    rapide: { url: '/static/ia/u2netp.onnx', taille: 320, moy: [0.485, 0.456, 0.406], ecart: [0.229, 0.224, 0.225], mo: 5 },
  };
  const sessions = {};
  let ortPret = null;

  function chargerOrt() {
    if (ortPret) return ortPret;
    ortPret = new Promise((ok, ko) => {
      if (window.ort) return ok(window.ort);
      const s = document.createElement('script');
      s.src = ORT_BASE + 'ort.wasm.min.js';
      s.onload = () => { window.ort.env.wasm.wasmPaths = ORT_BASE; window.ort.env.wasm.numThreads = 1; ok(window.ort); };
      s.onerror = () => { ortPret = null; ko(new Error('Impossible de charger le moteur de détourage. Vérifiez la connexion.')); };
      document.head.appendChild(s);
    });
    return ortPret;
  }

  async function telecharger(url, progression) {
    let cache = null;
    try { cache = await caches.open('affiche-ia-v1'); const deja = await cache.match(url); if (deja) return new Uint8Array(await deja.arrayBuffer()); } catch (e) { cache = null; }
    const rep = await fetch(url);
    if (!rep.ok) throw new Error('Téléchargement du modèle impossible.');
    const total = +rep.headers.get('Content-Length') || 0;
    const lecteur = rep.body.getReader(); const morceaux = []; let recu = 0;
    for (;;) {
      const { done, value } = await lecteur.read(); if (done) break;
      morceaux.push(value); recu += value.length;
      progression && progression(recu, total);
    }
    const tout = new Uint8Array(recu); let pos = 0;
    for (const m of morceaux) { tout.set(m, pos); pos += m.length; }
    if (cache) { try { await cache.put(url, new Response(tout, { headers: { 'Content-Type': 'application/octet-stream' } })); } catch (e) {} }
    return tout;
  }

  async function session(nom, progression) {
    if (sessions[nom]) return sessions[nom];
    const ort = await chargerOrt();
    const octets = await telecharger(MODELES[nom].url, progression);
    sessions[nom] = await ort.InferenceSession.create(octets, { executionProviders: ['wasm'], graphOptimizationLevel: 'all' });
    return sessions[nom];
  }

  function chargerImage(blob) {
    return new Promise((ok, ko) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ko(new Error('Image illisible.')); i.src = URL.createObjectURL(blob); });
  }

  /** Renvoie un Blob PNG avec l'arrière-plan transparent. */
  async function detourer(blob, { modele = 'precis', progression, etape } = {}) {
    const m = MODELES[modele];
    etape && etape('modele');
    const s = await session(modele, progression);
    etape && etape('calcul');
    const img = await chargerImage(blob);
    const T = m.taille;
    const cv = document.createElement('canvas'); cv.width = T; cv.height = T;
    const cx = cv.getContext('2d'); cx.drawImage(img, 0, 0, T, T);
    const px = cx.getImageData(0, 0, T, T).data;
    const n = T * T, entree = new Float32Array(3 * n);
    for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) entree[c * n + i] = (px[i * 4 + c] / 255 - m.moy[c]) / m.ecart[c];
    await new Promise(r => setTimeout(r, 30)); // laisse l'écran se rafraîchir
    const sortie = await s.run({ [s.inputNames[0]]: new window.ort.Tensor('float32', entree, [1, 3, T, T]) });
    const pred = sortie[s.outputNames[0]].data;
    let mi = Infinity, ma = -Infinity;
    for (let i = 0; i < n; i++) { const v = pred[i]; if (v < mi) mi = v; if (v > ma) ma = v; }
    const masque = cx.createImageData(T, T);
    for (let i = 0; i < n; i++) masque.data[i * 4 + 3] = Math.round(255 * (pred[i] - mi) / (ma - mi || 1));
    cx.putImageData(masque, 0, 0);
    const out = document.createElement('canvas'); out.width = img.naturalWidth; out.height = img.naturalHeight;
    const ox = out.getContext('2d'); ox.imageSmoothingQuality = 'high';
    ox.drawImage(img, 0, 0);
    ox.globalCompositeOperation = 'destination-in';
    ox.drawImage(cv, 0, 0, out.width, out.height);
    URL.revokeObjectURL(img.src);
    return await new Promise(ok => out.toBlob(ok, 'image/png'));
  }

  async function dejaTelecharge(modele) {
    try { const c = await caches.open('affiche-ia-v1'); return !!(await c.match(MODELES[modele].url)); } catch (e) { return false; }
  }

  window.Detourage = { detourer, dejaTelecharge, MODELES };
})();
