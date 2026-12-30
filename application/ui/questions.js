// Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
'use strict';
// ================= Questions et commentaires de Claude : dans la conversation, et à l'endroit dont ils parlent
const Q={
 /** ce qui attend l'utilisateur : [place dans le fil, message] */
 ouvertes:P=>(P?.suivi?.fil||[]).map((m,k)=>[k,m]).filter(([,m])=>m.q==='claude'&&!('rep'in m)&&(m.quest||m.com||m.choix)),
 questions:P=>Q.ouvertes(P).filter(([,m])=>!m.com),
 no:(P,k)=>Q.questions(P).findIndex(([j])=>j===k)+1,
 brouillons:new Map,
 async repond(A,k,rep){const P=A.P,m=P.suivi.fil[k];P.suivi=await api('message',{id:P.id,k,rep});Q.brouillons.delete(P.id+k);if(A.P!==P)return;const r=Q.questions(P).length;Q.partout(A);if(m.com)return;if(!r)await Q.envoie(A)},
 /** toutes les réponses partent ensemble : l'agent ne commence pas avec la moitié */
 async envoie(A){await A.demander(A.ca.moi()?'Voici mes réponses à tes questions.':'',true)},
 async mieux(A){const P=A.P;for(const[k]of Q.questions(P))P.suivi=await api('message',{id:P.id,k,rep:'Fais au mieux.'});Q.partout(A);await Q.envoie(A)},
 partout(A){A.ca.maj();A.tete();A.cr?.dessine();A.pg?.vue?.dessine?.();A.pg?.epingles?.()},
 lieu(m){const o=m.ou;if(!o)return'';return o.o+(o.nom?' · '+o.nom:'')+(o.t!=null?' · '+fmt(o.t)+' s':'')},
 /** la réponse : boutons, ou ses propres mots */
 reponse(A,k,m){if('rep'in m)return m.com?null:h('p.repq',ic('ok',15),h('span',brut(m.rep)));const cle=A.P.id+k,z=h('input',{placeholder:m.choix?.length?'Ou réponds avec tes mots':'Ta réponse','aria-label':'Ta réponse',value:Q.brouillons.get(cle)||'',oninput:()=>Q.brouillons.set(cle,z.value),onkeydown:e=>{e.stopPropagation();if(e.key==='Enter'&&z.value.trim())essai(()=>Q.repond(A,k,z.value.trim()))()}});
  if(m.com)return h('div.choix',h('button.btn',{onclick:essai(()=>Q.repond(A,k,'vu'))},ic('ok',16),'C’est vu'),h('button.btn',{onclick:()=>A.parler('À propos de ta remarque « '+m.x.slice(0,80)+' » : ')},'Répondre'));
  return h('div.choix',(m.choix||[]).map((c,i)=>h('button.btn'+(i||m.choix.length<2?'':'.cons'),{title:i||m.choix.length<2?'':'Conseillé',onclick:essai(()=>Q.repond(A,k,c))},brut(c))),h('label.fld.libre',z,h('button',{title:'Envoyer ma réponse','aria-label':'Envoyer ma réponse',onclick:()=>z.value.trim()&&essai(()=>Q.repond(A,k,z.value.trim()))()},ic('envoi',16))))},
 /** va à l'endroit et ouvre la petite carte */
 async va(A,k){const m=A.P.suivi.fil[k],o=m?.ou;if(!o)return;if(o.o==='Croquis'){const i=A.P.croquis.pages.findIndex(p=>p.id===o.pg);if(i>=0)A.ip=i;A.onglet('Croquis');if(o.p&&A.cr){const e=A.cr.ec(o.p);A.cr.ox+=A.cr.w/2-e[0];A.cr.oy+=A.cr.h/2-e[1];A.cr.dessine()}}else if(onglets(A.P.cats).includes(o.o)){if(A.o!==o.o)A.onglet(o.o);if(o.t!=null&&A.pg?.va){if(A.pg.vue==='photo')A.pg.aller(A.pg.S.scene?'3d':'photo');A.pg.va(o.t)}}else return dire('Cet onglet n’est pas dans ce projet.');await new Promise(r=>setTimeout(r,350));Q.ouvre=k;Q.placeTout(A)},
 ouvre:null,
 /** épingles posées dans une zone ; ou(o) donne la place à l'écran, ou null */
 pose(A,zone,cle,L,ou){let c=zone.querySelector(':scope>.epq');if(!L.length&&!c)return;if(!c){c=h('div.epq');zone.append(c)}const s=JSON.stringify([L.map(([k,m])=>[k,m.x]),Q.ouvre]);if(c.s!==s){c.s=s;c.replaceChildren(...L.map(([k,m])=>{const b=h('button.pin.q'+(m.com?'.com':''),{title:m.x,onclick:e=>{e.stopPropagation();Q.ouvre=Q.ouvre===k?null:k;c.s=null;Q.placeTout(A)}},m.com?'!':'?');b.k=k;b.m=m;return b}));const o=L.find(([k])=>k===Q.ouvre);if(o){const[k,m]=o,f=h('div.carteq',{onpointerdown:e=>e.stopPropagation()},h('b',m.com?'Remarque de Claude':'Question de Claude',h('button',{'aria-label':'Fermer',onclick:()=>{Q.ouvre=null;c.s=null;Q.placeTout(A)}},ic('croix',15))),riche(m.x),Q.reponse(A,k,m));f.k=k;c.append(f)}}
  const W=zone.clientWidth,H=zone.clientHeight;let i=0;for(const b of c.querySelectorAll('.pin')){const e=b.m.ou.p||b.m.ou.t!=null||b.m.ou.nom&&A.o!=='Croquis'?ou(b.m.ou):null,p=e||[W/2-20+34*i++,64];b.style.left=Math.max(4,Math.min(W-30,p[0]))+'px';b.style.top=Math.max(30,Math.min(H-6,p[1]))+'px';const f=c.querySelector('.carteq');if(f?.k===b.k){f.style.left=Math.max(6,Math.min(W-f.offsetWidth-6,p[0]+20))+'px';f.style.top=Math.max(6,Math.min(H-f.offsetHeight-6,p[1]-20))+'px'}}},
 placeTout(A){const L=Q.ouvertes(A.P).filter(([,m])=>m.ou?.o===A.o);if(A.o==='Croquis'){const cr=A.cr,pg=cr?.page;if(!cr)return;Q.pose(A,cr.boite,'c',L.filter(([,m])=>!m.ou.pg||m.ou.pg===pg?.id),o=>{const f=o.f&&pg.formes.find(f=>f.id===o.f),b=f&&G.boite([f]);return cr.ec(b?[(b[0]+b[2])/2,(b[1]+b[3])/2]:o.p)})}
  else if(A.pg){const g=A.pg,z=g.cen||A.corps.querySelector('.cen')||A.corps;Q.pose(A,z,'p',L,o=>A.o==='3D'&&o.p?g.vue?.ecran?.(o.p):o.t!=null&&g.fr?.pi?.offsetParent?(r=>{const c=z.getBoundingClientRect();return[r.left-c.left+o.t/(g.duree()||1)*r.width,r.top-c.top+30]})(g.fr.pi.getBoundingClientRect()):o.t!=null&&g.ecranT?g.ecranT(o.t):null)}}
};
const brut=t=>document.createTextNode(String(t));
{const d=Croquis.prototype.peindre;Croquis.prototype.peindre=function(c,W,H,ex){d.call(this,c,W,H,ex);if(!ex&&window.atelier?.P&&atelier.o==='Croquis')Q.placeTout(atelier)};const p=Page3D.prototype.placer;Page3D.prototype.placer=function(){p.call(this);if(window.atelier?.pg===this)Q.placeTout(atelier)}}
