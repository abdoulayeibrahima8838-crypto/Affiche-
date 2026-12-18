/* Montage vidéo — sous-titres automatiques : seul le son (WAV 16 kHz mono, par morceaux de 90 s) part au serveur. */
async function mtGenererSousTitres(progres) {
  const D = mtDuree(); if (D <= 0) throw new Error('Ajoutez d\'abord une vidéo avec du son.');
  progres && progres('Préparation du son…');
  const son = await mtMixer(D, 16000, 1, { voixSeule: true });
  // rien à écouter ?
  const ch = son.getChannelData(0); let max = 0; for (let i = 0; i < ch.length; i += 64) max = Math.max(max, Math.abs(ch[i]));
  if (max < 0.01) throw new Error('Je n\'entends aucune voix dans ce montage.');
  const MORCEAU = 90, segments = []; let estime = false;
  for (let d = 0, k = 0; d < D; d += MORCEAU, k++) {
    const f = Math.min(D, d + MORCEAU);
    progres && progres(`Écoute du passage ${k + 1} / ${Math.ceil(D / MORCEAU)}…`);
    const fd = new FormData(); fd.append('audio', mtWav(son, d, f), 'son.wav'); fd.append('duree', String(f - d));
    const r = await fetch('/sous_titres', { method: 'POST', body: fd });
    const j = await r.json().catch(() => ({}));
    if (!r.ok || !j.ok) throw Object.assign(new Error(j.error || 'Sous-titres impossibles pour le moment.'), { reponse: j, statut: r.status });
    for (const s of j.segments || []) { if (s.estime) estime = true; segments.push({ id: mtId(), debut: +(s.debut + d).toFixed(2), fin: +(s.fin + d).toFixed(2), texte: s.texte }); }
  }
  return { segments, estime };
}
