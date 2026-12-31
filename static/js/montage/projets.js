/* Montage vidéo — kit de marque, versions, commentaires et validation, fichier projet (.affplus), copies légères. */

/* ---------- kit de marque (repris de « Mes infos ») ---------- */
function mtKit() {
  let k = {}; try { k = JSON.parse(localStorage.getItem('mt-kit') || '{}'); } catch (e) {}
  const c = (typeof COMPTE !== 'undefined' && COMPTE) || null;
  const infos = (c && c.infos) || {};
  return { principale: k.principale || (c && c.couleurs && c.couleurs.principale) || '#F4B740', accent: k.accent || (c && c.couleurs && c.couleurs.accent) || '#1F3C88',
           police: k.police || 'Montserrat', intro: k.intro ?? 'impact', outro: k.outro ?? true, bandeau: k.bandeau || 'barre', musique: k.musique || '',
           nom: k.nom || infos.marque || infos.responsable || '', slogan: k.slogan ?? infos.slogan ?? '', telephone: k.telephone || infos.telephone || '',
           responsable: infos.responsable || '', fonction: infos.fonction || '', logo: !!(c && c.logo) };
}
function mtSauverKit(k) { try { localStorage.setItem('mt-kit', JSON.stringify(k)); } catch (e) {} }
async function mtAppliquerKit() {
  const k = mtKit(), p = MT.proj, c = (typeof COMPTE !== 'undefined' && COMPTE) || null;
  mtMemo();
  // retirer une ancienne application du kit
  p.clips = p.clips.filter(x => !x.kit); p.graphismes = p.graphismes.filter(x => !x.kit); p.elements = p.elements.filter(x => !x.kit); p.audios = p.audios.filter(x => !x.kit);
  let logo = null;
  if (k.logo && c && c.logo) { const m = await mtAjouterMedia(c.logo, 'Logo', 'image'); logo = m.id; }
  if (k.intro && k.intro !== 'aucun') {
    const d = 2.5; mtDecalerTout(d);
    const f = mtNouveauFond(d, 'degrade'); f.kit = true; p.clips.unshift(f);
    const g = mtNouveauGraphisme('titre', k.intro, 0); Object.assign(g, { titre: k.nom || 'Votre marque', sous: k.slogan || '', fin: d, kit: true }); p.graphismes.push(g);
  }
  if (k.responsable) {
    const d0 = k.intro && k.intro !== 'aucun' ? 3 : 1;
    const g = mtNouveauGraphisme('bandeau', k.bandeau, d0); Object.assign(g, { titre: k.responsable, sous: [k.fonction, k.nom].filter(Boolean).join(' · '), fin: d0 + 4, kit: true }); p.graphismes.push(g);
  }
  if (logo) { const D = mtDuree(); p.elements.push({ id: mtId(), media: logo, debut: 0, fin: Math.max(1, D), x: 0.86, y: 0.08, taille: 0.18, rotation: 0, opacite: 0.92, kit: true }); }
  if (k.outro) {
    const f = mtNouveauFond(3, 'rayons'); f.kit = true; const debut = mtDuree(); p.clips.push(f);
    const g = mtNouveauGraphisme('titre', 'generique', debut); Object.assign(g, { titre: k.nom || 'Merci', sous: k.telephone || k.slogan || '', fin: debut + 3, logo, kit: true }); p.graphismes.push(g);
  }
  if (k.musique) {
    try { const b = await (await fetch(`/static/videos/musique_${k.musique}.m4a`)).blob(); p.audios = p.audios.filter(a => a.genre !== 'musique'); const m = await mtAjouterMedia(b, 'Musique d\'identité', 'audio'); mtAjouterSonPrepare(m, 'musique'); p.audios[p.audios.length - 1].kit = true; } catch (e) {}
  }
  MT.sel = null; mtApresChangement();
}

/* ---------- versions ---------- */
function mtInstantane(nom) {
  const p = MT.proj; const data = JSON.parse(JSON.stringify(p)); delete data.versions;
  p.versions = p.versions || []; p.versions.unshift({ id: mtId(), nom: nom || 'Version du ' + new Date().toLocaleString('fr-FR'), date: Date.now(), data });
  if (p.versions.length > 12) p.versions.length = 12;
  mtSauver(true);
}
function mtRestaurerVersion(id) {
  const v = (MT.proj.versions || []).find(x => x.id === id); if (!v) return;
  mtMemo(); const versions = MT.proj.versions; MT.proj = mtCompleterProjet(JSON.parse(JSON.stringify(v.data))); MT.proj.versions = versions; MT.proj.id = MT.proj.id || mtId();
  mtApresChangement();
}

/* ---------- commentaires et validation ---------- */
const MT_STATUTS = { brouillon: 'Brouillon', a_valider: 'À valider', valide: 'Validé' };
function mtAjouterCommentaire(texte, auteur) {
  mtMemo(); MT.proj.commentaires.push({ id: mtId(), t: +MT.t.toFixed(2), texte, auteur: auteur || 'Moi', date: Date.now(), fait: false });
  MT.proj.commentaires.sort((a, b) => a.t - b.t); mtApresChangement();
}

/* ---------- fichier projet .affplus (zip : projet.json + médias) ---------- */
async function mtExporterProjet(avecMedias) {
  if (typeof fflate === 'undefined') throw new Error('Outil de compression indisponible.');
  const p = JSON.parse(JSON.stringify(MT.proj)); delete p.versions;
  const fichiers = { 'projet.json': fflate.strToU8(JSON.stringify({ affplus: 2, projet: p })) };
  const liste = [];
  if (avecMedias) for (const id of new Set(mtMediasDe(MT.proj))) {
    const rec = await mtLireMedia(id); if (!rec) continue;
    fichiers['medias/' + id] = [new Uint8Array(await rec.blob.arrayBuffer()), { level: 0 }];
    liste.push({ id, type: rec.type, nom: rec.nom, mime: rec.blob.type });
  }
  fichiers['medias.json'] = fflate.strToU8(JSON.stringify(liste));
  const zip = fflate.zipSync(fichiers);
  return new Blob([zip], { type: 'application/zip' });
}
async function mtImporterProjet(fichier) {
  const u8 = new Uint8Array(await fichier.arrayBuffer());
  let z; try { z = fflate.unzipSync(u8); } catch (e) { throw new Error('Ce fichier n\'est pas un projet Affiche+.'); }
  if (!z['projet.json']) throw new Error('Ce fichier n\'est pas un projet Affiche+.');
  const { projet } = JSON.parse(fflate.strFromU8(z['projet.json']));
  const liste = z['medias.json'] ? JSON.parse(fflate.strFromU8(z['medias.json'])) : [];
  for (const m of liste) {
    const data = z['medias/' + m.id]; if (!data) continue;
    if (await mtLireMedia(m.id)) continue;
    await mtStore('medias', 'readwrite', s => s.put({ id: m.id, type: m.type, nom: m.nom, blob: new Blob([data], { type: m.mime || '' }) }));
  }
  const existe = (await mtLireProjets()).some(x => x.id === projet.id);
  if (existe) { projet.id = mtId(); projet.nom += ' (copie)'; }
  projet.versions = []; mtCompleterProjet(projet);
  await mtStore('projets', 'readwrite', s => s.put(projet));
  const manque = mtMediasDe(projet).filter(id => !liste.some(m => m.id === id));
  return { projet, manque: manque.length };
}

/* ---------- copies légères (proxy) pour les vidéos lourdes : l'aperçu les lit, l'export lit l'original ---------- */
function mtVideoLourde(m) { return m && m.type === 'video' && !m.urlProxy && (Math.min(m.l || 0, m.h || 0) > 720 || (m.blob && m.blob.size > 50e6)); }
async function mtCreerProxy(m, progres) {
  if (typeof VideoEncoder === 'undefined' || typeof Mp4Muxer === 'undefined') throw new Error('Ce téléphone ne sait pas créer de copie légère.');
  const q = 480 / Math.min(m.l, m.h), L = Math.round(m.l * q / 2) * 2, H = Math.round(m.h * q / 2) * 2, IPS = 24;
  const vc = await mtCodecVideo(L, H, IPS, 1.2e6, 'h264'); if (!vc) throw new Error('Encodeur indisponible.');
  const muxer = new Mp4Muxer.Muxer({ target: new Mp4Muxer.ArrayBufferTarget(), fastStart: 'in-memory', firstTimestampBehavior: 'offset', video: { codec: 'avc', width: L, height: H, frameRate: IPS } });
  let err = null; const enc = new VideoEncoder({ output: (c, meta) => muxer.addVideoChunk(c, meta), error: e => { err = e; } }); enc.configure(vc.cfg);
  const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.preload = 'auto'; v.src = m.url;
  await new Promise(ok => { v.onloadeddata = ok; v.onerror = ok; setTimeout(ok, 5000); });
  const cv = document.createElement('canvas'); cv.width = L; cv.height = H; const ctx = cv.getContext('2d', { alpha: false });
  const N = Math.max(1, Math.floor(m.duree * IPS));
  for (let i = 0; i < N; i++) {
    if (err) throw err; await mtChercher(v, i / IPS); ctx.drawImage(v, 0, 0, L, H);
    const fr = new VideoFrame(cv, { timestamp: Math.round(i / IPS * 1e6), duration: Math.round(1e6 / IPS) }); enc.encode(fr, { keyFrame: i % IPS === 0 }); fr.close();
    while (enc.encodeQueueSize > 4) await new Promise(r => setTimeout(r, 5));
    if (progres && i % 10 === 0) progres((i + 1) / N);
  }
  await enc.flush(); enc.close(); muxer.finalize(); v.removeAttribute('src'); v.load();
  const proxy = new Blob([muxer.target.buffer], { type: 'video/mp4' });
  const rec = await mtLireMedia(m.id); if (rec) await mtStore('medias', 'readwrite', s => s.put({ ...rec, proxy }));
  m.urlProxy = URL.createObjectURL(proxy);
  for (const [id, el] of mtVids) if (el._media === m.id) { el.pause(); el.removeAttribute('src'); el.load(); mtVids.delete(id); }
  return proxy.size;
}
