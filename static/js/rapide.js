/* Affiche+ · gain de temps : dictée, nouvelle version, affiches récentes, kit WhatsApp,
   code QR, partage depuis WhatsApp, occasions du calendrier, formats automatiques.
   Utilise les fonctions globales de la page ($, el, S, toast, aller…). */

/* ================= 1. Dictée ================= */
const V = { reco: null, ecoute: false, base: '', enreg: null, morceaux: [], suite: null, remplacer: false, langue: 'fr' };
const RECO = window.SpeechRecognition || window.webkitSpeechRecognition;

function ouvrirDictee(suite, remplacer) {
  if (!S && suite !== 'demande') { toast('Choisissez d\'abord un modèle.'); return; }
  V.suite = suite || 'verif'; V.remplacer = !!remplacer; V.langue = 'fr';
  $('dic-texte').value = ''; $('dic-erreur').innerHTML = '';
  $('dic-remplacer').checked = V.remplacer;
  $('dic-remplacer').parentElement.style.display = V.suite === 'demande' ? 'none' : '';
  $('dic-ok').textContent = V.suite === 'demande' ? 'Proposer mon affiche' : V.suite === 'chat' ? 'Envoyer à l\'assistant' : 'Remplir l\'affiche';
  $('dic-remplacer').parentElement.style.display = ['demande', 'chat'].includes(V.suite) ? 'none' : '';
  $('dic-exemple').textContent = exempleDictee();
  const seg = $('dic-langue'); seg.innerHTML = '';
  const langues = [['fr', 'Français']].concat(CAPA.dictee_langues ? [['ha', 'Haoussa'], ['dje', 'Zarma']] : []);
  seg.style.display = langues.length > 1 ? '' : 'none';
  seg.style.gridTemplateColumns = `repeat(${langues.length},1fr)`;
  langues.forEach(([c, t]) => seg.append(el('button', { type: 'button', class: c === 'fr' ? 'on' : '', onclick: () => { arreterDictee(); V.langue = c; seg.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.textContent === t)); majMicro(); } }, t)));
  majMicro();
  $('feuille-dictee').classList.add('ouverte');
}
function fermerDictee() { arreterDictee(); $('feuille-dictee').classList.remove('ouverte'); }
function exempleDictee() {
  if (V.suite === 'chat') return 'Par exemple : « Mets le titre en jaune et déplace le logo en haut à droite »';
  if (V.suite === 'demande') return 'Par exemple : « Ouverture de ma boutique à Maradi samedi, 10 % de remise, appelez le 96 00 00 00 »';
  const ex = S.m.champs.filter(c => c.requis && c.exemple).slice(0, 4).map(c => c.exemple);
  return ex.length ? `Par exemple : « ${ex.join(', ')} »` : '';
}
function majMicro() {
  const b = $('dic-micro'), dispo = (V.langue === 'fr' && RECO) || (window.MediaRecorder && CAPA.dictee_langues);
  b.classList.toggle('actif', V.ecoute);
  $('dic-etat').textContent = V.ecoute ? (V.enreg ? 'J\'écoute… touchez pour terminer' : 'J\'écoute… parlez naturellement')
    : dispo ? 'Touchez le micro et dites tout ce qui doit figurer sur l\'affiche'
    : 'Votre navigateur ne sait pas écouter ici : utilisez le micro de votre clavier dans la zone ci-dessous.';
  b.disabled = !dispo;
}
function basculerDictee() { V.ecoute ? arreterDictee() : demarrerDictee(); }
function demarrerDictee() {
  $('dic-erreur').innerHTML = '';
  if (V.langue === 'fr' && RECO) {
    const r = new RECO(); V.reco = r;
    r.lang = 'fr-FR'; r.continuous = true; r.interimResults = true;
    V.base = $('dic-texte').value.trim();
    r.onresult = ev => {
      let fini = '', provisoire = '';
      for (let i = 0; i < ev.results.length; i++) (ev.results[i].isFinal ? (fini += ev.results[i][0].transcript + ' ') : (provisoire += ev.results[i][0].transcript));
      $('dic-texte').value = [V.base, fini + provisoire].filter(Boolean).join(' ').replace(/\s+/g, ' ').trim();
    };
    r.onerror = ev => { if (ev.error === 'not-allowed') erreurDictee('Autorisez le micro pour Affiche+ dans votre navigateur.'); else if (ev.error !== 'no-speech' && ev.error !== 'aborted') erreurDictee('Le micro s\'est arrêté. Touchez-le pour continuer.'); };
    r.onend = () => { V.ecoute = false; V.reco = null; majMicro(); };
    try { r.start(); V.ecoute = true; } catch (e) { erreurDictee('Micro indisponible.'); }
    majMicro(); return;
  }
  // enregistrement envoyé au serveur (langues nationales, ou téléphone sans reconnaissance vocale)
  navigator.mediaDevices.getUserMedia({ audio: true }).then(flux => {
    const types = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus', ''];
    const type = types.find(t => !t || (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t)));
    const enr = new MediaRecorder(flux, type ? { mimeType: type, audioBitsPerSecond: 32000 } : undefined);
    V.enreg = enr; V.morceaux = [];
    enr.ondataavailable = e => e.data.size && V.morceaux.push(e.data);
    enr.onstop = () => { flux.getTracks().forEach(t => t.stop()); envoyerEnregistrement(new Blob(V.morceaux, { type: enr.mimeType || 'audio/webm' })); };
    enr.start(); V.ecoute = true; majMicro();
    V.minuteur = setTimeout(() => arreterDictee(), 120000);
  }).catch(() => erreurDictee('Autorisez le micro pour Affiche+ dans votre navigateur.'));
}
function arreterDictee() {
  clearTimeout(V.minuteur);
  if (V.reco) try { V.reco.stop(); } catch (e) {}
  if (V.enreg && V.enreg.state === 'recording') V.enreg.stop();
  V.ecoute = false; majMicro();
}
async function envoyerEnregistrement(blob) {
  V.enreg = null;
  if (blob.size < 2000) { erreurDictee('Je n\'ai rien entendu. Réessayez plus près du téléphone.'); return; }
  $('dic-etat').textContent = 'Transcription…'; $('dic-micro').disabled = true;
  try {
    const fd = new FormData(); fd.append('audio', blob, 'dictee'); fd.append('langue', V.langue);
    const r = await (await fetch('/transcrire', { method: 'POST', body: fd })).json();
    if (!r.ok) throw new Error(r.error);
    $('dic-texte').value = [$('dic-texte').value.trim(), r.texte].filter(Boolean).join(' ');
  } catch (e) { erreurDictee(e.message || 'Transcription impossible.'); }
  finally { majMicro(); }
}
function erreurDictee(t) { $('dic-erreur').innerHTML = ''; $('dic-erreur').append(el('div', { class: 'erreur' }, t)); }
async function remplirParDictee() {
  arreterDictee();
  const texte = $('dic-texte').value.trim();
  if (texte.length < 6) { toast('Dites ou écrivez d\'abord vos informations.'); return; }
  if (V.suite === 'demande') { $('feuille-dictee').classList.remove('ouverte'); $('dem-texte').value = texte; proposerAffiche(); return; }
  if (V.suite === 'chat') { $('feuille-dictee').classList.remove('ouverte'); $('chat-texte').value = texte; envoyerChat(); return; }
  const b = $('dic-ok'); b.disabled = true; b.textContent = 'Je range vos informations…';
  try {
    const fd = new FormData(); fd.append('modele', S.m.id); fd.append('texte', texte);
    const r = await (await fetch('/extraire', { method: 'POST', body: fd })).json();
    if (!r.ok) throw new Error(r.error);
    const n = Object.keys(r.valeurs || {}).length;
    if (!n) throw new Error('Je n\'ai trouvé aucune information pour ce modèle. Précisez le titre, les prix, la date, le numéro…');
    if ($('dic-remplacer').checked) Object.assign(S.textes, r.valeurs); else garderSaisie(r.valeurs);
    S.remarques = r.remarques || [];
    sauverBrouillon();
    $('feuille-dictee').classList.remove('ouverte');
    toast(`${n} information${n > 1 ? 's' : ''} rangée${n > 1 ? 's' : ''} dans l'affiche`);
    if (V.suite === 'etapes') { afficherEtape(); planifierApercu(0); }
    else if (V.suite === 'version') { afficherVersion(); }
    else ouvrirVerif();
  } catch (e) { erreurDictee(e.message || 'Lecture impossible. Réessayez.'); }
  finally { b.disabled = false; b.textContent = 'Remplir l\'affiche'; }
}

/* ================= 2. Formats automatiques (prix, téléphones) ================= */
const RE_PRIX = /(prix|tarif|montant|participation|cout|coût|frais|promo_prix|ancien|nouveau)/i;
const RE_TEL = /(tel|t[ée]l[ée]phone|whatsapp|contact|numero|num[ée]ro|appel)/i;
function formaterTelephones(v) {
  return v.replace(/(?:\+?227[\s.-]?)?(\d{2})[\s.-]?(\d{2})[\s.-]?(\d{2})[\s.-]?(\d{2})(?!\d)/g, (m, a, b, c, d, i, tout) => {
    const avant = tout.slice(Math.max(0, i - 1), i);
    if (/\d/.test(avant)) return m;
    return `+227 ${a} ${b} ${c} ${d}`;
  });
}
function formaterPrix(v) {
  // « 7500f », « 12 500 F », « 5000 » → « 7 500 FCFA »… (appelé seulement pour un montant seul)
  const n = v.trim().replace(/\s*(f\s?cfa|cfa|francs?|f)\s*$/i, '').replace(/[\s.]/g, '').replace(',', '.');
  if (!/^\d+(\.\d+)?$/.test(n)) return v;
  return (+n).toLocaleString('fr-FR').replace(/\u202f|\u00a0/g, ' ') + ' FCFA';
}
document.addEventListener('focusout', ev => {
  const i = ev.target; if (!S || !i.id || !i.id.startsWith('f-') || !i.value) return;
  const cle = i.id.slice(2), c = typeof champ === 'function' ? champ(cle) : null; if (!c) return;
  const nom = cle + ' ' + (c.label || '');
  let v = i.value;
  if (RE_TEL.test(nom)) v = formaterTelephones(v);
  else if (RE_PRIX.test(nom) && /^\s*[\d\s.,]+\s*(f|fcfa|cfa|francs?)?\s*$/i.test(v)) v = formaterPrix(v);
  if (v !== i.value) { i.value = v; i.dispatchEvent(new Event('input')); }
});

/* ================= 3. Affiches récentes + nouvelle version ================= */
const MAX_RECENTES = 8;
async function lireRecentes() { try { return (await baseFaire('readonly', st => st.get('recentes'))) || []; } catch (e) { return []; } }
async function enregistrerRecente() {
  if (!S || !S.resultat) return;
  try {
    const vignette = await vignetteDe(S.resultat);
    const h = { id: Date.now(), quand: Date.now(), m: S.m.perso ? S.m : { id: S.m.id }, textes: { ...S.textes }, photos: { ...S.photos }, originaux: { ...(S.originaux || {}) },
      couleurs: { ...S.couleurs }, effets: S.effets, effetsChoisis: S.effetsChoisis, retouches: S.retouches || {}, calques: S.calques || [], lignes: S.lignes || {}, precisions: S.precisions, vignette };
    const liste = (await lireRecentes()).filter(x => !(x.m.id === h.m.id && JSON.stringify(x.textes) === JSON.stringify(h.textes)));
    liste.unshift(h);
    await baseFaire('readwrite', st => st.put(liste.slice(0, MAX_RECENTES), 'recentes'));
  } catch (e) {}
}
async function vignetteDe(url) {
  const bmp = await createImageBitmap(await (await fetch(url)).blob());
  const c = document.createElement('canvas'), k = 220 / bmp.width; c.width = 220; c.height = Math.round(bmp.height * k);
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
  return await new Promise(ok => c.toBlob(ok, 'image/jpeg', 0.8));
}
async function afficherRecentes() {
  const z = $('recentes'); if (!z) return; z.innerHTML = '';
  const liste = (await lireRecentes()).filter(h => h.m.perso || modeles.some(m => m.id === h.m.id));
  if (!liste.length) return;
  const rang = el('div', { class: 'recentes-rang' });
  liste.forEach(h => {
    const titre = Object.values(h.textes).find(v => String(v || '').trim()) || '';
    rang.append(el('button', { class: 'recente', type: 'button', onclick: () => refaire(h) },
      el('img', { src: URL.createObjectURL(h.vignette), alt: '' }),
      el('span', {}, String(titre).slice(0, 26)), el('small', {}, quandLisible(h.quand))));
  });
  z.append(el('div', { class: 'recentes-tete' }, el('span', { class: 'surtitre' }, 'Refaire une affiche récente'),
    el('span', { class: 'sous', style: 'font-size:12px' }, 'Tout est gardé : changez juste les prix ou la date')), rang);
}
function quandLisible(t) {
  const j = Math.floor((Date.now() - t) / 864e5);
  return j <= 0 ? 'aujourd\'hui' : j === 1 ? 'hier' : j < 7 ? `il y a ${j} jours` : new Date(t).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' });
}
function refaire(h) {
  const m = h.m.perso ? h.m : modeles.find(x => x.id === h.m.id); if (!m) return;
  if (S && aDesDonnees() && !S.resultat && !confirm('Remplacer l\'affiche en cours par celle-ci ?')) return;
  if (S) Object.values(S.urls).forEach(u => URL.revokeObjectURL(u));
  S = nouvelEtat(m);
  if (m.perso) enregistrerPerso(m);
  Object.assign(S, { textes: { ...h.textes }, couleurs: { ...h.couleurs }, effets: h.effets, effetsChoisis: h.effetsChoisis, retouches: h.retouches || {},
    calques: h.calques || [], lignes: h.lignes || {}, precisions: h.precisions || '', originaux: { ...(h.originaux || {}) } });
  for (const [k, b] of Object.entries(h.photos || {})) poserPhoto(k, b);
  nouvelleVersion();
}
/* champs qui changent d'une semaine à l'autre */
const RE_CHANGE = /(prix|tarif|montant|promo|reduc|réduc|remise|offre|date|jour|heure|horaire|mois|annee|année|edition|édition|periode|période|duree|durée|places|participation|j_|compte|nombre)/i;
function champsQuiChangent() {
  const tous = S.m.champs.filter(c => (S.textes[c.cle] || '').trim() || c.requis);
  const changent = tous.filter(c => RE_CHANGE.test(c.cle + ' ' + c.label) || /\d/.test(S.textes[c.cle] || '') && !RE_TEL.test(c.cle + ' ' + c.label));
  return changent.length ? changent : tous.slice(0, 4);
}
function nouvelleVersion() {
  if (!S) return;
  S.afficheId = null; S.payer = false; try { localStorage.removeItem('affiche-derniere'); } catch (e) {}
  S.resultat = null; S.verifie = false; S.verifs = 0; S.diag = null; S.decisions = {}; S.alertesVues = {};
  afficherVersion(); aller('e-version'); planifierApercuVersion();
}
function afficherVersion() {
  const z = $('version-champs'); z.innerHTML = '';
  $('version-nom').textContent = S.m.nom;
  champsQuiChangent().forEach(c => {
    const id = 'f-' + c.cle, long = c.max > 50;
    const i = el(long ? 'textarea' : 'input', { id, rows: long ? 2 : null, maxlength: 400, autocomplete: 'off', placeholder: c.exemple ? 'Ex : ' + c.exemple : '' });
    i.value = S.textes[c.cle] || '';
    i.addEventListener('input', () => { S.textes[c.cle] = i.value; sauverBrouillon(); planifierApercuVersion(); });
    z.append(el('div', { class: 'champ' }, el('label', { for: id }, c.label), i));
  });
}
let minuteurVersion = null;
function planifierApercuVersion() {
  clearTimeout(minuteurVersion);
  minuteurVersion = setTimeout(async () => {
    await rafraichirApercu();
    const cadre = $('version-apercu'); if (!S.apercuHtml || !cadre) return;
    cadre.querySelector('iframe').srcdoc = S.apercuHtml; ajusterCadre(cadre);
  }, 450);
}
function creerVersion() {
  const vides = S.m.champs.filter(c => c.requis && !(S.textes[c.cle] || '').trim());
  if (vides.length) { toast('À remplir : ' + vides.map(c => c.label).join(', ')); return; }
  telechargerDirect();
}

/* ================= 4. Kit WhatsApp : texte de publication + code QR ================= */
function texteSimple() {
  const t = S.textes, lignes = [];
  S.m.champs.forEach(c => { const v = (t[c.cle] || '').trim(); if (v && lignes.length < 7) lignes.push(v); });
  return lignes.join('\n');
}
async function ecrireLegende() {
  const z = $('legende-zone'), b = $('btn-legende');
  b.disabled = true; b.textContent = 'Claude écrit votre texte…'; z.innerHTML = '';
  let r = null;
  try { r = await (await fetch('/legende', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ modele: S.m.id, textes: S.textes }) })).json(); } catch (e) {}
  const textes = r && r.ok ? [['Statut et groupes WhatsApp', r.statut], ['Facebook', r.facebook]] : [['Texte à publier', texteSimple()]];
  textes.forEach(([titre, t]) => {
    const ta = el('textarea', { rows: 5, 'aria-label': titre }); ta.value = t;
    z.append(el('div', { class: 'legende' }, el('div', { class: 'tete' }, el('b', {}, titre),
      el('button', { class: 'copier', type: 'button', onclick: async () => { try { await navigator.clipboard.writeText(ta.value); toast('Texte copié : collez-le sous votre affiche.'); } catch (e) { ta.select(); document.execCommand('copy'); toast('Texte copié.'); } } }, 'Copier')), ta));
  });
  b.textContent = 'Réécrire le texte'; b.disabled = false;
}
function numeroWhatsApp() {
  const champs = S.m.champs.filter(c => RE_TEL.test(c.cle + ' ' + c.label)).map(c => S.textes[c.cle] || '');
  const sources = [...champs, ...Object.values((COMPTE && COMPTE.infos) || {})];
  for (const v of sources) {
    const d = String(v).replace(/[^\d+]/g, '');
    const m = d.match(/(?:\+?227)?(\d{8})/); if (m) return '227' + m[1];
  }
  return '';
}
async function ajouterCodeQR() {
  const defaut = numeroWhatsApp();
  const saisie = prompt('Numéro WhatsApp à ouvrir (ou adresse d\'un site, d\'une page Facebook) :', defaut ? '+' + defaut.replace(/^(\d{3})(\d{2})(\d{2})(\d{2})(\d{2})$/, '$1 $2 $3 $4 $5') : '+227 ');
  if (!saisie) return;
  let cible = saisie.trim();
  const chiffres = cible.replace(/[^\d]/g, '');
  if (!/[a-z]/i.test(cible) && chiffres.length >= 8) cible = 'https://wa.me/' + (chiffres.length === 8 ? '227' + chiffres : chiffres);
  else if (!/^https?:\/\//i.test(cible)) cible = 'https://' + cible;
  try {
    const blob = await (await fetch('/qr?texte=' + encodeURIComponent(cible))).blob();
    S.calques = calquesActifs();
    if (S.calques.length >= 12) { toast('12 éléments ajoutés au maximum.'); return; }
    let n = 1; while (S.calques.some(c => c.n === n)) n++;
    S.calques.push({ n, l: 0.2 });
    S.originaux = S.originaux || {}; S.originaux['calque_' + n] = blob;
    poserPhoto('calque_' + n, blob);
    toast('Code QR ajouté : faites-le glisser à sa place (un coin libre, assez grand pour être scanné).');
    chargerEditeur();
  } catch (e) { toast('Code QR impossible pour le moment.'); }
}

/* ================= 5. Reçu depuis WhatsApp (partage) ================= */
let PARTAGE = null;
(async () => {
  const cle = new URLSearchParams(location.search).get('partage'); if (!cle) return;
  history.replaceState(null, '', '/');
  try {
    const r = await (await fetch('/partage/' + cle)).json(); if (!r.ok) return;
    PARTAGE = { texte: r.texte || '', image: r.image ? await (await fetch(r.image)).blob() : null };
    afficherPartage();
  } catch (e) {}
})();
function afficherPartage() {
  const z = $('partage-recu'); if (!z || !PARTAGE) return; z.innerHTML = '';
  const image = PARTAGE.image ? el('img', { src: URL.createObjectURL(PARTAGE.image), alt: '' }) : null;
  z.append(el('div', { class: 'partage' }, image,
    el('div', { class: 'tx' }, el('strong', {}, PARTAGE.image ? 'Image reçue' : 'Message reçu'),
      el('span', {}, PARTAGE.image ? 'Choisissez un modèle ci-dessous : on y range ses informations.' : `« ${PARTAGE.texte.slice(0, 60)}${PARTAGE.texte.length > 60 ? '…' : ''} » · choisissez un modèle ci-dessous.`),
      PARTAGE.image ? el('button', { class: 'mini-lien', type: 'button', onclick: () => { const f = new File([PARTAGE.image], 'modele.jpg', { type: 'image/jpeg' }); PARTAGE = null; z.innerHTML = ''; ouvrirInspiration(); inspiChoisie(f); } }, 'Ou reproduire sa mise en page →') : null),
    el('button', { class: 'icone-btn', 'aria-label': 'Ignorer', onclick: () => { PARTAGE = null; z.innerHTML = ''; }, html: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>' })));
}
/* Affiche créée depuis Claude (connecteur) : lien /?mcp=… → ouverte dans l'éditeur */
(async () => {
  const cle = new URLSearchParams(location.search).get('mcp'); if (!cle) return;
  history.replaceState(null, '', '/');
  try {
    const r = await (await fetch('/mcp/editeur/' + encodeURIComponent(cle))).json();
    if (!r.ok) { toast(r.error || 'Ce lien a expiré.'); return; }
    for (let i = 0; i < 80 && !modeles.some(m => m.id === r.modele); i++) await new Promise(ok => setTimeout(ok, 250));
    if (!modeles.some(m => m.id === r.modele)) { toast('Modèle introuvable.'); return; }
    const photos = {};
    for (const [k, u] of Object.entries(r.photos || {})) {
      try {
        let b = await (await fetch(u)).blob();
        if (/svg/.test(b.type)) {  // drapeau : redessiné en PNG pour la création finale
          const img = new Image(); img.src = URL.createObjectURL(b); await img.decode();
          const cv = document.createElement('canvas'); cv.width = 1280; cv.height = 960; cv.getContext('2d').drawImage(img, 0, 0, 1280, 960);
          b = await new Promise(ok => cv.toBlob(ok, 'image/png'));
        }
        photos[k] = b;
      } catch (e) {}
    }
    refaire({ m: { id: r.modele }, textes: r.textes || {}, couleurs: r.couleurs || {}, retouches: r.retouches || {}, calques: r.calques || [], photos, originaux: { ...photos } });
  } catch (e) { toast('Impossible d\'ouvrir cette affiche.'); }
})();
/* après le choix du modèle, on remplit avec ce qui a été partagé */
function utiliserPartage() {
  if (!PARTAGE || !S) return false;
  const p = PARTAGE; PARTAGE = null; $('partage-recu').innerHTML = '';
  if (p.image) {
    ouvrirJointe();
    afficheChoisie({ files: [new File([p.image], 'affiche.jpg', { type: 'image/jpeg' })] }).then(() => lireAffiche());
  } else { ouvrirMessage(); $('msg-texte').value = p.texte; analyserMessage(); }
  return true;
}

/* ================= 6. Occasions du calendrier ================= */
// Fêtes religieuses : dates prévues, à un jour près selon la lune.
const OCCASIONS = [
  ['2026-12-18', 'Fête de la République', 'national'], ['2026-12-25', 'Noël', 'fete'], ['2027-01-01', 'Nouvel An', 'fete'],
  ['2027-02-08', 'Début du Ramadan', 'religion', true], ['2027-02-14', 'Saint-Valentin', 'promo'], ['2027-03-08', 'Journée de la femme', 'journee'],
  ['2027-03-10', 'Korité (Aïd el-Fitr)', 'religion', true], ['2027-04-24', 'Fête de la Concorde', 'national'], ['2027-05-01', 'Fête du Travail', 'national'],
  ['2027-05-13', 'Journée de la femme nigérienne', 'journee'], ['2027-05-17', 'Tabaski (Aïd el-Kébir)', 'religion', true],
  ['2027-06-06', 'Nouvel an musulman', 'religion', true], ['2027-08-03', 'Fête de l\'Indépendance', 'national'], ['2027-08-15', 'Mouloud', 'religion', true],
  ['2027-10-01', 'Rentrée scolaire', 'ecole'], ['2027-12-18', 'Fête de la République', 'national'], ['2027-12-25', 'Noël', 'fete'],
];
let OCCASION = null;
function afficherOccasions() {
  const z = $('occasions'); if (!z) return; z.innerHTML = '';
  const auj = new Date(); auj.setHours(0, 0, 0, 0);
  const proches = OCCASIONS.map(([d, nom, type, lune]) => ({ date: new Date(d + 'T00:00'), nom, type, lune }))
    .filter(o => o.date >= auj && (o.date - auj) / 864e5 <= 30).slice(0, 3);
  if (!proches.length) return;
  z.append(el('span', { class: 'surtitre' }, 'Bientôt · préparez votre affiche à l\'avance'),
    el('div', { class: 'occ-rang' }, ...proches.map(o => {
      const j = Math.round((o.date - auj) / 864e5);
      return el('button', { type: 'button', class: 'occ' + (OCCASION === o.nom ? ' on' : ''), onclick: () => choisirOccasion(o) },
        el('b', {}, o.nom), el('small', {}, (j === 0 ? 'aujourd\'hui' : j === 1 ? 'demain' : `dans ${j} jours`) + ' · ' + o.date.toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' }) + (o.lune ? ' (selon la lune)' : '')));
    })));
}
function choisirOccasion(o) {
  OCCASION = OCCASION === o.nom ? null : o.nom;
  afficherOccasions();
  if (OCCASION) toast(`« ${o.nom} » noté : choisissez un modèle.`);
}

/* ================= branchements sur la page ================= */
(function brancher() {
  // affiches récentes et occasions à l'accueil
  const repriseOrig = window.afficherReprise;
  window.afficherReprise = async function () { await repriseOrig(); afficherRecentes(); afficherOccasions(); afficherPartage(); };
  // après une création réussie : on garde l'affiche pour la refaire plus tard
  const observer = new MutationObserver(() => { if ($('e-resultat').classList.contains('actif') && S && S.resultat && S.resultat !== V.derniere) { V.derniere = S.resultat; enregistrerRecente(); majFrais(); $('legende-zone').innerHTML = ''; $('btn-legende').textContent = 'Écrire le texte de publication'; } });
  observer.observe($('e-resultat'), { attributes: true, attributeFilter: ['class'] });
  // modèle choisi : occasion et contenu partagé
  const choisirOrig = window.choisirModele;
  window.choisirModele = function (m) {
    choisirOrig(m);
    if (OCCASION && S && !(S.precisions || '').includes(OCCASION)) S.precisions = ((S.precisions || '') + ` Affiche pour ${OCCASION}.`).trim();
    utiliserPartage();
  };
  afficherRecentes(); afficherOccasions();
  setTimeout(() => { afficherRecentes(); }, 1500);
})();

/* ================= 7. Adapter l'affiche à un autre usage (même modèle) ================= */
const RE_GARDER = /(tel|t[ée]l[ée]phone|whatsapp|contact|numero|num[ée]ro|adresse|quartier|reseau|réseau|facebook|instagram|tiktok|site|web|mail|compte|marque|entreprise|etablissement|établissement|societe|société|logo_texte|nom_)/i;
const EXEMPLES_ADAPTATION = [
  'C\'est pour l\'ouverture de ma boulangerie : pains, croissants, gâteaux',
  'Même affiche pour recruter 3 vendeuses',
  'Promo spéciale Tabaski sur nos produits',
  'Annoncer une formation gratuite en informatique',
];
function ouvrirAdaptation(depuis) {
  if (!S) { toast('Choisissez d\'abord un modèle.'); return; }
  A_DEPUIS = depuis || 'etapes';
  $('adp-erreur').innerHTML = '';
  const z = $('adp-exemples'); z.innerHTML = '';
  EXEMPLES_ADAPTATION.forEach(t => z.append(el('button', { type: 'button', class: 'ex-puce', onclick: () => { $('adp-demande').value = t; $('adp-demande').focus(); } }, t)));
  $('feuille-adapter').classList.add('ouverte');
  setTimeout(() => $('adp-demande').focus(), 250);
}
let A_DEPUIS = 'etapes', AVANT_ADAPTATION = null;
function fermerAdaptation() { $('feuille-adapter').classList.remove('ouverte'); }
async function adapterAffiche() {
  const demande = $('adp-demande').value.trim();
  if (demande.length < 8) { $('adp-erreur').innerHTML = ''; $('adp-erreur').append(el('div', { class: 'erreur' }, 'Dites en une ou deux phrases à quoi doit servir l\'affiche.')); return; }
  const garder = $('adp-garder').checked ? S.m.champs.filter(c => RE_GARDER.test(c.cle + ' ' + c.label)).map(c => c.cle)
    .concat(Object.keys(S.textes).filter(k => RE_GARDER.test(k))) : [];
  const b = $('adp-ok'); b.disabled = true; b.textContent = 'Claude adapte votre affiche…';
  try {
    const r = await (await fetch('/adapter', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ modele: S.m.id, textes: S.textes, demande, garder: [...new Set(garder)], couleurs: $('adp-couleurs').checked }) })).json();
    if (!r.ok) throw new Error(r.error);
    AVANT_ADAPTATION = { textes: { ...S.textes }, couleurs: { ...S.couleurs }, effets: S.effets, effetsChoisis: S.effetsChoisis, precisions: S.precisions };
    S.textes = { ...S.textes, ...r.valeurs };
    for (const [k, v] of Object.entries(S.textes)) if (!String(v || '').trim()) delete S.textes[k];
    if (r.couleurs && r.couleurs.principale) Object.assign(S.couleurs, r.couleurs);
    S.precisions = `Usage de l'affiche : ${demande}`.slice(0, 400);
    S.resultat = null; S.verifie = false; S.verifs = 0; S.diag = null; S.decisions = {};
    fermerAdaptation();
    if (r.effets && r.effets.ambiance) { try { await choisirAmbiance(r.effets.ambiance, r.effets.elements ? { elements: r.effets.elements } : {}, false); } catch (e) {} }
    sauverBrouillon();
    afficherAdaptation(r);
    commencerEtapes(0);
    toast('Affiche adaptée : vérifiez chaque étape.');
  } catch (e) { $('adp-erreur').innerHTML = ''; $('adp-erreur').append(el('div', { class: 'erreur' }, e.message || 'Adaptation impossible.')); }
  finally { b.disabled = false; b.textContent = 'Adapter l\'affiche'; }
}
function afficherAdaptation(r) {
  const z = $('adapte-info'); z.innerHTML = '';
  const photo = cle => { const p = S.m.photos.find(x => x.cle === cle); return p ? p.label : cle; };
  const lignes = [
    ...(r.a_completer || []).map(t => el('li', {}, t)),
    ...(r.photos || []).map(p => el('li', {}, el('b', {}, photo(p.cle) + ' : '), p.conseil)),
  ];
  z.append(el('div', { class: 'adapte' },
    el('div', { class: 'tete' }, el('strong', {}, r.titre || 'Affiche adaptée'),
      AVANT_ADAPTATION ? el('button', { class: 'mini-lien', type: 'button', onclick: annulerAdaptation }, 'Annuler l\'adaptation') : null),
    r.compris ? el('p', {}, r.compris) : null,
    lignes.length ? el('span', { class: 'surtitre', style: 'margin-top:4px' }, 'À compléter') : null,
    lignes.length ? el('ul', {}, ...lignes) : null,
    el('button', { class: 'mini-lien', type: 'button', onclick: () => { z.innerHTML = ''; } }, 'Masquer')));
}
function annulerAdaptation() {
  if (!AVANT_ADAPTATION) return;
  Object.assign(S, { textes: AVANT_ADAPTATION.textes, couleurs: AVANT_ADAPTATION.couleurs, effets: AVANT_ADAPTATION.effets,
    effetsChoisis: AVANT_ADAPTATION.effetsChoisis, precisions: AVANT_ADAPTATION.precisions });
  AVANT_ADAPTATION = null; $('adapte-info').innerHTML = '';
  sauverBrouillon(); afficherEtape(); planifierApercu(0);
  toast('Textes d\'avant remis.');
}

/* ================= 8. « Que doit annoncer votre affiche ? » : proposition directe ================= */
const EXEMPLES_DEMANDE = [
  'Ouverture de ma boulangerie à Niamey, pains et gâteaux, le 15 janvier',
  'Promo Tabaski : -20 % sur les pagnes wax',
  'Inscriptions ouvertes à mon école pour la rentrée',
  'Formation gratuite en informatique, samedi à 9 h',
  'Mon restaurant livre à domicile : menu du jour 2 500 F',
];
(function () {
  const z = $('dem-exemples'); if (!z) return;
  EXEMPLES_DEMANDE.forEach(t => z.append(el('button', { type: 'button', class: 'ex-puce', onclick: () => { $('dem-texte').value = t; $('dem-texte').focus(); } }, t)));
})();
let PROP = null;  // dernière proposition : demande, réponse, autres modèles
async function proposerAffiche(idModele) {
  const demande = (idModele && PROP ? PROP.demande : $('dem-texte').value).trim();
  if (demande.length < 8) { toast('Dites en une phrase ce que l\'affiche doit annoncer.'); $('dem-texte').focus(); return; }
  if (S && aDesDonnees() && !S.resultat && !idModele && !confirm('Commencer une nouvelle affiche ? (l\'affiche en cours reste dans « Reprendre »)')) return;
  const z = $('prop-contenu'); z.innerHTML = '';
  z.append(el('div', { class: 'attente' }, el('div', { class: 'anneau' }),
    el('div', {}, el('h1', { style: 'font-size:22px' }, idModele ? 'Claude réécrit vos textes…' : 'Claude prépare votre affiche…'),
      el('p', { class: 'sous', style: 'margin-top:6px' }, idModele ? 'Même demande, autre modèle. Quelques secondes.' : 'Il choisit le modèle qui convient et écrit chaque texte. 10 à 20 secondes.'))));
  if (ecranActif() !== 'e-proposition') aller('e-proposition');
  const b = $('dem-ok'); b.disabled = true;
  try {
    const r = await (await fetch('/proposer', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ demande, modele: idModele || undefined }) })).json();
    if (!r.ok) throw new Error(r.error);
    const m = modeles.find(x => x.id === r.modele); if (!m) throw new Error('Modèle introuvable.');
    PROP = { demande, r, autres: idModele && PROP ? PROP.autres.filter(a => a.id !== idModele).concat(PROP.actuel ? [PROP.actuel] : []) : r.autres, actuel: { id: r.modele, raison: r.raison } };
    // nouvelle affiche avec ce modèle : compte d'abord (coordonnées, logo), puis les textes de Claude
    if (S) Object.values(S.urls || {}).forEach(u => URL.revokeObjectURL(u));
    S = nouvelEtat(m);
    remplirDepuisCompte();
    const duCompte = S.depuisCompte || {};
    for (const [k, v] of Object.entries(r.valeurs || {})) if (!duCompte[k] && String(v || '').trim()) S.textes[k] = v;
    if (r.couleurs && r.couleurs.principale && !(COMPTE && COMPTE.utiliserCouleurs)) Object.assign(S.couleurs, r.couleurs);
    S.precisions = `Usage de l'affiche : ${demande}`.slice(0, 400);
    if (r.effets && r.effets.ambiance) { try { await choisirAmbiance(r.effets.ambiance, r.effets.elements ? { elements: r.effets.elements } : {}, false); } catch (e) {} }
    sauverBrouillon();
    afficherProposition();
  } catch (e) {
    z.innerHTML = '';
    z.append(el('div', { class: 'erreur' }, e.message || 'Proposition impossible.'),
      el('button', { class: 'btn or plein', onclick: () => proposerAffiche(idModele) }, 'Réessayer'),
      el('button', { class: 'btn', onclick: () => history.back() }, 'Choisir un modèle moi-même'));
  } finally { b.disabled = false; }
}
async function afficherProposition() {
  const z = $('prop-contenu'), r = PROP.r; z.innerHTML = '';
  const cadre = el('div', { class: 'apercu-cadre prop-apercu', id: 'prop-apercu', style: 'width:min(100%,340px)' }, el('iframe', { title: 'Affiche proposée', tabindex: '-1' }));
  z.append(el('div', { class: 'titre-bloc' }, el('span', { class: 'surtitre' }, S.m.nom), el('h1', { style: 'font-size:24px' }, 'Voici votre affiche'),
    r.compris ? el('p', { class: 'sous', style: 'margin:0' }, r.compris) : null), cadre);
  const photo = cle => { const p = S.m.photos.find(x => x.cle === cle); return p ? p.label : cle; };
  const reste = [...(r.a_completer || []).map(t => el('li', {}, t)),
    ...(r.photos || []).map(p => el('li', {}, el('b', {}, photo(p.cle) + ' : '), p.conseil)),
    ...S.m.photos.filter(p => !S.photos[p.cle] && !(r.photos || []).some(x => x.cle === p.cle) && !/logo/.test(p.cle)).slice(0, 3).map(p => el('li', {}, el('b', {}, p.label + ' : '), 'à ajouter'))];
  if (reste.length) z.append(el('div', { class: 'prop-info' }, el('b', {}, 'Il reste à compléter'), el('ul', {}, ...reste)));
  z.append(el('button', { class: 'btn or plein', onclick: () => { AVANT_ADAPTATION = null; afficherAdaptation({ titre: 'Affiche proposée par Claude', compris: '', a_completer: r.a_completer, photos: r.photos }); commencerEtapes(0); } }, 'Compléter mon affiche'),
    el('div', { class: 'deux' },
      el('button', { class: 'btn', onclick: () => { ouvrirEditeur('e-proposition'); } }, 'Ajuster'),
      el('button', { class: 'btn', onclick: () => telechargerDirect() }, 'Télécharger tel quel')));
  if (PROP.autres && PROP.autres.length) {
    z.append(el('span', { class: 'surtitre', style: 'margin-top:6px' }, 'Ou avec un autre modèle'),
      el('div', { class: 'prop-autres' }, ...PROP.autres.map(a => { const m = modeles.find(x => x.id === a.id); if (!m) return null;
        return el('button', { class: 'prop-autre', type: 'button', onclick: () => proposerAffiche(a.id) }, el('img', { src: m.apercu, alt: '' }), el('b', {}, m.nom), a.raison ? el('small', {}, a.raison) : null); })));
  }
  z.append(el('button', { class: 'mini-lien', style: 'align-self:flex-start', onclick: () => { history.back(); setTimeout(() => $('dem-texte').focus(), 300); } }, 'Changer ma demande'));
  await rafraichirApercu();
  const f = cadre.querySelector('iframe'); f.srcdoc = S.apercuHtml || ''; ajusterCadre(cadre);
}

/* ================= 9. Compte, points et packs (1 point = 100 F, une affiche = 20 points) ================= */
const ROUTES_IA = ['/verifier', '/extraire', '/adapter', '/proposer', '/legende', '/transcrire', '/ia_image', '/inspirer', '/creer_modele', '/chat_editeur', '/traduire'];
const POINTS = { tarifs: null, compte: null, gratuites: 0, charge: false };
const prixIA = () => ((POINTS.tarifs && POINTS.tarifs.prix_point) || 100);
const fcfa = n => n.toLocaleString('fr-FR').replace(/ | /g, ' ') + ' F';
const pts = n => `${n} point${Math.abs(n) > 1 ? 's' : ''}`;
const coutIA = route => (POINTS.tarifs && POINTS.tarifs.couts_ia[route]) || 1;
const RANGS = { gratuit: 0, essentiel: 1, pro: 2, entreprise: 3 };
function jeton() { try { return localStorage.getItem('affiche-jeton') || ''; } catch (e) { return ''; } }
function appareil() {
  try { let a = localStorage.getItem('affiche-appareil'); if (!a) { a = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now()); localStorage.setItem('affiche-appareil', a); } return a; }
  catch (e) { return ''; }
}
const estGratuit = id => !!(POINTS.tarifs && POINTS.tarifs.gratuits.includes(id));
const comptesActifs = () => !!(POINTS.tarifs && POINTS.tarifs.actif);
async function chargerPoints() {
  try {
    if (!POINTS.tarifs) { POINTS.tarifs = await (await fetch('/compte/tarifs')).json(); if (typeof afficherGalerie === 'function') afficherGalerie(); }
    const envoye = jeton(), r = await (await fetch('/compte')).json();
    if (r.compte === null && envoye && envoye === jeton()) { try { localStorage.removeItem('affiche-jeton'); } catch (e) {} }  // jeton périmé
    POINTS.compte = r.compte; POINTS.gratuites = r.compte ? r.compte.gratuites : (r.gratuites || 0);
    POINTS.mouvements = r.mouvements || []; POINTS.paiements = r.paiements || [];
    POINTS.acces = !!r.acces; POINTS.video = !!r.video;
    document.body.classList.toggle('video', POINTS.video);
    try { localStorage.setItem('affiche-acces', POINTS.acces ? '1' : '0'); localStorage.setItem('affiche-video', POINTS.video ? '1' : '0'); } catch (e) {}
  } catch (e) {}
  POINTS.charge = true; majFrais(); dessinerPorte();
}
let minuteurPoints = null;
const rechargerPoints = () => { clearTimeout(minuteurPoints); minuteurPoints = setTimeout(chargerPoints, 600); };
function majFrais() {
  const c = POINTS.compte, actif = comptesActifs();
  const b = $('btn-points');
  if (b) { b.style.display = actif ? '' : 'none'; $('btn-points-txt').textContent = c ? pts(c.points) : 'Points'; }
  if ($('chat-frais')) $('chat-frais').textContent = actif ? `${pts(coutIA('/chat_editeur'))} / message` : '';
  if ($('res-frais')) $('res-frais').textContent = actif && c ? `Votre solde : ${pts(c.points)} (≈ ${c.affiches} affiche${c.affiches > 1 ? 's' : ''})` : '';
  const marquer = (id, route) => { const x = $(id); if (x) { if (actif) x.setAttribute('data-frais', coutIA(route) + ' pt' + (coutIA(route) > 1 ? 's' : '')); else x.removeAttribute('data-frais'); } };
  marquer('dem-ok', '/proposer'); marquer('adp-ok', '/adapter'); marquer('btn-legende', '/legende');
}
let accordIA = false;
try { accordIA = sessionStorage.getItem('affiche-accord-ia') === '1'; } catch (e) {}
function demanderAccordIA(route) {
  return new Promise(ok => {
    const n = coutIA(route), c = POINTS.compte;
    $('ia-texte').innerHTML = `Les actions d'IA se paient en points (1 point = ${fcfa(prixIA())}). Celle-ci utilise <b>${pts(n)}</b>. Les points ne sont retirés que si l'action réussit.`;
    $('ia-total').textContent = c ? `Votre solde : ${pts(c.points)}.` : '';
    const fin = r => { $('feuille-ia').classList.remove('ouverte'); $('ia-oui').onclick = $('ia-non').onclick = null; ok(r); };
    $('ia-oui').onclick = () => { accordIA = true; try { sessionStorage.setItem('affiche-accord-ia', '1'); } catch (e) {} fin(true); };
    $('ia-non').onclick = () => fin(false);
    $('feuille-ia').classList.add('ouverte');
  });
}
/* manque de points, de compte ou de formule : petite fenêtre qui mène à « Mes points » */
function besoinPoints(code, message) {
  $('besoin-texte').textContent = message;
  $('besoin-ok').textContent = code === 'connexion' ? 'Créer mon compte ou me connecter' : 'Voir les packs';
  $('besoin-ok').onclick = () => { $('feuille-besoin').classList.remove('ouverte'); ouvrirPoints(); };
  $('feuille-besoin').classList.add('ouverte');
}
(function () {
  const avant = window.fetch;
  window.fetch = async (url, opts) => {
    const route = typeof url === 'string' ? url.split('?')[0] : '';
    if (route.startsWith('/')) {  // nos routes : on joint le compte et l'appareil
      opts = { ...(opts || {}) }; const h = new Headers(opts.headers || {});
      const j = jeton(); if (j) h.set('Authorization', 'Bearer ' + j);
      const a = appareil(); if (a) h.set('X-Appareil', a);
      opts.headers = h;
    }
    const ia = ROUTES_IA.includes(route) && (opts.method || 'GET').toUpperCase() === 'POST' && comptesActifs();
    if (ia && POINTS.compte && !accordIA && !(await demanderAccordIA(route))) throw new Error('Action annulée : aucun point retiré.');
    const r = await avant(url, opts);
    if (route.startsWith('/') && (r.status === 401 || r.status === 402)) {
      try { const e = await r.clone().json(); if (['connexion', 'points', 'formule'].includes(e.code)) besoinPoints(e.code, e.error); } catch (e) {}
    }
    if (ia && r.ok) {
      try { const j = await r.clone().json(); if (j && j.ok !== false) { toast(`IA : −${pts(coutIA(route))}`); rechargerPoints(); } } catch (e) { rechargerPoints(); }
    }
    return r;
  };
  chargerPoints();
})();

/* ---- suppression réelle du compte sur le serveur (/compte/supprimer) ----
   Bouton masqué tant que ses textes ne sont pas validés : remplacer null par { bouton, question, code, fini }. */
const TEXTES_SUPPRESSION = null;
async function supprimerCompteServeur() {
  const T = TEXTES_SUPPRESSION; if (!T || !confirm(T.question)) return;
  const pin = prompt(T.code); if (!pin) return;
  try {
    const r = await (await fetch('/compte/supprimer', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pin }) })).json();
    if (!r.ok) throw new Error(r.error);
    try { localStorage.removeItem('affiche-jeton'); } catch (e) {}
    POINTS.compte = null; await chargerPoints(); dessinerPoints(); toast(T.fini);
  } catch (e) { toast(e.message); }
}

/* ---- phase pilote : écran fermé tant que le compte n'est pas validé ---- */
const porteFermee = () => !!($('porte') && !$('porte').hidden);
let etatPorte = null;
function dessinerPorte() {
  const p = $('porte'); if (!p) return;
  if (POINTS.acces !== undefined) p.hidden = POINTS.acces;
  document.querySelector('main').inert = !p.hidden;
  if (p.hidden) { etatPorte = null; return; }
  const T = POINTS.tarifs, c = POINTS.compte, etat = [!!T, !!c, PT.mode, PT.verif && PT.verif.ref].join();
  if (etat === etatPorte) return;  // ne pas effacer ce que la personne est en train d'écrire
  etatPorte = etat;
  const z = $('porte-connexion'); z.innerHTML = '';
  if (c) z.append(el('button', { class: 'btn', type: 'button', onclick: seDeconnecter }, 'Se déconnecter'));
  else if (T && T.actif) dessinerConnexion(z, T);
}
function seDeconnecter() {
  try { localStorage.removeItem('affiche-jeton'); } catch (e) {}
  POINTS.compte = null; chargerPoints().then(dessinerPoints);
}

/* ---- écran « Mes points » ---- */
const PT = { mode: document.getElementById('porte') ? 'connexion' : 'creer', pack: null, operateur: null };
function ouvrirPoints(message) { PT.message = message || ''; PT.pack = null; aller('e-points'); chargerPoints().then(dessinerPoints); dessinerPoints(); }
function dessinerPoints() {
  const z = $('pts-contenu'); if (!z) return; z.innerHTML = '';
  const T = POINTS.tarifs, c = POINTS.compte;
  dessinerPorte();
  if (!T) { z.append(el('p', { class: 'sous' }, 'Chargement…')); return; }
  if (!T.actif) { z.append(el('p', { class: 'note' }, 'Les comptes ne sont pas encore activés sur ce serveur. Tout reste utilisable gratuitement pour le moment.')); return; }
  if (PT.message) z.append(el('div', { class: 'adapte' }, el('p', { style: 'margin:0' }, PT.message)));
  if (!c) { if (!porteFermee()) dessinerConnexion(z, T); return; }
  const exp = c.expire ? new Date(c.expire * 1000).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' }) : null;
  z.append(el('div', { class: 'solde' },
    el('span', { class: 'surtitre' }, (c.nom ? c.nom + ' · ' : '') + (c.telephone.includes('@') ? '' : '+') + c.telephone),
    el('strong', {}, pts(c.points)),
    el('span', {}, `≈ ${c.affiches} affiche${c.affiches > 1 ? 's' : ''} · formule ${c.formule_nom}${exp ? ` jusqu'au ${exp}` : ''}`),
    el('span', { class: 'sous', style: 'font-size:12.5px' }, `Affiches gratuites ce mois-ci (modèles « Gratuit », avec mention) : ${c.gratuites}`)));
  const attente = (POINTS.paiements || []).filter(p => p.statut === 'attente');
  if (attente.length) z.append(el('div', { class: 'adapte' }, el('strong', {}, 'Paiement en cours de vérification'),
    ...attente.map(p => el('p', { style: 'margin:4px 0 0' }, `Pack ${T.packs[p.pack].nom} · ${fcfa(p.montant)} · ${p.operateur} · réf. ${p.reference}`)),
    el('p', { class: 'sous', style: 'font-size:12.5px;margin:4px 0 0' }, 'Vos points arrivent dès que le paiement est vérifié.')));
  if (PT.pack) { dessinerPaiement(z, T, c); return; }
  z.append(el('h2', { style: 'font-size:18px;margin:8px 0 0' }, 'Acheter des points'));
  Object.entries(T.packs).sort((a, b) => a[1].prix - b[1].prix).forEach(([id, p]) => z.append(el('div', { class: 'pack' + (id === 'pro' ? ' conseille' : '') },
    el('div', { class: 'pack-tete' }, el('strong', {}, p.nom), id === 'pro' ? el('em', {}, 'Le plus choisi') : null),
    el('div', { class: 'pack-prix' }, fcfa(p.prix), el('small', {}, ` · ${p.affiches} affiches (${pts(p.points)}) · ${fcfa(Math.round(p.prix / p.affiches))} l'affiche`)),
    el('ul', {}, ...p.inclus.map(t => el('li', {}, t))),
    el('button', { class: 'btn ' + (id === 'pro' ? 'or' : ''), type: 'button', onclick: () => { PT.pack = id; PT.operateur = null; dessinerPoints(); window.scrollTo(0, 0); } }, `Choisir ${p.nom}`))));
  z.append(el('h2', { style: 'font-size:18px;margin:8px 0 0' }, 'Ce que coûtent les actions'),
    el('div', { class: 'bareme' },
      el('div', {}, el('span', {}, 'Une affiche téléchargée'), el('b', {}, pts(T.points_affiche))),
      el('div', {}, el('span', {}, 'Relecture, texte de publication, traduction, message à l\'assistant, dictée'), el('b', {}, pts(1))),
      el('div', {}, el('span', {}, '« Décrivez votre affiche », adaptation par l\'IA'), el('b', {}, pts(2))),
      el('div', {}, el('span', {}, 'Image créée par l\'IA'), el('b', {}, pts(3))),
      el('div', {}, el('span', {}, 'Nouveau modèle à partir d\'une affiche'), el('b', {}, pts(5)))),
    el('p', { class: 'sous', style: 'font-size:12.5px;margin:0' }, `1 point = ${fcfa(T.prix_point)}. Corriger et retélécharger la même affiche dans les 24 h ne coûte rien. Les points achetés restent valables ${T.validite_jours} jours.`));
  if ((POINTS.mouvements || []).length) z.append(el('h2', { style: 'font-size:18px;margin:8px 0 0' }, 'Historique'),
    el('div', { class: 'histo' }, ...POINTS.mouvements.map(m => el('div', {}, el('span', {}, m.motif, el('small', {}, new Date(m.quand * 1000).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }))),
      el('b', { class: m.points > 0 ? 'plus' : '' }, m.points ? (m.points > 0 ? '+' : '') + m.points : '—')))));
  z.append(el('div', { class: 'outils', style: 'margin-top:8px' },
    c.admin ? el('a', { class: 'btn', href: '/admin', style: 'text-decoration:none;display:inline-flex;align-items:center' }, 'Administration') : null,
    el('button', { class: 'btn', type: 'button', onclick: seDeconnecter }, 'Se déconnecter'),
    TEXTES_SUPPRESSION ? el('button', { class: 'btn', type: 'button', onclick: supprimerCompteServeur }, TEXTES_SUPPRESSION.bouton) : null));
}
/* compte ouvert ou retrouvé : on garde la connexion et on affiche l'espace */
async function entrer(r, creer) {
  try { localStorage.setItem('affiche-jeton', r.jeton); } catch (e) {}
  PT.verif = null; POINTS.compte = r.compte; PT.message = creer ? `Bienvenue ! ${POINTS.tarifs.bonus} points vous sont offerts.` : '';
  await chargerPoints(); dessinerPoints(); toast(creer ? 'Compte créé.' : 'Connecté.');
}
const posterCompte = async (url, corps) => {
  const r = await (await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) })).json();
  if (!r.ok) throw new Error(r.error);
  return r;
};
/* preuve du contact, comme sur Fisca AI : code reçu par e-mail, ou code ENVOYÉ depuis son WhatsApp */
function dessinerVerif(z) {
  const V = PT.verif, msg = el('p', { class: 'erreur', style: 'display:none' });
  const dire = e => { msg.textContent = e.message || 'Impossible pour le moment.'; msg.style.display = ''; };
  const retour = el('button', { class: 'mini-lien', type: 'button', style: 'align-self:center', onclick: () => { PT.verif = null; dessinerPoints(); } }, "Changer l'e-mail ou le numéro");
  if (V.besoin === 'email') {
    const code = el('input', { id: 'pt-code', inputmode: 'numeric', maxlength: 6, autocomplete: 'one-time-code' });
    const ok = el('button', { class: 'btn or plein', type: 'button', onclick: async () => {
      msg.style.display = 'none'; ok.disabled = true;
      try { await entrer(await posterCompte('/compte/code/verifier', { ref: V.ref, code: code.value }), V.creer); } catch (e) { dire(e); }
      ok.disabled = false;
    } }, 'Vérifier le code');
    z.append(el('div', { class: 'titre-bloc', style: 'padding:0' }, el('h1', { style: 'font-size:24px' }, 'Vérifiez votre e-mail'),
      el('p', { class: 'sous' }, `Un code à 6 chiffres vient de partir vers ${V.contact}. Il est valable 5 minutes.`)),
      el('fieldset', {}, el('div', { class: 'champ' }, el('label', { for: 'pt-code' }, 'Code reçu'), code)), msg, ok, retour);
    return;
  }
  z.append(el('div', { class: 'titre-bloc', style: 'padding:0' }, el('h1', { style: 'font-size:24px' }, 'Vérifiez votre numéro'),
    el('p', { class: 'sous' }, "Touchez le bouton, puis envoyez le message déjà écrit, sans le changer, depuis le WhatsApp de ce numéro. Revenez ensuite ici : la suite se fait toute seule. Le code est valable 5 minutes.")),
    el('a', { class: 'btn or plein', href: V.lien, target: '_blank', rel: 'noopener', style: 'display:flex;align-items:center;justify-content:center;text-decoration:none' }, 'Envoyer le code sur WhatsApp'), msg, retour);
  const suivre = async () => {
    if (PT.verif !== V || !msg.isConnected) return;
    let r = null;
    try { r = await (await fetch('/compte/code/statut', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ref: V.ref, attente: V.attente }) })).json(); } catch (e) {}  // réseau coupé : on réessaie
    if (PT.verif !== V) return;
    if (r && r.jeton) { await entrer(r, V.creer); return; }
    if (r && !r.ok) { dire(new Error(r.error)); return; }
    setTimeout(suivre, 3000);
  };
  setTimeout(suivre, 3000);
}
function dessinerConnexion(z, T) {
  if (PT.verif) { dessinerVerif(z); return; }
  const creer = PT.mode === 'creer', oubli = PT.mode === 'oubli', verif = T.verif || {}, prouvable = verif.email || verif.whatsapp;
  z.append(el('div', { class: 'titre-bloc', style: 'padding:0' }, el('h1', { style: 'font-size:24px' }, creer ? 'Créez votre compte' : oubli ? 'Code secret oublié' : 'Connectez-vous'),
    el('p', { class: 'sous' }, creer ? `${T.bonus} points offerts pour essayer l'IA. Vos points vous suivent sur tous vos téléphones.`
      : oubli ? 'Choisissez un nouveau code secret, puis prouvez que ce contact est le vôtre.' : verif.email ? 'Avec votre numéro ou votre e-mail, et votre code secret.' : 'Avec votre numéro et votre code secret.')));
  const tel = el('input', { id: 'pt-tel', inputmode: verif.email ? 'email' : 'tel', placeholder: 'Ex. : 90 00 00 00', autocomplete: verif.email ? 'username' : 'tel', maxlength: verif.email ? 200 : 20 });
  const nom = el('input', { id: 'pt-nom', placeholder: 'Ex. : Boutique Al Baraka', maxlength: 60 });
  const pin = el('input', { id: 'pt-pin', type: 'password', inputmode: 'numeric', placeholder: '4 à 6 chiffres', maxlength: 6, autocomplete: creer || oubli ? 'new-password' : 'current-password' });
  const champ = (id, lib, inp) => el('div', { class: 'champ' }, el('label', { for: id }, lib), inp);
  const msg = el('p', { class: 'erreur', style: 'display:none' });
  const ok = el('button', { class: 'btn or plein', type: 'button', onclick: async () => {
    msg.style.display = 'none'; ok.disabled = true;
    try {
      const r = await posterCompte(creer ? '/compte/inscription' : oubli ? '/compte/code/oubli' : '/compte/connexion', { telephone: tel.value, pin: pin.value, nom: nom.value });
      if (r.besoin) { PT.verif = { ...r, creer, contact: tel.value.trim() }; dessinerPoints(); } else await entrer(r, creer);
    } catch (e) { msg.textContent = e.message || 'Impossible pour le moment.'; msg.style.display = ''; }
    ok.disabled = false;
  } }, creer ? 'Créer mon compte' : oubli ? 'Continuer' : 'Me connecter');
  const vers = (mode, texte) => el('button', { class: 'mini-lien', type: 'button', style: 'align-self:center', onclick: () => { PT.mode = mode; dessinerPoints(); } }, texte);
  z.append(el('fieldset', {}, champ('pt-tel', verif.email ? 'Numéro de téléphone ou e-mail' : 'Numéro de téléphone', tel), creer ? champ('pt-nom', 'Nom de votre activité (facultatif)', nom) : null,
    champ('pt-pin', oubli ? 'Nouveau code secret' : 'Code secret', pin)), msg, ok,
    vers(creer || oubli ? 'connexion' : 'creer', creer ? 'J\'ai déjà un compte' : oubli ? 'Retour à la connexion' : 'Créer un compte'));
  if (!creer && !oubli && prouvable) z.append(vers('oubli', 'Code secret oublié ?'));
  // pendant le pilote, rien n'est utilisable sans compte validé
  if (!$('porte')) z.append(el('p', { class: 'note', style: 'font-size:12.5px' }, `Sans compte : ${T.gratuites_par_mois} affiches gratuites par mois avec les modèles « Gratuit » (petite mention « Fait avec Affiche+ »). Gardez votre code secret : il protège vos points.`));
}
function dessinerPaiement(z, T, c) {
  const p = T.packs[PT.pack];
  z.append(el('button', { class: 'mini-lien', type: 'button', style: 'align-self:flex-start', onclick: () => { PT.pack = null; dessinerPoints(); } }, '← Autres packs'),
    el('h2', { style: 'font-size:19px;margin:0' }, `Pack ${p.nom} · ${fcfa(p.prix)}`),
    el('p', { class: 'sous', style: 'margin:0' }, `${p.affiches} affiches (${pts(p.points)}), valables ${T.validite_jours} jours.`));
  const ops = el('div', { class: 'ex-puces' }, ...T.operateurs.map(o => el('button', { type: 'button', class: 'ex-puce', style: PT.operateur === o ? 'border-color:var(--or);color:var(--texte)' : '',
    onclick: () => { PT.operateur = o; dessinerPoints(); } }, o)));
  z.append(el('h3', { style: 'margin:4px 0 0' }, '1. Choisissez votre moyen de paiement'), ops);
  if (!PT.operateur) return;
  z.append(el('h3', { style: 'margin:4px 0 0' }, '2. Envoyez le paiement'),
    T.numero ? el('div', { class: 'solde' }, el('span', {}, `Envoyez ${fcfa(p.prix)} par ${PT.operateur} au`), el('strong', { style: 'font-size:26px' }, T.numero),
      el('span', {}, `au nom de ${T.nom_paiement}`), el('button', { class: 'mini-lien', type: 'button', onclick: () => { try { navigator.clipboard.writeText(T.numero.replace(/\s/g, '')); toast('Numéro copié.'); } catch (e) {} } }, 'Copier le numéro'))
      : el('p', { class: 'note' }, 'Le numéro de paiement n\'est pas encore configuré : contactez Affiche+.'));
  const ref = el('input', { id: 'pt-ref', placeholder: 'Ex. : CI251211.1532.A12345', maxlength: 60, autocomplete: 'off' });
  const msg = el('p', { class: 'erreur', style: 'display:none' });
  const ok = el('button', { class: 'btn or plein', type: 'button', onclick: async () => {
    msg.style.display = 'none'; ok.disabled = true;
    try {
      const r = await (await fetch('/compte/achat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pack: PT.pack, operateur: PT.operateur, reference: ref.value }) })).json();
      if (!r.ok) throw new Error(r.error);
      PT.pack = null; PT.message = 'Merci ! Votre paiement est en cours de vérification : vos points arrivent dès qu\'il est confirmé.';
      await chargerPoints(); dessinerPoints(); window.scrollTo(0, 0);
    } catch (e) { msg.textContent = e.message || 'Envoi impossible.'; msg.style.display = ''; }
    ok.disabled = false;
  } }, 'J\'ai payé : envoyer la référence');
  z.append(el('h3', { style: 'margin:4px 0 0' }, '3. Entrez la référence du message de confirmation'),
    el('div', { class: 'champ' }, el('label', { for: 'pt-ref' }, 'Référence de la transaction'), ref), msg, ok);
}
/* ---- téléchargement : coût affiché et identifiant d'affiche (retéléchargement gratuit 24 h) ---- */
function idAffiche() {
  if (!S.afficheId) {
    try { const d = JSON.parse(localStorage.getItem('affiche-derniere') || 'null'); if (d && d.m === S.m.id && Date.now() - d.quand < 864e5 && d.cle === JSON.stringify(Object.keys(S.textes).sort())) S.afficheId = d.id; } catch (e) {}
    if (!S.afficheId) S.afficheId = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2)).slice(0, 36);
  }
  try { localStorage.setItem('affiche-derniere', JSON.stringify({ m: S.m.id, id: S.afficheId, quand: Date.now(), cle: JSON.stringify(Object.keys(S.textes).sort()) })); } catch (e) {}
  return S.afficheId;
}
function coutTelechargement() {
  if (!comptesActifs()) return null;
  const c = POINTS.compte, T = POINTS.tarifs;
  if (estGratuit(S.m.id) && POINTS.gratuites > 0 && !S.payer) return { gratuit: true, texte: `Gratuit (${POINTS.gratuites} restante${POINTS.gratuites > 1 ? 's' : ''} ce mois-ci), avec la mention « Fait avec Affiche+ ».` };
  if (!c) return { bloque: 'connexion', texte: `Ce modèle demande un compte et ${pts(T.points_affiche)} (${fcfa(T.points_affiche * T.prix_point)}).` };
  if (c.points < T.points_affiche) return { bloque: 'points', texte: `${pts(T.points_affiche)} (${fcfa(T.points_affiche * T.prix_point)}) · votre solde : ${pts(c.points)}.` };
  return { texte: `${pts(T.points_affiche)} (${fcfa(T.points_affiche * T.prix_point)}) · votre solde : ${pts(c.points)}. Les corrections dans les 24 h sont gratuites.` };
}
/* ================= 10. Assistant IA dans « Ajuster » ================= */
const CHAT = { fil: [] };
const EXEMPLES_CHAT = ['Mets le titre en jaune', 'Agrandis la photo', 'Déplace le logo en haut à droite', 'Ajoute « -20 % » en gros', 'Passe l\'affiche en vert', 'Retourne la photo'];
(function () {
  const z = $('chat-exemples'); if (!z) return;
  EXEMPLES_CHAT.forEach(t => z.append(el('button', { type: 'button', class: 'ex-puce', onclick: () => { $('chat-texte').value = t; envoyerChat(); } }, t)));
  $('chat-texte').addEventListener('keydown', ev => { if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); envoyerChat(); } });
})();
function basculerChat(forcer) {
  const c = $('chat-corps'), ouvert = forcer !== undefined ? forcer : c.style.display === 'none';
  c.style.display = ouvert ? 'flex' : 'none'; $('chat-plier').setAttribute('aria-expanded', ouvert);
  majFrais();
}
function elementsPourIA() {
  const doc = ED.doc; if (!doc) return [];
  const aff = doc.getElementById('affiche'); if (!aff) return [];
  const a = aff.getBoundingClientRect(), aire = a.width * a.height, liste = [];
  doc.querySelectorAll('[data-ri]').forEach(e => {
    const b = e.getBoundingClientRect(); if (b.width * b.height < 300) return;
    const st = doc.defaultView.getComputedStyle(e);
    const texteDirect = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (e.classList.contains('ondes') || e.closest('.ondes')) return;  // motif décoratif
    const image = e.tagName === 'IMG' || (st.backgroundImage.includes('url(') && !st.backgroundImage.includes('data:image/svg'));
    const calque = e.hasAttribute('data-calque');
    if (!(texteDirect || image || calque || b.width * b.height > aire * 0.02)) return;
    liste.push({ cle: e.getAttribute('data-ri'), description: decrireElement(e), type: image ? 'image' : texteDirect || calque ? 'texte' : 'forme',
      x: b.left - a.left, y: b.top - a.top, l: b.width, h: b.height });
  });
  return liste.slice(0, 80);
}
function bulle(qui, texte, annuler) {
  const b = el('div', { class: 'bulle-chat ' + qui }, texte);
  if (annuler) b.append(el('br'), el('button', { class: 'mini-lien', type: 'button', onclick: () => { annuler(); b.querySelector('.mini-lien').remove(); } }, 'Annuler ce changement'));
  $('chat-fil').append(b); $('chat-fil').scrollTop = $('chat-fil').scrollHeight;
  return b;
}
async function envoyerChat() {
  const msg = $('chat-texte').value.trim(); if (!msg || !S) return;
  $('chat-texte').value = ''; bulle('moi', msg); CHAT.fil.push({ de: 'client', texte: msg });
  const attente = bulle('ia', 'Je regarde votre affiche…'); $('chat-ok').disabled = true;
  try {
    const r = await (await fetch('/chat_editeur', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ modele: S.m.id, textes: S.textes, couleurs: S.couleurs, retouches: S.retouches, elements: elementsPourIA(),
        historique: CHAT.fil.slice(-8), message: msg }) })).json();
    if (!r.ok) throw new Error(r.error);
    attente.remove();
    const annuler = (r.actions || []).length ? await appliquerActionsIA(r.actions) : null;
    bulle('ia', r.reponse || 'C\'est fait.', annuler); CHAT.fil.push({ de: 'ia', texte: r.reponse || '' });
  } catch (e) { attente.textContent = e.message || 'L\'assistant ne répond pas. Réessayez.'; }
  finally { $('chat-ok').disabled = false; }
}
async function appliquerActionsIA(actions) {
  const avant = JSON.stringify({ retouches: S.retouches, textes: S.textes, couleurs: S.couleurs, calques: S.calques || [] });
  memoriser();
  let recharger = false, dernier = null;
  for (const a of actions) {
    if (a.type === 'retouche') {
      if (a.reset) { delete S.retouches[a.cle]; }
      else { const rr = S.retouches[a.cle] = { ...(S.retouches[a.cle] || {}), ...a.changements }; (a.retirer || []).forEach(k => delete rr[k]); if (rr.s === 1) delete rr.s; }
      dernier = a.cle;
    } else if (a.type === 'texte') { S.textes[a.champ] = a.valeur; recharger = true; }
    else if (a.type === 'couleurs') {
      if (a.principale) S.couleurs.principale = a.principale; if (a.accent) S.couleurs.accent = a.accent;
      if (a.fond) S.retouches['@fond'] = { f: a.fond };
      if (a.principale || a.accent) recharger = true;
    } else if (a.type === 'ajout_texte') {
      S.calques = calquesActifs(); if (S.calques.length >= 12) continue;
      let n = 1; while (S.calques.some(c => c.n === n)) n++;
      S.calques.push({ n, l: 0.35, t: a.texte });
      const rr = {}; if (a.x) rr.x = a.x; if (a.y) rr.y = a.y; if (a.couleur) rr.c = a.couleur; if (a.police) rr.ff = a.police;
      if (Object.keys(rr).length) S.retouches['calque:' + n] = rr;
      recharger = true; dernier = 'calque:' + n;
    }
  }
  sauverBrouillon();
  // recadrage demandé par l'assistant : il faut la proportion de la photo pour le calcul
  for (const [cle, rr] of Object.entries(S.retouches)) if ((rr.bz || rr.bx != null || rr.by != null) && !rr.ra && ED.doc) {
    const e = [...ED.doc.querySelectorAll('[data-ri]')].find(x => x.getAttribute('data-ri') === cle), src = e && urlFond(e);
    if (src) rr.ra = (await ratioImage(src)) || 1;
  }
  if (recharger) { ED.aSelectionner = dernier; await chargerEditeur(); }
  else { edAppliquer(); if (dernier && ED.doc) { ED.sel = [...ED.doc.querySelectorAll('[data-ri]')].find(x => x.getAttribute('data-ri') === dernier) || ED.sel; majSelection(); } panneauEditeur(); }
  return async () => { const v = JSON.parse(avant); Object.assign(S, v); sauverBrouillon(); await chargerEditeur(true); toast('Changement annulé.'); };
}

/* ================= 11. Panneau des éléments, bibliothèque, recadrage, texte avancé, traduction ================= */
const ICO = {
  oeil: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  cache: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18M10.6 5.1A10.6 10.6 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4M6.6 6.6A17 17 0 0 0 2 12s3.6 7 10 7a10 10 0 0 0 5.4-1.6"/></svg>',
  cadenas: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
  ouvert: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.8-1"/></svg>',
};
function choisirElementAffiche(cle) {
  const e = ED.doc && [...ED.doc.querySelectorAll('[data-ri]')].find(x => x.getAttribute('data-ri') === cle);
  if (!e) return; ED.sel = e; majSelection(); panneauEditeur();
  const cadre = $('apercu-edit'); if (cadre) cadre.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}
function basculer(cle, k) { memoriser(); const rr = S.retouches[cle] = { ...(S.retouches[cle] || {}) }; if (rr[k]) delete rr[k]; else rr[k] = 1; if (!Object.keys(rr).length) delete S.retouches[cle]; edAppliquer(); panneauEditeur(); sauverBrouillon(); }
function sectionsGlobales() {
  const liste = el('div', { class: 'calques-liste' });
  elementsPourIA().forEach(x => {
    const r = S.retouches[x.cle] || {};
    liste.append(el('div', { class: 'calque-l' + (r.h ? ' masque' : '') },
      el('button', { class: 'nom', type: 'button', onclick: () => choisirElementAffiche(x.cle) }, x.description || x.type, el('small', {}, { texte: 'texte', image: 'image', forme: 'forme' }[x.type] || '')),
      el('button', { class: 'ic' + (r.h ? ' on' : ''), type: 'button', title: r.h ? 'Afficher' : 'Masquer', 'aria-label': r.h ? 'Afficher' : 'Masquer', html: r.h ? ICO.cache : ICO.oeil, onclick: () => basculer(x.cle, 'h') }),
      el('button', { class: 'ic' + (r.k ? ' on' : ''), type: 'button', title: r.k ? 'Déverrouiller' : 'Verrouiller', 'aria-label': r.k ? 'Déverrouiller' : 'Verrouiller', html: r.k ? ICO.cadenas : ICO.ouvert, onclick: () => basculer(x.cle, 'k') })));
  });
  const LANGUES = [['en', 'Anglais'], ['ha', 'Haoussa'], ['dje', 'Zarma'], ['ar', 'Arabe'], ['fr', 'Français']];
  return [
    el('button', { class: 'btn', type: 'button', style: 'height:42px;font-size:13.5px', onclick: ouvrirElements }, '+ Forme, flèche, étiquette, pictogramme…'),
    el('h3', { style: 'margin-top:6px' }, 'Éléments de l\'affiche'),
    el('p', { class: 'sous', style: 'font-size:12.5px;margin:0' }, 'Touchez un nom pour le sélectionner. L\'œil masque, le cadenas bloque l\'élément pour ne pas le déplacer par erreur.'),
    liste,
    el('h3', { style: 'margin-top:6px' }, 'Traduire l\'affiche'),
    el('div', { class: 'outils' }, ...LANGUES.map(([c, t]) => el('button', { type: 'button', onclick: () => traduireAffiche(c, t) }, t))),
    el('p', { class: 'sous', style: 'font-size:12px;margin:0' }, `Tous les textes sont traduits ; noms, numéros et prix ne changent pas. IA : ${pts(coutIA('/traduire'))}.`),
  ];
}
function panneauVerrouille(p, e) {
  const cle = e.getAttribute('data-ri');
  p.append(el('div', { class: 'cible' }, decrireElement(e)),
    el('p', { class: 'sous', style: 'font-size:13px;margin:0' }, 'Cet élément est verrouillé : il ne bouge plus quand vous touchez l\'affiche.'),
    el('div', { class: 'outils' }, el('button', { type: 'button', onclick: () => basculer(cle, 'k') }, 'Déverrouiller'),
      el('button', { type: 'button', onclick: () => { ED.sel = null; majSelection(); panneauEditeur(); } }, 'Désélectionner')));
}
/* ---- bibliothèque d'éléments ---- */
let BIBLIO = null, BIBLIO_CAT = 'Formes';
async function ouvrirElements() {
  if (!BIBLIO) { try { BIBLIO = await (await fetch('/static/elements.json')).json(); } catch (e) { toast('Bibliothèque indisponible.'); return; } }
  const cats = [...new Set(Object.values(BIBLIO).map(b => b.cat)), 'Drapeaux'];
  const zc = $('elts-cats'); zc.innerHTML = '';
  cats.forEach(c => zc.append(el('button', { type: 'button', class: 'ex-puce', style: c === BIBLIO_CAT ? 'border-color:var(--or);color:var(--texte)' : '', onclick: () => { BIBLIO_CAT = c; ouvrirElements(); } }, c)));
  const g = $('elts-grille'); g.innerHTML = '';
  if (BIBLIO_CAT === 'Drapeaux') { await grilleDrapeaux(g); $('feuille-elements').classList.add('ouverte'); return; }
  Object.entries(BIBLIO).filter(([, b]) => b.cat === BIBLIO_CAT).forEach(([id, b]) => g.append(el('button', { type: 'button', class: 'elt', onclick: () => ajouterElement(id) },
    el('span', { html: `<svg viewBox="${b.vb}" style="width:100%;height:100%">${b.svg}</svg>`, style: 'width:70%;height:55%;display:block;color:var(--or)' }), el('span', {}, b.nom))));
  $('feuille-elements').classList.add('ouverte');
}
/* drapeaux de tous les pays (flag-icons, licence MIT) : ajoutés comme une image */
let DRAPEAUX = null, DRAPEAU_FILTRE = '';
const sansAccent = t => (t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
async function grilleDrapeaux(g) {
  if (!DRAPEAUX) { try { DRAPEAUX = await (await fetch('/static/drapeaux/drapeaux.json')).json(); } catch (e) { toast('Drapeaux indisponibles.'); return; } }
  const champ = el('input', { type: 'search', placeholder: 'Pays (ex. Niger)', value: DRAPEAU_FILTRE,
    style: 'grid-column:1/-1;height:44px;border-radius:12px;border:1px solid var(--ligne-2);background:var(--surface-2);color:inherit;padding:0 12px;font:inherit' });
  const liste = el('div', { style: 'display:contents' });
  const remplir = () => {
    liste.innerHTML = ''; const f = sansAccent(DRAPEAU_FILTRE);
    DRAPEAUX.filter(d => !f || sansAccent(d.nom).includes(f) || sansAccent(d.en).includes(f) || d.code === f).slice(0, 60)
      .forEach(d => liste.append(el('button', { type: 'button', class: 'elt', onclick: () => ajouterDrapeau(d.code) },
        el('img', { src: '/static/drapeaux/' + d.code + '.svg', alt: '', loading: 'lazy', style: 'width:70%;height:auto;display:block;border-radius:3px;box-shadow:0 1px 3px rgba(0,0,0,.3)' }), el('span', {}, d.nom))));
  };
  champ.oninput = () => { DRAPEAU_FILTRE = champ.value; remplir(); };
  g.append(champ, liste); remplir();
}
async function ajouterDrapeau(code) {
  S.calques = calquesActifs();
  if (S.calques.length >= 12) { toast('12 éléments ajoutés au maximum.'); return; }
  try {
    const svg = await (await fetch('/static/drapeaux/' + code + '.svg')).text();
    const img = new Image(); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    await img.decode();
    const cv = document.createElement('canvas'); cv.width = 1280; cv.height = 960;
    cv.getContext('2d').drawImage(img, 0, 0, 1280, 960);
    const blob = await new Promise(r => cv.toBlob(r, 'image/png'));
    const n = nouveauNumero();
    S.calques.push({ n, l: 0.3 });
    S.originaux = S.originaux || {}; S.originaux['calque_' + n] = blob;
    poserPhoto('calque_' + n, blob);
    $('feuille-elements').classList.remove('ouverte');
    ED.aSelectionner = 'calque:' + n; sauverBrouillon();
    chargerEditeur().then(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
    toast('Drapeau ajouté : faites-le glisser à sa place.');
  } catch (e) { toast('Drapeau impossible pour le moment.'); }
}
function nouveauNumero() { S.calques = calquesActifs(); let n = 1; while (S.calques.some(c => c.n === n)) n++; return n; }
function ajouterElement(id) {
  S.calques = calquesActifs();
  if (S.calques.length >= 12) { toast('12 éléments ajoutés au maximum.'); return; }
  const n = nouveauNumero(), b = BIBLIO[id];
  const large = b.vb.split(' ').map(Number), ratio = large[2] / large[3];
  S.calques.push({ n, l: ratio > 2 ? 0.45 : 0.22, el: id });
  S.retouches['calque:' + n] = { c: S.couleurs.principale };
  $('feuille-elements').classList.remove('ouverte');
  ED.aSelectionner = 'calque:' + n; sauverBrouillon();
  chargerEditeur().then(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
  toast('Faites-le glisser à sa place ; réglez sa couleur et sa taille ici.');
}
function dupliquer(e) {
  const n0 = +e.getAttribute('data-calque'), c0 = (S.calques || []).find(c => c.n === n0); if (!c0) return;
  if (calquesActifs().length >= 12) { toast('12 éléments ajoutés au maximum.'); return; }
  memoriser();
  const n = nouveauNumero(); S.calques.push({ ...c0, n });
  if (!c0.t && !c0.el) { const b = S.photos['calque_' + n0]; if (b) { S.originaux = S.originaux || {}; S.originaux['calque_' + n] = (S.originaux['calque_' + n0]) || b; poserPhoto('calque_' + n, b); } }
  const r0 = S.retouches['calque:' + n0] || {};
  S.retouches['calque:' + n] = { ...r0, x: (r0.x || 0) + 40, y: (r0.y || 0) + 40 };
  ED.aSelectionner = 'calque:' + n; sauverBrouillon(); chargerEditeur();
}
/* ---- recadrage d'une photo dans sa place ---- */
function urlFond(e) { const st = e.ownerDocument.defaultView.getComputedStyle(e), m = (st.backgroundImage || '').match(/url\(["']?(.*?)["']?\)/); return e.tagName === 'IMG' ? e.src : m ? m[1] : null; }
function ratioImage(src) { return new Promise(ok => { const i = new Image(); i.onload = () => ok(i.naturalWidth / i.naturalHeight); i.onerror = () => ok(null); i.src = src; }); }
function sectionsSelection(p, e, r, { image, aTexte, curseur }) {
  const cle = e.getAttribute('data-ri'), calque = e.hasAttribute('data-calque');
  const estElement = calque && e.querySelector('svg') && !e.textContent.trim();
  if (estElement) p.append(el('div', { class: 'ligne-ed' }, el('span', {}, 'Couleur'), nuancier(r.c, c => regler('c', c), true)));
  if (calque) p.append(el('div', { class: 'outils' }, el('button', { type: 'button', onclick: () => dupliquer(e) }, 'Dupliquer')));
  // recadrer la photo dans sa place (photos du modèle) ; cadres pour les images ajoutées
  if (image) {
    const src = urlFond(e);
    if (src && !src.startsWith('data:image/svg')) {
      p.append(el('h3', { style: 'margin-top:4px' }, calque ? 'Forme de l\'image' : 'Recadrer la photo dans sa place'));
      if (!calque) {
        const avecRatio = ecrire => (rr, v) => { if (!rr.ra) rr.ra = ED.ratio || 1; ecrire(rr, v); };
        ratioImage(src).then(x => { ED.ratio = x || 1; });
        p.append(curseur('Zoom', 100, 300, 1, Math.round((r.bz || 1) * 100), v => `Zoom ${v} %`, avecRatio((rr, v) => { if (v === 100) delete rr.bz; else rr.bz = v / 100; })),
          curseur('Gauche-droite', 0, 100, 1, Math.round((r.bx ?? 0.5) * 100), v => `Position ${v} %`, avecRatio((rr, v) => { rr.bx = v / 100; })),
          curseur('Haut-bas', 0, 100, 1, Math.round((r.by ?? 0.5) * 100), v => `Hauteur ${v} %`, avecRatio((rr, v) => { rr.by = v / 100; })));
        p.append(el('p', { class: 'sous', style: 'font-size:12px;margin:0' }, 'Zoomez puis déplacez la photo pour cadrer le visage ou le produit, sans changer la mise en page.'));
      }
      if (calque || e.tagName === 'IMG') p.append(el('div', { class: 'outils' },
        ...[[null, 'Normale'], ['rond', 'Rond'], ['arrondi', 'Arrondi'], ['bord', 'Bord blanc'], ['tel', 'Téléphone']].map(([v, t]) =>
          el('button', { type: 'button', class: (r.fr || null) === v ? 'on' : '', onclick: () => regler('fr', v) }, t))));
    }
  }
  // aligner sur l'affiche (marge de 5 %)
  const aligner = (axe, ou) => {
    memoriser(); const rr = retouche(e, true), b = e.getBoundingClientRect(), W = S.m.largeur, H = S.m.hauteur, m = Math.round(W * 0.05);
    if (axe === 'x') { const cible = ou === 0 ? m : ou === 1 ? (W - b.width) / 2 : W - m - b.width; rr.x = Math.round((rr.x || 0) + cible - b.left); if (!rr.x) delete rr.x; }
    else { const cible = ou === 0 ? m : ou === 1 ? (H - b.height) / 2 : H - m - b.height; rr.y = Math.round((rr.y || 0) + cible - b.top); if (!rr.y) delete rr.y; }
    edAppliquer(); panneauEditeur(); sauverBrouillon();
  };
  if (!r.k) p.append(el('div', { class: 'ligne-ed' }, el('span', {}, 'Aligner sur l\'affiche'), el('div', { class: 'outils' },
    el('button', { type: 'button', onclick: () => aligner('x', 0) }, '⇤ Gauche'), el('button', { type: 'button', onclick: () => aligner('x', 1) }, 'Centre'), el('button', { type: 'button', onclick: () => aligner('x', 2) }, 'Droite ⇥'),
    el('button', { type: 'button', onclick: () => aligner('y', 0) }, '⤒ Haut'), el('button', { type: 'button', onclick: () => aligner('y', 1) }, 'Milieu'), el('button', { type: 'button', onclick: () => aligner('y', 2) }, 'Bas ⤓'))));
  // ombre portée ou lueur : formes, images, éléments, textes
  p.append(el('div', { class: 'ligne-ed' }, el('span', {}, 'Ombre portée'), el('div', { class: 'outils' },
    ...[[null, 'Aucune'], [1, 'Douce'], [2, 'Forte'], [3, 'Lueur blanche']].map(([v, t]) => el('button', { type: 'button', class: (r.ds || null) === v ? 'on' : '', onclick: () => regler('ds', v) }, t)))));
  if (aTexte) p.append(el('div', { class: 'ligne-ed' }, el('span', {}, 'Pastille derrière le texte'), nuancier(r.bg, c => regler('bg', c), true)));
  // texte avancé : alignement, espacement, interligne, arc
  if (aTexte) {
    p.append(el('div', { class: 'ligne-ed' }, el('span', {}, 'Alignement'), el('div', { class: 'outils' },
      ...[['l', 'Gauche'], ['c', 'Centré'], ['r', 'Droite']].map(([v, t]) => el('button', { type: 'button', class: r.ta === v ? 'on' : '', onclick: () => regler('ta', r.ta === v ? null : v) }, t)))));
    p.append(curseur('Lettres', -10, 60, 1, Math.round((r.ls ?? 0) * 100), v => `Lettres ${v > 0 ? '+' : ''}${v}`, (rr, v) => { if (!v) delete rr.ls; else rr.ls = v / 100; }),
      curseur('Interligne', 70, 250, 5, Math.round((r.lh || 1.15) * 100), v => `Interligne ${v} %`, (rr, v) => { rr.lh = v / 100; }));
    if (e.hasAttribute('data-arc') || !e.querySelector('img,div,p,li,ul,svg,br'))
      p.append(curseur('Arc', -180, 180, 5, r.arc || 0, v => v ? `Arc ${v > 0 ? 'vers le haut' : 'vers le bas'} ${Math.abs(v)}°` : 'Texte droit', (rr, v) => { if (!v) delete rr.arc; else rr.arc = v; }));
  }
}
/* ---- traduction ---- */
async function traduireAffiche(code, nom) {
  if (!S) return;
  toast(`Traduction en ${nom.toLowerCase()}…`);
  try {
    const r = await (await fetch('/traduire', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ modele: S.m.id, textes: S.textes, langue: code }) })).json();
    if (!r.ok) throw new Error(r.error);
    const avant = { ...S.textes };
    memoriser(); Object.assign(S.textes, r.valeurs); sauverBrouillon();
    await chargerEditeur();
    const b = el('div', { class: 'adapte' }, el('div', { class: 'tete' }, el('strong', {}, `Affiche traduite en ${nom.toLowerCase()}`),
      el('button', { class: 'mini-lien', type: 'button', onclick: async () => { S.textes = avant; sauverBrouillon(); await chargerEditeur(true); b.remove(); toast('Textes d\'avant remis.'); } }, 'Annuler')),
      r.remarque ? el('p', {}, r.remarque) : null, el('p', {}, 'Relisez chaque texte : faites-le vérifier par quelqu\'un qui parle la langue avant d\'imprimer.'));
    $('edit-panneau').prepend(b);
  } catch (e) { toast(e.message || 'Traduction impossible.'); }
}

/* ================= 12. Sélection multiple et groupes ================= */
function entrerMulti() { ED.modeMulti = true; ED.multi = ED.sel ? [ED.sel.getAttribute('data-ri')] : []; majSelection(); panneauEditeur(); toast('Touchez les autres éléments à ajouter.'); }
function sortirMulti() { ED.modeMulti = false; ED.multi = []; majSelection(); panneauEditeur(); }
function elsMulti() { return (ED.multi || []).map(k => [...ED.doc.querySelectorAll('[data-ri]')].find(x => x.getAttribute('data-ri') === k)).filter(Boolean); }
function deplacerVers(e, dx, dy) { const rr = retouche(e, true); if (dx) rr.x = Math.round((rr.x || 0) + dx); if (dy) rr.y = Math.round((rr.y || 0) + dy); if (!rr.x) delete rr.x; if (!rr.y) delete rr.y; }
function alignerEntre(mode) {
  const els = elsMulti(); if (els.length < 2) return; memoriser();
  const R = els.map(e => e.getBoundingClientRect());
  const g = Math.min(...R.map(b => b.left)), d = Math.max(...R.map(b => b.right)), h = Math.min(...R.map(b => b.top)), bas = Math.max(...R.map(b => b.bottom));
  els.forEach((e, i) => { const b = R[i];
    if (mode === 'g') deplacerVers(e, g - b.left, 0); if (mode === 'd') deplacerVers(e, d - b.right, 0); if (mode === 'c') deplacerVers(e, (g + d) / 2 - (b.left + b.width / 2), 0);
    if (mode === 'h') deplacerVers(e, 0, h - b.top); if (mode === 'b') deplacerVers(e, 0, bas - b.bottom); if (mode === 'm') deplacerVers(e, 0, (h + bas) / 2 - (b.top + b.height / 2)); });
  edAppliquer(); panneauEditeur(); sauverBrouillon();
}
function repartir(axe) {
  const els = elsMulti(); if (els.length < 3) return; memoriser();
  const L = els.map(e => ({ e, b: e.getBoundingClientRect() })).sort((a, z) => axe === 'x' ? a.b.left - z.b.left : a.b.top - z.b.top);
  const debut = axe === 'x' ? L[0].b.left : L[0].b.top, fin = axe === 'x' ? L[L.length - 1].b.right : L[L.length - 1].b.bottom;
  const somme = L.reduce((t, o) => t + (axe === 'x' ? o.b.width : o.b.height), 0), ecart = (fin - debut - somme) / (L.length - 1);
  let pos = debut;
  L.forEach(o => { const avant = axe === 'x' ? o.b.left : o.b.top; deplacerVers(o.e, axe === 'x' ? pos - avant : 0, axe === 'y' ? pos - avant : 0); pos += (axe === 'x' ? o.b.width : o.b.height) + ecart; });
  edAppliquer(); panneauEditeur(); sauverBrouillon();
}
function centrerEnsemble(axe) {
  const els = elsMulti(); if (!els.length) return; memoriser();
  const R = els.map(e => e.getBoundingClientRect());
  const dx = axe === 'x' ? S.m.largeur / 2 - (Math.min(...R.map(b => b.left)) + Math.max(...R.map(b => b.right))) / 2 : 0;
  const dy = axe === 'y' ? S.m.hauteur / 2 - (Math.min(...R.map(b => b.top)) + Math.max(...R.map(b => b.bottom))) / 2 : 0;
  els.forEach(e => deplacerVers(e, dx, dy)); edAppliquer(); panneauEditeur(); sauverBrouillon();
}
function grouper() {
  const cles = ED.multi || []; if (cles.length < 2) return; memoriser();
  const pris = new Set(Object.values(S.retouches).map(r => r.g).filter(Boolean)); let g = 1; while (pris.has(g)) g++;
  cles.forEach(k => { S.retouches[k] = { ...(S.retouches[k] || {}), g }; });
  sauverBrouillon(); toast('Groupé : faites glisser un élément, tout le groupe suit.'); sortirMulti();
}
function degrouper(g) { memoriser(); Object.values(S.retouches).forEach(r => { if (r.g === g) delete r.g; }); edAppliquer(); panneauEditeur(); sauverBrouillon(); toast('Groupe défait.'); }
function selectionnerGroupe(g) { ED.modeMulti = true; ED.multi = Object.keys(S.retouches).filter(k => S.retouches[k].g === g); majSelection(); panneauEditeur(); }
function panneauMulti(p) {
  const els = elsMulti(), n = els.length;
  const groupes = [...new Set(els.map(e => (S.retouches[e.getAttribute('data-ri')] || {}).g))];
  const memeGroupe = n >= 2 && groupes.length === 1 && groupes[0];
  const b = (t, f, actif = true) => el('button', { type: 'button', disabled: actif ? null : 'disabled', onclick: f }, t);
  p.append(el('div', { style: 'display:flex;align-items:center;gap:8px' }, el('div', { class: 'cible', style: 'flex:1' }, `Sélection multiple : ${n} élément${n > 1 ? 's' : ''}`),
      el('button', { class: 'mini-lien', type: 'button', onclick: sortirMulti }, 'Terminer')),
    el('p', { class: 'sous', style: 'font-size:13px;margin:0' }, n < 2 ? 'Touchez sur l\'affiche les éléments à ajouter.' : 'Faites glisser l\'un d\'eux : tous bougent ensemble. Touchez un autre élément pour l\'ajouter.'),
    el('div', { class: 'ex-puces' }, ...els.map(e => el('button', { type: 'button', class: 'ex-puce', onclick: () => { ED.multi = ED.multi.filter(k => k !== e.getAttribute('data-ri')); majSelection(); panneauEditeur(); } }, decrireElement(e).slice(0, 26) + ' ✕'))));
  if (n >= 2) p.append(
    el('div', { class: 'ligne-ed' }, el('span', {}, 'Aligner entre eux'), el('div', { class: 'outils' },
      b('⇤ Gauches', () => alignerEntre('g')), b('Centres', () => alignerEntre('c')), b('Droites ⇥', () => alignerEntre('d')),
      b('⤒ Hauts', () => alignerEntre('h')), b('Milieux', () => alignerEntre('m')), b('Bas ⤓', () => alignerEntre('b')))),
    el('div', { class: 'ligne-ed' }, el('span', {}, 'Espacer pareil'), el('div', { class: 'outils' },
      b('⇹ En largeur', () => repartir('x'), n >= 3), b('En hauteur', () => repartir('y'), n >= 3))),
    el('div', { class: 'ligne-ed' }, el('span', {}, 'L\'ensemble sur l\'affiche'), el('div', { class: 'outils' },
      b('Centrer en largeur', () => centrerEnsemble('x')), b('Centrer en hauteur', () => centrerEnsemble('y')))),
    el('div', { class: 'outils' },
      memeGroupe ? b('Dégrouper', () => { degrouper(memeGroupe); sortirMulti(); }) : b('Grouper', grouper),
      b('Masquer tout', () => { memoriser(); ED.multi.forEach(k => { S.retouches[k] = { ...(S.retouches[k] || {}), h: 1 }; }); edAppliquer(); panneauEditeur(); })));
}
/* bouton d'entrée + infos de groupe dans le panneau d'un élément */
(function () {
  const avant = sectionsSelection;
  sectionsSelection = function (p, e, r, o) {
    // en haut du panneau, juste sous le nom de l'élément
    const haut = [el('div', { class: 'outils' }, el('button', { type: 'button', onclick: entrerMulti }, '☐ Sélectionner plusieurs éléments'))];
    if (r.g) haut.unshift(el('div', { class: 'ligne-ed' }, el('span', {}, 'Fait partie d\'un groupe'), el('div', { class: 'outils' },
      el('button', { type: 'button', onclick: () => selectionnerGroupe(r.g) }, 'Voir le groupe'), el('button', { type: 'button', onclick: () => degrouper(r.g) }, 'Dégrouper'))));
    if (p.firstElementChild) p.firstElementChild.after(...haut); else p.append(...haut);
    avant(p, e, r, o);
  };
  const glob = sectionsGlobales;
  sectionsGlobales = function () { return [el('button', { class: 'btn', type: 'button', style: 'height:42px;font-size:13.5px', onclick: entrerMulti }, '☐ Sélectionner plusieurs éléments'), ...glob()]; };
})();

/* ================= 13. Mes modèles : garder une affiche pour la refaire chaque semaine ================= */
const MAX_MES_MODELES = 30;
async function lireMesModeles() { try { return (await baseFaire('readonly', st => st.get('mesmodeles'))) || []; } catch (e) { return []; } }
function ouvrirGarderModele() {
  if (!S || !S.resultat) return;
  if (comptesActifs() && RANGS[(POINTS.compte || {}).formule || 'gratuit'] < 1) { besoinPoints('formule', 'Mes modèles est inclus à partir du pack Essentiel.'); return; }
  const premier = Object.values(S.textes).find(v => String(v || '').trim()) || S.m.nom || '';
  $('mm-nom').value = String(premier).replace(/\*/g, '').slice(0, 40);
  $('feuille-modele').classList.add('ouverte'); setTimeout(() => $('mm-nom').focus(), 200);
}
async function garderModele() {
  const nom = $('mm-nom').value.trim() || 'Mon modèle';
  try {
    const vignette = await vignetteDe(S.resultat);
    const h = { id: Date.now(), nom, quand: Date.now(), m: S.m.perso ? S.m : { id: S.m.id }, textes: { ...S.textes }, photos: { ...S.photos }, originaux: { ...(S.originaux || {}) },
      couleurs: { ...S.couleurs }, effets: S.effets, effetsChoisis: S.effetsChoisis, retouches: S.retouches || {}, calques: S.calques || [], lignes: S.lignes || {}, precisions: S.precisions, vignette };
    const liste = (await lireMesModeles()).filter(x => x.nom !== nom);
    liste.unshift(h);
    await baseFaire('readwrite', st => st.put(liste.slice(0, MAX_MES_MODELES), 'mesmodeles'));
    $('feuille-modele').classList.remove('ouverte');
    toast(`« ${nom} » est gardé dans Mes modèles, sur l'accueil.`);
    afficherMesModeles();
  } catch (e) { toast('Impossible d\'enregistrer ce modèle sur ce téléphone.'); }
}
async function supprimerMonModele(id) {
  if (!confirm('Supprimer ce modèle ?')) return;
  const liste = (await lireMesModeles()).filter(x => x.id !== id);
  await baseFaire('readwrite', st => st.put(liste, 'mesmodeles')); afficherMesModeles();
}
async function afficherMesModeles() {
  const z = $('mes-modeles'); if (!z) return; z.innerHTML = '';
  const liste = (await lireMesModeles()).filter(h => h.m.perso || modeles.some(m => m.id === h.m.id));
  if (!liste.length) return;
  const rang = el('div', { class: 'recentes-rang' });
  liste.forEach(h => rang.append(el('div', { class: 'recente mm' },
    el('button', { type: 'button', class: 'mm-ouvrir', onclick: () => refaire(h), 'aria-label': 'Utiliser ' + h.nom },
      el('img', { src: URL.createObjectURL(h.vignette), alt: '' }), el('span', {}, h.nom)),
    el('button', { type: 'button', class: 'mm-suppr', 'aria-label': 'Supprimer ' + h.nom, onclick: () => supprimerMonModele(h.id) }, '✕'))));
  z.append(el('div', { class: 'recentes-tete' }, el('span', { class: 'surtitre' }, 'Mes modèles'),
    el('span', { class: 'sous', style: 'font-size:12px' }, 'Vos affiches gardées : touchez pour changer les prix, la date…')), rang);
}
(function () {
  const rep = window.afficherReprise;
  window.afficherReprise = async function () { await rep(); afficherMesModeles(); };
  afficherMesModeles(); setTimeout(afficherMesModeles, 1500);
})();
