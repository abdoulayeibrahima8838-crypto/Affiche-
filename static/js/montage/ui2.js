/* Montage vidéo — panneaux de la v2 : mode simple / pro, assistant, objectifs, outils IA, incrustations, clés,
   motion design, fonds, effets et studio son, voix de synthèse, marque, projet (versions, commentaires, fichier), déclinaisons. */

/* ---------- mode simple / professionnel ---------- */
MT.mode = (() => { try { return localStorage.getItem('mt-mode') || 'simple'; } catch (e) { return 'simple'; } })();
function mtBasculerMode() {
  MT.mode = MT.mode === 'pro' ? 'simple' : 'pro';
  try { localStorage.setItem('mt-mode', MT.mode); } catch (e) {}
  mtMajMode(); mtFermerPanneau(); mtOutils(); mtDessinerFrise();
  toast(MT.mode === 'pro' ? 'Mode professionnel : clés, incrustations, studio son, réglages d\'export.' : 'Mode simplifié.');
}
function mtMajMode() {
  const b = $('mt-mode'); if (b) { b.textContent = MT.mode === 'pro' ? 'Pro' : 'Simple'; b.classList.toggle('or2', MT.mode === 'pro'); }
  const e = $('e-montage'); if (e) e.classList.toggle('mt-mode-pro', MT.mode === 'pro');
}
function mtEtatReseau() { const h = $('mt-horsligne'); if (h) h.classList.toggle('vu', navigator.onLine === false); }
const _mtRafraichirBase = mtRafraichir;
mtRafraichir = function () { _mtRafraichirBase(); mtMajMode(); mtEtatReseau(); };

/* service worker : le montage s'ouvre sans connexion */
if ('serviceWorker' in navigator && location.protocol !== 'file:') {
  // updateViaCache 'none' : le téléphone vérifie à chaque visite s'il existe une nouvelle version
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js', { scope: '/', updateViaCache: 'none' }).then(r => r.update && r.update().catch(() => {})).catch(() => {}); });
}

/* petits éléments communs */
const mtNote = t => el('p', { class: 'mt-note' }, t);
const mtTitre = t => el('strong', { style: 'font-size:13px' }, t);
function mtBouton(texte, fn, cls = 'btn') {
  const b = el('button', { class: cls, type: 'button' }, texte);
  b.onclick = async () => { if (b.disabled) return; b.disabled = true; const t0 = b.textContent; try { await fn(b); } catch (e) { console.error(e); toast(e.message || 'Échec.'); } finally { b.disabled = false; if (b.textContent === '…') b.textContent = t0; } };
  return b;
}
function mtChampTexte(val, surChange, ph) {
  const i = el('input', { value: val || '', placeholder: ph || '', class: 'mt-champ' }); let memo = false;
  i.addEventListener('input', () => { if (!memo) { mtMemo(); memo = true; } surChange(i.value); mtDessinerApercu(); });
  i.addEventListener('change', () => { memo = false; mtSauver(); mtDessinerFrise(); });
  return i;
}

/* ---------- clés (keyframes) ---------- */
function mtPanneauCles(type, o) {
  const ici = mtCleIci(type, o), nb = mtTempsCles(o).length;
  mtPanneau('Images clés',
    mtNote(nb ? `${nb} clé${nb > 1 ? 's' : ''}. Déplacez la tête de lecture, puis glissez, pincez ou réglez : la clé se crée ou se met à jour à cet instant.` : 'Posez une clé ici, avancez la tête de lecture, puis déplacez ou agrandissez l\'objet : il s\'animera entre les deux.'),
    el('div', { class: 'mt-puces' },
      el('button', { class: 'mt-puce on', type: 'button', onclick: () => { mtMemo(); mtPoserCle(type, o); mtApresChangement(); mtPanneauCles(type, o); } }, ici ? '◆ Mettre à jour la clé ici' : '◆ Poser une clé ici'),
      ...(ici ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); mtRetirerCle(type, o); mtApresChangement(); mtPanneauCles(type, o); } }, 'Retirer cette clé')] : []),
      ...(nb ? [el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); delete o.kf; mtApresChangement(); mtPanneauCles(type, o); } }, 'Tout retirer')] : [])),
    ...(nb ? [mtTitre('Mouvement entre les clés'), mtPuces(MT_COURBES, ((o.kf && Object.values(o.kf)[0] || [])[1] || [])[2] || 'douce', k => mtCourbeCles(o, k))] : []),
    ...(['texte', 'element', 'incrustation', 'graphisme', 'clip'].includes(type) ? [mtCurseur('Opacité', 0, 1, 0.05, mtAvecKf(o, MT.t - mtDebutObjet(type, o), type).opacite ?? 1, v => Math.round(v * 100) + ' %', v => { if (mtAKf(o)) mtPoserCle(type, o, { ...mtAvecKf(o, MT.t - mtDebutObjet(type, o), type), opacite: v }); else o.opacite = v; })] : []),
    ...(type === 'clip' ? [mtCurseur('Angle', -180, 180, 1, mtAvecKf(o, MT.t - mtDebutObjet(type, o), type).angle || 0, v => v + '°', v => { if (mtAKf(o)) mtPoserCle(type, o, { ...mtAvecKf(o, MT.t - mtDebutObjet(type, o), type), angle: v }); else o.angle = v; })] : []),
    el('div', { class: 'mt-puces' }, el('button', { class: 'mt-puce', type: 'button', onclick: () => { const ts = mtTempsCles(o), d0 = mtDebutObjet(type, o), n = ts.find(t => d0 + t > MT.t + 0.05); if (n !== undefined) { MT.t = d0 + n; mtSuivreFrise(); mtCaler(); mtPanneauCles(type, o); } } }, 'Clé suivante ›'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { MT.t = mtDebutObjet(type, o); mtSuivreFrise(); mtLire(); } }, 'Voir')));
}

/* ---------- incrustations (image dans l'image, fond vert) ---------- */
async function mtAjouterIncrustation(f) {
  try {
    const m = await mtAjouterMedia(f, f.name);
    if (m.type === 'audio') { toast('Choisissez une vidéo ou une image.'); return; }
    mtMemo();
    const d = m.type === 'video' ? Math.min(m.duree, Math.max(2, mtDuree() - MT.t) || m.duree) : 4;
    const x = { id: mtId(), media: m.id, type: m.type, debut: MT.t, fin: MT.t + d, src_debut: 0, x: 0.72, y: 0.28, taille: 0.42, rotation: 0, opacite: 1,
                arrondi: 0.12, ombre: true, bord: false, bordCouleur: '#FFFFFF', cercle: false, volume: 1, muet: false, chroma: { actif: false, couleur: '#00B140', tolerance: 0.4, adoucir: 0.5 } };
    MT.proj.incrustations.push(x); MT.sel = { type: 'incrustation', id: x.id }; mtApresChangement(); mtPanneauIncrustation(x);
  } catch (e) { toast('Fichier illisible.'); }
}
function mtPanneauIncrustation(x) {
  mtPanneau('Incrustation',
    mtPuces({ rect: 'Rectangle', rond: 'Rond' }, x.cercle ? 'rond' : 'rect', k => { x.cercle = k === 'rond'; }),
    mtCurseur('Taille', 0.1, 1.2, 0.01, x.taille, v => Math.round(v * 100) + ' %', v => { x.taille = v; }),
    mtCurseur('Arrondi', 0, 1, 0.02, x.arrondi || 0, v => Math.round(v * 100) + ' %', v => { x.arrondi = v; }),
    mtCurseur('Opacité', 0.1, 1, 0.05, x.opacite ?? 1, v => Math.round(v * 100) + ' %', v => { x.opacite = v; }),
    mtBascule('Ombre', x.ombre, v => { x.ombre = v; }), mtBascule('Bordure', x.bord, v => { x.bord = v; }),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Bordure'), mtNuancier(x.bordCouleur, c => { x.bordCouleur = c; })),
    el('div', { class: 'mt-puces' }, ...[['Haut gauche', 0.28, 0.2], ['Haut droite', 0.72, 0.2], ['Bas gauche', 0.28, 0.78], ['Bas droite', 0.72, 0.78], ['Centre', 0.5, 0.5]].map(([n, px, py]) =>
      el('button', { class: 'mt-puce', type: 'button', onclick: () => { mtMemo(); x.x = px; x.y = py; mtApresChangement(); } }, n))),
    mtNote('Glissez et pincez l\'incrustation sur l\'aperçu. Rognez-la avec ses poignées sur la frise.'));
}
function mtPanneauChroma(x) {
  x.chroma = x.chroma || { actif: false, couleur: '#00B140', tolerance: 0.4, adoucir: 0.5 };
  const couleurs = { '#00B140': 'Vert', '#0047BB': 'Bleu', '#FFFFFF': 'Blanc', '#000000': 'Noir' };
  mtPanneau('Fond vert', mtBascule('Retirer la couleur de fond', x.chroma.actif, v => { x.chroma.actif = v; }),
    mtPuces(couleurs, x.chroma.couleur, k => { x.chroma.couleur = k; }),
    mtCurseur('Tolérance', 0, 1, 0.02, x.chroma.tolerance, v => Math.round(v * 100) + ' %', v => { x.chroma.tolerance = v; }),
    mtCurseur('Adoucir', 0, 1, 0.02, x.chroma.adoucir, v => Math.round(v * 100) + ' %', v => { x.chroma.adoucir = v; }),
    mtNote('Filmez la personne devant un tissu vert uni et bien éclairé. Augmentez la tolérance si du vert reste visible.'));
}

/* ---------- titres, bandeaux, formes, compteurs, graphiques ---------- */
function mtPanneauGraphismes() {
  const z = [];
  for (const [genre, d] of Object.entries(MT_GRAPHISMES)) {
    z.push(mtTitre(d.nom));
    z.push(el('div', { class: 'mt-puces' }, ...Object.entries(d.styles).map(([style, nom]) => el('button', { class: 'mt-puce', type: 'button', onclick: () => {
      mtMemo(); const g = mtNouveauGraphisme(genre, style, MT.t); MT.proj.graphismes.push(g); MT.sel = { type: 'graphisme', id: g.id }; mtApresChangement(); mtPanneauGraphisme(g);
    } }, nom))));
  }
  mtPanneau('Titres et animations', ...z, mtNote('Créés par Affiche+ · libres d\'usage dans vos vidéos.'));
}
function mtPanneauGraphisme(g) {
  const d = MT_GRAPHISMES[g.genre] || { styles: {} }, z = [mtPuces(d.styles, g.style, k => { g.style = k; })];
  if ('titre' in g) z.push(el('div', { class: 'mt-ligne' }, el('label', {}, 'Texte'), mtChampTexte(g.titre, v => { g.titre = v; })));
  if ('sous' in g) z.push(el('div', { class: 'mt-ligne' }, el('label', {}, 'Ligne 2'), mtChampTexte(g.sous, v => { g.sous = v; })));
  if (g.genre === 'compteur') z.push(el('div', { class: 'mt-ligne' }, el('label', {}, 'Nombre'), mtChampTexte(String(g.valeur), v => { g.valeur = +String(v).replace(/[^\d.-]/g, '') || 0; })),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Avant'), mtChampTexte(g.prefixe, v => { g.prefixe = v; }, 'ex. +')), el('div', { class: 'mt-ligne' }, el('label', {}, 'Après'), mtChampTexte(g.suffixe, v => { g.suffixe = v; }, 'ex. clients')));
  if (g.genre === 'barres') g.donnees.forEach((x, i) => z.push(el('div', { class: 'mt-ligne' }, mtChampTexte(x[0], v => { g.donnees[i][0] = v; }), mtChampTexte(String(x[1]), v => { g.donnees[i][1] = +v || 0; }))));
  if (g.genre === 'barres' && g.donnees.length < 6) z.push(el('button', { class: 'mini-lien', type: 'button', onclick: () => { mtMemo(); g.donnees.push(['D', 50]); mtApresChangement(); mtPanneauGraphisme(g); } }, '+ Une barre'));
  z.push(mtCurseur('Taille', 0.1, 1.5, 0.01, g.taille, v => Math.round(v * 100) + ' %', v => { g.taille = v; }));
  if (g.genre === 'fleche' || g.genre === 'forme') z.push(mtCurseur('Rotation', -180, 180, 1, g.rotation || 0, v => v + '°', v => { g.rotation = v; }));
  z.push(el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancier(g.couleur, c => { g.couleur = c; })), el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur 2'), mtNuancier(g.couleur2, c => { g.couleur2 = c; })));
  z.push(mtPuces(Object.fromEntries(Object.keys(MT_POLICES).map(k => [k, k])), g.police, k => { g.police = k; }));
  z.push(el('button', { class: 'btn', type: 'button', onclick: () => { MT.t = g.debut; mtSuivreFrise(); mtLire(); } }, 'Voir'));
  mtPanneau((d.nom || 'Animation'), ...z);
}

/* ---------- fonds animés ---------- */
function mtPanneauFonds() {
  const g = el('div', { class: 'mt-puces' }, ...Object.entries(MT_FONDS).map(([k, n]) => el('button', { class: 'mt-puce', type: 'button', onclick: () => {
    mtMemo(); const f = mtNouveauFond(4, k); const P = mtPlacement(); let pos = P.findIndex(x => MT.t < x.fin); pos = pos < 0 ? MT.proj.clips.length : pos + 1; if (!P.length) pos = 0;
    MT.proj.clips.splice(pos, 0, f); MT.sel = { type: 'clip', id: f.id }; mtApresChangement(); mtPanneauFond(f);
  } }, n)));
  mtPanneau('Fonds animés', g, mtNote('Un fond animé s\'ajoute comme un clip (pour un titre, une intro, un écran de fin). Créé par Affiche+ · libre d\'usage.'));
}
function mtPanneauFond(c) {
  mtPanneau('Fond animé', mtPuces(MT_FONDS, c.genre, k => { c.genre = k; }),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancier(c.couleur, v => { c.couleur = v; })),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur 2'), mtNuancier(c.couleur2, v => { c.couleur2 = v; })),
    mtCurseur('Durée', 0.5, 20, 0.1, c.duree, v => v.toFixed(1) + ' s', v => { c.duree = v; }));
}

/* ---------- effets sonores, studio son, pistes ---------- */
function mtPanneauEffets() {
  const z = el('div', { class: 'mt-puces' }, ...Object.entries(MT_EFFETS).map(([k, n]) => el('button', { class: 'mt-puce', type: 'button', onclick: async () => {
    try { const b = await mtSynthEffet(k); await mtAjouterSon(b, 'Effet ' + n.toLowerCase(), 'effet'); toast(`« ${n} » ajouté à la tête de lecture.`); } catch (e) { toast('Effet indisponible.'); }
  } }, '✦ ' + n)));
  mtPanneau('Effets sonores', z, mtNote('Créés par Affiche+ · libres d\'usage. L\'effet se place à la tête de lecture.'));
}
const _mtAjouterSonPrepareBase = mtAjouterSonPrepare;
mtAjouterSonPrepare = function (m, genre) {
  _mtAjouterSonPrepareBase(m, genre === 'effet' ? 'voix' : genre);
  const a = MT.proj.audios[MT.proj.audios.length - 1];
  if (genre === 'effet') { a.genre = 'effet'; a.debut = MT.t; a.volume = 0.8; }
};
function mtPanneauStudio() {
  const s = MT.proj.son; const f = v => (v > 0 ? '+' : '') + v + ' dB';
  const rafr = () => mtPanneauStudio();
  const ecoute = el('p', { class: 'mt-note' });
  mtPanneau('Studio son',
    mtTitre('Préréglage pour les voix'),
    mtPuces(Object.fromEntries(Object.entries(MT_PRESETS_SON).map(([k, v]) => [k, v.nom])), s.preset, k => { const r = MT_PRESETS_SON[k].r; Object.assign(s, JSON.parse(JSON.stringify(r)), { preset: k }); setTimeout(rafr, 0); }),
    mtCurseur('Réduire le bruit', 0, 1, 0.05, s.debruit || 0, v => Math.round(v * 100) + ' %', v => { s.debruit = v; s.preset = 'perso'; }),
    mtCurseur('Couper les graves', 0, 200, 5, s.passe_haut || 0, v => v ? v + ' Hz' : 'Non', v => { s.passe_haut = v; s.preset = 'perso'; }),
    mtCurseur('Graves', -12, 12, 1, s.eq.bas, f, v => { s.eq.bas = v; s.preset = 'perso'; }),
    mtCurseur('Médiums', -12, 12, 1, s.eq.med, f, v => { s.eq.med = v; s.preset = 'perso'; }),
    mtCurseur('Aigus', -12, 12, 1, s.eq.aigu, f, v => { s.eq.aigu = v; s.preset = 'perso'; }),
    mtBascule('Compresseur (voix régulière)', s.compresseur, v => { s.compresseur = v; }),
    mtBascule('Volume normalisé (≈ -14 LUFS)', s.normaliser, v => { s.normaliser = v; }),
    mtTitre('Volume des pistes'),
    ...[['clips', 'Vidéos'], ['incrustations', 'Incrustations'], ['voix', 'Voix off'], ['musique', 'Musique'], ['effet', 'Effets']].map(([k, n]) =>
      mtCurseur(n, 0, 2, 0.05, MT.proj.pistes[k] ?? 1, v => Math.round(v * 100) + ' %', v => { MT.proj.pistes[k] = v; })),
    mtBascule('Baisser la musique quand quelqu\'un parle', MT.proj.attenuation, v => { MT.proj.attenuation = v; }),
    mtBouton('Écouter 8 s traitées à partir d\'ici', async b => { b.textContent = 'Préparation…'; const d = await mtEcouterTraite(); ecoute.textContent = d ? `Lecture de ${d.toFixed(1)} s avec le traitement.` : ''; b.textContent = 'Écouter 8 s traitées à partir d\'ici'; }),
    ecoute, mtNote('Le traitement s\'applique à la vidéo exportée. Tout se calcule dans le téléphone.'));
}

/* ---------- voix de synthèse (ajoutée au panneau Voix off) ---------- */
const _mtPanneauVoixBase = mtPanneauVoix;
mtPanneauVoix = function () {
  _mtPanneauVoixBase();
  const p = $('mt-panneau'), ta = el('textarea', { 'aria-label': 'Texte à lire', placeholder: 'Écrivez le texte que la voix doit lire…' });
  let voix = 'Kore';
  p.append(el('hr', { style: 'border:0;border-top:1px solid var(--ligne);width:100%' }), mtTitre('Voix de synthèse'), ta,
    mtPuces(MT_VOIX_TTS, voix, k => { voix = k; }),
    mtBouton('Créer la voix', async b => {
      const t = ta.value.trim(); if (t.length < 2) { toast('Écrivez le texte à lire.'); return; }
      b.textContent = 'Création…'; const blob = await mtSyntheseVocale(t, voix); await mtAjouterSon(blob, 'Voix de synthèse', 'voix'); toast('Voix ajoutée à la tête de lecture.'); b.textContent = 'Créer la voix';
    }, 'btn or'),
    mtNote(mtCout('voix') + '. Voix prêtes à l\'emploi (pas de copie de la voix d\'une personne). Le français et l\'anglais sont les mieux prononcés.'));
};

/* ---------- outils IA (analyse dans le téléphone) ---------- */
function mtPanneauOutilsIA() {
  let seuil = -38, duree = 0.6, trouves = null, plans = null;
  const res = el('div', { class: 'mt-liste-ia' }), resP = el('p', { class: 'mt-note' });
  const majSil = () => {
    res.innerHTML = '';
    if (!trouves) return;
    const tot = trouves.reduce((s, [a, b]) => s + b - a, 0);
    res.append(mtNote(trouves.length ? `${trouves.length} silence${trouves.length > 1 ? 's' : ''} (${tot.toFixed(1)} s) :` : 'Aucun silence trouvé avec ces réglages.'));
    for (const [a, b] of trouves.slice(0, 30)) res.append(el('button', { class: 'mt-puce', type: 'button', onclick: () => { MT.t = a; mtSuivreFrise(); mtCaler(); } }, `${mtFmt(a)} → ${mtFmt(b)}`));
    if (trouves.length) res.append(el('button', { class: 'btn or', type: 'button', onclick: () => { mtMemo(); const r = mtCouperIntervalles(trouves); mtApresChangement(); toast(`${r.toFixed(1)} s de silence retirées. « Annuler » pour revenir.`); trouves = null; majSil(); } }, 'Retirer ces silences'));
  };
  mtPanneau('Outils IA',
    mtTitre('Supprimer les silences'),
    mtCurseur('Seuil', -60, -20, 1, seuil, v => v + ' dB', v => { seuil = v; }), mtCurseur('Au moins', 0.2, 3, 0.1, duree, v => v.toFixed(1) + ' s', v => { duree = v; }),
    mtBouton('Chercher les silences', async () => { trouves = await mtDetecterSilences(seuil, duree); majSil(); }), res,
    mtTitre('Changements de plan'),
    mtBouton('Chercher les changements de plan', async b => { b.textContent = 'Analyse…'; plans = await mtDetecterPlans(0.35, t => { resP.textContent = t; });
      resP.textContent = plans.length ? `${plans.length} changement${plans.length > 1 ? 's' : ''} : ${plans.map(mtFmt).join(', ')}` : 'Aucun changement de plan net.';
      b.textContent = 'Chercher les changements de plan';
      if (plans.length) resP.after(el('button', { class: 'btn or', type: 'button', onclick: ev => { mtMemo(); for (const t of [...plans].reverse()) mtScinderA(t); mtApresChangement(); toast('Clips scindés aux changements de plan.'); ev.currentTarget.remove(); } }, 'Scinder aux changements de plan'));
    }), resP,
    mtTitre('Montage par le texte'), mtNote('Barrez des phrases de la transcription pour couper les passages.'), el('button', { class: 'btn', type: 'button', onclick: mtPanneauTexteMontage }, 'Ouvrir la transcription'),
    mtTitre('Assistant'), el('button', { class: 'btn', type: 'button', onclick: mtPanneauAssistant }, 'Demander à l\'assistant'),
    mtNote('Silences, plans et recadrage sont calculés dans le téléphone : gratuits et sans Internet.'));
}
function mtPanneauTexteMontage() {
  const st = MT.proj.sous_titres;
  if (!st.segments.length) { mtPanneau('Montage par le texte', mtNote('Il faut d\'abord la transcription : créez les sous-titres automatiques.'), el('button', { class: 'btn or', type: 'button', onclick: mtPanneauSousTitres }, 'Créer les sous-titres')); return; }
  const barres = new Set(), liste = el('div', { class: 'mt-transcription' });
  for (const s of st.segments) {
    const b = el('button', { class: 'mt-phrase', type: 'button' }, el('span', { class: 'tc' }, mtFmt(s.debut)), ' ' + s.texte);
    b.onclick = () => { if (barres.has(s.id)) barres.delete(s.id); else barres.add(s.id); b.classList.toggle('barre', barres.has(s.id)); MT.t = s.debut + 0.01; mtSuivreFrise(); mtCaler(); maj(); };
    liste.append(b);
  }
  const go = el('button', { class: 'btn or', type: 'button', disabled: '' }, 'Couper les phrases barrées');
  const maj = () => { go.disabled = !barres.size; go.textContent = barres.size ? `Couper ${barres.size} phrase${barres.size > 1 ? 's' : ''}` : 'Couper les phrases barrées'; };
  go.onclick = () => { const iv = st.segments.filter(s => barres.has(s.id)).map(s => [s.debut, s.fin]); mtMemo(); const r = mtCouperIntervalles(iv); mtApresChangement(); toast(`${r.toFixed(1)} s coupées.`); mtPanneauTexteMontage(); };
  mtPanneau('Montage par le texte', mtNote('Touchez une phrase pour la barrer, puis coupez. Le découpage se fait par phrase (la transcription n\'a pas l\'heure de chaque mot).'), liste, go);
}

/* ---------- assistant ---------- */
MT.histoIA = [];
const MT_SUGGESTIONS = ['Supprime les silences', 'Fais une version de 60 secondes', 'Passe en format TikTok', 'Ajoute des transitions discrètes', 'Mets une musique sans couvrir la voix', 'Fais apparaître les mots importants', 'Retrouve le passage où l\'on parle du prix'];
function mtPanneauAssistant(demandeInit) {
  const ta = el('textarea', { 'aria-label': 'Votre demande', placeholder: 'Ex. : supprime les silences et fais une version de 30 secondes' }); ta.value = typeof demandeInit === 'string' ? demandeInit : '';
  const zone = el('div', { class: 'mt-liste-ia' });
  const sugg = el('div', { class: 'mt-puces' }, ...MT_SUGGESTIONS.map(t => el('button', { class: 'mt-puce', type: 'button', onclick: () => { ta.value = t; } }, t)));
  const envoyer = mtBouton('Envoyer', async b => {
    const demande = ta.value.trim(); if (demande.length < 3) { toast('Dites ce que vous voulez changer.'); return; }
    b.textContent = 'L\'assistant réfléchit…';
    let j;
    try { j = await mtAppelIA('/montage/assistant', { mode: 'commande', demande, resume: mtResume() }); }
    catch (e) {
      // sans Internet ou sans IA : les demandes simples sont comprises dans le téléphone
      const loc = mtCommandeLocale(demande);
      if (!loc.length) throw e;
      j = { message: 'Compris sans Internet :', actions: loc }; toast(e.message + ' Demande comprise dans le téléphone.');
    }
    b.textContent = 'Envoyer'; MT.histoIA.unshift({ demande, message: j.message, n: j.actions.length });
    mtMontrerActions(zone, j.message, j.actions);
  }, 'btn or');
  const histo = MT.histoIA.length ? [mtTitre('Historique'), ...MT.histoIA.slice(0, 5).map(h => el('button', { class: 'mini-lien', type: 'button', onclick: () => { ta.value = h.demande; } }, `« ${h.demande} » → ${h.n} action${h.n > 1 ? 's' : ''}`))] : [];
  mtPanneau('Assistant', ta, sugg, envoyer, mtNote(mtCout('assistant') + '. Les changements s\'affichent avant d\'être appliqués, et « Annuler » revient en arrière.'), zone, ...histo);
}
function mtMontrerActions(zone, message, actions) {
  zone.innerHTML = '';
  if (message) zone.append(el('p', { class: 'mt-bulle' }, message));
  if (!actions.length) { zone.append(mtNote('Aucune modification proposée.')); return; }
  const coches = actions.map(a => { const i = el('input', { type: 'checkbox' }); i.checked = true; zone.append(el('label', { class: 'mt-ligne', style: 'gap:10px' }, i, mtDecrireAction(a))); return i; });
  const etat = mtNote('');
  zone.append(mtBouton('Appliquer', async b => {
    const choisies = actions.filter((a, k) => coches[k].checked); b.textContent = 'Application…';
    const notes = await mtAppliquerActions(choisies, t => { etat.textContent = t + '…'; });
    etat.textContent = notes.length ? notes.join(' ') : 'Appliqué. « Annuler » pour revenir en arrière.'; b.remove(); mtSuivreFrise(); mtCaler();
  }, 'btn or'), etat);
}
/* compréhension locale des demandes simples (sans Internet) */
function mtCommandeLocale(d) {
  d = d.toLowerCase(); const a = [];
  if (/silence/.test(d)) a.push({ type: 'supprimer_silences', seuil_db: -38, duree_min: 0.6 });
  const m = d.match(/(\d+)\s*(s\b|sec|seconde)/); if (/version|court|raccourci|dur/.test(d) && m) a.push({ type: 'version_courte', duree: +m[1] });
  if (/tiktok|vertical|statut|reels|shorts/.test(d)) a.push({ type: 'format', format: '9:16' });
  else if (/youtube|horizontal|paysage/.test(d)) a.push({ type: 'format', format: '16:9' });
  else if (/carr/.test(d)) a.push({ type: 'format', format: '1:1' });
  else if (/instagram|portrait/.test(d)) a.push({ type: 'format', format: '4:5' });
  if (/transition/.test(d)) a.push({ type: 'ajouter_transition', transition: /zoom/.test(d) ? 'zoom' : /gliss/.test(d) ? 'glisse' : 'fondu', duree: /discr/.test(d) ? 0.3 : 0.5 });
  if (/musique/.test(d)) a.push({ type: 'musique', ambiance: /dynam|énerg|energ/.test(d) ? 'lancement' : 'message', volume: 0.45, attenuation: true });
  if (/plan/.test(d)) a.push({ type: 'scinder_plans' });
  if (/recadr|visage|sujet/.test(d)) a.push({ type: 'recadrer_sujet' });
  return a;
}

/* ---------- montage par objectif ---------- */
function mtPanneauObjectif() {
  let choix = MT.proj.objectif || 'publicite';
  const detail = el('div');
  const dessiner = () => {
    const o = MT_OBJECTIFS[choix];
    detail.replaceChildren(mtNote(`Structure : ${o.structure.join(' → ')}. Durée visée : ${o.duree < 60 ? o.duree + ' s' : Math.round(o.duree / 60) + ' min'}. Plans d'environ ${o.rythme} s.`));
  };
  const etat = mtNote(''), zone = el('div', { class: 'mt-liste-ia' });
  mtPanneau('Montage par objectif',
    mtPuces(Object.fromEntries(Object.entries(MT_OBJECTIFS).map(([k, v]) => [k, v.nom])), choix, k => { choix = k; MT.proj.objectif = k; dessiner(); }), detail,
    mtBouton('Montage automatique (IA)', async b => {
      if (!MT.proj.clips.length) { toast('Ajoutez d\'abord vos vidéos (rushes).'); return; }
      b.textContent = 'Préparation…'; const o = MT_OBJECTIFS[choix];
      try {
        const j = await mtAppelIA('/montage/assistant', { mode: 'auto', demande: `Objectif : ${o.nom}.`, resume: mtResume({ nom: o.nom, structure: o.structure, duree_visee: o.duree, rythme_s: o.rythme, transition: o.transition, musique: o.musique }) });
        mtMontrerActions(zone, j.message || 'Première version proposée :', j.actions);
      } catch (e) { etat.textContent = e.message + ' Vous pouvez utiliser « Sans IA ».'; }
      b.textContent = 'Montage automatique (IA)';
    }, 'btn or'),
    mtNote(mtCout('assistant') + '. Les rushes restent dans le téléphone : seuls leurs durées et la transcription sont envoyés.'),
    el('button', { class: 'btn', type: 'button', onclick: async () => { mtMemo(); const suite = mtMontageAutoLocal(choix); await mtAppliquerActions(suite, null, true); toast('Règles de l\'objectif appliquées (sans IA). « Annuler » pour revenir.'); } }, 'Sans IA : appliquer les règles'),
    etat, zone);
  dessiner();
}

/* ---------- sous-titres : langues et IA (ajouté au panneau Sous-titres) ---------- */
const _mtPanneauSousTitresBase = mtPanneauSousTitres;
mtPanneauSousTitres = function () {
  _mtPanneauSousTitresBase();
  const st = MT.proj.sous_titres, p = $('mt-panneau'); if (!st.segments.length) return;
  const langues = { '': 'Original', en: 'Anglais', fr: 'Français', ha: 'Haoussa', ar: 'Arabe' };
  const dispo = Object.fromEntries(Object.entries(langues).filter(([k]) => !k || (st.versions && st.versions[k])));
  const avert = mtNote('');
  p.append(el('hr', { style: 'border:0;border-top:1px solid var(--ligne);width:100%' }), mtTitre('Langue affichée'),
    mtPuces(dispo, st.langue || '', k => { st.langue = k || null; setTimeout(mtPanneauSousTitres, 0); }),
    mtTitre('Traduire'),
    el('div', { class: 'mt-puces' }, ...['en', 'fr', 'ha', 'ar'].map(k => mtBouton(langues[k], async () => { const a = await mtSousTitresIA('traduire', k); avert.textContent = a || `Traduction en ${langues[k].toLowerCase()} prête.`; setTimeout(mtPanneauSousTitres, 1500); }, 'mt-puce'))),
    el('div', { class: 'mt-puces' },
      mtBouton('Corriger l\'orthographe', async () => { await mtSousTitresIA('corriger'); avert.textContent = 'Orthographe corrigée.'; }, 'mt-puce'),
      mtBouton('Mots importants en couleur', async () => { await mtSousTitresIA('importants'); avert.textContent = 'Mots importants mis en valeur.'; }, 'mt-puce')),
    avert, mtNote(mtCout('sous_titres_ia') + ' par opération. Haoussa et arabe : relisez, la qualité n\'est pas garantie. Le zarma n\'est pas proposé pour l\'instant.'),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancier(st.couleur || '#F4B740', c => { st.couleur = c; })));
};

/* ---------- ma marque ---------- */
function mtPanneauKit() {
  const k = mtKit(), brut = (() => { try { return JSON.parse(localStorage.getItem('mt-kit') || '{}'); } catch (e) { return {}; } })();
  const maj = (cle, v) => { brut[cle] = v; mtSauverKit(brut); };
  mtPanneau('Ma marque',
    mtNote(k.nom ? `Repris de « Mes infos » : ${k.nom}${k.logo ? ' (avec logo)' : ''}.` : 'Remplissez « Mes infos » (nom, logo, couleurs) pour qu\'ils soient repris ici.'),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur'), mtNuancierKit(k.principale, c => maj('principale', c))),
    el('div', { class: 'mt-ligne' }, el('label', {}, 'Couleur 2'), mtNuancierKit(k.accent, c => maj('accent', c))),
    mtTitre('Police'), mtPucesKit(Object.fromEntries(Object.keys(MT_POLICES).map(x => [x, x])), k.police, v => maj('police', v)),
    mtTitre('Générique d\'ouverture'), mtPucesKit({ aucun: 'Aucun', ...MT_GRAPHISMES.titre.styles }, k.intro, v => maj('intro', v)),
    mtTitre('Bandeau'), mtPucesKit(MT_GRAPHISMES.bandeau.styles, k.bandeau, v => maj('bandeau', v)),
    mtTitre('Musique d\'identité'), mtPucesKit({ '': 'Aucune', lancement: 'Énergique', message: 'Douce', guide: 'Calme', appli: 'Moderne', explication: 'Légère' }, k.musique, v => maj('musique', v)),
    el('label', { class: 'mt-ligne', style: 'gap:10px' }, (() => { const i = el('input', { type: 'checkbox' }); i.checked = !!k.outro; i.onchange = () => maj('outro', i.checked); return i; })(), 'Écran de fin avec logo et contact'),
    mtBouton('Appliquer ma marque à ce montage', async () => { await mtAppliquerKit(); toast('Votre marque est appliquée. « Annuler » pour revenir.'); }, 'btn or'));
}
function mtNuancierKit(actuel, f) { const z = el('div', { class: 'mt-couleurs' }); for (const c of MT_COULEURS) { const b = el('button', { type: 'button', class: c === actuel ? 'on' : '', onclick: () => { f(c); z.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); } }); b.style.background = c; z.append(b); } return z; }
function mtPucesKit(opts, actuel, f) { const z = el('div', { class: 'mt-puces' }); for (const [k, v] of Object.entries(opts)) z.append(el('button', { class: 'mt-puce' + (k === actuel ? ' on' : ''), type: 'button', onclick: ev => { f(k); z.querySelectorAll('.mt-puce').forEach(b => b.classList.toggle('on', b === ev.currentTarget)); } }, v)); return z; }

/* ---------- projet : statut, versions, commentaires, fichier, copies légères ---------- */
function mtPanneauProjet() {
  const p = MT.proj;
  const lourdes = [...new Set(p.clips.concat(p.incrustations).map(c => c.media).filter(Boolean))].map(id => MT.medias.get(id)).filter(mtVideoLourde);
  const prox = el('p', { class: 'mt-note' });
  mtPanneau('Projet',
    mtTitre('Statut'), mtPuces(MT_STATUTS, p.statut || 'brouillon', k => { p.statut = k; if (k === 'valide') { p.valide_le = Date.now(); } }),
    el('div', { class: 'mt-puces' }, el('button', { class: 'mt-puce', type: 'button', onclick: mtPanneauCommentaires }, `💬 Commentaires (${(p.commentaires || []).filter(c => !c.fait).length})`),
      el('button', { class: 'mt-puce', type: 'button', onclick: mtPanneauVersions }, `Versions (${(p.versions || []).length})`)),
    mtTitre('Partager le projet (fichier .affplus)'),
    el('div', { class: 'mt-puces' },
      mtBouton('Avec les médias', async b => { b.textContent = 'Préparation…'; const z = await mtExporterProjet(true); mtTelecharger(z, `${p.nom}.affplus`); b.textContent = 'Avec les médias'; toast(`Fichier prêt (${(z.size / 1e6).toFixed(1)} Mo).`); }, 'mt-puce'),
      mtBouton('Projet seul (léger)', async () => { const z = await mtExporterProjet(false); mtTelecharger(z, `${p.nom}.affplus`); }, 'mt-puce'),
      el('button', { class: 'mt-puce', type: 'button', onclick: () => $('mt-fichier-projet').click() }, 'Ouvrir un fichier')),
    mtNote('Envoyez le fichier (WhatsApp, e-mail) au responsable : il l\'ouvre dans Affiche+, commente et valide, puis vous le renvoie. La collaboration en direct n\'est pas possible ici (il faudrait un stockage en ligne, par exemple Cloudflare R2, à brancher plus tard).'),
    ...(lourdes.length ? [mtTitre('Vidéos lourdes'), mtNote(`${lourdes.length} vidéo${lourdes.length > 1 ? 's' : ''} en haute définition : créez des copies légères pour un aperçu fluide (l'export utilise toujours l'original).`),
      mtBouton('Créer les copies légères', async b => { let i = 0; for (const m of lourdes) { i++; await mtCreerProxy(m, q => { prox.textContent = `Copie ${i} / ${lourdes.length} : ${Math.round(q * 100)} %`; }); } prox.textContent = 'Copies légères prêtes.'; mtCaler(); }), prox] : []));
}
function mtPanneauVersions() {
  const p = MT.proj, nom = el('input', { placeholder: 'Nom de la version (ex. Avant validation)', class: 'mt-champ' });
  mtPanneau('Versions', el('div', { class: 'mt-ligne' }, nom, el('button', { class: 'mt-b or', type: 'button', onclick: () => { mtInstantane(nom.value.trim()); mtPanneauVersions(); toast('Version enregistrée.'); } }, 'Enregistrer')),
    ...(p.versions || []).map(v => el('div', { class: 'mt-ligne' }, el('span', { style: 'flex:1' }, `${v.nom} · ${new Date(v.date).toLocaleString('fr-FR')}`),
      el('button', { class: 'mt-b', type: 'button', onclick: () => { if (confirm('Revenir à cette version ? (« Annuler » reste possible)')) { mtRestaurerVersion(v.id); mtFermerPanneau(); } } }, 'Revenir'))),
    mtNote(`Historique : ${MT.histo.length} modification${MT.histo.length > 1 ? 's' : ''} annulable${MT.histo.length > 1 ? 's' : ''} pendant cette séance.`));
}
function mtPanneauCommentaires() {
  const p = MT.proj, ta = el('textarea', { placeholder: `Commentaire à ${mtFmt(MT.t)}…` }), auteur = el('input', { class: 'mt-champ', placeholder: 'Votre nom (facultatif)' });
  try { auteur.value = localStorage.getItem('mt-auteur') || ''; } catch (e) {}
  mtPanneau('Commentaires', ta, auteur,
    el('button', { class: 'btn or', type: 'button', onclick: () => { if (!ta.value.trim()) return; try { localStorage.setItem('mt-auteur', auteur.value.trim()); } catch (e) {} mtAjouterCommentaire(ta.value.trim(), auteur.value.trim()); mtPanneauCommentaires(); } }, `Ajouter à ${mtFmt(MT.t)}`),
    ...(p.commentaires || []).map(c => el('div', { class: 'mt-com-l' + (c.fait ? ' fait' : '') },
      el('button', { class: 'mini-lien', type: 'button', onclick: () => { MT.t = c.t; mtSuivreFrise(); mtCaler(); } }, mtFmt(c.t)),
      el('span', {}, `${c.auteur ? c.auteur + ' : ' : ''}${c.texte}`),
      el('button', { class: 'mt-b', type: 'button', onclick: () => { mtMemo(); c.fait = !c.fait; mtApresChangement(); mtPanneauCommentaires(); } }, c.fait ? 'Rouvrir' : 'Fait'))),
    mtNote('Les commentaires voyagent avec le fichier .affplus.'));
}
async function mtImporterProjetUI(f) {
  try { const r = await mtImporterProjet(f); toast(r.manque ? `Projet ouvert : ${r.manque} média${r.manque > 1 ? 's' : ''} manquant${r.manque > 1 ? 's' : ''}.` : 'Projet ouvert.'); await mtOuvrir(r.projet); }
  catch (e) { toast(e.message); }
}

/* ---------- déclinaisons en série ---------- */
function mtPanneauSerie() {
  const opts = { v60: true, extraits: true, st_fr: true, st_ha: false, miniature: true, texte: true };
  const noms = { v60: 'Version de 60 s', extraits: '3 extraits de 30 s', st_fr: 'Version sous-titrée en français', st_ha: 'Version sous-titrée en haoussa', miniature: 'Miniature (image)', texte: 'Texte de publication' };
  const zone = el('div', { class: 'mt-liste-ia' }), etat = mtNote(''), barre = el('div', { class: 'mt-progres' }, el('div', {}));
  const coches = Object.entries(noms).map(([k, n]) => { const i = el('input', { type: 'checkbox' }); i.checked = opts[k]; i.onchange = () => { opts[k] = i.checked; }; return el('label', { class: 'mt-ligne', style: 'gap:10px' }, i, n); });
  const go = mtBouton('Lancer les déclinaisons', async b => {
    b.textContent = 'Préparation…'; zone.innerHTML = '';
    const D = mtDuree(), st = MT.proj.sous_titres; let ia = null;
    if ((opts.extraits || opts.v60 || opts.texte) && st.segments.length) { try { ia = await mtAppelIA('/montage/assistant', { mode: 'serie', resume: mtResume() }); } catch (e) { etat.textContent = e.message + ' Choix automatique dans le téléphone.'; } }
    const extraits = (ia && ia.extraits && ia.extraits.length) ? ia.extraits : [0.1, 0.4, 0.7].map(k => [Math.max(0, D * k - 15), Math.min(D, D * k + 15)]).filter(([a, b2]) => b2 - a > 3);
    const file = [];
    if (opts.v60 && D > 62) file.push(['Version 60 s', p => { if (ia && ia.version_60 && ia.version_60.length) mtGarderIntervalles(ia.version_60); else mtVersionCourte(60); }]);
    if (opts.extraits) extraits.slice(0, 3).forEach(([a, b2], i) => file.push([`Extrait ${i + 1}`, () => mtGarderIntervalles([[a, b2]])]));
    if (opts.st_fr && st.segments.length) file.push(['Sous-titrée (français)', p => { p.sous_titres.langue = (p.sous_titres.versions && p.sous_titres.versions.fr) ? 'fr' : null; }]);
    if (opts.st_ha && st.segments.length) {
      if (!(st.versions && st.versions.ha)) { b.textContent = 'Traduction en haoussa…'; try { await mtSousTitresIA('traduire', 'ha'); } catch (e) { etat.textContent = 'Haoussa : ' + e.message; } }
      if (MT.proj.sous_titres.versions && MT.proj.sous_titres.versions.ha) file.push(['Sous-titrée (haoussa)', p => { p.sous_titres.langue = 'ha'; }]);
    }
    let i = 0;
    for (const [nom, modif] of file) {
      i++; b.textContent = `${nom} (${i} / ${file.length})…`;
      const res = await mtExporterVariante(modif, { hauteur: 720, mention: !!(MT.regles && MT.regles.comptes), progres: q => { barre.firstChild.style.width = Math.round(((i - 1 + q) / file.length) * 100) + '%'; } });
      zone.append(el('div', { class: 'mt-ligne' }, el('span', { style: 'flex:1' }, `${nom} · ${(res.blob.size / 1e6).toFixed(1)} Mo`), el('button', { class: 'mt-b or', type: 'button', onclick: () => mtTelecharger(res.blob, `${MT.proj.nom} - ${nom}.${res.type === 'video/webm' ? 'webm' : 'mp4'}`) }, 'Enregistrer')));
    }
    if (opts.miniature) { const png = await mtMiniature(ia && ia.titre_miniature); zone.append(el('div', { class: 'mt-ligne' }, el('img', { src: URL.createObjectURL(png), style: 'width:72px;border-radius:6px' }), el('span', { style: 'flex:1' }, 'Miniature'), el('button', { class: 'mt-b or', type: 'button', onclick: () => mtTelecharger(png, `${MT.proj.nom} - miniature.png`) }, 'Enregistrer'))); }
    if (opts.texte) {
      const t = (ia && ia.texte_publication) || `${MT.proj.nom}\n\n${(mtKit().nom ? mtKit().nom + ' · ' : '')}${mtKit().telephone || ''}`.trim();
      const ta = el('textarea'); ta.value = t; zone.append(mtTitre('Texte de publication'), ta, el('button', { class: 'mini-lien', type: 'button', onclick: () => { navigator.clipboard && navigator.clipboard.writeText(ta.value); toast('Texte copié.'); } }, 'Copier'));
    }
    barre.firstChild.style.width = '100%'; b.textContent = 'Relancer les déclinaisons'; etat.textContent = etat.textContent || 'Déclinaisons prêtes. Votre montage n\'a pas changé.';
  }, 'btn or');
  mtPanneau('Déclinaisons en série', ...coches, go, barre, etat, zone,
    mtNote((MT.regles && MT.regles.comptes ? `Choix des extraits par l'IA : ${MT_COUTS.assistant} points ; traduction : ${MT_COUTS.sous_titres_ia} point. ` : '') + 'Les vidéos sont fabriquées l\'une après l\'autre dans votre téléphone.'));
}
