// Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
'use strict';
// Formes en mm, Y vers le haut. Une forme n'est jamais modifiée sur place : on la remplace (annuler devient gratuit).
const G={
 rad:a=>a*Math.PI/180,dist:(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]),mil:(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2],
 cache:new WeakMap(),
 /** contour en petits segments */
 plat(f){let r=G.cache.get(f);if(!r)G.cache.set(f,r=G._plat(f));return r},
 _plat(f){const R=[];switch(f.t){
  case'poly':{const P=f.pts,n=P.length;if(!f.r||!f.r.some(v=>v>0)){R.push(...P);if(f.ferme&&n>2)R.push(P[0]);return R}
   for(let i=0;i<n;i++){const p=P[i],r=f.r[i]||0,a=P[(i+n-1)%n],b=P[(i+1)%n];if(!r||(!f.ferme&&(i===0||i===n-1))){R.push(p);continue}
    const u=G.vers(p,a),w=G.vers(p,b),co=Math.max(-1,Math.min(1,u[0]*w[0]+u[1]*w[1])),an=Math.acos(co);if(an<.02||an>Math.PI-.02){R.push(p);continue}
    let d=r/Math.tan(an/2);const m=Math.min(G.dist(p,a)*(f.ferme||i>1?.5:1),G.dist(p,b)*(f.ferme||i<n-2?.5:1));d=Math.min(d,m);const q=d*Math.tan(an/2),s=[u[0]+w[0],u[1]+w[1]],l=Math.hypot(...s),k=q/Math.sin(an/2),c=[p[0]+s[0]/l*k,p[1]+s[1]/l*k];
    let a0=Math.atan2(p[1]+u[1]*d-c[1],p[0]+u[0]*d-c[0]),a1=Math.atan2(p[1]+w[1]*d-c[1],p[0]+w[0]*d-c[0]),da=a1-a0;while(da>Math.PI)da-=2*Math.PI;while(da<-Math.PI)da+=2*Math.PI;
    for(let j=0;j<=10;j++)R.push([c[0]+q*Math.cos(a0+da*j/10),c[1]+q*Math.sin(a0+da*j/10)])}
   if(f.ferme)R.push(R[0]);return R}
  case'ell':{const a=G.rad(f.a||0),c=Math.cos(a),s=Math.sin(a);for(let i=0;i<=72;i++){const t=i/36*Math.PI,x=f.rx*Math.cos(t),y=f.ry*Math.sin(t);R.push([f.c[0]+x*c-y*s,f.c[1]+x*s+y*c])}return R}
  case'arc':{let b=f.a1;while(b<=f.a0)b+=360;const n=Math.max(4,Math.ceil((b-f.a0)/5));for(let i=0;i<=n;i++){const t=G.rad(f.a0+(b-f.a0)*i/n);R.push([f.c[0]+f.r*Math.cos(t),f.c[1]+f.r*Math.sin(t)])}return R}
  case'courbe':{const P=f.pts,n=P.length;if(n<3)return P;const g=i=>f.ferme?P[(i+n)%n]:P[Math.max(0,Math.min(n-1,i))];for(let i=0;i<(f.ferme?n:n-1);i++){const a=g(i-1),b=g(i),c=g(i+1),d=g(i+2);for(let j=0;j<10;j++){const t=j/10,u=t*t,v=u*t;R.push([0,1].map(k=>.5*(2*b[k]+(c[k]-a[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*u+(3*b[k]-a[k]-3*c[k]+d[k])*v)))}}R.push(f.ferme?P[0]:P[n-1]);return R}
  case'fleche':return f.pts;
  case'cote':{const[a,b]=G.cote(f).l;return[a,b]}
  case'image':case'vue':case'ui':{const[x,y]=f.p;return[[x,y],[x+f.w,y],[x+f.w,y+f.h],[x,y+f.h],[x,y]]}
  case'note':return[f.p];default:return[f.p]}},
 vers(a,b){const l=G.dist(a,b)||1;return[(b[0]-a[0])/l,(b[1]-a[1])/l]},
 /** ligne de cote : extrémités, centre du texte, valeur */
 cote(f){if(f.k==='ang')return G.angle(f);const[a,b]=f.pts,k=f.k||'lin',m=G.mil(a,b);if(k==='dia'||k==='ray'){const u=G.vers(a,b);return{l:[a,b],o:[a,b],m:f.g!=null||f.d?[m[0]+u[0]*(f.g||0)-u[1]*(f.d||0),m[1]+u[1]*(f.g||0)+u[0]*(f.d||0)]:m,v:G.dist(a,b)}}
  let u=k==='h'?[1,0]:k==='v'?[0,1]:G.vers(a,b);const n=[-u[1],u[0]],pr=p=>{const e=(p[0]-m[0])*u[0]+(p[1]-m[1])*u[1];return[m[0]+u[0]*e+n[0]*f.d,m[1]+u[1]*e+n[1]*f.d]};const A=pr(a),B=pr(b);
  return{l:[A,B],o:[a,b],m:[m[0]+n[0]*f.d+u[0]*(f.g||0),m[1]+n[1]*f.d+u[1]*(f.g||0)],v:G.dist(A,B)}},
 boite(F){let b=[1/0,1/0,-1/0,-1/0];for(const f of F)for(const p of f.t==='note'?[f.p,f.b]:G.plat(f)){b[0]=Math.min(b[0],p[0]);b[1]=Math.min(b[1],p[1]);b[2]=Math.max(b[2],p[0]);b[3]=Math.max(b[3],p[1])}return b},
 /** applique g à tous les points de la forme */
 points(f,g){const r={...f};if(f.pts)r.pts=f.pts.map(g);if(f.c)r.c=g(f.c);if(f.p)r.p=g(f.p);if(f.b)r.b=g(f.b);return r},
 /** congés d'un contour : sommet, centre, rayon réel, points de tangence */
 coins(f){const P=f.pts,n=P.length,R=[];if(!f.r)return R;for(let i=0;i<n;i++){const r=f.r[i]||0,p=P[i],a=P[(i+n-1)%n],b=P[(i+1)%n];if(!r||(!f.ferme&&(i===0||i===n-1)))continue;const u=G.vers(p,a),w=G.vers(p,b),an=Math.acos(Math.max(-1,Math.min(1,u[0]*w[0]+u[1]*w[1])));if(an<.02||an>Math.PI-.02)continue;const m=Math.min(G.dist(p,a)*(f.ferme||i>1?.5:1),G.dist(p,b)*(f.ferme||i<n-2?.5:1)),d=Math.min(r/Math.tan(an/2),m),q=d*Math.tan(an/2),s=G.vers([0,0],[u[0]+w[0],u[1]+w[1]]),k=q/Math.sin(an/2);R.push({i,r:q,c:[p[0]+s[0]*k,p[1]+s[1]*k],a:[p[0]+u[0]*d,p[1]+u[1]*d],b:[p[0]+w[0]*d,p[1]+w[1]*d]})}return R},
 bord:(f,i)=>[f.pts[i],f.pts[(i+1)%f.pts.length]],
 pied(p,[a,b]){const u=G.vers(a,b),t=(p[0]-a[0])*u[0]+(p[1]-a[1])*u[1];return[a[0]+u[0]*t,a[1]+u[1]*t]},
 /** croisement de deux droites sans fin */
 droites([a,b],[c,d]){const x=b[0]-a[0],y=b[1]-a[1],u=d[0]-c[0],v=d[1]-c[1],q=x*v-y*u;if(Math.abs(q)<1e-9)return null;const t=((c[0]-a[0])*v-(c[1]-a[1])*u)/q;return[a[0]+x*t,a[1]+y*t]},
 /** cote d'angle : pts = sommet puis une direction de chaque côté, d = rayon de l'arc, g = glissement du texte */
 angle(f){const[x,a,b]=f.pts,t=p=>Math.atan2(p[1]-x[1],p[0]-x[0]),n=v=>((v%(2*Math.PI))+2*Math.PI)%(2*Math.PI);let u=t(a),w=n(t(b)-u);if(w>Math.PI){u=t(b);w=2*Math.PI-w}const r=Math.max(f.d,.1),P=[],q=(s,k=r)=>[x[0]+k*Math.cos(s),x[1]+k*Math.sin(s)];for(let i=0;i<=24;i++)P.push(q(u+w*i/24));return{ang:P,x,l:[P[0],P.at(-1)],o:[],m:q(u+w/2+(f.g||0)),v:w*180/Math.PI}},
 /** point d'une forme désigné par une attache de cote */
 attache(f,l,autre){const k=l[1];if(k==='x')return G.surAngle(f,l[2]);if(k==='rx'){const c=G.coins(f).find(c=>c.i===l[2]);return c&&[c.c[0]+c.r*Math.cos(G.rad(l[3])),c.c[1]+c.r*Math.sin(G.rad(l[3]))]}if(k==='pied')return f.pts?.[l[2]]&&autre&&G.pied(autre,G.bord(f,l[2]));return G.accroches(f,true).find(a=>a[2]===k)?.[0]},
 /** copie parallèle, du côté du point p */
 decaler(f,d,p){if(f.t==='ell'){const s=G.dedans(f,p)?-1:1;return f.rx+s*d>.05&&f.ry+s*d>.05?{...f,rx:f.rx+s*d,ry:f.ry+s*d}:null}if(f.t==='arc'){const s=G.dist(p,f.c)<f.r?-1:1;return f.r+s*d>.05?{...f,r:f.r+s*d}:null}if(!f.pts||f.pts.length<2)return null;
  const P=f.pts,n=P.length,ps=G.plat(f),q=G.surContour(f,p),a=ps[q.i],b=ps[q.i+1],s=Math.sign((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))||1;if(f.t==='courbe')return{...f,pts:P.map((p,i)=>{const u=G.vers(P[f.ferme?(i+n-1)%n:Math.max(0,i-1)],P[f.ferme?(i+1)%n:Math.min(n-1,i+1)]);return[p[0]-u[1]*d*s,p[1]+u[0]*d*s]})};
  const seg=i=>{const[a,b]=G.bord(f,i),u=G.vers(a,b);return[[a[0]-u[1]*d*s,a[1]+u[0]*d*s],[b[0]-u[1]*d*s,b[1]+u[0]*d*s]]},N=P.map((_,i)=>{if(!f.ferme&&i===0)return seg(0)[0];if(!f.ferme&&i===n-1)return seg(n-2)[1];const A=seg((i+n-1)%n),B=seg(i);return G.droites(A,B)||B[0]});for(let i=0;i<n-(f.ferme?0:1);i++){const[a,b]=G.bord(f,i),c=N[i],e=N[(i+1)%n];if((b[0]-a[0])*(e[0]-c[0])+(b[1]-a[1])*(e[1]-c[1])<=1e-9)return null}
  const r=f.r?.map((v,i)=>{if(!v)return 0;const a=P[(i+n-1)%n],p=P[i],b=P[(i+1)%n],t=Math.sign((p[0]-a[0])*(b[1]-p[1])-(p[1]-a[1])*(b[0]-p[0]));return Math.max(0,v-t*s*d)});return{...f,pts:N,...(r?{r}:{})}},
 /** symétrique par rapport à une droite */
 reflet(f,[a,b]){const t=Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;return G.tourne(G.echelle(G.tourne(f,a,-t),a,1,-1),a,t)},
 deplace:(f,x,y)=>G.points(f,p=>[p[0]+x,p[1]+y]),
 tourne(f,c,a){const k=Math.cos(G.rad(a)),s=Math.sin(G.rad(a)),g=p=>[c[0]+(p[0]-c[0])*k-(p[1]-c[1])*s,c[1]+(p[0]-c[0])*s+(p[1]-c[1])*k];if(f.t==='image'||f.t==='vue'||f.t==='ui'){const m=g([f.p[0]+f.w/2,f.p[1]+f.h/2]);return{...f,p:[m[0]-f.w/2,m[1]-f.h/2]}}
  const r=G.points(f,g);if(f.t==='ell')r.a=((f.a||0)+a)%180;if(f.t==='arc'){r.a0=f.a0+a;r.a1=f.a1+a}if(f.t==='cote'&&f.k!=='lin'&&(f.k==='h'||f.k==='v')&&Math.abs(a%180)===90)r.k=f.k==='h'?'v':'h';return r},
 echelle(f,c,x,y){const g=p=>[c[0]+(p[0]-c[0])*x,c[1]+(p[1]-c[1])*y],r=G.points(f,g),X=Math.abs(x),Y=Math.abs(y);if(f.t==='image'||f.t==='vue'||f.t==='ui'){r.w=f.w*X;r.h=f.h*Y;if(x<0)r.p=[r.p[0]-r.w,r.p[1]];if(y<0)r.p=[r.p[0],r.p[1]-r.h]}
  if(f.t==='ell'){const a=((f.a||0)%180+180)%180;if(Math.abs(X-Y)<1e-9){r.rx=f.rx*X;r.ry=f.ry*X}else if(a>45&&a<135){r.rx=f.rx*Y;r.ry=f.ry*X}else{r.rx=f.rx*X;r.ry=f.ry*Y}if(x*y<0)r.a=-(f.a||0)}
  if(f.t==='arc'){r.r=f.r*Math.sqrt(X*Y);if(x<0&&y>0){r.a0=180-f.a1;r.a1=180-f.a0}else if(y<0&&x>0){r.a0=-f.a1;r.a1=-f.a0}else if(x<0){r.a0=f.a0+180;r.a1=f.a1+180}}
  if(f.reg&&Math.abs(X-Y)>1e-9)delete r.reg;if(f.t==='cote'&&f.pi&&f.k!=='ang'){const e=f.k==='h'?X:f.k==='v'?Y:Math.abs(X-Y)<1e-9?X:G.cote({...r,d:0}).v/(f.v||1);if(!f.x)r.v=f.v*e}if(f.t==='poly'&&f.r&&Math.abs(X-Y)<1e-9)r.r=f.r.map(v=>v*X);if(f.t==='texte')r.taille=f.taille*Math.sqrt(X*Y)||f.taille;if(f.t==='cote'&&x*y<0)r.d=-f.d;return r},
 /** points d'accroche : [point, sorte, clé] */
 accroches(f,tout){const R=[];if(f.t==='pt')return[[f.p,'ext','c']];if(f.t==='poly'||f.t==='courbe'||f.t==='fleche'){const C=f.t==='poly'?G.coins(f):[];for(const c of C)R.push([c.a,'ext','ra'+c.i],[c.b,'ext','rb'+c.i],[c.c,'cen','rc'+c.i]);f.pts.forEach((p,i)=>{if(tout||!C.some(c=>c.i===i))R.push([p,'ext','p'+i])});if(f.t!=='courbe')for(let i=0;i<f.pts.length-(f.ferme?0:1);i++)R.push([G.mil(f.pts[i],f.pts[(i+1)%f.pts.length]),'mil','m'+i]);if(f.ferme&&f.pts.length>2){const b=G.boite([f]);R.push([[(b[0]+b[2])/2,(b[1]+b[3])/2],'cen','c'])}}
  else if(f.t==='ell'){R.push([f.c,'cen','c']);const P=G.plat(f);[0,18,36,54].forEach(i=>R.push([P[i],'qua','q'+i]))}
  else if(f.t==='arc'){const P=G.plat(f);R.push([f.c,'cen','c'],[P[0],'ext','d'],[P.at(-1),'ext','f'])}
  else if(f.t==='image'||f.t==='vue'||f.t==='ui')G.plat(f).slice(0,4).forEach((p,i)=>R.push([p,'ext','k'+i]));return R},
 proche(p,a,b){const x=b[0]-a[0],y=b[1]-a[1],l=x*x+y*y,t=l?Math.max(0,Math.min(1,((p[0]-a[0])*x+(p[1]-a[1])*y)/l)):0;return[[a[0]+x*t,a[1]+y*t],t]},
 surContour(f,p){let m=1/0,q=null,i=0;const P=G.plat(f);for(let k=0;k<P.length-1;k++){const[r]=G.proche(p,P[k],P[k+1]),d=G.dist(p,r);if(d<m){m=d;q=r;i=k}}return P.length<2?{d:G.dist(p,P[0]),p:P[0],i:0}:{d:m,p:q,i}},
 dedans(f,p){const P=G.plat(f);let r=false;for(let i=0,j=P.length-1;i<P.length;j=i++)if((P[i][1]>p[1])!==(P[j][1]>p[1])&&p[0]<(P[j][0]-P[i][0])*(p[1]-P[i][1])/(P[j][1]-P[i][1])+P[i][0])r=!r;return r},
 croise(a,b,c,d){const x=b[0]-a[0],y=b[1]-a[1],u=d[0]-c[0],v=d[1]-c[1],q=x*v-y*u;if(Math.abs(q)<1e-12)return null;const t=((c[0]-a[0])*v-(c[1]-a[1])*u)/q,s=((c[0]-a[0])*y-(c[1]-a[1])*x)/q;return t>=-1e-9&&t<=1+1e-9&&s>=-1e-9&&s<=1+1e-9?{t,p:[a[0]+x*t,a[1]+y*t]}:null},
 longueur(P){let l=0;for(let i=1;i<P.length;i++)l+=G.dist(P[i-1],P[i]);return l},
 reduire(P,e){if(P.length<3)return P;const a=P[0],b=P.at(-1);let m=0,k=0;for(let i=1;i<P.length-1;i++){const d=G.dist(P[i],G.proche(P[i],a,b)[0]);if(d>m){m=d;k=i}}return m>e?[...G.reduire(P.slice(0,k+1),e).slice(0,-1),...G.reduire(P.slice(k),e)]:[a,b]},
 rond(P){let x=0,y=0,a=0,b=0,c=0,d=0,e=0,n=P.length;for(const p of P){x+=p[0];y+=p[1]}x/=n;y/=n;let uuu=0,vvv=0,uvv=0,vuu=0;for(const p of P){const u=p[0]-x,v=p[1]-y;a+=u*u;b+=v*v;c+=u*v;uuu+=u*u*u;vvv+=v*v*v;uvv+=u*v*v;vuu+=v*u*u}const q=a*b-c*c;if(Math.abs(q)<1e-9)return null;d=(b*(uuu+uvv)-c*(vvv+vuu))/2/q;e=(a*(vvv+vuu)-c*(uuu+uvv))/2/q;const r=Math.sqrt(d*d+e*e+(a+b)/n),C=[x+d,y+e];return{c:C,r,e:Math.max(...P.map(p=>Math.abs(G.dist(p,C)-r)))}},
 arc3(a,b,m){const r=G.rond([a,b,m]);if(!r||r.r>1e5)return null;const g=p=>Math.atan2(p[1]-r.c[1],p[0]-r.c[0])*180/Math.PI;let u=g(a),v=g(b),w=g(m);const n=x=>((x%360)+360)%360;if(n(w-u)>n(v-u))[u,v]=[v,u];return{t:'arc',c:r.c,r:r.r,a0:u,a1:u+n(v-u)}},
 /** trait à main levée → forme propre */
 reconnaitre(P,redresse){
  const L=G.longueur(P);if(L<.5||P.length<3)return null;let b=G.boite([{t:'poly',pts:P}]);const w=b[2]-b[0],hh=b[3]-b[1],D=Math.hypot(w,hh),clos=G.dist(P[0],P.at(-1))<Math.max(L*.12,D*.1)&&L>D*1.6;
  if(redresse){const e=Math.max(...P.map(p=>G.dist(p,G.proche(p,P[0],P.at(-1))[0])));
   if(!clos&&e<D*.045){let[a,c]=[P[0],P.at(-1)];const g=Math.abs(Math.atan2(c[1]-a[1],c[0]-a[0])*180/Math.PI)%180;if(g<6||g>174)c=[c[0],a[1]];else if(Math.abs(g-90)<6)c=[a[0],c[1]];return{t:'poly',pts:[a,c]}}
   if(clos){const C=[(b[0]+b[2])/2,(b[1]+b[3])/2],er=P.reduce((s,p)=>s+Math.abs(Math.hypot((p[0]-C[0])/(w/2||1),(p[1]-C[1])/(hh/2||1))-1),0)/P.length;
    // coins francs : on compare à un polygone simplifié
    const fin=Math.min(w,hh),tol=Math.max(D*.02,Math.min(D*.07,fin*.28));let q=G.reduire([...P,P[0]],tol).slice(0,-1);if(q.length>3&&G.dist(q[0],q.at(-1))<tol*2)q.pop();
    q=q.filter((p,i)=>{const a=q[(i+q.length-1)%q.length],c=q[(i+1)%q.length],u=G.vers(p,a),v=G.vers(p,c);return u[0]*v[0]+u[1]*v[1]>-.94});
    const ep=q.length>2?P.reduce((s,p)=>s+G.surContour({t:'poly',pts:q,ferme:true},p).d,0)/P.length/D:1;
    if(er<.085&&er*.35<ep){const r=Math.abs(w-hh)<D*.13?(w+hh)/4:0;return{t:'ell',c:C,rx:r||w/2,ry:r||hh/2,a:0}}
    if(q.length===4){const dr=q.every((p,i)=>{const u=G.vers(p,q[(i+3)%4]),v=G.vers(p,q[(i+1)%4]);return Math.abs(u[0]*v[0]+u[1]*v[1])<.32}),ax=q.every((p,i)=>{const u=G.vers(p,q[(i+1)%4]);return Math.min(Math.abs(u[0]),Math.abs(u[1]))<.2});if(dr&&ax){const X=q.map(p=>p[0]).sort((a,b)=>a-b),Y=q.map(p=>p[1]).sort((a,b)=>a-b),x0=(X[0]+X[1])/2,x1=(X[2]+X[3])/2,y0=(Y[0]+Y[1])/2,y1=(Y[2]+Y[3])/2;return{t:'poly',pts:[[x0,y0],[x1,y0],[x1,y1],[x0,y1]],ferme:true}}}
    if(q.length>2&&q.length<9&&ep<.022){q=q.map(p=>[...p]);q.forEach((p,i)=>{const c=q[(i+1)%q.length],u=G.vers(p,c);for(const k of[0,1])if(Math.abs(u[k])<.09)p[k]=c[k]=(p[k]+c[k])/2});return{t:'poly',pts:q,ferme:true}}}
   else{const r=G.rond(P);if(r&&r.e<D*.045&&r.r<D*4)return G.arc3(P[0],P.at(-1),P[P.length>>1]);const q=G.reduire(P,D*.05);if(q.length<7&&q.length>2&&P.every(p=>G.surContour({t:'poly',pts:q},p).d<D*.028))return{t:'poly',pts:q}}}
  // lissage : moyenne glissante puis points utiles, reliés par une courbe
  let S=P;for(let k=0;k<3;k++)S=S.map((p,i)=>i===0||i===S.length-1?p:[(S[i-1][0]+2*p[0]+S[i+1][0])/4,(S[i-1][1]+2*p[1]+S[i+1][1])/4]);const q=G.reduire(S,D*.008);if(clos){if(q.length>3)q.pop();return{t:'courbe',pts:q,ferme:true}}return{t:'courbe',pts:q}},
 /** enlève le morceau cliqué, entre les deux croisements voisins ; renvoie les restes, ou null */
 couper(f,p,autres){const P=G.plat(f);if(P.length<2)return null;const cl=f.t==='ell'||!!f.ferme,s=G.surContour(f,p),cum=[0];for(let i=1;i<P.length;i++)cum.push(cum[i-1]+G.dist(P[i-1],P[i]));const T=cum.at(-1),ici=cum[s.i]+G.dist(P[s.i],s.p),X=[];
  for(const g of autres){const Q=G.plat(g);for(let i=0;i<P.length-1;i++)for(let j=0;j<Q.length-1;j++){const c=G.croise(P[i],P[i+1],Q[j],Q[j+1]);if(c)X.push(cum[i]+c.t*(cum[i+1]-cum[i]))}}
  if(f.t==='poly'&&!f.ferme&&f.pts.length>2)for(let i=0;i<P.length-1;i++)for(let j=i+2;j<P.length-1;j++){const c=G.croise(P[i],P[i+1],P[j],P[j+1]);if(c){X.push(cum[i]+c.t*(cum[i+1]-cum[i]));const d=G.croise(P[j],P[j+1],P[i],P[i+1]);X.push(cum[j]+d.t*(cum[j+1]-cum[j]))}}
  const e=T*1e-5,Y=X.filter(x=>cl||(x>e&&x<T-e)).sort((a,b)=>a-b).filter((x,i,A)=>!i||x-A[i-1]>e);if(!Y.length||(cl&&Y.length<2))return[];
  const bout=(u,v)=>{const q=[],at=t=>{if(cl)t=((t%T)+T)%T;let i=cum.findIndex((c,k)=>k&&c>=t);if(i<1)i=1;const k=(t-cum[i-1])/(cum[i]-cum[i-1]||1);return[P[i-1][0]+(P[i][0]-P[i-1][0])*k,P[i-1][1]+(P[i][1]-P[i-1][1])*k]};q.push(at(u===T?0:u));for(const t of[0,T])for(let i=cl?1:0;i<P.length;i++){const c=cum[i]+t;if(c>u+e&&c<v-e)q.push(P[i])}q.push(at(v));
   if(q.length<2||G.longueur(q)<e*3)return null;const base={...f,ferme:undefined,r:undefined,id:uid(),rp:undefined};if(f.t==='ell'&&Math.abs(f.rx-f.ry)<1e-6||f.t==='arc'){const a=G.arc3(q[0],q.at(-1),q[q.length>>1]);if(a)return{...base,rx:undefined,ry:undefined,a:undefined,...a}}
   if(f.t==='ell'||f.t==='courbe'){const D=T/200;return{...base,t:'courbe',c:undefined,rx:undefined,ry:undefined,a:undefined,pts:G.reduire(q,D/4)}}return{...base,t:'poly',pts:G.reduire(q,1e-6)}};
  let R;if(cl){let k=Y.findIndex(y=>y>ici);const v=k<0?Y[0]+T:Y[k],u=k<=0?Y.at(-1)-(k<0?0:T):Y[k-1];R=[bout(((v%T)+T)%T,((v%T)+T)%T+T-(v-u))]}else{const u=Y.filter(y=>y<ici).at(-1),v=Y.find(y=>y>ici);R=[u!=null?bout(0,u):null,v!=null?bout(v,T):null]}
  return R.filter(Boolean)}
};
