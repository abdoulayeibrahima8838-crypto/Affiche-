/* Affiche+ — service worker : l'application (et surtout le montage vidéo) s'ouvre sans connexion.
   Les fonctions qui utilisent l'IA ou le serveur restent « Internet requis ». */
const CACHE = 'affiche-plus-v2';
const ESSENTIELS = [
  '/', '/static/manifest.webmanifest', '/static/elements.json',
  '/static/js/montage/montage.css?v=2', '/static/js/vendor/mp4-muxer.js', '/static/js/vendor/fflate.min.js',
  ...['etat', 'kf', 'rendu', 'graphismes', 'audio', 'audio_pro', 'lecture', 'export', 'sous_titres', 'analyse', 'assistant', 'projets', 'ui', 'ui2'].map(n => `/static/js/montage/${n}.js?v=2`),
  ...['lancement', 'message', 'guide', 'appli', 'explication'].map(n => `/static/videos/musique_${n}.m4a`),
];
self.addEventListener('install', ev => {
  ev.waitUntil(caches.open(CACHE).then(c => Promise.all(ESSENTIELS.map(u => c.add(u).catch(() => null)))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', ev => {
  ev.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('affiche-plus-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', ev => {
  const req = ev.request; if (req.method !== 'GET') return;
  const url = new URL(req.url); if (url.origin !== location.origin) return;
  if (url.pathname.startsWith('/static/')) {
    // fichiers statiques : le cache d'abord, mis à jour en arrière-plan
    ev.respondWith(caches.open(CACHE).then(async c => {
      const deja = await c.match(req);
      const reseau = fetch(req).then(r => { if (r.ok && r.status === 200) c.put(req, r.clone()); return r; }).catch(() => null);
      return deja || (await reseau) || new Response('', { status: 504 });
    }));
    return;
  }
  if (['/modeles', '/capacites', '/videos', '/montage/regles', '/compte/tarifs'].includes(url.pathname)) {
    // catalogues : le réseau d'abord, la dernière copie si pas de connexion
    ev.respondWith(fetch(req).then(r => { if (r.ok) { const k = r.clone(); caches.open(CACHE).then(c => c.put(req, k)); } return r; })
      .catch(() => caches.match(req).then(r => r || new Response(url.pathname === '/modeles' ? '[]' : '{}', { status: 200, headers: { 'Content-Type': 'application/json' } }))));
    return;
  }
  if (req.mode === 'navigate' && url.pathname === '/') {
    // page d'accueil : le réseau d'abord, sinon la copie gardée
    ev.respondWith(fetch(req).then(r => { const k = r.clone(); caches.open(CACHE).then(c => c.put('/', k)); return r; })
      .catch(() => caches.match('/').then(r => r || new Response('Hors connexion', { status: 503 }))));
  }
});
