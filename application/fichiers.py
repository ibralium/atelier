# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Projets de code : fichiers du dossier code/, sauvegardes, aperçu d'un site, commande de lancement."""
import functools, json, os, re, secrets, shutil, subprocess, threading, time, zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import noyau as N, outils
IGNORE = {".git", "node_modules", "__pycache__", ".venv", "venv", ".pio", "build", "dist", "target", ".cache"}
def base(p): d = p+"/code"; os.makedirs(d, exist_ok=True); return d
def sur(p, f):
    d = os.path.realpath(base(p)); q = os.path.realpath(os.path.join(d, str(f)))
    if not q.startswith(d+os.sep): raise N.Erreur("Ce fichier est en dehors du projet.")
    return q
def liste(p):
    d = base(p); R = []
    for r, D, F in os.walk(d):
        D[:] = sorted(x for x in D if x not in IGNORE and not os.path.islink(os.path.join(r, x)))
        for f in sorted(F):
            q = os.path.join(r, f)
            try: s = os.stat(q)
            except OSError: continue
            R.append(dict(f=os.path.relpath(q, d), o=s.st_size, h=s.st_mtime))
            if len(R) >= 2000: return R
    return R
def lire(p, f):
    q = sur(p, f)
    if not os.path.isfile(q): raise N.Erreur("Fichier absent.")
    if os.path.getsize(q) > 1_000_000: return dict(f=f, gros=True)
    b = open(q, "rb").read()
    try: return dict(f=f, x=b.decode("utf-8"), h=os.path.getmtime(q)) if b"\0" not in b else dict(f=f, gros=True)
    except UnicodeDecodeError: return dict(f=f, gros=True)
def ecrire(p, f, x, h=None):
    q = sur(p, f)
    if h and os.path.exists(q) and abs(os.path.getmtime(q)-h) > .01: raise N.Erreur("Ce fichier a changé entre-temps. Rouvre-le avant d'enregistrer.")
    os.makedirs(os.path.dirname(q), exist_ok=True); t = q+".atelier-tmp"
    with open(t, "w", encoding="utf-8") as o: o.write(x)
    if os.path.exists(q): shutil.copymode(q, t)
    os.replace(t, q); return dict(h=os.path.getmtime(q))
def nouveau(p, f):
    q = sur(p, f)
    if os.path.exists(q): raise N.Erreur("Ce fichier existe déjà.")
    return ecrire(p, f, "")
def jeter(p, f):
    sauver(p, "Avant suppression de "+f); os.remove(sur(p, f))
def signature(p): return [[x["f"], x["o"], round(x["h"], 2)] for x in liste(p)]
def historique(p):
    d = p+"/historique"; R = []
    for f in os.listdir(d) if os.path.isdir(d) else []:
        if f.endswith(".json"): R.append(N.lire_json(f"{d}/{f}"))
    return sorted(R, key=lambda x: -x["n"])
def sauver(p, texte):
    """garde une copie de tout le code, si quelque chose a changé"""
    L = liste(p); H = historique(p); s = signature(p)
    if not L or (H and H[0].get("s") == s): return None
    d = p+"/historique"; os.makedirs(d, exist_ok=True); n = (H[0]["n"] if H else 0)+1
    with zipfile.ZipFile(f"{d}/{n}.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for x in L:
            if x["o"] < 20_000_000: z.write(sur(p, x["f"]), x["f"])
    N.ecrire_json(f"{d}/{n}.json", dict(n=n, texte=texte[:120], h=time.time(), nb=len(L), s=s)); return n
def revenir(p, n):
    z = f"{p}/historique/{int(n)}.zip"
    if not os.path.exists(z): raise N.Erreur("Sauvegarde introuvable.")
    sauver(p, "Avant retour à la sauvegarde %d" % n)
    with zipfile.ZipFile(z) as a:
        noms = set(a.namelist())
        for x in liste(p):
            if x["f"] not in noms and x["o"] < 20_000_000: os.remove(sur(p, x["f"]))
        for f in noms: q = sur(p, f); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "wb").write(a.read(f))
    sauver(p, "Retour à la sauvegarde %d" % n)
def verifier(p):
    """contrôle de syntaxe, sans rien exécuter"""
    R = []
    for x in liste(p):
        f = x["f"]
        try:
            if f.endswith(".py"): compile(open(sur(p, f), encoding="utf-8").read(), f, "exec")
            elif f.endswith(".json"): json.load(open(sur(p, f), encoding="utf-8"))
        except (SyntaxError, ValueError) as e: R.append(f"{f} : {e}")
    return R
# ---------- aperçu d'un site : autre port que l'app, donc sans accès à elle
SITES = {}
def apercu(p):
    if p in SITES: return SITES[p]
    d = base(p); cle = secrets.token_urlsafe(12)
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k): super().__init__(*a, directory=d, **k)
        def log_message(self, *a): pass
        def end_headers(self): self.send_header("Cache-Control", "no-store"); super().end_headers()
        def do_GET(self):
            if self.headers.get("Host", "").split(":")[0] != "127.0.0.1": return self.send_error(403)
            u = self.path.split("?")[0]
            if u == "/.atelier-simulation.js": return self.donne(open(N.ICI+"/ui/simu_page.js", "rb").read(), "text/javascript; charset=utf-8")
            q = self.translate_path(self.path); q = q+"/index.html" if os.path.isdir(q) else q
            if self.headers.get("Sec-Fetch-Dest") == "iframe" and q.endswith((".html", ".htm")) and os.path.isfile(q):
                b = open(q, "rb").read(); s = b'<script src="/.atelier-simulation.js"></script>'; m = re.search(rb"<head[^>]*>", b, re.I) or re.search(rb"<!doctype[^>]*>", b, re.I); k = m.end() if m else 0
                return self.donne(b[:k]+s+b[k:], "text/html; charset=utf-8")
            super().do_GET()
        def donne(self, b, t): self.send_response(200); self.send_header("Content-Type", t); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def list_directory(self, q): self.send_error(404, "Pas de page index.html"); return None
        def translate_path(self, q):
            r = super().translate_path(q); return r if os.path.realpath(r).startswith(os.path.realpath(d)) else d+"/.absent"
    s = ThreadingHTTPServer(("127.0.0.1", 0), H); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start()
    SITES[p] = f"http://127.0.0.1:{s.server_address[1]}/"; return SITES[p]
def commandes(p): return N.lire_json(p+"/projet.json", {}).get("commandes", [])
def commande(p, nom, cmd):
    j = N.lire_json(p+"/projet.json"); L = [c for c in j.get("commandes", []) if c["nom"] != nom]
    if cmd.strip(): L.append(dict(nom=nom[:40], cmd=cmd.strip()[:500]))
    j["commandes"] = L[:6]; N.ecrire_json(p+"/projet.json", j)
def executer(p, cmd):
    """dans un terminal visible, seulement sur un clic de l'utilisateur ; la commande doit être celle affichée"""
    if cmd not in [c["cmd"] for c in commandes(p)]: raise N.Erreur("Cette commande a changé. Recharge la page.")
    outils.terminal(cmd+'\necho; read -rp "Terminé. Entrée pour fermer."', base(p))
