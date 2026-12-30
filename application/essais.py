#!/usr/bin/env python3
# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Essais automatiques d'Atelier, dans un dossier jetable : ni les projets, ni les réglages, ni un vrai agent ne sont touchés.
essais.py          tout (environ une minute) ;  essais.py --vite : sans FreeCAD, Blender ni l'interface"""
import base64, io, json, os, shutil, stat, subprocess, sys, tempfile, time, traceback, zipfile
ICI = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, ICI); sys.dont_write_bytecode = True
BAC = tempfile.mkdtemp(prefix=".atelier-essais-", dir=os.path.expanduser("~"))  # pas dans /tmp : les flatpaks ne le voient pas
os.environ.update(ATELIER_PROJETS=BAC+"/projets", ATELIER_REGLAGES=BAC+"/reglages.json", ATELIER_PARTAGE=BAC+"/partage", ATELIER_CLE="essai", PYTHONDONTWRITEBYTECODE="1"); os.makedirs(BAC+"/projets")
import noyau as N, outils, sauvegardes, partage, questions, video, agents, miseajour, agent, serveur
T = []; vite = "--vite" in sys.argv
def essai(f): T.append(f); return f
def refuse(f, *a):
    try: f(*a)
    except N.Erreur as e: return str(e)
    raise AssertionError("aurait dû être refusé")
def projet(nom, cats): i = N.creer(nom, "Essais", cats); return i if os.path.isabs(str(i)) else N.chemin(i)
def outil(*a): return subprocess.run([sys.executable, ICI+"/atelier.py", *a], capture_output=True, text=True, cwd=BAC)
def media(p, nom, *a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a, f"{p}/medias/{nom}"], check=True, stdin=subprocess.DEVNULL)
@essai
def questions_et_commentaires():
    p = projet("Questions", ["3d", "video"]); r = outil("question", "Essais/Questions", "Quelle taille ?", "Petite", "Grande", "--ou", "3d:1,2,3"); assert not r.returncode, r.stdout+r.stderr
    outil("commenter", "Essais/Questions", "Trop fin ici", "--ou", "montage:2"); F = N.suivi(p)["fil"]; assert F[0]["quest"] and F[0]["ou"]["p"] == [1, 2, 3] and F[1]["com"] and F[1]["ou"]["t"] == 2
    questions.repondre(p, 0, "Grande"); assert N.suivi(p)["fil"][0]["rep"] == "Grande" and "Grande" in N.lire(p); assert outil("question", "Essais/Questions", "Où ?", "--ou", "nullepart:1").returncode
@essai
def sauvegardes_et_reparation():
    p = projet("Sauvegardes", ["3d"]); f = p+"/croquis.json"; N.ecrire_json(f, dict(pages=[])); bon = open(f).read(); n = sauvegardes.sauver(p, "un"); assert n and sauvegardes.sauver(p, "deux") is None
    open(f, "w").write("{cassé"); assert "croquis.json" in sauvegardes.reparer(p) and json.loads(open(f).read()) == json.loads(bon)
    open(p+"/neuf.txt", "w").write("x"); sauvegardes.revenir(p, sauvegardes.liste(p)[-1]["n"]); assert not os.path.exists(p+"/neuf.txt")
@essai
def partage_et_pieges():
    p = projet("Partage", ["firmware"]); os.makedirs(p+"/code", exist_ok=True); open(p+"/code/a.ino", "w").write('const char* pass = "tres-secret-123";\n// '+os.path.expanduser("~")+"/x"); a = partage.examiner(p, {})["alertes"]; assert any("a.ino" in x["f"] for x in a)
    f = partage.exporter(p, {})["f"]; assert os.path.expanduser("~").encode() not in b"".join(zipfile.ZipFile(f).read(n) for n in zipfile.ZipFile(f).namelist())
    q = N.chemin(partage.importer(f)["id"]); assert N.recu(q); refuse(N.confiance, q); refuse(agent.demander, q, "salut") if hasattr(agent, "demander") else None; partage.croire(q); N.confiance(q)
    def piege(plus):
        g = BAC+"/piege.atelier"; o = zipfile.ZipFile(g, "w", zipfile.ZIP_DEFLATED); z = zipfile.ZipFile(f); [o.writestr(n, z.read(n)) for n in z.namelist()]; plus(o); o.close(); refuse(partage.importer, g)
    piege(lambda o: o.writestr("projet/../../evade", "x")); piege(lambda o: o.writestr("/tmp/evade", "x")); piege(lambda o: o.writestr("projet/bombe", b"\0"*400000000))
    def lien(o): i = zipfile.ZipInfo("projet/lien"); i.create_system = 3; i.external_attr = (stat.S_IFLNK | 0o777) << 16; o.writestr(i, "/etc/passwd")
    piege(lien)
@essai
def montage_video():
    if not outils.present("kdenlive"): return "Kdenlive absent"
    p = projet("Montage", ["video"]); video.dos(p); media(p, "a b.mp4", "-f", "lavfi", "-i", "testsrc=s=320x180:d=3:r=25", "-f", "lavfi", "-i", "sine=d=3", "-c:v", "mpeg4", "-c:a", "aac"); media(p, "été.png", "-f", "lavfi", "-i", "color=red:s=200x200", "-frames:v", "1"); time.sleep(.6)
    x = video.scruter(p); m = {y["nom"]: y["id"] for y in x["medias"]}; t = time.time()
    while not all(video.pret(p, y) for y in x["medias"]): assert time.time()-t < 60, "aperçus trop longs"; time.sleep(.2)
    video.recevoir(p, dict(format=[1280, 720], ips=30, pistes=[dict(nom="Images", type="video", elements=[dict(m=m["a b"], debut=0, duree=2), dict(m=m["été"], debut=2, duree=1, tr=dict(type="fondu", duree=.4), effets=["nb"])]), dict(nom="T", type="video", elements=[dict(titre="Bonjour", debut=0, duree=1)])]))
    refuse(video.recevoir, p, dict(pistes=[dict(type="video", elements=[dict(m="mXX", debut=0, duree=1)])])); video.rendre(p, "rapide"); t = time.time()
    while video.REND["etat"] == "encours": assert time.time()-t < 120, "rendu bloqué"; time.sleep(.2)
    assert video.REND["etat"] == "ok", video.REND["x"]; s = video.sonde(p+"/montage/montage-rapide.mp4"); assert s["image"] and abs(s["duree"]-3) < .2, s
    f = p+"/montage/montage.kdenlive"; y = open(f, encoding="utf-8").read().replace("Bonjour", "Bonsoir"); open(f, "w", encoding="utf-8").write(y); assert refuse(video.kdenlive, p).startswith("RETOUCHE")
@essai
def autres_agents():
    m = {}; L = [z for j in [dict(type="thread.started", thread_id="s1"), dict(type="item.completed", item=dict(type="agent_message", text="Salut")), dict(type="turn.completed", usage=dict(input_tokens=10, output_tokens=2))] for z in agents.traduire("codex", j, m)]; assert L[-1]["result"] == "Salut" and L[-1]["session_id"] == "s1"
    m = {}; L = [z for j in [dict(type="init", session_id="g"), dict(type="message", role="assistant", content="A"), dict(type="message", role="assistant", content="B"), dict(type="result", status="success", stats={})] for z in agents.traduire("gemini", j, m)]; assert L[-1]["result"] == "AB"
    assert "Codex" in agents.adapter("codex", agent.COMMUN) and "Tu es Claude" not in agents.adapter("ollama", agent.COMMUN)
@essai
def mise_a_jour():
    f = BAC+"/x.run"; open(f, "wb").write(b"#!/bin/sh\n# Autre\n"); refuse(miseajour.verifier, f); refuse(miseajour.appliquer, f); r = miseajour.rapport("souci avec "+os.path.expanduser("~")+"/a toto@exemple.fr", False)["x"]; assert os.path.expanduser("~") not in r and "toto@" not in r
@essai
def enfermement():
    if vite or not outils.present("freecad"): return "passé"
    p = projet("Enferme", ["3d"]); os.makedirs(p+"/travail", exist_ok=True)
    open(p+"/travail/ok.py", "w").write('piece("Cube", Part.makeBox(10,20,30))'); r = outil("construire", "Essais/Enferme", "travail/ok.py", "essai"); assert not r.returncode, r.stdout+r.stderr
    open(p+"/travail/non.py", "w").write('import os, socket\nR=[os.path.exists(%r)]\ntry: socket.create_connection(("127.0.0.1", %d), 2); R.append(True)\nexcept OSError: R.append(False)\nraise Exception("VU"+repr(R))' % (os.path.expanduser("~/.config"), PORT)); r = outil("construire", "Essais/Enferme", "travail/non.py", "essai"); assert "VU[False, False]" in r.stdout+r.stderr, r.stdout+r.stderr
JS = r"""const dort=t=>new Promise(r=>setTimeout(r,t)),o=[];addEventListener('error',e=>o.push('ERREUR '+e.message+' '+(e.filename||'').split('/').pop()+':'+e.lineno));addEventListener('unhandledrejection',e=>o.push('REJET '+(e.reason?.stack||e.reason)));
for(let i=0;i<60&&!window.atelier;i++)await dort(100);await dort(600);const P=await api('projets');for(const p of P.projets||P){await atelier.ouvrir(p.id);for(const t of onglets(atelier.P.cats)){atelier.onglet(t);await dort(350);if(!document.querySelector('.corps,.cen'))o.push('page vide '+t)}}
for(const p of['general','agent','logiciels','place','fond','apropos']){atelier.reglages(p);await dort(250);document.querySelectorAll('.voile').forEach(v=>v.remove())}atelier.partager();await dort(100);document.querySelectorAll('.voile').forEach(v=>v.remove());atelier.aide();await dort(100);window.__r='FIN '+o.join(' | ')"""
@essai
def interface():
    if vite: return "passé"
    projet("Tout", list(N.CATS)); s = r"""
import os,sys,threading
os.environ["QT_QPA_PLATFORM"]="offscreen"; os.environ["QTWEBENGINE_CHROMIUM_FLAGS"]="--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist"
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import QTimer,QUrl
a=QApplication(sys.argv[:1]); v=QWebEngineView(); v.resize(1400,900); v.show()
def voir(): v.page().runJavaScript("window.__r||''",0,lambda r:(print(r,flush=True),os._exit(0)) if r else QTimer.singleShot(200,voir))
v.loadFinished.connect(lambda ok:(v.page().runJavaScript("(async()=>{try{"+sys.argv[2]+"}catch(e){window.__r='ERREUR '+(e.stack||e)}})();0"),voir())); v.load(QUrl(sys.argv[1])); QTimer.singleShot(100000,lambda:os._exit(3)); a.exec()"""
    r = subprocess.run([sys.executable, "-c", s, f"http://127.0.0.1:{PORT}/?cle=essai", JS], capture_output=True, text=True, timeout=130); assert r.stdout.strip() == "FIN", r.stdout[-1500:]+r.stderr[-300:]
if __name__ == "__main__":
    PORT = serveur.demarrer(); mal = 0
    try:
        for f in T:
            t = time.time()
            try: r = f(); print(f"  ok    {f.__name__.replace('_', ' ')} ({time.time()-t:.1f} s){' : '+r if r else ''}", flush=True)
            except Exception as e: mal += 1; print(f"  RATÉ  {f.__name__.replace('_', ' ')} : {e or ''}\n"+traceback.format_exc(limit=-2), flush=True)
    finally: shutil.rmtree(BAC, ignore_errors=True)
    print(f"{len(T)-mal} essais sur {len(T)} réussis."); sys.stdout.flush(); os._exit(bool(mal))
