/* Montage vidéo — export MP4 dans le téléphone (WebCodecs + mp4-muxer), repli WebM (MediaRecorder). */
const MT_IPS = 30;

/* codecs essayés : H.265 ou AV1 seulement si le téléphone sait les fabriquer, sinon H.264 */
const MT_CODECS = {
  h264: { muxe: 'avc', liste: ['avc1.640033', 'avc1.640028', 'avc1.4d0028', 'avc1.42e028', 'avc1.42001f'], extra: { avc: { format: 'avc' } } },
  h265: { muxe: 'hevc', liste: ['hvc1.1.6.L123.B0', 'hev1.1.6.L123.B0', 'hvc1.1.6.L120.90'], extra: { hevc: { format: 'hevc' } } },
  av1: { muxe: 'av1', liste: ['av01.0.08M.08', 'av01.0.05M.08', 'av01.0.04M.08'], extra: {} },
};
async function mtCodecVideo(L, H, ips = MT_IPS, debit = 0, prefere = 'h264') {
  if (typeof VideoEncoder === 'undefined') return null;
  const ordre = [...new Set([prefere, 'h264'])];
  for (const nom of ordre) {
    const k = MT_CODECS[nom]; if (!k) continue;
    for (const codec of k.liste) {
      const cfg = { codec, width: L, height: H, bitrate: Math.round(debit || L * H * ips * 0.12), framerate: ips, ...k.extra };
      try { if ((await VideoEncoder.isConfigSupported(cfg)).supported) return { cfg, muxe: k.muxe, nom }; } catch (e) {}
    }
  }
  return null;
}
async function mtCodecsDisponibles(L = 1280, H = 720) {
  const r = {}; for (const nom of Object.keys(MT_CODECS)) { const c = await mtCodecVideo(L, H, 30, 0, nom); r[nom] = !!(c && c.nom === nom); } return r;
}
async function mtCodecAudio() {
  if (typeof AudioEncoder === 'undefined') return null;
  for (const [codec, muxe] of [['mp4a.40.2', 'aac'], ['opus', 'opus']]) {
    const cfg = { codec, sampleRate: 48000, numberOfChannels: 2, bitrate: 128000 };
    try { if ((await AudioEncoder.isConfigSupported(cfg)).supported) return { cfg, muxe }; } catch (e) {}
  }
  return null;
}

/* place une vidéo d'export à l'instant voulu */
function mtChercher(v, t) {
  return new Promise(ok => {
    if (Math.abs(v.currentTime - t) < 0.002 && v.readyState >= 2) return ok();
    const fin = () => { v.removeEventListener('seeked', fin); clearTimeout(minu); ok(); };
    const minu = setTimeout(fin, 3000);
    v.addEventListener('seeked', fin); v.currentTime = t;
  });
}

/* opts : { hauteur: 720|1080, mention: bool, progres: fn(0..1, texte) } → { blob, type, nom } */
async function mtExporter(opts) {
  await mtChargerPolices(); await mtPreparerElements();
  const [l0, h0] = MT_FORMATS[MT.proj.format];
  const q = (opts.hauteur || 720) / Math.min(l0, h0);
  const L = Math.round(l0 * q / 2) * 2, H = Math.round(h0 * q / 2) * 2;
  const D = mtDuree(); if (D <= 0) throw new Error('Le montage est vide.');
  const IPS = opts.ips || MT_IPS;
  const vc = await mtCodecVideo(L, H, IPS, opts.debit ? opts.debit * 1e6 : 0, opts.codec || 'h264');
  if (!vc || typeof Mp4Muxer === 'undefined') return mtExporterWebm(opts, L, H, D);
  const vcfg = vc.cfg;
  const acodec = await mtCodecAudio();
  const prog = opts.progres || (() => {});
  prog(0, 'Préparation du son…');
  const son = acodec ? await mtMixer(D, 48000, 2) : null;

  const muxer = new Mp4Muxer.Muxer({
    target: new Mp4Muxer.ArrayBufferTarget(), fastStart: 'in-memory', firstTimestampBehavior: 'offset',
    video: { codec: vc.muxe, width: L, height: H, frameRate: IPS },
    ...(acodec ? { audio: { codec: acodec.muxe, numberOfChannels: 2, sampleRate: 48000 } } : {}),
  });
  let erreur = null;
  const venc = new VideoEncoder({ output: (ch, meta) => muxer.addVideoChunk(ch, meta), error: e => { erreur = e; } });
  venc.configure(vcfg);

  // son : en morceaux de 1024 échantillons
  if (acodec && son) {
    const aenc = new AudioEncoder({ output: (ch, meta) => muxer.addAudioChunk(ch, meta), error: e => { erreur = e; } });
    aenc.configure(acodec.cfg);
    const g = son.getChannelData(0), d = son.getChannelData(1), N = son.length, B = 1024;
    for (let i = 0; i < N; i += B) {
      const n = Math.min(B, N - i), data = new Float32Array(n * 2);
      data.set(g.subarray(i, i + n), 0); data.set(d.subarray(i, i + n), n);
      const ad = new AudioData({ format: 'f32-planar', sampleRate: 48000, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round(i / 48000 * 1e6), data });
      aenc.encode(ad); ad.close();
    }
    await aenc.flush(); aenc.close();
  }

  // images
  const cv = document.createElement('canvas'); cv.width = L; cv.height = H;
  const ctx = cv.getContext('2d', { alpha: false });
  const vids = new Map(), vidsIncr = new Map();
  const N = Math.max(1, Math.round(D * IPS));
  const t0 = performance.now();
  try {
    for (let i = 0; i < N; i++) {
      if (erreur) throw erreur;
      if (opts.annule && opts.annule()) throw new Error('annulé');
      const t = i / IPS;
      for (const { c, local } of mtClipsA(t)) {
        if (c.type !== 'video') continue;
        const v = mtVideoClip(c, vids, true);
        if (v.readyState < 1) await new Promise(ok => { v.addEventListener('loadeddata', ok, { once: true }); setTimeout(ok, 4000); });
        await mtChercher(v, Math.min(local, (MT.medias.get(c.media).duree || local) - 0.001));
      }
      for (const x of MT.proj.incrustations || []) {
        if (x.type !== 'video' || t < x.debut || t > x.fin) continue;
        const v = mtVideoClip(x, vidsIncr, true); if (!v) continue;
        if (v.readyState < 1) await new Promise(ok => { v.addEventListener('loadeddata', ok, { once: true }); setTimeout(ok, 4000); });
        await mtChercher(v, Math.min((x.src_debut || 0) + t - x.debut, (MT.medias.get(x.media).duree || 1) - 0.001));
      }
      mtDessiner(ctx, L, H, t, c => c.type === 'image' ? (MT.medias.get(c.media) || {}).img : vids.get(c.id),
        { mention: !!opts.mention, sourceIncr: x => x.type === 'image' ? (MT.medias.get(x.media) || {}).img : vidsIncr.get(x.id) });
      const fr = new VideoFrame(cv, { timestamp: Math.round(t * 1e6), duration: Math.round(1e6 / IPS) });
      venc.encode(fr, { keyFrame: i % (IPS * 2) === 0 }); fr.close();
      while (venc.encodeQueueSize > 4) await new Promise(r => setTimeout(r, 5));
      if (i % 5 === 0) {
        const ecoule = (performance.now() - t0) / 1000, reste = ecoule / (i + 1) * (N - i - 1);
        prog((i + 1) / N, `Image ${i + 1} / ${N} · encore ${Math.ceil(reste)} s environ`);
        await new Promise(r => setTimeout(r, 0));
      }
    }
    await venc.flush(); venc.close();
  } finally {
    for (const v of [...vids.values(), ...vidsIncr.values()]) { v.removeAttribute('src'); v.load(); }
  }
  muxer.finalize();
  prog(1, 'Terminé');
  const blob = new Blob([muxer.target.buffer], { type: 'video/mp4' });
  return { blob, type: 'video/mp4', nom: `montage-${Date.now()}.mp4`, son: acodec ? acodec.muxe : 'aucun', codec: vc.nom, L, H, ips: IPS };
}

/* repli sans WebCodecs : on rejoue le montage en temps réel dans un MediaRecorder (WebM) */
async function mtExporterWebm(opts, L, H, D) {
  if (typeof MediaRecorder === 'undefined') throw new Error("Ce téléphone ne sait pas fabriquer de vidéo. Mettez à jour Chrome.");
  const prog = opts.progres || (() => {});
  prog(0, 'Ce téléphone est ancien : la vidéo est enregistrée en temps réel (WebM)…');
  const cv = document.createElement('canvas'); cv.width = L; cv.height = H; const ctx = cv.getContext('2d');
  const son = await mtMixer(D, 48000, 2);
  const ac = new AudioContext(); const dest = ac.createMediaStreamDestination();
  const src = ac.createBufferSource(); src.buffer = son; src.connect(dest);
  const flux = new MediaStream([...cv.captureStream(opts.ips || MT_IPS).getVideoTracks(), ...dest.stream.getAudioTracks()]);
  const type = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'].find(x => MediaRecorder.isTypeSupported(x)) || '';
  const rec = new MediaRecorder(flux, type ? { mimeType: type, videoBitsPerSecond: 4e6 } : {});
  const morceaux = []; rec.ondataavailable = e => e.data.size && morceaux.push(e.data);
  const vids = new Map();
  const fini = new Promise(ok => { rec.onstop = ok; });
  rec.start(500); src.start(); const debut = performance.now();
  await new Promise(ok => {
    const tic = () => {
      const t = (performance.now() - debut) / 1000;
      if (t >= D) return ok();
      for (const { c, local } of mtClipsA(t)) if (c.type === 'video') {
        const v = mtVideoClip(c, vids, true); v.playbackRate = c.vitesse || 1;
        if (Math.abs(v.currentTime - local) > 0.25) v.currentTime = local; if (v.paused) v.play().catch(() => {});
      }
      for (const x of MT.proj.incrustations || []) if (x.type === 'video' && t >= x.debut && t <= x.fin) {
        const v = mtVideoClip(x, vids, true); const loc = (x.src_debut || 0) + t - x.debut;
        if (Math.abs(v.currentTime - loc) > 0.25) v.currentTime = loc; if (v.paused) v.play().catch(() => {});
      }
      mtDessiner(ctx, L, H, t, c => c.type === 'image' ? (MT.medias.get(c.media) || {}).img : vids.get(c.id),
        { mention: !!opts.mention, sourceIncr: x => x.type === 'image' ? (MT.medias.get(x.media) || {}).img : vids.get(x.id) });
      prog(t / D, `Enregistrement… ${Math.ceil(D - t)} s`);
      requestAnimationFrame(tic);
    };
    tic();
  });
  rec.stop(); await fini; ac.close();
  for (const v of vids.values()) v.pause();
  return { blob: new Blob(morceaux, { type: 'video/webm' }), type: 'video/webm', nom: `montage-${Date.now()}.webm`, son: 'opus' };
}
