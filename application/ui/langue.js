// Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
'use strict';
// ================= Langue de l'interface, et nom de l'agent choisi. Ce que l'utilisateur écrit n'est jamais traduit.
const Langue={
 agent:'Claude',D:null,M:[],W:new WeakMap,
 async prepare(){const R=await api('reglages'),en=R.langue==='en';document.documentElement.lang=en?'en':'fr';if(en&&!window.EN)await new Promise((ok,non)=>{const s=document.createElement('script');s.src='anglais.js';s.onload=ok;s.onerror=non;document.head.append(s)});this.D=en?window.EN:null;
  if(en){const q=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');this.M=Object.entries(EN).filter(([k])=>k.includes('{}')&&k.replace(/\{\}|[^a-zà-ÿ]/gi,'').length>3).map(([k,v])=>[RegExp('^'+k.split('{}').map(q).join('([^]{0,160}?)')+'$'),v])}
  this.nomme(R.modele);if(en)this.suit()},
 nomme(m){const n={claude:'Claude',codex:'Codex',gemini:'Gemini',ollama:'le modèle local'}[(m||'').split(':')[0]]||'Claude',v=this.D&&n==='le modèle local'?'the local model':n;if(v!==this.agent){this.agent=v;this.suit()}},
 t(s){if(!/[a-zà-ÿ]/i.test(s))return s;const D=this.D;let r=null;if(D){const k=s.trim();r=D[s]??(k&&k!==s&&D[k]!=null?s.replace(k,()=>D[k]):null);if(r==null&&s.length<400)for(const[m,v]of this.M){const x=m.exec(s);if(x){let i=1;r=v.replace(/\{\}/g,()=>{const g=x[i++];return D[g]??D[g.trim()]??g});break}}}
  if(this.agent!=='Claude'&&/Claude/.test(r??s)&&!/abonnement|compte|Codex|account|connexion|sign-in/.test(s))r=(r??s).replace(/Claude/g,this.agent);return r??s},
 evite:'.carte b,.barre>b,.barre .fil,.msg>p,.msg>div:not(.choix),.note p,.chem,.nomm,.mm b,.me span,.repq,textarea,script,style',
 noeud(n){if(n.nodeType===3){const v=n.data;if(this.W.get(n)===v)return;if(n.parentElement?.closest(this.evite))return;const r=this.t(v);this.W.set(n,r);if(r!==v)n.data=r}
  else if(n.nodeType===1){for(const a of['title','placeholder','aria-label','label']){const v=n.getAttribute(a);if(v){const r=this.t(v);if(r!==v)n.setAttribute(a,r)}}for(const c of n.childNodes)this.noeud(c)}},
 /** la conversation sortie de l'app a sa propre page */
 aussi(b){if(this.O){this.noeud(b);this.O.observe(b,this.quoi)}},
 suit(){if(this.O){this.noeud(document.body);return}this.noeud(document.body);this.O=new MutationObserver(L=>{for(const m of L){if(m.type==='childList')m.addedNodes.forEach(n=>this.noeud(n));else if(m.type==='characterData')this.noeud(m.target);else this.noeud(m.target)}});this.O.observe(document.body,this.quoi)},
 quoi:{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['title','placeholder','aria-label','label']}
};
