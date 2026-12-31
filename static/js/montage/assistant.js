/* Montage vidéo — assistant en langage naturel, montage par objectif, déclinaisons en série, sous-titres IA.
   Le serveur renvoie seulement des actions contrôlées ; le téléphone les applique (annulables d'un toucher). */

/* coût affiché avant chaque opération IA */
const MT_COUTS = { assistant: 2, sous_titres_ia: 1, voix: 1, sous_titres: 1 };
function mtCout(k, n = 1) {
  const c = (MT_COUTS[k] || 1) * n;
  return MT.regles && MT.regles.comptes ? `Coût : ${c} point${c > 1 ? 's' : ''} · Internet requis` : 'Internet requis';
}
function mtEnLigne() { return navigator.onLine !== false; }

/* résumé compact du projet envoyé à l'assistant */
function mtResume(objectif) {
  const p = MT.proj;
  return {
    format: p.format, duree: +mtDuree().toFixed(2),
    clips: mtPlacement().map(x => ({ id: x.c.id, type: x.c.type, debut: +x.debut.toFixed(2), fin: +x.fin.toFixed(2), nom: ((MT.medias.get(x.c.media) || {}).nom || x.c.type).slice(0, 40), son: x.c.type === 'video' && !x.c.muet, vitesse: x.c.vitesse || 1 })),
    segments: p.sous_titres.segments.map(s => ({ id: s.id, debut: +(+s.debut).toFixed(2), fin: +(+s.fin).toFixed(2), texte: s.texte })),
    textes: p.textes.map(x => ({ texte: x.texte, debut: +x.debut.toFixed(2), fin: +x.fin.toFixed(2) })),
    musique: p.audios.some(a => a.genre === 'musique'), objectif: objectif || null,
  };
}

async function mtAppelIA(url, corps) {
  if (!mtEnLigne()) throw new Error('Internet requis pour cette fonction.');
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || !j.ok) throw Object.assign(new Error(j.error || 'Service indisponible pour le moment.'), { reponse: j, statut: r.status });
  return j;
}

/* ---------- application des actions ---------- */
const MT_NOMS_ACTIONS = {
  supprimer_silences: 'Supprimer les silences', couper: 'Couper un passage', garder_intervalles: 'Garder les meilleurs passages', ordonner: 'Changer l\'ordre des clips',
  ajouter_texte: 'Ajouter un texte', ajouter_transition: 'Transitions', musique: 'Musique de fond', volume: 'Volume', format: 'Format', vitesse: 'Vitesse',
  sous_titres_style: 'Style des sous-titres', mots_importants: 'Mots importants en valeur', filtre: 'Filtre', aller_a: 'Aller au passage', version_courte: 'Version courte',
  bandeau: 'Bandeau d\'information', titre_intro: 'Titre d\'ouverture', recadrer_sujet: 'Recadrer sur le sujet', scinder_plans: 'Scinder aux changements de plan', creer_sous_titres: 'Créer les sous-titres',
};
function mtDecrireAction(a) {
  const n = MT_NOMS_ACTIONS[a.type] || a.type;
  if (a.type === 'couper') return `${n} : ${mtFmt(a.debut)} → ${mtFmt(a.fin)}`;
  if (a.type === 'garder_intervalles') return `${n} (${a.intervalles.length})`;
  if (a.type === 'ajouter_texte' || a.type === 'bandeau' || a.type === 'titre_intro') return `${n} : « ${a.texte} »`;
  if (a.type === 'ajouter_transition') return `${n} : ${MT_TRANSITIONS[a.transition] || a.transition}`;
  if (a.type === 'format') return `${n} : ${a.format}`;
  if (a.type === 'version_courte') return `${n} : ${Math.round(a.duree)} s`;
  if (a.type === 'aller_a') return `${n} : ${mtFmt(a.temps)}${a.raison ? ' — ' + a.raison : ''}`;
  if (a.type === 'volume') return `${n} ${a.cible} : ${Math.round(a.valeur * 100)} %`;
  return n;
}
async function mtAppliquerActions(actions, progres, sansMemo) {
  if (!sansMemo) mtMemo();
  const notes = [];
  for (const a of actions) {
    progres && progres(mtDecrireAction(a));
    try { const n = await mtAppliquerAction(a); if (n) notes.push(n); } catch (e) { console.warn(a, e); notes.push(`${MT_NOMS_ACTIONS[a.type] || a.type} : ${e.message}`); }
  }
  mtApresChangement();
  return notes;
}
function mtGarderIntervalles(ivs) {
  const D = mtDuree(); const tri = ivs.map(([a, b]) => [Math.max(0, a), Math.min(D, b)]).filter(([a, b]) => b - a > 0.1).sort((x, y) => x[0] - y[0]);
  const fusion = []; for (const iv of tri) { const z = fusion[fusion.length - 1]; if (z && iv[0] <= z[1] + 0.05) z[1] = Math.max(z[1], iv[1]); else fusion.push([...iv]); }
  const retirer = []; let t = 0; for (const [a, b] of fusion) { if (a - t > 0.05) retirer.push([t, a]); t = b; } if (D - t > 0.05) retirer.push([t, D]);
  return mtCouperIntervalles(retirer);
}
function mtVersionCourte(cible) {
  const D = mtDuree(); if (D <= cible + 0.5) return 0;
  // sans transcription : chaque clip est raccourci dans la même proportion (on garde son début)
  const k = cible / D;
  for (const c of MT.proj.clips) {
    if (c.type === 'image' || c.type === 'fond') c.duree = Math.max(0.6, c.duree * k);
    else c.fin = c.debut + Math.max(0.6, (c.fin - c.debut) * k);
    if (c.kf) delete c.kf;
  }
  const D2 = mtDuree();
  for (const o of [...MT.proj.textes, ...MT.proj.elements, ...MT.proj.graphismes, ...MT.proj.incrustations]) { o.debut = Math.min(o.debut * k, D2 - 0.5); o.fin = Math.min(Math.max(o.debut + 0.5, o.fin * k), D2); }
  MT.proj.sous_titres.segments = []; MT.proj.sous_titres.versions = {};
  return D - D2;
}
async function mtAppliquerAction(a) {
  const p = MT.proj;
  switch (a.type) {
    case 'supprimer_silences': { const iv = await mtDetecterSilences(a.seuil_db, a.duree_min); const r = mtCouperIntervalles(iv); return `${iv.length} silence${iv.length > 1 ? 's' : ''} retiré${iv.length > 1 ? 's' : ''} (${r.toFixed(1)} s).`; }
    case 'couper': mtCouperIntervalles([[a.debut, a.fin]]); return null;
    case 'garder_intervalles': { const r = mtGarderIntervalles(a.intervalles); return `${r.toFixed(1)} s retirées.`; }
    case 'ordonner': { const m = new Map(p.clips.map(c => [c.id, c])); if (a.ordre.every(id => m.has(id))) p.clips = a.ordre.map(id => m.get(id)); return null; }
    case 'ajouter_texte': {
      const y = { haut: 0.18, centre: 0.5, bas: 0.72 }[a.position] ?? 0.5, taille = a.style === 'titre' ? 0.075 : a.style === 'mot' ? 0.09 : 0.05;
      p.textes.push({ id: mtId(), texte: a.texte, debut: a.debut, fin: a.fin, x: 0.5, y, taille, police: a.style === 'titre' ? 'Anton' : 'Poppins', couleur: '#FFFFFF', contour: true, contourCouleur: '#000000', pastille: a.style === 'mot', pastilleCouleur: (mtKit() || {}).principale || '#F4B740', ombre: true, anim_in: a.style === 'mot' ? 'pop' : 'glisse', anim_out: 'fondu', rotation: 0 });
      return null;
    }
    case 'bandeau': { const g = mtNouveauGraphisme('bandeau', 'barre', a.debut); g.titre = a.texte; g.sous = a.sous || ''; g.fin = Math.max(a.fin, a.debut + 2); p.graphismes.push(g); return null; }
    case 'titre_intro': { mtDecalerTout(a.duree); const f = mtNouveauFond(a.duree); p.clips.unshift(f); const g = mtNouveauGraphisme('titre', 'impact', 0); g.titre = a.texte; g.sous = a.sous || ''; g.fin = a.duree; p.graphismes.push(g); return null; }
    case 'ajouter_transition': for (const c of p.clips.slice(0, -1)) c.transition = { type: a.transition, duree: a.duree }; return null;
    case 'musique': {
      p.audios = p.audios.filter(x => x.genre !== 'musique');
      const b = await (await fetch(`/static/videos/musique_${a.ambiance}.m4a`)).blob();
      const m = await mtAjouterMedia(b, 'Musique', 'audio'); mtAjouterSonPrepare(m, 'musique');
      const s = p.audios[p.audios.length - 1]; s.volume = a.volume; p.attenuation = a.attenuation !== false; MT.sel = null; return null;
    }
    case 'volume': p.pistes[a.cible] = a.valeur; return null;
    case 'format': p.format = a.format; return null;
    case 'vitesse': for (const c of p.clips) if (!a.clip || c.id === a.clip) if (c.type === 'video') c.vitesse = a.valeur; return null;
    case 'sous_titres_style': p.sous_titres.style = a.style; return null;
    case 'mots_importants': for (const s of p.sous_titres.segments) if (a.mots[s.id]) s.importants = a.mots[s.id]; return null;
    case 'filtre': for (const c of p.clips) c.filtre = a.nom; return null;
    case 'aller_a': MT.t = a.temps; return a.raison ? `Passage trouvé à ${mtFmt(a.temps)} : ${a.raison}` : null;
    case 'version_courte': { const r = mtVersionCourte(a.duree); return r ? `Version de ${Math.round(mtDuree())} s (${r.toFixed(1)} s retirées).` : null; }
    case 'recadrer_sujet': { let n = 0; for (const c of p.clips) if ((!a.clip || c.id === a.clip) && c.type !== 'fond') { await mtRecadrerSujet(c); n++; } return `${n} clip${n > 1 ? 's' : ''} recadré${n > 1 ? 's' : ''}.`; }
    case 'scinder_plans': { const t = await mtDetecterPlans(); for (const x of t.reverse()) mtScinderA(x); return `${t.length} changement${t.length > 1 ? 's' : ''} de plan.`; }
    case 'creer_sous_titres': { const r = await mtGenererSousTitres(); p.sous_titres.segments = r.segments; return `${r.segments.length} sous-titres créés.`; }
  }
  return null;
}
/* tout décaler vers la droite (pour insérer une ouverture) */
function mtDecalerTout(d) {
  const p = MT.proj;
  for (const o of [...p.textes, ...p.elements, ...p.graphismes, ...p.incrustations, ...p.sous_titres.segments]) { o.debut += d; o.fin += d; }
  if (p.sous_titres.versions) for (const k in p.sous_titres.versions) for (const o of p.sous_titres.versions[k]) { o.debut += d; o.fin += d; }
  for (const a of p.audios) if (a.genre !== 'musique') a.debut += d;
  for (const c of p.commentaires || []) c.t += d;
}
function mtNouveauFond(duree, genre) {
  const k = mtKit() || {};
  return { id: mtId(), type: 'fond', media: null, genre: genre || 'degrade', couleur: k.accent || '#1F3C88', couleur2: k.principale || '#F4B740', duree: duree || 3,
           debut: 0, fin: 0, vitesse: 1, volume: 0, muet: true, cadrage: 'remplir', rotation: 0, zoom: 1, dx: 0, dy: 0, filtre: 'aucun', reglages: { lum: 0, con: 0, sat: 0, cha: 0 }, transition: { type: 'aucune', duree: 0.5 } };
}

/* ---------- montage par objectif ---------- */
const MT_OBJECTIFS = {
  publicite: { nom: 'Publicité', duree: 30, rythme: 2.5, transition: 'glisse', musique: 'lancement', structure: ['Accroche', 'Problème', 'Produit', 'Avantages', 'Appel à l\'action'] },
  reportage: { nom: 'Reportage', duree: 120, rythme: 6, transition: 'fondu', musique: 'guide', structure: ['Introduction', 'Sujet', 'Images d\'illustration', 'Interviews', 'Commentaires', 'Conclusion', 'Générique'] },
  formation: { nom: 'Formation', duree: 180, rythme: 10, transition: 'fondu', musique: 'explication', structure: ['Titre', 'Objectif', 'Étapes', 'Résumé', 'Contact'] },
  interview: { nom: 'Interview', duree: 120, rythme: 12, transition: 'aucune', musique: 'message', structure: ['Présentation de l\'invité', 'Questions et réponses', 'Mot de la fin'] },
  evenement: { nom: 'Événement', duree: 60, rythme: 3, transition: 'zoom', musique: 'lancement', structure: ['Ouverture', 'Temps forts', 'Ambiance', 'Remerciements'] },
  institutionnel: { nom: 'Institutionnel', duree: 90, rythme: 6, transition: 'fondu', musique: 'guide', structure: ['Présentation', 'Missions', 'Chiffres clés', 'Engagements', 'Contact'] },
  reseaux: { nom: 'Réseaux sociaux', duree: 30, rythme: 2, transition: 'glisse', musique: 'appli', structure: ['Accroche en 2 s', 'Message', 'Appel à l\'action'] },
};
/* repli sans IA (hors connexion, ou service indisponible) : règles de l'objectif appliquées directement */
function mtMontageAutoLocal(cle) {
  const o = MT_OBJECTIFS[cle], p = MT.proj;
  for (const c of p.clips) {
    if (c.type === 'image' || c.type === 'fond') c.duree = Math.min(c.duree, o.rythme + 0.5);
    else if ((c.fin - c.debut) / (c.vitesse || 1) > o.rythme * 2.2) c.fin = c.debut + o.rythme * 2.2 * (c.vitesse || 1);
    if (o.transition !== 'aucune') c.transition = { type: o.transition, duree: 0.4 };
  }
  if (mtDuree() > o.duree * 1.2) mtVersionCourte(o.duree);
  return [{ type: 'musique', ambiance: o.musique, volume: 0.45, attenuation: true }];
}

/* ---------- sous-titres : traduction, correction, mots importants ---------- */
async function mtSousTitresIA(mode, langue) {
  const st = MT.proj.sous_titres; if (!st.segments.length) throw new Error('Créez d\'abord les sous-titres.');
  const j = await mtAppelIA('/montage/sous_titres_ia', { mode, langue, segments: st.segments.map(s => ({ id: s.id, texte: s.texte })) });
  mtMemo();
  if (mode === 'importants') { for (const s of st.segments) s.importants = j.mots[s.id] || []; }
  else if (mode === 'corriger') { for (const s of st.segments) if (j.textes[s.id]) s.texte = j.textes[s.id]; }
  else {
    st.versions = st.versions || {}; st.langue_source = st.langue_source || 'fr';
    st.versions[langue] = st.segments.map(s => ({ ...s, id: mtId(), texte: j.textes[s.id] || s.texte, importants: [] }));
    st.langue = langue;
  }
  mtApresChangement();
  return j.avertissement || '';
}
function mtSrt(segs, vtt) {
  const f = t => { const h = Math.floor(t / 3600), m = Math.floor(t % 3600 / 60), s = Math.floor(t % 60), ms = Math.round((t % 1) * 1000); const p = (n, k = 2) => String(n).padStart(k, '0'); return `${p(h)}:${p(m)}:${p(s)}${vtt ? '.' : ','}${p(ms, 3)}`; };
  const corps = segs.map((s, i) => `${vtt ? '' : i + 1 + '\n'}${f(+s.debut)} --> ${f(+s.fin)}\n${s.texte}\n`).join('\n');
  return vtt ? 'WEBVTT\n\n' + corps : corps;
}
function mtTelecharger(blob, nom) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = nom; document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000); }

/* ---------- déclinaisons en série ---------- */
async function mtMiniature(titre) {
  const [l, h] = MT_FORMATS[MT.proj.format]; const q = 1280 / Math.max(l, h), L = Math.round(l * q), H = Math.round(h * q);
  const cv = document.createElement('canvas'); cv.width = L; cv.height = H; const ctx = cv.getContext('2d');
  const D = mtDuree(), t = D * 0.3, vids = new Map();
  for (const { c, local } of mtClipsA(t)) if (c.type === 'video') { const v = mtVideoClip(c, vids, true); await new Promise(ok => { if (v.readyState >= 2) ok(); else { v.addEventListener('loadeddata', ok, { once: true }); setTimeout(ok, 4000); } }); await mtChercher(v, local); }
  await mtChargerPolices();
  const sauve = { t: MT.proj.textes, g: MT.proj.graphismes }; MT.proj.textes = []; MT.proj.graphismes = [];
  mtDessiner(ctx, L, H, t, c => c.type === 'image' ? (MT.medias.get(c.media) || {}).img : vids.get(c.id), {});
  MT.proj.textes = sauve.t; MT.proj.graphismes = sauve.g;
  for (const v of vids.values()) { v.removeAttribute('src'); v.load(); }
  const gr = ctx.createLinearGradient(0, H * 0.45, 0, H); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(0,0,0,.75)'); ctx.fillStyle = gr; ctx.fillRect(0, 0, L, H);
  const px = Math.round(Math.min(L, H) * 0.09); ctx.font = `400 ${px}px "mt-Anton", sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  const lignes = mtLignes(ctx, (titre || MT.proj.nom).toUpperCase(), L * 0.86);
  lignes.forEach((l2, i) => { const y = H * 0.8 - (lignes.length - 1 - i) * px * 1.1; ctx.lineWidth = px * 0.14; ctx.strokeStyle = '#000'; ctx.lineJoin = 'round'; ctx.strokeText(l2, L / 2, y); ctx.fillStyle = i === lignes.length - 1 ? ((mtKit() || {}).principale || '#F4B740') : '#FFFFFF'; ctx.fillText(l2, L / 2, y); });
  return new Promise(ok => cv.toBlob(ok, 'image/png'));
}
/* exporte une variante du projet sans toucher au projet de l'utilisateur */
async function mtExporterVariante(modifier, opts) {
  const original = JSON.stringify(MT.proj);
  try { await modifier(MT.proj); return await mtExporter(opts); }
  finally { MT.proj = JSON.parse(original); }
}
