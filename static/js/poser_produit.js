(function(){
/* « Poser sur un produit » : le logo épouse la face d'un produit (perspective, courbe, plis) et reprend sa lumière.
   Même code dans l'aperçu et dans le rendu final : on ne garde que les réglages (4 coins, forme, intensités). */
var IM={},ATT=[];
function charger(src){var i=IM[src];if(!i){i=new Image();i.decoding='sync';i.src=src;IM[src]=i;}
  if(i.complete&&i.naturalWidth)return i;
  if(i.__err)return null;
  if(!i.__att){i.__att=new Promise(function(ok){i.addEventListener('load',function(){ok();relancer();});i.addEventListener('error',function(){i.__err=1;ok();});});}
  ATT.push(i.__att);return null;}
var minut=null;function relancer(){clearTimeout(minut);minut=setTimeout(function(){if(window.__retouches&&window.__ppR)window.__retouches(window.__ppR);},0);}
function quad(r){var q=r.pp.q,cx=(q[0]+q[2]+q[4]+q[6])/4,cy=(q[1]+q[3]+q[5]+q[7])/4,s=r.s||1,a=(r.r||0)*Math.PI/180,co=Math.cos(a),si=Math.sin(a),o=[];
  for(var k=0;k<4;k++){var dx=(q[2*k]-cx)*s,dy=(q[2*k+1]-cy)*s;o.push(cx+dx*co-dy*si+(r.x||0),cy+dx*si+dy*co+(r.y||0));}return o;}
/* carré unité -> quadrilatère (coins : haut-gauche, haut-droite, bas-droite, bas-gauche) */
function homog(q){var x0=q[0],y0=q[1],x1=q[2],y1=q[3],x2=q[4],y2=q[5],x3=q[6],y3=q[7],dx1=x1-x2,dx2=x3-x2,dy1=y1-y2,dy2=y3-y2,sx=x0-x1+x2-x3,sy=y0-y1+y2-y3,
  den=(dx1*dy2-dx2*dy1)||1e-9,g=(sx*dy2-dx2*sy)/den,h=(dx1*sy-sx*dy1)/den;
  return [x1-x0+g*x1,x3-x0+h*x3,x0,y1-y0+g*y1,y3-y0+h*y3,y0,g,h,1];}
function inverse(m){var a=m[0],b=m[1],c=m[2],d=m[3],e=m[4],f=m[5],g=m[6],h=m[7],i=m[8],A=e*i-f*h,B=-(d*i-f*g),C=d*h-e*g,det=a*A+b*B+c*C||1e-12;
  return [A/det,-(b*i-c*h)/det,(b*f-c*e)/det,B/det,(a*i-c*g)/det,-(a*f-c*d)/det,C/det,-(a*h-b*g)/det,(a*e-b*d)/det];}
function pos(v,libre){if(!v)return libre/2;v=v.trim();var n=parseFloat(v);
  if(v==='left'||v==='top')return 0;if(v==='right'||v==='bottom')return libre;if(v==='center')return libre/2;
  if(v.charAt(v.length-1)==='%')return libre*n/100;return isNaN(n)?libre/2:n;}
function lon(v,boite){if(!v||v==='auto')return null;var n=parseFloat(v);if(isNaN(n))return null;return v.charAt(v.length-1)==='%'?boite*n/100:n;}
/* dessine la photo qui se trouve sous le logo (image ou fond CSS), à sa place exacte */
function photo(p,ctx,X0,Y0,k){var b=p.getBoundingClientRect(),cs=getComputedStyle(p),src,iw,ih,dx,dy,dw,dh;
  if(p.tagName==='IMG'){if(!p.complete||!p.naturalWidth)return false;src=p;iw=p.naturalWidth;ih=p.naturalHeight;var of=cs.objectFit,sc=0;
    if(of==='cover')sc=Math.max(b.width/iw,b.height/ih);else if(of==='contain'||of==='scale-down')sc=Math.min(b.width/iw,b.height/ih);
    if(sc){dw=iw*sc;dh=ih*sc;var op=cs.objectPosition.split(' ');dx=b.left+pos(op[0],b.width-dw);dy=b.top+pos(op[1],b.height-dh);}else{dw=b.width;dh=b.height;dx=b.left;dy=b.top;}}
  else{var m=/url\(["']?([^"')]+)["']?\)/.exec(cs.backgroundImage);if(!m)return false;src=charger(m[1]);if(!src)return false;iw=src.naturalWidth;ih=src.naturalHeight;
    var bs=cs.backgroundSize.split(',')[0].trim(),pz=bs.split(' ');
    if(bs==='cover'||bs==='contain'){var s1=(bs==='cover'?Math.max:Math.min)(b.width/iw,b.height/ih);dw=iw*s1;dh=ih*s1;}
    else{dw=lon(pz[0],b.width);dh=lon(pz[1],b.height);if(dw==null&&dh==null){dw=iw;dh=ih;}else if(dw==null)dw=iw*dh/ih;else if(dh==null)dh=ih*dw/iw;}
    var bp=cs.backgroundPosition.split(',')[0].trim().split(' ');dx=b.left+pos(bp[0],b.width-dw);dy=b.top+pos(bp[1],b.height-dh);}
  ctx.save();ctx.beginPath();ctx.rect((b.left-X0)*k,(b.top-Y0)*k,b.width*k,b.height*k);ctx.clip();
  try{ctx.drawImage(src,(dx-X0)*k,(dy-Y0)*k,dw*k,dh*k);}catch(err){ctx.restore();return false;}ctx.restore();return true;}
function sous(e,x,y){var L=document.querySelectorAll('#affiche *, #calques > img'),t=null;
  for(var i=0;i<L.length;i++){var p=L[i];if(p===e||p.hasAttribute('data-ppq')||p.closest('[id^="fx-"]'))continue;
    var b=p.getBoundingClientRect();if(x<b.left||x>b.right||y<b.top||y>b.bottom||b.width<4||b.height<4)continue;
    var cs=getComputedStyle(p);if(cs.visibility==='hidden'||cs.display==='none'||parseFloat(cs.opacity)<0.05)continue;
    if(p.tagName==='IMG'||cs.backgroundImage.indexOf('url(')>=0)t=p;}
  return t;}
function flou(src,w,h,r){if(r<1)return src;var t=new Float32Array(w*h),o=new Float32Array(w*h),x,y,s,n,i;
  for(y=0;y<h;y++){s=0;n=0;var b=y*w;for(x=0;x<=r&&x<w;x++){s+=src[b+x];n++;}
    for(x=0;x<w;x++){t[b+x]=s/n;var a=x+r+1,d=x-r;if(a<w){s+=src[b+a];n++;}if(d>=0){s-=src[b+d];n--;}}}
  for(x=0;x<w;x++){s=0;n=0;for(y=0;y<=r&&y<h;y++){s+=t[y*w+x];n++;}
    for(y=0;y<h;y++){o[y*w+x]=s/n;var a2=y+r+1,d2=y-r;if(a2<h){s+=t[a2*w+x];n++;}if(d2>=0){s-=t[d2*w+x];n--;}}}
  return o;}
function poser(e,r,regler){var A=document.getElementById('affiche');if(!A)return;
  var W=A.offsetWidth,H=A.offsetHeight,Q=quad(r),P=r.pp;e.setAttribute('data-ppq',JSON.stringify(Q.map(function(v){return Math.round(v);})));
  var xs=[Q[0],Q[2],Q[4],Q[6]],ys=[Q[1],Q[3],Q[5],Q[7]],bx0=Math.min.apply(0,xs),by0=Math.min.apply(0,ys),bx1=Math.max.apply(0,xs),by1=Math.max.apply(0,ys);
  /* l'image d'origine reste, invisible, sur la face : on la touche pour la choisir */
  regler(e,'left',bx0+'px');regler(e,'top',by0+'px');regler(e,'width',Math.max(4,bx1-bx0)+'px');regler(e,'height',Math.max(4,by1-by0)+'px');
  regler(e,'max-width','none');regler(e,'transform','none');regler(e,'object-fit','fill');regler(e,'opacity','0');
  if(r.h)return;
  var logo=charger(e.getAttribute('src')||'');if(!logo)return;
  var k=Math.min(3,Math.max(1,window.devicePixelRatio||1)),pad=14,X0=Math.max(0,Math.floor(bx0-pad)),Y0=Math.max(0,Math.floor(by0-pad)),X1=Math.min(W,Math.ceil(bx1+pad)),Y1=Math.min(H,Math.ceil(by1+pad));
  if(X1<=X0||Y1<=Y0)return;
  var cw=Math.round((X1-X0)*k),ch=Math.round((Y1-Y0)*k);
  var c=document.createElement('canvas');c.id='fx-pp-'+(e.getAttribute('data-calque')||'x');c.width=cw;c.height=ch;
  c.style.cssText='position:absolute;left:'+X0+'px;top:'+Y0+'px;width:'+(X1-X0)+'px;height:'+(Y1-Y0)+'px;pointer-events:none';
  e.parentNode.insertBefore(c,e.nextSibling);
  /* pixels du logo */
  var lw=logo.naturalWidth,lh=logo.naturalHeight,ls=Math.min(1,1400/Math.max(lw,lh));lw=Math.max(1,Math.round(lw*ls));lh=Math.max(1,Math.round(lh*ls));
  var cl=document.createElement('canvas');cl.width=lw;cl.height=lh;var xl=cl.getContext('2d');xl.drawImage(logo,0,0,lw,lh);
  var Ld;try{Ld=xl.getImageData(0,0,lw,lh).data;}catch(err){return;}
  /* photo sous le logo : lumière et plis */
  var Lu=null,Lb=null,moy=128,cx=(Q[0]+Q[2]+Q[4]+Q[6])/4,cy=(Q[1]+Q[3]+Q[5]+Q[7])/4,ph=sous(e,cx,cy);
  if(ph){var cp=document.createElement('canvas');cp.width=cw;cp.height=ch;var xp=cp.getContext('2d');
    if(photo(ph,xp,X0,Y0,k)){try{var pd=xp.getImageData(0,0,cw,ch).data,lum=new Float32Array(cw*ch);
      for(var j=0;j<cw*ch;j++)lum[j]=pd[4*j+3]<10?-1:0.299*pd[4*j]+0.587*pd[4*j+1]+0.114*pd[4*j+2];
      for(var j2=0;j2<cw*ch;j2++)if(lum[j2]<0)lum[j2]=128;
      Lu=flou(lum,cw,ch,Math.round(1.2*k));Lb=P.f==='t'?flou(lum,cw,ch,Math.round(5*k)):null;}catch(err){Lu=null;}}}
  var Qo=[];for(var q=0;q<8;q+=2){Qo.push((Q[q]-X0)*k,(Q[q+1]-Y0)*k);}
  var I=inverse(homog(Qo)),f=P.f||'p',ar=f==='c'?(P.a==null?0.5:P.a):0,re=P.re==null?0.5:P.re,lu=P.lu==null?0.6:P.lu,st=P.st?1:0,opa=r.o==null?1:r.o;
  var th=ar*1.35,sth=Math.sin(th);
  /* lumière moyenne de la face : on ne garde que les écarts (ombres, reflets) */
  if(Lu){var sm=0,nb=0;for(var yy=0;yy<ch;yy+=2)for(var xx=0;xx<cw;xx+=2){var D=I[6]*xx+I[7]*yy+I[8],u0=(I[0]*xx+I[1]*yy+I[2])/D,v0=(I[3]*xx+I[4]*yy+I[5])/D;
      if(u0>=0&&u0<=1&&v0>=0&&v0<=1){sm+=Lu[yy*cw+xx];nb++;}}if(nb)moy=Math.max(8,sm/nb);}
  var out=new Uint8ClampedArray(cw*ch*4),dep=re*9*k,pas=Math.max(2,Math.round(4*k));
  for(var y=0;y<ch;y++)for(var x=0;x<cw;x++){var px=x+.5,py=y+.5,o=y*cw+x;
    if(Lb&&x>=pas&&y>=pas&&x<cw-pas&&y<ch-pas){var gx=(Lb[o+pas]-Lb[o-pas])/10,gy=(Lb[o+pas*cw]-Lb[o-pas*cw])/10;gx=gx>1.5?1.5:gx<-1.5?-1.5:gx;gy=gy>1.5?1.5:gy<-1.5?-1.5:gy;px+=gx*dep;py+=gy*dep;}
    var Dn=I[6]*px+I[7]*py+I[8],u=(I[0]*px+I[1]*py+I[2])/Dn,v=(I[3]*px+I[4]*py+I[5])/Dn;
    if(u<-0.01||u>1.01||v<-0.05||v>1.05)continue;
    var om=1;
    if(th>0.01){var xx2=2*u-1;xx2=xx2>1?1:xx2<-1?-1:xx2;var phi=Math.asin(xx2*sth);u=(phi/th+1)/2;v=v-0.06*ar*(1-xx2*xx2);om=1-0.42*ar*xx2*xx2;}
    var tu=u*lw-.5,tv=v*lh-.5,bord=Math.min(u*lw,(1-u)*lw,v*lh,(1-v)*lh)*1+.5;if(bord<=0)continue;bord=bord>1?1:bord;
    var x0=Math.floor(tu),y0=Math.floor(tv),fx=tu-x0,fy=tv-y0,xa=x0<0?0:x0>lw-1?lw-1:x0,xb=x0+1>lw-1?lw-1:x0+1<0?0:x0+1,ya=y0<0?0:y0>lh-1?lh-1:y0,yb=y0+1>lh-1?lh-1:y0+1<0?0:y0+1;
    var i00=4*(ya*lw+xa),i10=4*(ya*lw+xb),i01=4*(yb*lw+xa),i11=4*(yb*lw+xb),w00=(1-fx)*(1-fy),w10=fx*(1-fy),w01=(1-fx)*fy,w11=fx*fy;
    var al=Ld[i00+3]*w00+Ld[i10+3]*w10+Ld[i01+3]*w01+Ld[i11+3]*w11;if(al<1)continue;
    var R=(Ld[i00]*Ld[i00+3]*w00+Ld[i10]*Ld[i10+3]*w10+Ld[i01]*Ld[i01+3]*w01+Ld[i11]*Ld[i11+3]*w11)/al,
        G=(Ld[i00+1]*Ld[i00+3]*w00+Ld[i10+1]*Ld[i10+3]*w10+Ld[i01+1]*Ld[i01+3]*w01+Ld[i11+1]*Ld[i11+3]*w11)/al,
        B=(Ld[i00+2]*Ld[i00+3]*w00+Ld[i10+2]*Ld[i10+3]*w10+Ld[i01+2]*Ld[i01+3]*w01+Ld[i11+2]*Ld[i11+3]*w11)/al;
    var j4=4*o;out[j4]=R*om;out[j4+1]=G*om;out[j4+2]=B*om;out[j4+3]=al*bord;}
  /* autocollant : fin liseré blanc autour du logo */
  if(st){var am=new Float32Array(cw*ch);for(var a1=0;a1<cw*ch;a1++)am[a1]=out[4*a1+3]>40?1:0;var rb=Math.max(1,Math.round(2.6*k)),di=flou(am,cw,ch,rb);
    for(var a2=0;a2<cw*ch;a2++){var dd=di[a2]>0.02?Math.min(1,di[a2]*6):0;if(!dd)continue;var aa=out[4*a2+3]/255,j5=4*a2;
      out[j5]=out[j5]*aa+255*(1-aa);out[j5+1]=out[j5+1]*aa+255*(1-aa);out[j5+2]=out[j5+2]*aa+255*(1-aa);out[j5+3]=255*Math.max(aa,dd);}}
  /* lumière de la photo : ombres (multiplier) et reflets (éclaircir) */
  if(Lu&&lu>0){var fo=st?0.75:1;for(var a3=0;a3<cw*ch;a3++){var j6=4*a3;if(!out[j6+3])continue;var rt=Lu[a3]/moy;
      if(rt<1){var m1=1-lu*fo*(1-rt);out[j6]*=m1;out[j6+1]*=m1;out[j6+2]*=m1;}
      else{var hl=Math.min(1,(rt-1)*1.1)*lu*0.8;out[j6]+=(255-out[j6])*hl;out[j6+1]+=(255-out[j6+1])*hl;out[j6+2]+=(255-out[j6+2])*hl;}}}
  var ct=document.createElement('canvas');ct.width=cw;ct.height=ch;ct.getContext('2d').putImageData(new ImageData(out,cw,ch),0,0);
  var x2=c.getContext('2d');x2.globalAlpha=opa;
  if(st){x2.shadowColor='rgba(0,0,0,.32)';x2.shadowBlur=7*k;x2.shadowOffsetY=3*k;}
  else{x2.filter='blur('+(0.35*k)+'px)';}
  x2.drawImage(ct,0,0);
  if(!st&&lu>0){x2.filter='none';x2.globalAlpha=opa*0.9;x2.drawImage(ct,0,0);}}
window.__ppPoser=poser;
window.__ppPret=function(){var p=ATT.slice();ATT=[];if(!p.length)return Promise.resolve(true);
  return Promise.all(p).then(function(){if(window.__retouches&&window.__ppR)window.__retouches(window.__ppR);return window.__ppPret();});};
})();
