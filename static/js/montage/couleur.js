/* Montage vidéo — couleur façon « Lumetri » : roues (ombres, tons moyens, hautes lumières), courbes RVB,
   couleur ciblée (TSL secondaire), vignette, LUT .cube, correspondance de couleur entre deux clips, scopes.
   Calcul sur la carte graphique (WebGL) ; sans WebGL, les réglages simples restent appliqués par le filtre du canvas. */

const MT_GL = { cv: null, gl: null, prog: null, u: {}, tex: null, courbes: null, lut: null, lutCle: '', courbeCle: '', ok: null };
const mtCopiesCouleur = new Map(); // clip.id → canvas 2D (une copie par clip : deux clips peuvent être visibles pendant une transition)

const MT_GL_VS = `attribute vec2 p; varying vec2 v; void main(){ v = vec2(p.x*.5+.5, .5-p.y*.5); gl_Position = vec4(p,0.,1.); }`;
const MT_GL_FS = `precision highp float;
varying vec2 v;
uniform sampler2D src, courbes, lut;
uniform float lum, con, sat, cha;
uniform vec3 lift, gam, gain;
uniform float tslOn, tslH, tslPlage, tslDoux, tslDh, tslDs, tslDl;
uniform float vig, vigTaille;
uniform float lutOn, lutN, lutForce;
uniform float matchOn; uniform vec3 mt, st, mr, sr;
uniform float courbesOn;
vec3 rgb2hsl(vec3 c){ float mx=max(c.r,max(c.g,c.b)), mn=min(c.r,min(c.g,c.b)); float l=(mx+mn)*.5; float h=0., s=0.;
  if(mx>mn){ float d=mx-mn; s = l>.5 ? d/(2.-mx-mn) : d/(mx+mn);
    if(mx==c.r) h=(c.g-c.b)/d+(c.g<c.b?6.:0.); else if(mx==c.g) h=(c.b-c.r)/d+2.; else h=(c.r-c.g)/d+4.; h/=6.; }
  return vec3(h,s,l); }
float hue2(float p,float q,float t){ if(t<0.)t+=1.; if(t>1.)t-=1.; if(t<1./6.)return p+(q-p)*6.*t; if(t<.5)return q; if(t<2./3.)return p+(q-p)*(2./3.-t)*6.; return p; }
vec3 hsl2rgb(vec3 h){ if(h.y<=0.) return vec3(h.z); float q = h.z<.5 ? h.z*(1.+h.y) : h.z+h.y-h.z*h.y; float p=2.*h.z-q;
  return vec3(hue2(p,q,h.x+1./3.), hue2(p,q,h.x), hue2(p,q,h.x-1./3.)); }
vec3 lin(vec3 c){ return mix(c/12.92, pow((c+.055)/1.055, vec3(2.4)), step(.04045,c)); }
vec3 srgb(vec3 c){ c=max(c,0.); return mix(c*12.92, 1.055*pow(c, vec3(1./2.4))-.055, step(.0031308,c)); }
vec3 rgb2lab(vec3 c){ vec3 l=lin(c); vec3 x = vec3(dot(l,vec3(.4124,.3576,.1805))/.95047, dot(l,vec3(.2126,.7152,.0722)), dot(l,vec3(.0193,.1192,.9505))/1.08883);
  vec3 f = mix(7.787*x+16./116., pow(x, vec3(1./3.)), step(.008856, x)); return vec3(116.*f.y-16., 500.*(f.x-f.y), 200.*(f.y-f.z)); }
vec3 lab2rgb(vec3 b){ float fy=(b.x+16.)/116.; vec3 f=vec3(fy+b.y/500., fy, fy-b.z/200.);
  vec3 x = mix((f-16./116.)/7.787, f*f*f, step(.2069, f)); x *= vec3(.95047,1.,1.08883);
  vec3 l = vec3(dot(x,vec3(3.2406,-1.5372,-.4986)), dot(x,vec3(-.9689,1.8758,.0415)), dot(x,vec3(.0557,-.2040,1.0570))); return srgb(l); }
vec3 lutLire(vec3 c){ float n=lutN; c=clamp(c,0.,1.)*(n-1.); float b0=floor(c.b), b1=min(b0+1.,n-1.), fb=c.b-b0;
  vec2 t0=vec2((c.r+.5+b0*n)/(n*n), (c.g+.5)/n), t1=vec2((c.r+.5+b1*n)/(n*n), (c.g+.5)/n);
  return mix(texture2D(lut,t0).rgb, texture2D(lut,t1).rgb, fb); }
void main(){
  vec4 px = texture2D(src, v); vec3 c = px.rgb;
  // réglages de base (luminosité, contraste, saturation, chaleur)
  c *= 1. + lum/100.; c = (c-.5)*(1.+con/100.)+.5;
  float g = dot(c, vec3(.299,.587,.114)); c = mix(vec3(g), c, max(0., 1.+sat/100.));
  c += vec3(cha, cha*.35, -cha)/400.;
  // correspondance de couleur (Reinhard, espace Lab)
  if(matchOn>.5){ vec3 lb = rgb2lab(clamp(c,0.,1.)); lb = (lb-mt)/max(st,vec3(.001))*sr+mr; c = lab2rgb(lb); }
  // roues : relevé (ombres), gamma (tons moyens), gain (hautes lumières)
  c = clamp(c*gain + lift*(1.-c), 0., 1.); c = pow(c, 1./max(gam, vec3(.05)));
  // courbes
  if(courbesOn>.5){ c = clamp(c,0.,1.); c = vec3(texture2D(courbes, vec2(c.r*.996+.002,.5)).r, texture2D(courbes, vec2(c.g*.996+.002,.5)).g, texture2D(courbes, vec2(c.b*.996+.002,.5)).b); }
  // couleur ciblée (TSL secondaire)
  if(tslOn>.5){ vec3 h = rgb2hsl(clamp(c,0.,1.)); float d = abs(h.x-tslH); d = min(d, 1.-d);
    float w = 1.-smoothstep(tslPlage, tslPlage+tslDoux+.001, d); w *= smoothstep(.04,.18,h.y);
    vec3 h2 = vec3(fract(h.x+tslDh), clamp(h.y*(1.+tslDs),0.,1.), clamp(h.z+tslDl*.5,0.,1.)); c = mix(c, hsl2rgb(h2), w); }
  // LUT 3D
  if(lutOn>.5){ c = mix(c, lutLire(c), lutForce); }
  // vignette
  if(vig!=0.){ float r = distance(v, vec2(.5))*1.414; float k = smoothstep(vigTaille, 1.05, r); c *= 1. - vig*k; }
  gl_FragColor = vec4(clamp(c,0.,1.), px.a);
}`;

function mtGlPret() {
  if (MT_GL.ok !== null) return MT_GL.ok;
  try {
    const cv = document.createElement('canvas'); const gl = cv.getContext('webgl', { premultipliedAlpha: false, preserveDrawingBuffer: true }) || cv.getContext('experimental-webgl');
    if (!gl) return (MT_GL.ok = false);
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, MT_GL_VS)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, MT_GL_FS)); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    gl.useProgram(p);
    const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(p, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const tex = (unite) => { const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unite); gl.bindTexture(gl.TEXTURE_2D, t);
      for (const [k, val] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, val); return t; };
    Object.assign(MT_GL, { cv, gl, prog: p, tex: tex(0), courbes: tex(1), lut: tex(2) });
    for (const n of ['src', 'courbes', 'lut', 'lum', 'con', 'sat', 'cha', 'lift', 'gam', 'gain', 'tslOn', 'tslH', 'tslPlage', 'tslDoux', 'tslDh', 'tslDs', 'tslDl', 'vig', 'vigTaille', 'lutOn', 'lutN', 'lutForce', 'matchOn', 'mt', 'st', 'mr', 'sr', 'courbesOn']) MT_GL.u[n] = gl.getUniformLocation(p, n);
    gl.uniform1i(MT_GL.u.src, 0); gl.uniform1i(MT_GL.u.courbes, 1); gl.uniform1i(MT_GL.u.lut, 2);
    // textures vides par défaut
    gl.activeTexture(gl.TEXTURE1); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 255]));
    gl.activeTexture(gl.TEXTURE2); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 255]));
    MT_GL.ok = true;
  } catch (e) { console.warn('WebGL indisponible', e); MT_GL.ok = false; }
  return MT_GL.ok;
}

/* ---------------------------------------------------------------- réglages d'un clip */
function mtCouleurNeuve() {
  return { roues: { ombres: { a: 0, f: 0, l: 0 }, tons: { a: 0, f: 0, l: 0 }, lumieres: { a: 0, f: 0, l: 0 } },
           courbes: { m: [[0, 0], [1, 1]], r: [[0, 0], [1, 1]], g: [[0, 0], [1, 1]], b: [[0, 0], [1, 1]] },
           tsl: { actif: false, h: 0.08, plage: 0.06, doux: 0.06, dh: 0, ds: 0, dl: 0 }, vignette: 0, vignette_taille: 0.45, lut: null, lut_force: 1, match: null };
}
function mtCourbeId(l) { return !l || (l.length === 2 && l[0][0] === 0 && l[0][1] === 0 && l[1][0] === 1 && l[1][1] === 1); }
function mtCouleurActive(c) {
  const k = c && c.couleur; if (!k) return false;
  const r = k.roues || {};
  return ['ombres', 'tons', 'lumieres'].some(n => r[n] && (r[n].f || r[n].l)) || ['m', 'r', 'g', 'b'].some(n => !mtCourbeId((k.courbes || {})[n]))
    || (k.tsl && k.tsl.actif) || !!k.vignette || !!k.lut || !!k.match;
}
/* sur la carte graphique, les réglages simples passent aussi par WebGL : ils marchent sur iPhone (où le filtre du canvas est ignoré) */
function mtUtiliserGl(c) {
  if (c.type === 'fond') return false;
  const simples = (c.filtre && c.filtre !== 'aucun') || Object.values(c.reglages || {}).some(v => v);
  const safari = typeof CanvasRenderingContext2D !== 'undefined' && !('filter' in CanvasRenderingContext2D.prototype);
  return (mtCouleurActive(c) || (simples && safari)) && mtGlPret();
}
function mtTeinteRgb(a) { const h = ((a % 360) + 360) % 360 / 60, x = 1 - Math.abs(h % 2 - 1); const [r, g, b] = h < 1 ? [1, x, 0] : h < 2 ? [x, 1, 0] : h < 3 ? [0, 1, x] : h < 4 ? [0, x, 1] : h < 5 ? [x, 0, 1] : [1, 0, x]; return [r, g, b]; }
function mtRoueVec(r) { // décalage de couleur centré (somme nulle) + luminosité
  if (!r) return [0, 0, 0];
  const [x, y, z] = mtTeinteRgb(r.a || 0), m = (x + y + z) / 3, f = (r.f || 0) * 0.35;
  return [(x - m) * f + (r.l || 0) * 0.25, (y - m) * f + (r.l || 0) * 0.25, (z - m) * f + (r.l || 0) * 0.25];
}
/* courbe monotone (Fritsch-Carlson) → 256 valeurs */
function mtCourbeTable(pts) {
  const p = (pts && pts.length >= 2 ? pts : [[0, 0], [1, 1]]).slice().sort((a, b) => a[0] - b[0]);
  const n = p.length, dx = [], dy = [], m = [], t = new Float32Array(256);
  for (let i = 0; i < n - 1; i++) { dx[i] = Math.max(1e-6, p[i + 1][0] - p[i][0]); dy[i] = (p[i + 1][1] - p[i][1]) / dx[i]; }
  m[0] = dy[0]; m[n - 1] = dy[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = dy[i - 1] * dy[i] <= 0 ? 0 : (dy[i - 1] + dy[i]) / 2;
  for (let i = 0; i < n - 1; i++) { if (!dy[i]) { m[i] = m[i + 1] = 0; continue; } const a = m[i] / dy[i], b = m[i + 1] / dy[i], s = a * a + b * b; if (s > 9) { const k = 3 / Math.sqrt(s); m[i] = k * a * dy[i]; m[i + 1] = k * b * dy[i]; } }
  for (let j = 0; j < 256; j++) {
    const x = j / 255; let i = 0; while (i < n - 2 && x > p[i + 1][0]) i++;
    if (x <= p[0][0]) { t[j] = p[0][1]; continue; } if (x >= p[n - 1][0]) { t[j] = p[n - 1][1]; continue; }
    const h = dx[i], u = (x - p[i][0]) / h, u2 = u * u, u3 = u2 * u;
    t[j] = Math.max(0, Math.min(1, (2 * u3 - 3 * u2 + 1) * p[i][1] + (u3 - 2 * u2 + u) * h * m[i] + (-2 * u3 + 3 * u2) * p[i + 1][1] + (u3 - u2) * h * m[i + 1]));
  }
  return t;
}
function mtChargerCourbes(k) {
  const gl = MT_GL.gl, cle = JSON.stringify(k.courbes || {}); if (cle === MT_GL.courbeCle) return;
  const M = mtCourbeTable(k.courbes.m), R = mtCourbeTable(k.courbes.r), G = mtCourbeTable(k.courbes.g), B = mtCourbeTable(k.courbes.b);
  const d = new Uint8Array(256 * 4), lire = (tab, x) => tab[Math.max(0, Math.min(255, Math.round(x * 255)))];
  for (let i = 0; i < 256; i++) { const m = M[i]; d[i * 4] = lire(R, m) * 255; d[i * 4 + 1] = lire(G, m) * 255; d[i * 4 + 2] = lire(B, m) * 255; d[i * 4 + 3] = 255; }
  gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, MT_GL.courbes); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, d);
  MT_GL.courbeCle = cle;
}
function mtChargerLut(id) {
  const L = (MT.proj.luts || {})[id]; if (!L) return 0;
  if (MT_GL.lutCle === id) return L.n;
  const gl = MT_GL.gl, n = L.n, src = Uint8Array.from(atob(L.b64), ch => ch.charCodeAt(0)), d = new Uint8Array(n * n * n * 4);
  // .cube : rouge varie le plus vite, puis vert, puis bleu → texture (n*n) × n, tranches de bleu côte à côte
  for (let b = 0; b < n; b++) for (let g = 0; g < n; g++) for (let r = 0; r < n; r++) {
    const i = (b * n * n + g * n + r) * 3, x = b * n + r, o = (g * n * n + x) * 4;
    d[o] = src[i]; d[o + 1] = src[i + 1]; d[o + 2] = src[i + 2]; d[o + 3] = 255;
  }
  gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, MT_GL.lut); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, n * n, n, 0, gl.RGBA, gl.UNSIGNED_BYTE, d);
  MT_GL.lutCle = id; return n;
}
/* renvoie un canvas avec les couleurs du clip appliquées (taille réduite au besoin) */
function mtAppliquerCouleur(c, src, max = 1280) {
  const sw = src.videoWidth || src.width, sh = src.videoHeight || src.height; if (!sw || !sh) return src;
  const k0 = Math.min(1, max / Math.max(sw, sh)), w = Math.max(2, Math.round(sw * k0)), h = Math.max(2, Math.round(sh * k0));
  const { gl, u, cv } = MT_GL; if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  gl.viewport(0, 0, w, h);
  gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, MT_GL.tex);
  try { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src); } catch (e) { return src; }
  const k = c.couleur || mtCouleurNeuve();
  const r = { lum: 0, con: 0, sat: 0, cha: 0 }, f = (MT_FILTRES[c.filtre || 'aucun'] || MT_FILTRES.aucun).r;
  for (const x in r) r[x] = (f[x] || 0) + ((c.reglages || {})[x] || 0);
  gl.uniform1f(u.lum, r.lum); gl.uniform1f(u.con, r.con); gl.uniform1f(u.sat, r.sat); gl.uniform1f(u.cha, r.cha);
  const ro = k.roues || {}, lo = mtRoueVec(ro.ombres), mi = mtRoueVec(ro.tons), hi = mtRoueVec(ro.lumieres);
  gl.uniform3f(u.lift, lo[0], lo[1], lo[2]); gl.uniform3f(u.gam, 1 + mi[0], 1 + mi[1], 1 + mi[2]); gl.uniform3f(u.gain, 1 + hi[0], 1 + hi[1], 1 + hi[2]);
  const avecCourbes = ['m', 'r', 'g', 'b'].some(n => !mtCourbeId((k.courbes || {})[n]));
  if (avecCourbes) mtChargerCourbes(k);
  gl.uniform1f(u.courbesOn, avecCourbes ? 1 : 0);
  const t = k.tsl || {};
  gl.uniform1f(u.tslOn, t.actif ? 1 : 0); gl.uniform1f(u.tslH, t.h || 0); gl.uniform1f(u.tslPlage, t.plage ?? 0.06); gl.uniform1f(u.tslDoux, t.doux ?? 0.06);
  gl.uniform1f(u.tslDh, t.dh || 0); gl.uniform1f(u.tslDs, t.ds || 0); gl.uniform1f(u.tslDl, t.dl || 0);
  gl.uniform1f(u.vig, k.vignette || 0); gl.uniform1f(u.vigTaille, k.vignette_taille ?? 0.45);
  const n = k.lut ? mtChargerLut(k.lut) : 0;
  gl.uniform1f(u.lutOn, n ? 1 : 0); gl.uniform1f(u.lutN, n || 2); gl.uniform1f(u.lutForce, k.lut_force ?? 1);
  const m = k.match;
  gl.uniform1f(u.matchOn, m ? 1 : 0);
  if (m) { gl.uniform3fv(u.mt, m.mt); gl.uniform3fv(u.st, m.st); gl.uniform3fv(u.mr, m.mr); gl.uniform3fv(u.sr, m.sr); }
  gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  let copie = mtCopiesCouleur.get(c.id);
  if (!copie) { copie = document.createElement('canvas'); mtCopiesCouleur.set(c.id, copie); if (mtCopiesCouleur.size > 24) mtCopiesCouleur.delete(mtCopiesCouleur.keys().next().value); }
  if (copie.width !== w || copie.height !== h) { copie.width = w; copie.height = h; }
  const x = copie.getContext('2d'); x.clearRect(0, 0, w, h); x.drawImage(cv, 0, 0);
  return copie;
}

/* ---------------------------------------------------------------- LUT .cube */
async function mtImporterLut(fichier) {
  const txt = await fichier.text(); let n = 0; const vals = [];
  for (const l of txt.split(/\r?\n/)) {
    const s = l.trim(); if (!s || s[0] === '#') continue;
    if (/^LUT_3D_SIZE/i.test(s)) { n = parseInt(s.split(/\s+/)[1], 10); continue; }
    if (/^[A-Z_]/i.test(s)) continue;
    const p = s.split(/\s+/).map(Number); if (p.length >= 3 && p.every(x => isFinite(x))) vals.push(p[0], p[1], p[2]);
  }
  if (!n || n > 65 || vals.length < n * n * n * 3) throw new Error('Fichier LUT .cube 3D non reconnu.');
  const b = new Uint8Array(n * n * n * 3); for (let i = 0; i < b.length; i++) b[i] = Math.round(Math.max(0, Math.min(1, vals[i])) * 255);
  let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode.apply(null, b.subarray(i, i + 8192));
  const id = mtId(); MT.proj.luts = MT.proj.luts || {}; MT.proj.luts[id] = { nom: fichier.name.replace(/\.cube$/i, ''), n, b64: btoa(s) };
  return id;
}

/* ---------------------------------------------------------------- correspondance de couleur */
function mtStatsLab(src) {
  const cv = document.createElement('canvas'), sw = src.videoWidth || src.width, sh = src.videoHeight || src.height;
  const k = Math.min(1, 160 / Math.max(sw, sh)); cv.width = Math.max(2, Math.round(sw * k)); cv.height = Math.max(2, Math.round(sh * k));
  const x = cv.getContext('2d', { willReadFrequently: true }); x.drawImage(src, 0, 0, cv.width, cv.height);
  const d = x.getImageData(0, 0, cv.width, cv.height).data, s = [0, 0, 0], s2 = [0, 0, 0]; let n = 0;
  const lin = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const f = t => t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116;
  for (let i = 0; i < d.length; i += 4) {
    const r = lin(d[i]), g = lin(d[i + 1]), b = lin(d[i + 2]);
    const X = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, Y = 0.2126 * r + 0.7152 * g + 0.0722 * b, Z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883;
    const lab = [116 * f(Y) - 16, 500 * (f(X) - f(Y)), 200 * (f(Y) - f(Z))];
    for (let j = 0; j < 3; j++) { s[j] += lab[j]; s2[j] += lab[j] * lab[j]; } n++;
  }
  const m = s.map(v => v / n), e = s2.map((v, j) => Math.sqrt(Math.max(1e-6, v / n - m[j] * m[j])));
  return { m, e };
}
async function mtImageDuClip(c) { // image du clip à son milieu
  if (c.type === 'image') return (MT.medias.get(c.media) || {}).img;
  const m = MT.medias.get(c.media); if (!m) return null;
  const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.src = m.urlProxy || m.url;
  await new Promise(ok => { v.onloadeddata = ok; v.onerror = ok; setTimeout(ok, 5000); });
  await new Promise(ok => { v.onseeked = ok; v.currentTime = (c.debut + c.fin) / 2; setTimeout(ok, 4000); });
  const cv = document.createElement('canvas'); cv.width = v.videoWidth || 2; cv.height = v.videoHeight || 2; cv.getContext('2d').drawImage(v, 0, 0);
  v.removeAttribute('src'); v.load(); return cv;
}
async function mtAccorderCouleur(cible, ref) {
  const a = await mtImageDuClip(cible), b = await mtImageDuClip(ref); if (!a || !b) throw new Error('Images indisponibles.');
  const sa = mtStatsLab(a), sb = mtStatsLab(b);
  cible.couleur = cible.couleur || mtCouleurNeuve();
  cible.couleur.match = { mt: sa.m, st: sa.e, mr: sb.m, sr: sb.e };
}

/* ---------------------------------------------------------------- scopes (histogramme, forme d'onde) */
function mtDessinerScopes(cvScope, mode) {
  const src = $('mt-canvas'); if (!src) return;
  const w = 180, h = Math.round(180 * src.height / src.width), t = document.createElement('canvas'); t.width = w; t.height = h;
  const tx = t.getContext('2d', { willReadFrequently: true }); tx.drawImage(src, 0, 0, w, h);
  const d = tx.getImageData(0, 0, w, h).data, x = cvScope.getContext('2d'), W = cvScope.width, H = cvScope.height;
  x.fillStyle = '#0b0e14'; x.fillRect(0, 0, W, H);
  x.strokeStyle = 'rgba(255,255,255,.12)'; for (let i = 1; i < 4; i++) { x.beginPath(); x.moveTo(0, H * i / 4); x.lineTo(W, H * i / 4); x.stroke(); }
  if (mode === 'onde') {
    const im = x.getImageData(0, 0, W, H), o = im.data;
    for (let px = 0; px < w; px++) for (let py = 0; py < h; py++) {
      const i = (py * w + px) * 4, X = Math.floor(px / w * W);
      for (let k = 0; k < 3; k++) { const Y = H - 1 - Math.floor(d[i + k] / 255 * (H - 1)), j = (Y * W + X) * 4; o[j + k] = Math.min(255, o[j + k] + 40); o[j + 3] = 255; }
    }
    x.putImageData(im, 0, 0);
  } else {
    const hist = [new Uint32Array(256), new Uint32Array(256), new Uint32Array(256)];
    for (let i = 0; i < d.length; i += 4) { hist[0][d[i]]++; hist[1][d[i + 1]]++; hist[2][d[i + 2]]++; }
    const max = Math.max(1, ...hist.map(hh => Math.max(...hh)));
    x.globalCompositeOperation = 'lighter';
    ['#ff4040', '#40ff60', '#4080ff'].forEach((col, k) => { x.fillStyle = col; x.globalAlpha = 0.6; x.beginPath(); x.moveTo(0, H);
      for (let i = 0; i < 256; i++) x.lineTo(i / 255 * W, H - Math.sqrt(hist[k][i] / max) * H * 0.95); x.lineTo(W, H); x.closePath(); x.fill(); });
    x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1;
  }
}
