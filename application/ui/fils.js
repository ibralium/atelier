// Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
'use strict';
// ================= Fils du montage : droits, avec des angles à 45°, qui contournent les composants
const D8=[[1,0],[1,1],[0,1],[-1,1],[-1,0],[-1,-1],[0,-1],[1,-1]];
/** L = [{net,a,b,da,db}] ; boites = [x0,y0,x1,y1] ; ajoute à chaque fil ses points */
function traceFils(L,boites,sorties=[]){if(!L.length)return L;const P=1.27,M=16;let x0=1/0,y0=1/0,x1=-1/0,y1=-1/0;for(const b of[...boites,...L.map(f=>[...f.a,...f.a]),...L.map(f=>[...f.b,...f.b])]){x0=Math.min(x0,b[0]);y0=Math.min(y0,b[1]);x1=Math.max(x1,b[2]);y1=Math.max(y1,b[3])}
 x0-=M;y0-=M;x1+=M;y1+=M;const nx=Math.ceil((x1-x0)/P)+1,ny=Math.ceil((y1-y0)/P)+1,N=nx*ny,mur=new Uint8Array(N),pris=new Int16Array(N),cel=p=>[Math.max(1,Math.min(nx-2,Math.round((p[0]-x0)/P))),Math.max(1,Math.min(ny-2,Math.round((p[1]-y0)/P)))],noms=new Map,num=n=>{if(!noms.has(n))noms.set(n,noms.size+1);return noms.get(n)};
 for(const b of boites)for(let j=Math.max(0,Math.ceil((b[1]-.9-y0)/P));j<=Math.min(ny-1,Math.floor((b[3]+.9-y0)/P));j++)for(let i=Math.max(0,Math.ceil((b[0]-.9-x0)/P));i<=Math.min(nx-1,Math.floor((b[2]+.9-x0)/P));i++)mur[j*nx+i]=1;
 // sortie d'une broche : tout droit jusqu'au bord de son composant
 const sort=(a,d)=>{let[i,j]=cel(a);for(let k=0;k<60&&mur[j*nx+i];k++){i+=d[0];j+=d[1];if(i<1||j<1||i>nx-2||j>ny-2)return null}return[i,j]};for(const s of sorties){const c=sort(s.a,s.d);if(c)for(let k=0;k<2;k++){const q=(c[1]+k*s.d[1])*nx+c[0]+k*s.d[0];if(q>=0&&q<N&&!pris[q])pris[q]=num(s.net)}}
 const g=new Float32Array(N*8),av=new Int32Array(N*8),vu=new Uint8Array(N*8);
 for(const f of[...L].sort((p,q)=>Math.hypot(p.a[0]-p.b[0],p.a[1]-p.b[1])-Math.hypot(q.a[0]-q.b[0],q.a[1]-q.b[1]))){const s=sort(f.a,f.da),t=sort(f.b,f.db),moi=num(f.net),dir=d=>D8.findIndex(x=>x[0]===d[0]&&x[1]===d[1]);let R=null;if(s&&t){const ds=dir(f.da),dt=(dir(f.db)+4)%8,T=t[1]*nx+t[0];g.fill(1/0);vu.fill(0);const Q=[],mets=(c,e)=>{let k=Q.length;Q.push([c,e]);while(k){const p=k-1>>1;if(Q[p][0]<=c)break;[Q[p],Q[k]]=[Q[k],Q[p]];k=p}},prends=()=>{const r=Q[0],z=Q.pop();if(Q.length){Q[0]=z;let k=0;for(;;){let m=2*k+1;if(m>=Q.length)break;if(m+1<Q.length&&Q[m+1][0]<Q[m][0])m++;if(Q[m][0]>=Q[k][0])break;[Q[m],Q[k]]=[Q[k],Q[m]];k=m}}return r},H=(i,j)=>{const a=Math.abs(i-t[0]),b=Math.abs(j-t[1]);return Math.max(a,b)+.414*Math.min(a,b)};
   const S=(s[1]*nx+s[0])*8+ds;g[S]=0;av[S]=-1;mets(H(...s),S);let fin=-1;while(Q.length){const[,e]=prends();if(vu[e])continue;vu[e]=1;const c=e>>3,d=e&7;if(c===T&&d===dt){fin=e;break}const i=c%nx,j=c/nx|0;for(let w=-2;w<=2;w++){const n=(d+w+8)%8;
     // sur place on ne fait que tourner à l'arrivée
     if(c===T){const u=c*8+n,k=g[e]+Math.abs(w)*1.6;if(w&&k<g[u]){g[u]=k;av[u]=e;mets(k,u)}continue}const a=i+D8[n][0],b=j+D8[n][1];if(a<1||b<1||a>nx-2||b>ny-2)continue;const q=b*nx+a;if(mur[q])continue;const u=q*8+n;if(vu[u])continue;const o=pris[q],k=g[e]+(n&1?1.414:1)*(o===moi?.55:1)+[0,1.6,5][Math.abs(w)]+(o&&o!==moi?7:0);if(k<g[u]){g[u]=k;av[u]=e;mets(k+H(a,b)*.55,u)}}}
   if(fin>=0){const C=[];for(let e=fin;e>=0;e=av[e]){const c=e>>3;if(!C.length||C.at(-1)[2]!==c)C.push([c%nx,c/nx|0,c])}C.reverse();for(const c of C)pris[c[2]]=moi;
    // suites de directions, puis recalage exact sur les deux broches
    const D=[[f.da,f.a]];for(let k=1;k<C.length;k++){const d=[C[k][0]-C[k-1][0],C[k][1]-C[k-1][1]],z=D.at(-1)[0];if(d[0]!==z[0]||d[1]!==z[1])D.push([d,[x0+C[k][0]*P,y0+C[k][1]*P]])}const db=[-f.db[0],-f.db[1]],z=D.at(-1);if(z[0][0]===db[0]&&z[0][1]===db[1]&&D.length>1)z[1]=f.b;else if(D.length>1||z[0][0]!==db[0]||z[0][1]!==db[1])D.push([db,f.b]);
    R=[f.a];if(D.length===1){const v=[f.b[0]-f.a[0],f.b[1]-f.a[1]],e=D[0][0][0]?v[1]:v[0];if(Math.abs(e)>.05){const m=D[0][0][0]?[f.a[0]+v[0]/2-Math.sign(v[0])*Math.abs(e)/2,f.a[1]]:[f.a[0],f.a[1]+v[1]/2-Math.sign(v[1])*Math.abs(e)/2];R.push(m,D[0][0][0]?[m[0]+Math.sign(v[0])*Math.abs(e),f.b[1]]:[f.b[0],m[1]+Math.sign(v[1])*Math.abs(e)])}}
    else for(let k=1;k<D.length;k++){const[u,p]=D[k-1],[v,q]=D[k],x=u[0]*v[1]-u[1]*v[0];if(!x)continue;const m=((q[0]-p[0])*v[1]-(q[1]-p[1])*v[0])/x;R.push([p[0]+u[0]*m,p[1]+u[1]*m])}R.push(f.b)}}
  f.pts=R||coude(f.a,f.b)}return L}
/** passage simple : droit, puis à 45° */
function coude(a,b){const x=b[0]-a[0],y=b[1]-a[1],m=Math.min(Math.abs(x),Math.abs(y));return Math.abs(x)>Math.abs(y)?[a,[b[0]-Math.sign(x)*m,a[1]],b]:[a,[a[0],b[1]-Math.sign(y)*m],b]}
/** câble qui part vers le bas et arrive par le haut */
function descente(a,b,k=0){const x=b[0]-a[0],y=b[1]-a[1],s=Math.sign(x),e=Math.abs(x);if(e<.05||y<=1)return[a,b];if(e<y*.8){const m=a[1]+(y-e)/2+Math.max(-1,Math.min(1,k*s*.3))*(y-e)/2.2;return[a,[a[0],m],[b[0],m+e],b]}const m=a[1]+y*.55-k*s*1.1,c=Math.min(2.2,e/2);return[a,[a[0],m-c],[a[0]+s*c,m],[b[0]-s*c,m],[b[0],m+c],b]}
const chemin=(g,L)=>{g.beginPath();L.forEach((p,i)=>i?g.lineTo(...p):g.moveTo(...p));g.lineJoin=g.lineCap='round';g.stroke()};
