/* Agent contenu (voir agent.py) : règles du client, programme de la semaine, préparation, correction, validation.
   Tous les textes affichés sont réunis dans TX : une seule liste à relire et à valider. */
const TX = {
  nom: 'Mon agent',
  accueil_titre: 'Mon agent contenu', accueil_texte: 'Il propose votre semaine et prépare vos textes, affiches et vidéos, selon vos règles.',
  intro_titre: 'Un agent qui prépare vos publications',
  intro_texte: 'Donnez vos règles une seule fois. Chaque semaine, l\'agent propose un programme, puis prépare chaque contenu. Vous relisez, vous corrigez, vous publiez.',
  intro_points: ['Vous choisissez les jours et le type de contenu.', 'Il n\'utilise que vos prix, vos contacts et vos informations.', 'Rien n\'est publié sans vous.'],
  intro_bouton: 'Choisir mes règles',
  connexion: 'Créez votre compte ou connectez-vous : vos règles et vos contenus vous suivront sur tous vos téléphones.', connexion_bouton: 'Créer mon compte ou me connecter',
  regles_titre: 'Les règles de mon agent', regles_texte: 'L\'agent les suit pour chaque contenu. Vous pouvez les changer quand vous voulez.',
  bloc_activite: 'Votre activité', bloc_style: 'Votre style', bloc_rythme: 'Votre rythme', bloc_limites: 'Vos limites', bloc_retenues: 'Corrections retenues',
  c_nom: 'Nom de l\'activité', e_nom: 'Ex. : Boutique Al Baraka',
  c_activite: 'Que faites-vous ?', e_activite: 'Ex. : vente de pagnes et couture sur mesure pour femmes et enfants',
  c_offres: 'Vos produits, services et prix', e_offres: 'Ex. :\nPagne wax : 12 000 F\nCouture : à partir de 5 000 F',
  a_offres: 'L\'agent n\'écrira que les prix et les chiffres donnés ici.',
  c_lieu: 'Où vous trouver ?', e_lieu: 'Ex. : Grand marché de Niamey, face à la pharmacie',
  c_contact: 'Contact à afficher', e_contact: 'Ex. : +227 90 00 00 00',
  c_public: 'À qui parlez-vous ?', e_public: 'Ex. : femmes de 20 à 45 ans à Niamey',
  c_but: 'Votre but principal', buts: { vendre: 'Vendre', informer: 'Informer', recruter: 'Recruter', fideliser: 'Fidéliser', sensibiliser: 'Sensibiliser' },
  c_ton: 'Le ton', tons: { chaleureux: 'Chaleureux', professionnel: 'Professionnel', dynamique: 'Dynamique', pedagogue: 'Pédagogue', humour: 'Avec humour' },
  c_langue: 'La langue', langues: { fr: 'Français', ha: 'Haoussa', dje: 'Zarma', en: 'Anglais' },
  c_longueur: 'La longueur des textes', longueurs: { court: 'Courts', moyen: 'Moyens', long: 'Longs' },
  c_emojis: 'Les émojis', emojis: { aucun: 'Aucun', peu: 'Quelques-uns', beaucoup: 'Beaucoup' },
  c_hashtags: 'Ajouter des hashtags sur Facebook',
  jours: ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche'], jours_courts: ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'],
  types_courts: { '': 'Rien', texte: 'Texte', affiche: 'Affiche', video: 'Vidéo' }, types: { texte: 'Texte', affiche: 'Affiche', video: 'Vidéo animée' },
  a_rythme: 'Choisissez ce que l\'agent prépare chaque jour.', c_heure: 'Heure de vos rappels',
  c_toujours: 'À respecter toujours', e_toujours: 'Ex. : vouvoyer, rappeler que l\'essayage est gratuit',
  c_jamais: 'À ne jamais faire', e_jamais: 'Ex. : parler de politique, citer un concurrent',
  c_mots: 'Mots interdits', e_mots: 'Ex. : pas cher, soldes', a_mots: 'Séparez-les par des virgules.',
  oublier: 'Oublier', enregistrer: 'Enregistrer mes règles', enregistre: 'Règles enregistrées.',
  semaine_de: 'Semaine du', prec: 'Semaine précédente', suiv: 'Semaine suivante', mes_regles: 'Mes règles',
  vide_titre: 'Aucun contenu cette semaine', vide_passe: 'Aucun contenu cette semaine-là.',
  vide_texte: 'L\'agent propose un sujet pour chaque jour choisi. Vous gardez, changez ou supprimez.',
  proposer: 'Proposer mon programme', reproposer: 'Proposer d\'autres sujets', programme_attente: 'L\'agent prépare votre semaine… 20 à 40 secondes.',
  tout: n => `Tout préparer (${n})`, tout_question: (n, p) => `Préparer ${n} contenus pour ${p} ?`,
  etats: { propose: 'Proposé', pret: 'À relire', valide: 'Validé', publie: 'Publié' },
  preparer: 'Préparer', ouvrir: 'Relire', voir: 'Ouvrir', modifier: 'Changer le sujet', attente: 'Préparation…', prepare: 'Contenu prêt à relire.',
  rappels: 'Ajouter les rappels à mon calendrier', rappels_vide: 'Validez d\'abord un contenu à venir.', rappel_titre: 'Publier :',
  sujet: 'Sujet', message: 'Message à faire passer', date: 'Date de publication', type: 'Type de contenu', garder: 'Enregistrer', garde: 'Enregistré.',
  pourquoi: 'Pourquoi ce sujet : ', verifier: 'À vérifier avant de publier', completer: 'Il reste à compléter',
  affiche: 'Votre affiche', affiche_bouton: 'Compléter mon affiche', video: 'Votre vidéo', video_bouton: 'Compléter ma vidéo',
  visuel_note: 'La création de l\'affiche ou de la vidéo se paie au tarif habituel.',
  whatsapp: 'Statut et groupes WhatsApp', facebook: 'Facebook', copier: 'Copier', copie: 'Texte copié.', partager: 'Partager',
  corriger: 'Demander une correction', e_corriger: 'Ex. : plus court, et parle de la livraison', retenir: 'Retenir cette règle pour les prochains contenus',
  corriger_bouton: 'Corriger', corrige: 'Textes corrigés.', valider: 'Valider', valide: 'Contenu validé.', publie_bouton: 'Marquer comme publié', publie: 'Marqué comme publié.',
  rouvrir: 'Remettre à relire', supprimer: 'Supprimer', supprimer_question: 'Supprimer ce contenu ?', supprime: 'Contenu supprimé.',
  suite_titre: 'Continuer avec mon agent', suite_texte: 'À partir de cette affiche : les textes de publication et une vidéo animée assortie.', suite_bouton: 'Préparer le texte et la vidéo',
  reseau: 'Connexion impossible. Réessayez dans un instant.', annule: 'Action annulée : aucun point retiré.',
};
const AG = { regles: null, contenus: [], couts: {}, auj: '', lundi: '', ouvert: null, occupe: new Set(), charge: false };
const AG_IC = {
  texte: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 11h16M4 16h10"/></svg>',
  affiche: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="m5 16 4-4 3 3 2-2 5 5"/></svg>',
  video: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="14" height="14" rx="2"/><path d="m17 10 4-2.5v9L17 14"/></svg>',
  agent: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18M8.5 15.5l2.2 2.2 4.8-4.8"/></svg>',
};

/* ---- outils ---- */
const agDate = iso => new Date(iso + 'T12:00:00');
const agIso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const agPlus = (iso, n) => { const d = agDate(iso); d.setDate(d.getDate() + n); return agIso(d); };
const agLundi = iso => agPlus(iso, -((agDate(iso).getDay() + 6) % 7));
const agLong = iso => agDate(iso).toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });
const agFrais = (cle, court) => comptesActifs() && AG.couts[cle] ? ` · ${court ? AG.couts[cle] + ' pt' + (AG.couts[cle] > 1 ? 's' : '') : pts(AG.couts[cle])}` : '';
async function agAppel(url, methode, corps) {
  let r;
  try { r = await fetch(url, { method: methode || 'GET', headers: corps ? { 'Content-Type': 'application/json' } : {}, body: corps ? JSON.stringify(corps) : undefined }); }
  catch (e) { throw new Error(e && e.message === TX.annule ? TX.annule : TX.reseau); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok || !j.ok) { const e = new Error(j.error || TX.reseau); e.code = j.code; throw e; }
  return j;
}
function agRemplacer(c) { const i = AG.contenus.findIndex(x => x.id === c.id); if (i < 0) AG.contenus.push(c); else AG.contenus[i] = c; }
function agChoix(options, valeur, choisir, classe) {
  const z = el('div', { class: classe || 'ag-puces', role: 'group' });
  Object.entries(options).forEach(([k, lib]) => z.append(el('button', { type: 'button', 'aria-pressed': String(k === valeur()), onclick: ev => {
    choisir(k); z.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === ev.currentTarget))); } }, lib)));
  return z;
}
async function agCopier(t) {
  try { await navigator.clipboard.writeText(t); }
  catch (e) { const ta = el('textarea', {}); ta.value = t; document.body.append(ta); ta.select(); document.execCommand('copy'); ta.remove(); }
  toast(TX.copie);
}
const agAttente = t => el('div', { class: 'attente', role: 'status' }, el('div', { class: 'anneau' }), el('p', { class: 'sous' }, t));

/* ---- entrée ---- */
async function ouvrirAgent() {
  if (AG.chargement) return;
  AG.chargement = true; aller('e-agent');
  try { await chargerAgent(); } finally { AG.chargement = false; }
}
async function chargerAgent() {
  const z = $('ag-contenu');
  if (!AG.charge) { z.innerHTML = ''; z.append(agAttente('Chargement…')); }
  for (let i = 0; i < 40 && !POINTS.charge; i++) await new Promise(ok => setTimeout(ok, 100));
  if (!POINTS.compte) { AG.charge = false; dessinerAgent(); return; }
  try {
    const j = await agAppel('/agent');
    Object.assign(AG, { regles: j.regles, contenus: j.contenus, couts: j.couts, auj: j.aujourdhui, charge: true });
    if (!AG.lundi) {
      AG.lundi = agLundi(AG.auj);
      // samedi ou dimanche sans programme : la semaine qui vient est plus utile
      if (agDate(AG.auj).getDay() % 6 === 0 && !AG.contenus.some(c => agLundi(c.jour) === AG.lundi)) AG.lundi = agPlus(AG.lundi, 7);
    }
    dessinerAgent();
  } catch (e) { z.innerHTML = ''; z.append(el('div', { class: 'erreur' }, e.message), el('button', { class: 'btn or plein', type: 'button', onclick: () => { history.back(); setTimeout(ouvrirAgent, 200); } }, 'Réessayer')); }
}
function dessinerAgent() {
  const z = $('ag-contenu'); if (!z) return; z.innerHTML = '';
  $('ag-regles-btn').style.visibility = AG.regles && POINTS.compte ? '' : 'hidden';
  if (!POINTS.compte || !AG.regles) {
    z.append(el('div', { class: 'titre-bloc' }, el('h1', {}, TX.intro_titre), el('p', { class: 'sous' }, TX.intro_texte)),
      el('div', { class: 'prop-info' }, el('ul', {}, ...TX.intro_points.map(t => el('li', {}, t)))));
    if (!comptesActifs()) z.append(el('p', { class: 'note' }, 'Les comptes ne sont pas encore activés.'));
    else if (!POINTS.compte) z.append(el('p', { class: 'sous' }, TX.connexion), el('button', { class: 'btn or plein', type: 'button', onclick: () => ouvrirPoints() }, TX.connexion_bouton));
    else z.append(el('button', { class: 'btn or plein', type: 'button', onclick: ouvrirReglesAgent }, TX.intro_bouton));
    return;
  }
  const semaine = [...Array(7)].map((_, i) => agPlus(AG.lundi, i));
  const items = AG.contenus.filter(c => semaine.includes(c.jour)).sort((a, b) => a.jour.localeCompare(b.jour));
  const fleche = (sens, lib) => el('button', { class: 'icone-btn', type: 'button', 'aria-label': lib, onclick: () => { AG.lundi = agPlus(AG.lundi, sens * 7); dessinerAgent(); },
    html: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${sens < 0 ? 'm15 18-6-6 6-6' : 'm9 18 6-6-6-6'}"/></svg>` });
  z.append(el('div', { class: 'ag-nav' }, fleche(-1, TX.prec), el('strong', {}, `${TX.semaine_de} ${agDate(AG.lundi).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' })}`), fleche(1, TX.suiv)),
    el('div', { class: 'ag-semaine' }, ...semaine.map((j, i) => {
      const c = items.find(x => x.jour === j);
      return el('div', { class: 'ag-jour' + (j === AG.auj ? ' auj' : ''), title: c ? TX.etats[c.statut] : '' }, TX.jours_courts[i], el('b', {}, String(agDate(j).getDate())), el('i', { class: c ? c.statut : '' }));
    })));
  const passee = semaine[6] < AG.auj, libres = AG.regles.semaine.some((t, i) => t && semaine[i] >= AG.auj && !items.some(c => c.jour === semaine[i] && c.statut !== 'propose'));
  if (AG.occupe.has('programme')) { z.append(agAttente(TX.programme_attente)); return; }
  if (!items.length) {
    z.append(el('div', { class: 'titre-bloc' }, el('h1', { style: 'font-size:20px' }, passee ? TX.vide_passe : TX.vide_titre), passee ? null : el('p', { class: 'sous' }, TX.vide_texte)));
    if (!passee) z.append(el('button', { class: 'btn or plein', type: 'button', onclick: proposerProgramme }, TX.proposer + agFrais('programme')));
    return;
  }
  const aFaire = items.filter(c => c.statut === 'propose' && c.jour >= AG.auj);
  if (aFaire.length > 1) z.append(el('button', { class: 'btn or plein', type: 'button', disabled: AG.occupe.size ? '' : null, onclick: () => toutPreparer(aFaire) }, TX.tout(aFaire.length)));
  items.forEach(c => z.append(carteContenu(c)));
  if (aFaire.length && libres) z.append(el('button', { class: 'btn', type: 'button', disabled: AG.occupe.size ? '' : null, onclick: proposerProgramme }, TX.reproposer + agFrais('programme')));
  if (items.some(c => c.statut === 'valide')) z.append(el('button', { class: 'btn', type: 'button', onclick: rappelsAgent }, TX.rappels));
}
function carteContenu(c) {
  const occupe = AG.occupe.has(c.id);
  return el('article', { class: 'ag-carte ' + c.statut },
    el('div', { class: 'ag-tete' }, el('span', { class: 'ag-ic ' + c.type, 'aria-hidden': 'true', html: AG_IC[c.type] }),
      el('div', { class: 'ag-tx' }, el('small', {}, `${agLong(c.jour)} · ${TX.types[c.type]}`), el('strong', {}, c.sujet)),
      el('span', { class: 'ag-etat ' + c.statut }, TX.etats[c.statut])),
    c.statut === 'propose' ? el('p', {}, c.message) : el('p', {}, String(c.whatsapp || '').slice(0, 130) + (String(c.whatsapp || '').length > 130 ? '…' : '')),
    c.statut === 'propose'
      ? el('div', { class: 'deux' }, el('button', { class: 'btn', type: 'button', disabled: occupe ? '' : null, onclick: () => ouvrirContenu(c.id) }, TX.modifier),
        el('button', { class: 'btn or', type: 'button', disabled: occupe ? '' : null, onclick: () => preparerContenu(c.id) }, occupe ? el('span', { class: 'ag-tourne', 'aria-hidden': 'true' }) : null, occupe ? TX.attente : TX.preparer + agFrais(c.type, true)))
      : el('button', { class: 'btn' + (c.statut === 'pret' ? ' or' : ''), type: 'button', style: 'flex:none', onclick: () => ouvrirContenu(c.id) }, c.statut === 'pret' ? TX.ouvrir : TX.voir));
}

/* ---- programme et préparation ---- */
async function proposerProgramme() {
  if (AG.occupe.has('programme')) return;
  AG.occupe.add('programme'); dessinerAgent();
  try { AG.contenus = (await agAppel('/agent/programme', 'POST', { semaine: AG.lundi })).contenus; }
  catch (e) { toast(e.message); }
  AG.occupe.delete('programme'); dessinerAgent();
}
async function preparerContenu(id, silencieux) {
  const c = AG.contenus.find(x => x.id === id); if (!c || AG.occupe.has(id)) return false;
  AG.occupe.add(id); agRafraichir(id);
  let ok = false;
  try { agRemplacer((await agAppel('/agent/' + c.type, 'POST', { id })).contenu); ok = true; if (!silencieux) toast(TX.prepare); }
  catch (e) { toast(e.message); }
  AG.occupe.delete(id); agRafraichir(id);
  return ok;
}
async function toutPreparer(liste) {
  const total = liste.reduce((n, c) => n + (AG.couts[c.type] || 0), 0);
  if (!confirm(TX.tout_question(liste.length, pts(total)))) return;
  for (const c of liste) if (!(await preparerContenu(c.id, true))) break;  // plus de points, plus de réseau : on s'arrête là
}
function agRafraichir(id) {
  if (ecranActif() === 'e-agent') dessinerAgent();
  else if (ecranActif() === 'e-agent-contenu' && AG.ouvert === id) dessinerContenu();
}

/* ---- un contenu ---- */
function ouvrirContenu(id) { AG.ouvert = id; dessinerContenu(); aller('e-agent-contenu'); requestAnimationFrame(agAjuster); }
async function majContenu(id, d, message) {
  try { const j = await agAppel('/agent/contenu/' + id, 'PATCH', d); agRemplacer(j.contenu); if (message) toast(message); return true; }
  catch (e) { toast(e.message); return false; }
}
function dessinerContenu() {
  const c = AG.contenus.find(x => x.id === AG.ouvert), z = $('ag-detail'); if (!z) return; z.innerHTML = '';
  if (!c) return;
  const occupe = AG.occupe.has(c.id), propose = c.statut === 'propose';
  z.append(el('div', { class: 'ag-tete' }, el('span', { class: 'ag-ic ' + c.type, 'aria-hidden': 'true', html: AG_IC[c.type] }),
    el('div', { class: 'ag-tx' }, el('small', {}, `${agLong(c.jour)} · ${TX.types[c.type]}`), el('strong', {}, c.sujet)), el('span', { class: 'ag-etat ' + c.statut }, TX.etats[c.statut])));
  if (occupe) { z.append(agAttente(TX.attente)); return; }
  if (propose) {
    const sujet = el('input', { id: 'ag-sujet', maxlength: 90 }), msg = el('textarea', { id: 'ag-message', rows: 4, maxlength: 500 }), date = el('input', { id: 'ag-date', type: 'date' });
    sujet.value = c.sujet; msg.value = c.message || ''; date.value = c.jour; let type = c.type;
    const change = () => sujet.value !== c.sujet || msg.value !== (c.message || '') || date.value !== c.jour || type !== c.type;
    const garder = async () => !change() || await majContenu(c.id, { sujet: sujet.value, message: msg.value, jour: date.value, type });
    if (c.raison) z.append(el('p', { class: 'sous' }, TX.pourquoi + c.raison));
    z.append(el('fieldset', {}, el('div', { class: 'champ' }, el('label', { for: 'ag-sujet' }, TX.sujet), sujet), el('div', { class: 'champ' }, el('label', { for: 'ag-message' }, TX.message), msg),
      el('div', { class: 'champ' }, el('label', {}, TX.type), agChoix({ texte: TX.types_courts.texte, affiche: TX.types_courts.affiche, video: TX.types_courts.video }, () => type, k => { type = k; b.textContent = TX.preparer + agFrais(k); }, 'ag-choix')),
      el('div', { class: 'champ' }, el('label', { for: 'ag-date' }, TX.date), date)));
    const b = el('button', { class: 'btn or', type: 'button', onclick: async () => { if (await garder()) preparerContenu(c.id); } }, TX.preparer + agFrais(c.type));
    z.append(el('div', { class: 'deux' }, el('button', { class: 'btn', type: 'button', onclick: async () => { if (await garder()) { toast(TX.garde); dessinerContenu(); } } }, TX.garder), b));
  } else {
    const aVoir = c.alertes || [];
    if (aVoir.length) z.append(el('div', { class: 'adapte' }, el('strong', { style: 'color:var(--texte)' }, TX.verifier), el('ul', {}, ...aVoir.map(t => el('li', {}, t)))));
    if ((c.a_completer || []).length) z.append(el('div', { class: 'prop-info' }, el('b', {}, TX.completer), el('ul', {}, ...c.a_completer.map(t => el('li', {}, t)))));
    if (c.type === 'affiche' && c.affiche) z.append(blocVisuel(c, TX.affiche, TX.affiche_bouton, () => ouvrirAfficheAgent(c)));
    if (c.type === 'video' && c.video_textes) z.append(blocVisuel(c, TX.video, TX.video_bouton, () => ouvrirVideoAgent(c)));
    const zones = {};
    [['whatsapp', TX.whatsapp, 6], ['facebook', TX.facebook, 9]].forEach(([k, lib, n]) => {
      const ta = zones[k] = el('textarea', { rows: n, 'aria-label': lib }); ta.value = c[k] || '';
      ta.addEventListener('change', () => { if (ta.value !== c[k]) majContenu(c.id, { [k]: ta.value }, TX.garde).then(ok => ok && dessinerContenu()); });
      z.append(el('div', { class: 'legende' }, el('div', { class: 'tete' }, el('b', {}, lib), el('span', { class: 'ag-actions' },
        el('button', { class: 'mini-lien', type: 'button', onclick: () => agCopier(ta.value) }, TX.copier),
        el('button', { class: 'mini-lien', type: 'button', onclick: () => partagerTexteAgent(k, ta.value) }, TX.partager))), ta));
    });
    if (c.statut !== 'publie') {
      const dem = el('input', { id: 'ag-corr', maxlength: 400, placeholder: TX.e_corriger }), ret = el('input', { type: 'checkbox' });
      z.append(el('fieldset', { class: 'facultatif' }, el('div', { class: 'champ' }, el('label', { for: 'ag-corr' }, TX.corriger), dem), el('label', { class: 'accord' }, ret, el('span', {}, TX.retenir)),
        el('button', { class: 'btn', type: 'button', onclick: () => corrigerContenu(c.id, dem.value.trim(), ret.checked) }, TX.corriger_bouton + agFrais('corriger'))));
    }
    if (c.statut === 'pret') z.append(el('button', { class: 'btn or plein', type: 'button', onclick: () => changerEtat(c.id, 'valide', TX.valide) }, TX.valider));
    if (c.statut === 'valide') z.append(el('button', { class: 'btn or plein', type: 'button', onclick: () => changerEtat(c.id, 'publie', TX.publie) }, TX.publie_bouton));
    if (c.statut !== 'pret') z.append(el('button', { class: 'btn', type: 'button', onclick: () => changerEtat(c.id, 'pret') }, TX.rouvrir));
  }
  z.append(el('button', { class: 'mini-lien', type: 'button', style: 'align-self:center;color:var(--corail-clair)', onclick: () => supprimerContenu(c.id) }, TX.supprimer));
}
async function changerEtat(id, statut, message) { if (await majContenu(id, { statut }, message)) dessinerContenu(); window.scrollTo({ top: 0, behavior: 'smooth' }); }
async function supprimerContenu(id) {
  if (!confirm(TX.supprimer_question)) return;
  try { await agAppel('/agent/contenu/' + id, 'DELETE'); AG.contenus = AG.contenus.filter(c => c.id !== id); toast(TX.supprime); history.back(); } catch (e) { toast(e.message); }
}
async function corrigerContenu(id, demande, retenir) {
  if (demande.length < 4) { toast('Dites ce qu\'il faut corriger.'); return; }
  AG.occupe.add(id); dessinerContenu();
  try { const j = await agAppel('/agent/corriger', 'POST', { id, demande, retenir }); agRemplacer(j.contenu); AG.regles = j.regles; toast(TX.corrige); }
  catch (e) { toast(e.message); }
  AG.occupe.delete(id); agRafraichir(id);
}
async function partagerTexteAgent(reseau, t) {
  if (reseau === 'whatsapp') { window.open('https://wa.me/?text=' + encodeURIComponent(t), '_blank', 'noopener'); return; }
  if (navigator.share) { try { await navigator.share({ text: t }); return; } catch (e) { if (e.name === 'AbortError') return; } }
  agCopier(t);
}

/* ---- aperçu, puis éditeur habituel ---- */
function blocVisuel(c, titre, bouton, ouvrir) {
  const f = el('iframe', { title: titre, tabindex: '-1', sandbox: 'allow-scripts allow-same-origin' }), cadre = el('div', { class: 'ag-apercu' }, f);
  const poser = (l, h, html) => { cadre.dataset.l = l; cadre.dataset.h = h; f.srcdoc = html; agAjuster(); };
  (async () => {
    try {
      const envoi = d => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
      if (c.type === 'affiche') {
        for (let i = 0; i < 40 && !modeles.length; i++) await new Promise(ok => setTimeout(ok, 150));
        const m = modeles.find(x => x.id === c.affiche.modele); if (!m) throw 0;
        const coul = COMPTE && COMPTE.utiliserCouleurs ? COMPTE.couleurs : c.affiche.couleurs;
        const r = await fetch('/apercu', envoi({ modele: m.id, textes: { ...Object.fromEntries(m.champs.filter(x => x.requis).map(x => [x.cle, '•••'])), ...c.affiche.valeurs }, couleurs: { ...m.couleurs, ...(coul || {}) }, photos: [] })); if (!r.ok) throw 0;
        poser(m.largeur, m.hauteur, await r.text());
      } else {
        if (!VID.liste.length) VID.liste = (await (await fetch('/videos')).json()).videos || [];
        const m = VID.liste.find(x => x.id === c.video); if (!m) throw 0;
        const d = vidDims(m, m.format), r = await fetch('/video/apercu', envoi({ id: m.id, textes: c.video_textes, couleurs: (COMPTE && COMPTE.utiliserCouleurs && COMPTE.couleurs) || m.couleurs })); if (!r.ok) throw 0;
        poser(d.l, d.h, await r.text());
      }
    } catch (e) { cadre.remove(); }  // l'aperçu est un confort
  })();
  return el('div', { class: 'corriger' }, el('span', { class: 'surtitre' }, titre), cadre, el('button', { class: 'btn or', type: 'button', style: 'flex:none', onclick: ouvrir }, bouton),
    comptesActifs() ? el('p', { class: 'sous', style: 'font-size:12.5px;margin:0' }, TX.visuel_note) : null);
}
function agAjuster() {
  document.querySelectorAll('.ag-apercu').forEach(c => {
    const l = +c.dataset.l, h = +c.dataset.h, f = c.querySelector('iframe'); if (!l) return;
    const k = (c.clientWidth || 300) / l; f.style.width = l + 'px'; f.style.height = h + 'px'; f.style.transform = `scale(${k})`; c.style.height = Math.round(h * k) + 'px';
  });
}
window.addEventListener('resize', agAjuster);
async function ouvrirAfficheAgent(c) {
  // déjà commencée : on reprend le travail du client, pas la proposition
  if (S && S.projet === c.id) { S.resultat ? aller('e-resultat') : commencerEtapes(S.etape); return; }
  const deja = (await projetsLocaux()).find(b => b.projet === c.id);
  if (deja) { ouvrirProjet({ id: c.id, b: deja }); return; }
  if (POINTS.compte) { try { const l = await (await fetch('/projets')).json(); if (l.ok && l.projets.some(p => p.id === c.id)) { ouvrirProjet({ id: c.id }); return; } } catch (e) {} }
  const m = modeles.find(x => x.id === c.affiche.modele); if (!m) { toast('Modèle introuvable.'); return; }
  const a = c.affiche, r = { ...a, a_completer: c.a_completer };
  if (S) Object.values(S.urls || {}).forEach(u => URL.revokeObjectURL(u));
  S = nouvelEtat(m); S.projet = c.id;
  remplirDepuisCompte();
  const duCompte = S.depuisCompte || {};
  for (const [k, v] of Object.entries(a.valeurs || {})) if (!duCompte[k]) S.textes[k] = v;
  if (a.couleurs && a.couleurs.principale && !(COMPTE && COMPTE.utiliserCouleurs)) Object.assign(S.couleurs, a.couleurs);
  S.precisions = `Usage de l'affiche : ${c.sujet}. ${c.message || ''}`.slice(0, 400);
  if (a.effets && a.effets.ambiance) { try { await choisirAmbiance(a.effets.ambiance, a.effets.elements ? { elements: a.effets.elements } : {}, false); } catch (e) {} }
  PROP = { demande: `${c.sujet}. ${c.message || ''}`, r: { ...r, modele: m.id, raison: '' }, autres: [], actuel: { id: m.id, raison: '' } };
  sauverBrouillon(); $('prop-contenu').innerHTML = ''; aller('e-proposition'); afficherProposition();
}
async function ouvrirVideoAgent(c) {
  if (!VID.liste.length) await ouvrirVideos();
  if (!VID.liste.some(m => m.id === c.video)) { toast('Vidéo inconnue.'); return; }
  const memoire = 'agent_video_' + c.id; let deja = null;
  try { deja = JSON.parse(localStorage.getItem(memoire) || 'null'); } catch (e) {}
  await choisirVideo(c.video);
  const m = VID.m;
  for (const ch of m.champs) VID.textes[ch.cle] = (c.video_textes || {})[ch.cle] || '';  // jamais les exemples du modèle
  if (!deja) { const tel = COMPTE && COMPTE.infos && COMPTE.infos.telephone; if (tel && 'telephone' in VID.textes && !VID.textes.telephone) VID.textes.telephone = tel; }
  VID.couleurs = { ...m.couleurs, ...(COMPTE && COMPTE.utiliserCouleurs ? COMPTE.couleurs : {}) };
  if (deja && deja.id === m.id) { Object.assign(VID.textes, deja.textes); VID.couleurs = deja.couleurs || VID.couleurs; VID.options = deja.options || VID.options; VID.format = deja.format || VID.format; }
  VID.agent = memoire;
  dessinerEtapeVideo(); apercuVideo(true);
}

/* ---- après l'affiche ---- */
async function suiteAgent() {
  const b = $('ag-suite-btn'); if (!S || !S.m) return;
  if (!POINTS.compte) { besoinPoints('connexion', TX.connexion); return; }
  try { if (!AG.charge) { const j = await agAppel('/agent'); Object.assign(AG, { regles: j.regles, contenus: j.contenus, couts: j.couts, auj: j.aujourdhui, charge: true }); AG.lundi = agLundi(AG.auj); } }
  catch (e) { toast(e.message); return; }
  if (!AG.regles) { ouvrirReglesAgent(); return; }
  b.disabled = true; b.textContent = TX.attente;
  try { const j = await agAppel('/agent/suite', 'POST', { modele: S.m.id, textes: S.textes }); agRemplacer(j.contenu); AG.lundi = agLundi(j.contenu.jour); toast(TX.prepare); ouvrirContenu(j.contenu.id); }
  catch (e) { toast(e.message); }
  b.disabled = false; b.textContent = TX.suite_bouton + agFrais('suite');
}

/* ---- règles ---- */
let AGR = null;
function ouvrirReglesAgent() {
  const i = (COMPTE && COMPTE.infos) || {};
  AGR = AG.regles ? JSON.parse(JSON.stringify(AG.regles)) : { nom: i.marque || i.responsable || (POINTS.compte && POINTS.compte.nom) || '', activite: i.activite || '', offres: '', lieu: [i.adresse, i.ville].filter(Boolean).join(', '),
    contact: [i.telephone || i.whatsapp, i.reseau].filter(Boolean).join(' · '), public: '', but: 'vendre', ton: 'chaleureux', langue: 'fr', longueur: 'moyen', emojis: 'peu', hashtags: true,
    semaine: ['texte', '', 'affiche', '', 'texte', '', ''], heure: '10:00', toujours: '', jamais: '', mots_interdits: '', retenues: [] };
  dessinerReglesAgent(); aller('e-agent-regles');
}
function dessinerReglesAgent() {
  const z = $('ag-regles'); z.innerHTML = '';
  const champ = (cle, lib, ex, max, lignes, aide) => {
    const id = 'agr-' + cle, i = lignes ? el('textarea', { id, rows: lignes, maxlength: max, placeholder: ex }) : el('input', { id, maxlength: max, placeholder: ex, autocomplete: 'off' });
    i.value = AGR[cle] || ''; i.addEventListener('input', () => { AGR[cle] = i.value; });
    return el('div', { class: 'champ' }, el('label', { for: id }, lib), i, aide ? el('p', { class: 'aide' }, aide) : null);
  };
  const choix = (cle, lib, options) => el('div', { class: 'champ' }, el('label', {}, lib), agChoix(options, () => AGR[cle], k => { AGR[cle] = k; }));
  const hash = el('input', { type: 'checkbox' }); hash.checked = AGR.hashtags; hash.addEventListener('change', () => { AGR.hashtags = hash.checked; });
  const heure = el('input', { id: 'agr-heure', type: 'time' }); heure.value = AGR.heure; heure.addEventListener('input', () => { AGR.heure = heure.value; });
  z.append(el('div', { class: 'titre-bloc' }, el('h1', { style: 'font-size:24px' }, TX.regles_titre), el('p', { class: 'sous' }, TX.regles_texte)),
    el('fieldset', {}, el('legend', {}, TX.bloc_activite), champ('nom', TX.c_nom, TX.e_nom, 80), champ('activite', TX.c_activite, TX.e_activite, 300, 2), champ('offres', TX.c_offres, TX.e_offres, 1500, 5, TX.a_offres),
      champ('lieu', TX.c_lieu, TX.e_lieu, 160), champ('contact', TX.c_contact, TX.e_contact, 160), champ('public', TX.c_public, TX.e_public, 200)),
    el('fieldset', {}, el('legend', {}, TX.bloc_rythme), el('p', { class: 'sous', style: 'margin:0' }, TX.a_rythme),
      ...TX.jours.map((j, i) => el('div', { class: 'ag-ligne' }, el('span', {}, j), agChoix({ rien: TX.types_courts[''], texte: TX.types_courts.texte, affiche: TX.types_courts.affiche, video: TX.types_courts.video },
        () => AGR.semaine[i] || 'rien', k => { AGR.semaine[i] = k === 'rien' ? '' : k; }, 'ag-choix'))),
      el('div', { class: 'champ' }, el('label', { for: 'agr-heure' }, TX.c_heure), heure)),
    el('fieldset', {}, el('legend', {}, TX.bloc_style), choix('but', TX.c_but, TX.buts), choix('ton', TX.c_ton, TX.tons), choix('langue', TX.c_langue, TX.langues), choix('longueur', TX.c_longueur, TX.longueurs), choix('emojis', TX.c_emojis, TX.emojis),
      el('label', { class: 'accord' }, hash, el('span', {}, TX.c_hashtags))),
    el('fieldset', { class: 'facultatif' }, el('legend', {}, TX.bloc_limites), champ('toujours', TX.c_toujours, TX.e_toujours, 400, 2), champ('jamais', TX.c_jamais, TX.e_jamais, 400, 2), champ('mots_interdits', TX.c_mots, TX.e_mots, 300, 0, TX.a_mots)));
  if (AGR.retenues.length) z.append(el('fieldset', { class: 'facultatif' }, el('legend', {}, TX.bloc_retenues), ...AGR.retenues.map((t, i) => el('div', { class: 'ag-regle' }, el('span', {}, t),
    el('button', { class: 'mini-lien', type: 'button', onclick: () => { AGR.retenues.splice(i, 1); const y = window.scrollY; dessinerReglesAgent(); window.scrollTo(0, y); } }, TX.oublier)))));
  const erreur = el('div', { class: 'erreur', role: 'alert', style: 'display:none' });
  const b = el('button', { class: 'btn or plein', type: 'button', onclick: async () => {
    b.disabled = true; erreur.style.display = 'none';
    try {
      const premiere = !AG.regles; AG.regles = (await agAppel('/agent/regles', 'PUT', AGR)).regles; toast(TX.enregistre);
      history.back(); setTimeout(() => { if (premiere && ecranActif() !== 'e-agent') return; dessinerAgent(); }, 60);
    } catch (e) { erreur.textContent = e.message; erreur.style.display = ''; erreur.scrollIntoView({ block: 'center' }); }
    b.disabled = false;
  } }, TX.enregistrer);
  z.append(erreur, b);
}

/* ---- rappels : fichier de calendrier (iPhone, Android, ordinateur), sans service payant ---- */
function rappelsAgent() {
  const items = AG.contenus.filter(c => c.statut === 'valide' && c.jour >= AG.auj);
  if (!items.length) { toast(TX.rappels_vide); return; }
  const net = t => String(t).replace(/([\\;,])/g, '\\$1').replace(/\n/g, '\\n'), maintenant = new Date().toISOString().replace(/[-:]|\.\d+/g, '');
  const plier = l => l.match(/.{1,60}/gsu).join('\r\n ');
  const [h, mn] = AG.regles.heure.split(':').map(Number);
  const evts = items.map(c => {
    const [a, m, j] = c.jour.split('-').map(Number), d = new Date(Date.UTC(a, m - 1, j, h - 1, mn)).toISOString().replace(/[-:]|\.\d+/g, '');  // Niamey : UTC+1
    return ['BEGIN:VEVENT', `UID:${c.id}@affiche-plus`, `DTSTAMP:${maintenant}`, `DTSTART:${d}`, 'DURATION:PT15M', plier(`SUMMARY:${net(`${TX.rappel_titre} ${c.sujet}`)}`),
      plier(`DESCRIPTION:${net(c.whatsapp || '')}`), 'BEGIN:VALARM', 'ACTION:DISPLAY', 'TRIGGER:PT0M', plier(`DESCRIPTION:${net(c.sujet)}`), 'END:VALARM', 'END:VEVENT'].join('\r\n');
  });
  const url = URL.createObjectURL(new Blob([['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Affiche+//Agent//FR', ...evts, 'END:VCALENDAR', ''].join('\r\n')], { type: 'text/calendar' }));
  const a = el('a', { href: url, download: 'publications.ics' }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 5000);
}

/* ---- branchements : visible seulement pour les comptes autorisés, ou pour tous (AGENT_CONTENU=tous) ---- */
(async function () {
  let pourTous = false;
  try { pourTous = !!(await (await fetch('/capacites')).json()).agent; } catch (e) {}
  ROUTES_IA.push('/agent/programme', '/agent/texte', '/agent/affiche', '/agent/video', '/agent/corriger', '/agent/suite');
  $('ag-entree').append(el('button', { class: 'bandeau-inspi', type: 'button', onclick: ouvrirAgent }, el('span', { class: 'ic', 'aria-hidden': 'true', html: AG_IC.agent }),
    el('span', { class: 'tx' }, el('strong', {}, TX.accueil_titre), el('span', {}, TX.accueil_texte)), el('span', { class: 'fl', 'aria-hidden': 'true' }, '→')));
  $('ag-suite').append(el('div', { class: 'corriger' }, el('span', { class: 'surtitre' }, TX.suite_titre), el('p', { class: 'sous', style: 'font-size:12.5px;margin:0' }, TX.suite_texte),
    el('button', { class: 'btn', id: 'ag-suite-btn', type: 'button', onclick: suiteAgent }, TX.suite_bouton)));
  const montrer = () => { const oui = pourTous || !!(POINTS.compte && POINTS.compte.agent); $('ag-entree').hidden = !oui; $('ag-suite').hidden = !oui; if (!oui && /^e-agent/.test(ecranActif())) aller('e-galerie'); };
  montrer();
  // compte changé ou perdu : les contenus d'un autre compte ne restent pas à l'écran
  const points = window.chargerPoints; let vu;
  window.chargerPoints = async function () {
    await points();
    const id = POINTS.compte ? POINTS.compte.telephone : null;
    if (vu !== undefined && id !== vu) Object.assign(AG, { regles: null, contenus: [], charge: false, lundi: '' });
    vu = id; montrer();
    const b = $('ag-suite-btn'), t = POINTS.tarifs && POINTS.tarifs.couts_ia; if (b && t && comptesActifs()) { AG.couts.suite = t['/agent/suite']; if (!b.disabled) b.textContent = TX.suite_bouton + agFrais('suite'); }
  };
  // premier chargement du compte, lancé avant ce fichier
  const attente = setInterval(() => { if (POINTS.charge) { clearInterval(attente); montrer(); } }, 150);
  // retour sur l'agent (bouton du téléphone) : la liste est redessinée
  new MutationObserver(() => { if ($('e-agent').classList.contains('actif') && !AG.chargement) { AG.charge ? dessinerAgent() : POINTS.compte ? ouvrirAgent() : dessinerAgent(); } })
    .observe($('e-agent'), { attributes: true, attributeFilter: ['class'] });
  // vidéo ouverte par l'agent : gardée avec ce contenu, sans toucher au brouillon habituel de ce modèle
  const garder = window.vidGarder, choisir = window.choisirVideo;
  window.vidGarder = function () {
    if (!VID.agent) return garder();
    try { localStorage.setItem(VID.agent, JSON.stringify({ id: VID.m.id, textes: VID.textes, couleurs: VID.couleurs, options: VID.options, format: VID.format })); } catch (e) {}
  };
  window.choisirVideo = function (id) { VID.agent = null; return choisir(id); };
})();
