// Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
'use strict';
/* Mesures entre points, arêtes et faces. Un élément : {t:'pt'|'ar'|'fa', p:pièce, i, q:point}
   Le maillage donne un premier résultat, puis la vraie géométrie (plan, cylindre, cercle…) le rend exact. */
const MES={
 cle:e=>e.t+e.p.nom+'/'+e.i,
 geo:e=>e.t==='ar'?e.p.cotes[e.i][2]:e.t==='fa'?e.p.faces[e.i][3]:null,
 nom(e){const g=MES.geo(e);return e.t==='pt'?'Point':e.t==='ar'?({Line:'Arête droite',Circle:g.plein?'Cercle':'Arc'}[g.t]||'Arête courbe'):({Plane:'Face plane',Cylinder:'Face cylindrique',Cone:'Face conique',Sphere:'Sphère',Toroid:'Arrondi'}[g.t]||'Face courbe')},
 /** petits morceaux : points, segments ou triangles */
 prims(e){if(e.pr)return e.pr;const p=e.p;if(e.t==='pt')return e.pr=[[e.q]];if(e.t==='ar'){const[a,n]=p.cotes[e.i],R=[];for(let k=a*6;k<(a+n)*6;k+=6)R.push([[p.a[k],p.a[k+1],p.a[k+2]],[p.a[k+3],p.a[k+4],p.a[k+5]]]);return e.pr=R}
  const[a,n]=p.faces[e.i],R=[],v=i=>[p.s[i*6],p.s[i*6+1],p.s[i*6+2]];for(let k=a*3;k<(a+n)*3;k+=3)R.push([v(p.t[k]),v(p.t[k+1]),v(p.t[k+2])]);return e.pr=R},
 sommets(e){if(e.so)return e.so;const S=new Map;for(const q of MES.prims(e))for(const p of q)S.set(p.map(v=>v.toFixed(4)).join(),p);return e.so=[...S.values()]},
 surSeg(p,a,b){const u=M3.sub(b,a),l=M3.dot(u,u),t=l?Math.max(0,Math.min(1,M3.dot(M3.sub(p,a),u)/l)):0;return M3.add(a,u,t)},
 surTri(p,[a,b,c]){const u=M3.sub(b,a),v=M3.sub(c,a),n=M3.cross(u,v),l=M3.dot(n,n);if(l>1e-18){const w=M3.sub(p,a),g=M3.dot(M3.cross(u,w),n)/l,be=M3.dot(M3.cross(w,v),n)/l;if(g>=0&&be>=0&&g+be<=1)return M3.add(M3.add(a,u,be),v,g)}let m=1/0,r=a;for(const[x,y]of[[a,b],[b,c],[c,a]]){const q=MES.surSeg(p,x,y),d=M3.dist(p,q);if(d<m){m=d;r=q}}return r},
 segSeg(a,b,c,d){const u=M3.sub(b,a),v=M3.sub(d,c),w=M3.sub(a,c),A=M3.dot(u,u),B=M3.dot(u,v),C=M3.dot(v,v),D=M3.dot(u,w),E=M3.dot(v,w),q=A*C-B*B;let s=q>1e-12?Math.max(0,Math.min(1,(B*E-C*D)/q)):0;let y=MES.surSeg(M3.add(a,u,s),c,d);const x=MES.surSeg(y,a,b);y=MES.surSeg(x,c,d);return[x,y]},
 perce([a,b],[p,q,r]){const d=M3.sub(b,a),e=M3.sub(q,p),f=M3.sub(r,p),h=M3.cross(d,f),k=M3.dot(e,h);if(Math.abs(k)<1e-12)return null;const s=M3.sub(a,p),u=M3.dot(s,h)/k,z=M3.cross(s,e),v=M3.dot(d,z)/k,t=M3.dot(f,z)/k;return u>=0&&v>=0&&u+v<=1&&t>=0&&t<=1?M3.add(a,d,t):null},
 entre(A,B){let m=1/0,R=null;const v=(x,y)=>{const d=M3.dist(x,y);if(d<m){m=d;R=[x,y]}},bords=P=>P.length===1?[]:P.length===2?[P]:[[P[0],P[1]],[P[1],P[2]],[P[2],P[0]]],sur=(p,P)=>P.length===1?P[0]:P.length===2?MES.surSeg(p,...P):MES.surTri(p,P);
  for(const p of A)v(p,sur(p,B));for(const p of B)v(sur(p,A),p);const a=bords(A),b=bords(B);for(const x of a)for(const y of b)v(...MES.segSeg(...x,...y));if(B.length===3)for(const x of a){const p=MES.perce(x,B);if(p)v(p,p)}if(A.length===3)for(const x of b){const p=MES.perce(x,A);if(p)v(p,p)}return[m,R]},
 plusCourt(a,b){const bo=P=>P.map(q=>{const c=[0,1,2].map(k=>q.reduce((s,p)=>s+p[k],0)/q.length);return{q,c,r:Math.max(...q.map(p=>M3.dist(p,c)))}}),A=bo(MES.prims(a)),B=bo(MES.prims(b));let m=1/0,R=null;for(const p of MES.sommets(a).slice(0,40))for(const q of MES.sommets(b)){const d=M3.dist(p,q);if(d<m){m=d;R=[p,q]}}
  for(const x of A)for(const y of B){if(M3.dist(x.c,y.c)-x.r-y.r>=m)continue;const[d,r]=MES.entre(x.q,y.q);if(d<m){m=d;R=r}}
  const droit=e=>e.t==='pt'||e.t==='ar'&&MES.geo(e).t==='Line'||e.t==='fa'&&MES.geo(e).t==='Plane'&&MES.geo(e).droit;let ok=droit(a)&&droit(b);if(!ok&&m>1e-3){let[p,q]=R;for(let k=0;k<300;k++){const p2=MES.projette(a,q),q2=p2&&MES.projette(b,p2);if(!q2)break;const f=M3.dist(p2,p)+M3.dist(q2,q);p=p2;q=q2;if(f<1e-9){k=1e9}}
   const tol=.35,pres=(e,x)=>MES.prims(e).some(P=>MES.entre([x],P)[0]<tol);if(MES.projette(a,q)&&MES.projette(b,p)&&M3.dist(p,q)<=m+.01&&M3.dist(p,q)>m-.6&&pres(a,p)&&pres(b,q)){R=[p,q];m=M3.dist(p,q);ok=true}}
  return{v:m<2e-3?0:m,l:R,env:!ok&&m>2e-3}},
 /** point le plus proche sur la vraie surface ou courbe */
 projette(e,q){if(e.t==='pt')return e.q;const g=MES.geo(e),c=g.c,a=g.a;if(!c)return null;const w=M3.sub(q,c),h=a?M3.dot(w,a):0,ra=a?M3.sub(w,a.map(v=>v*h)):w,l=Math.hypot(...ra)||1e-9;
  if(e.t==='ar'){if(g.t==='Line'){const P=MES.prims(e);return MES.surSeg(q,P[0][0],P.at(-1)[1])}if(g.t==='Circle')return M3.add(c,ra,g.r/l);return null}
  if(g.t==='Plane')return M3.add(q,a,-h);if(g.t==='Cylinder')return M3.add(M3.add(c,a,h),ra,g.r/l);if(g.t==='Sphere')return M3.add(c,w,g.r/(Math.hypot(...w)||1e-9));if(g.t==='Toroid'){const o=M3.add(c,ra,g.R/l),z=M3.sub(q,o);return M3.add(o,z,g.r/(Math.hypot(...z)||1e-9))}return null},
 plusLong(a,b){const red=S=>{const n=Math.ceil(S.length/3000);return n>1?S.filter((_,i)=>i%n===0):S},A=red(MES.sommets(a)),B=red(MES.sommets(b));let m=-1,R=null;for(const p of A)for(const q of B){const d=M3.dist(p,q);if(d>m){m=d;R=[p,q]}}
  const loin=(e,p,q)=>{if(e.t!=='ar')return p;const g=MES.geo(e);if(g.t!=='Circle'||!g.plein)return p;const w=M3.sub(q,g.c),h=M3.dot(w,g.a),r=M3.sub(w,g.a.map(v=>v*h)),l=Math.hypot(...r);return l<1e-6?p:M3.add(g.c,r,-g.r/l)};let[p,q]=R;for(let k=0;k<20;k++){p=loin(a,p,q);q=loin(b,q,p)}return{v:M3.dist(p,q),l:[p,q]}},
 /** direction : droite ou axe → 'd', plan → 'n' */
 dir(e){const g=MES.geo(e);if(!g?.a)return null;if(e.t==='ar')return g.t==='Line'?['d',g.a]:g.t==='Circle'?['n',g.a]:null;return g.t==='Plane'?['n',g.a]:['d',g.a]},
 centre(e){if(e.t==='pt')return e.q;const g=MES.geo(e);return e.t==='ar'&&g.t==='Circle'||e.t==='fa'&&['Sphere','Toroid'].includes(g.t)?g.c:null},
 lignes(S){const R=[],aj=(nom,v,u,l,x)=>R.push({nom,v,u,l,...x});if(S.length===1){const e=S[0],g=MES.geo(e);if(e.t==='pt'){aj('Largeur (X)',e.q[0],'mm');aj('Profondeur (Y)',e.q[1],'mm');aj('Hauteur (Z)',e.q[2],'mm')}
   else if(e.t==='ar'){const P=MES.prims(e),a=P[0][0],b=P.at(-1)[1];if(g.t==='Circle'){aj('Diamètre',2*g.r,'mm',[M3.add(g.c,M3.sub(a,g.c),-1),a]);aj('Rayon',g.r,'mm',[g.c,a])}aj('Longueur',g.l,'mm',g.t==='Line'?[a,b]:null);if(g.t==='Line'){['largeur','profondeur','hauteur'].forEach((n,k)=>{const d=Math.abs(b[k]-a[k]);if(d>1e-4&&d<g.l-1e-4)aj('En '+n,d,'mm')})}else if(!g.plein)aj('Entre ses deux bouts',M3.dist(a,b),'mm',[a,b])}
   else{aj('Surface',g.aire,'mm²');if(['Cylinder','Sphere'].includes(g.t)){aj('Diamètre',2*g.r,'mm');aj('Rayon',g.r,'mm')}if(g.t==='Toroid')aj('Rayon de l’arrondi',g.r,'mm');if(g.t==='Cylinder'){const H=MES.sommets(e).map(p=>M3.dot(M3.sub(p,g.c),g.a)),a=Math.min(...H),b=Math.max(...H);aj('Longueur du cylindre',b-a,'mm',[M3.add(g.c,g.a,a),M3.add(g.c,g.a,b)])}const m=MES.plusLong(e,e);aj('Plus grande longueur',m.v,'mm',m.l)}return R}
  if(S.length===2){const[a,b]=S,c=MES.plusCourt(a,b),l=MES.plusLong(a,b),pt=a.t==='pt'&&b.t==='pt';aj(pt?'Distance':'Distance la plus courte',c.v,'mm',c.l,{env:c.env});if(!pt)aj('Distance la plus longue',l.v,'mm',l.l);
   const da=MES.dir(a),db=MES.dir(b),ga=MES.geo(a),gb=MES.geo(b),ca=MES.centre(a),cb=MES.centre(b),axe=e=>e.t==='fa'&&['Cylinder','Cone'].includes(MES.geo(e).t);if(ca&&cb&&!pt)aj('Entre les centres',M3.dist(ca,cb),'mm',[ca,cb]);
   const versAxe=(e,p)=>{const g=MES.geo(e);return M3.add(g.c,g.a,M3.dot(M3.sub(p,g.c),g.a))};if(axe(a)&&axe(b)&&Math.abs(M3.dot(ga.a,gb.a))>.99999){const q=versAxe(a,gb.c);aj('Entre les axes',M3.dist(q,gb.c),'mm',[q,gb.c])}else for(const[x,y,o]of[[a,cb,b],[b,ca,a]])if(axe(x)&&y){const q=versAxe(x,y);aj(o.t==='pt'?'Du point à l’axe':'Du centre à l’axe',M3.dist(q,y),'mm',[q,y])}
   if(da&&db){const co=Math.min(1,Math.abs(M3.dot(da[1],db[1]))),an=Math.acos(co)*180/Math.PI,v=da[0]===db[0]?an:90-an;aj('Angle',v,'°',null,{plus:v>.005&&v<89.995?`ou ${fmt2(180-v)}°`:v<.005?'parallèles':'perpendiculaires'});if(da[0]==='n'&&db[0]==='n'&&an<.01){const d=M3.dot(M3.sub(gb.c,ga.c),da[1]);if(Math.abs(Math.abs(d)-c.v)>.005)aj('Écart entre les plans',Math.abs(d),'mm',[ga.c,M3.add(ga.c,da[1],d)])}}
   if(c.v>1e-3)['largeur (X)','profondeur (Y)','hauteur (Z)'].forEach((n,k)=>{const d=Math.abs(c.l[1][k]-c.l[0][k]);if(d>1e-3&&d<c.v-1e-3)aj('Écart en '+n,d,'mm')})}
  const F=S.filter(e=>e.t==='fa'),E=S.filter(e=>e.t==='ar');if(F.length>1)aj('Surface totale',F.reduce((s,e)=>s+MES.geo(e).aire,0),'mm²');if(E.length>1)aj('Longueur totale',E.reduce((s,e)=>s+MES.geo(e).l,0),'mm');return R},
 /** élément sous la souris : un point d'abord, puis une arête, puis une face */
 sous(V,x,y,quoi){const q=V.vise(x,y),B=[];if(quoi!=='fa'){for(const p of V.pieces){if(!p.vu||!p.cotes)continue;if(quoi!=='ar')p.points.forEach((v,i)=>{const e=V.ecran(v);if(e){const d=Math.hypot(e[0]-x,e[1]-y);if(d<11)B.push([d-12,{t:'pt',p,i,q:v},v])}});if(quoi!=='pt')p.cotes.forEach(([a,n],i)=>{let m=9,c=null;for(let k=a*6;k<(a+n)*6;k+=6){const u=V.ecran([p.a[k],p.a[k+1],p.a[k+2]]),w=V.ecran([p.a[k+3],p.a[k+4],p.a[k+5]]);if(!u||!w)continue;const[r,t]=G.proche([x,y],u,w),d=Math.hypot(r[0]-x,r[1]-y);if(d<m){m=d;c=[0,1,2].map(j=>p.a[k+j]+(p.a[k+3+j]-p.a[k+j])*t)}}if(c)B.push([m,{t:'ar',p,i},c])});
   if(quoi!=='ar')p.cotes.forEach(([,,g],i)=>{if(g.t!=='Circle')return;const e=V.ecran(g.c);if(e){const d=Math.hypot(e[0]-x,e[1]-y);if(d<8)B.push([d-6,{t:'pt',p,i:'c'+i,q:g.c,centre:true},g.c])}})}
   const cp=V.plan();B.sort((a,b)=>a[0]-b[0]);for(const[,e,p]of B.slice(0,12)){if(cp&&M3.dot(cp,p)>cp[3]+.01)continue;const o=V.O,d=M3.sub(p,o),l=Math.hypot(...d);if(e.centre||!V.lancer(o,M3.nor(d),l-V.D*.004))return e}}
  return q&&(quoi==='fa'||quoi==='auto')&&q.piece.cotes?{t:'fa',p:q.piece,i:q.face-1}:null}
};
const fmt2=v=>{const s=(Math.round(v*100)/100).toString();return s==='-0'?'0':s.replace('.',',')};
const surfaceTxt=v=>v>=1e4?fmt2(v/100)+' cm²':fmt2(v)+' mm²';
