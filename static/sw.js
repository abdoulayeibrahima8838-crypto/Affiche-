/* Affiche+ — service worker (version __VERSION__).
   But : ouvrir l'application et le montage vidéo sans connexion, SANS jamais servir une ancienne version.
   Règles :
   - jamais d'interception des envois (POST…), des requêtes vers d'autres sites, des lectures partielles (Range),
     ni des adresses du serveur (aperçu, détourage, IA, comptes…) : elles vont toujours directement au réseau ;
   - pages et scripts : le réseau d'abord, la copie gardée seulement hors connexion ;
   - polices, musiques et bibliothèques : la copie gardée d'abord (elles ne changent pas).
   Chaque déploiement change la version : les anciennes copies sont effacées. */
const VERSION = '__VERSION__';
const CACHE = 'affiche-plus-' + VERSION;
const SCRIPTS = ['etat', 'kf', 'rendu', 'graphismes', 'audio', 'audio_pro', 'lecture', 'export', 'sous_titres', 'analyse', 'assistant', 'projets', 'ui', 'ui2', 'couleur', 'anim', 'pro', 'ui3', 'serveur'];
const ESSENTIELS = [
  '/', '/static/manifest.webmanifest', '/static/elements.json',
  '/static/js/rapide.js?v=' + VERSION, '/static/js/videos.js?v=' + VERSION, '/static/js/projets.js?v=' + VERSION,
  '/static/js/montage/montage.css?v=' + VERSION,
  '/static/js/agent/agent.css?v=' + VERSION, '/static/js/agent/agent.js?v=' + VERSION,
  '/static/js/vendor/mp4-muxer.js?v=' + VERSION, '/static/js/vendor/fflate.min.js?v=' + VERSION,
  ...SCRIPTS.map(n => `/static/js/montage/${n}.js?v=${VERSION}`),
];
const FIXES = /^\/static\/(fonts|videos|marque|js\/vendor)\//;          // ne changent pas : la copie d'abord
const CATALOGUES = ['/modeles', '/capacites', '/videos', '/montage/regles', '/compte/tarifs'];

self.addEventListener('install', ev => {
  ev.waitUntil(caches.open(CACHE)
    .then(c => Promise.all(ESSENTIELS.map(u => c.add(new Request(u, { cache: 'reload' })).catch(() => null))))
    .then(() => self.skipWaiting()));
});
self.addEventListener('activate', ev => {
  ev.waitUntil(caches.keys()
    .then(ks => Promise.all(ks.filter(k => k.startsWith('affiche-plus-') && k !== CACHE).map(k => caches.delete(k)))) // garde les modèles de détourage (affiche-ia-…)
    .then(() => self.clients.claim()));
});
self.addEventListener('message', ev => { if (ev.data === 'version?' && ev.source) ev.source.postMessage({ sw: VERSION }); });

function reseauDabord(req, cle) {
  return fetch(req).then(r => {
    if (r && r.ok && r.status === 200 && r.type === 'basic') { const k = r.clone(); caches.open(CACHE).then(c => c.put(cle || req, k)).catch(() => {}); }
    return r;
  }).catch(() => caches.match(cle || req).then(r => r || caches.match(cle || req, { ignoreSearch: true })));
}

self.addEventListener('fetch', ev => {
  const req = ev.request;
  if (req.method !== 'GET') return;                        // envois : jamais interceptés
  if (req.headers.has('range')) return;                     // vidéos et sons lus par morceaux
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;               // autres sites
  if (url.pathname === '/sw.js') return;
  if (req.mode === 'navigate') {
    if (url.pathname !== '/') return;                         // autres pages : le réseau seul
    ev.respondWith(reseauDabord(req, '/').then(r => r || new Response('Hors connexion : réessayez quand le réseau revient.', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } })));
    return;
  }
  if (url.pathname.startsWith('/static/')) {
    if (url.pathname.startsWith('/static/modeles/') || /\.(png|jpe?g|webp|gif|svg)$/i.test(url.pathname) && !FIXES.test(url.pathname)) return; // vignettes : le navigateur gère
    if (FIXES.test(url.pathname)) {
      ev.respondWith(caches.match(req).then(d => d || fetch(req).then(r => {
        if (r && r.ok && r.status === 200) { const k = r.clone(); caches.open(CACHE).then(c => c.put(req, k)).catch(() => {}); }
        return r;
      })));
      return;
    }
    ev.respondWith(reseauDabord(req).then(r => r || new Response('', { status: 504 })));
    return;
  }
  if (CATALOGUES.includes(url.pathname)) {
    ev.respondWith(reseauDabord(req).then(r => r || new Response(url.pathname === '/modeles' ? '[]' : '{}', { status: 200, headers: { 'Content-Type': 'application/json' } })));
  }
  // tout le reste (aperçu, détourage, IA, comptes, partage…) : le réseau directement, sans passer par ici
});
