# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Version de l'app, mises à jour par fichier, retour en arrière, et rapport de problème (jamais envoyé tout seul)."""
import hashlib, os, platform, re, shutil, subprocess, sys, tempfile, time
import noyau as N, outils
ANCIENNE = N.ICI+".ancienne"
def installee():
    """vrai pour une app installée par le fichier .run, faux pour le dossier de travail"""
    return os.path.exists(N.ICI+"/.installe")
def licence():
    try: return open(N.ICI+"/LICENCE.txt", encoding="utf-8").read()
    except OSError: return ""
def apropos(): v = ANCIENNE+"/outils.py"; m = re.search(r'VERSION = "([^"]+)"', open(v, encoding="utf-8").read()) if os.path.exists(v) else None; return dict(depot=outils.DEPOT, version=outils.VERSION, installee=installee(), ancienne=m[1] if m else "5.1" if os.path.exists(ANCIENNE+"/fenetre.py") else None, licence=licence(), dossier=N.RACINE)
def verifier(f):
    """le fichier doit être complet et intact ; cela ne prouve pas qui l'a fabriqué"""
    with open(f, "rb") as h: t = h.read(6000)
    m = re.search(rb"^SOMME=([0-9a-f]{64})$", t, re.M); d = re.search(rb"^DEBUT=(\d+)$", t, re.M); v = re.search(rb"^VERSION=([0-9.]+)$", t, re.M)
    if not (t.startswith(b"#!/bin/sh\n# Atelier\n") and m and d and v): raise N.Erreur("Ce fichier n'est pas une mise à jour d'Atelier.")
    with open(f, "rb") as h: h.seek(int(d[1])); x = hashlib.file_digest(h, "sha256").hexdigest()
    if x != m[1].decode(): raise N.Erreur("Ce fichier est abîmé ou incomplet. Redemande-le.")
    return v[1].decode()
def appliquer(f):
    v = verifier(f)
    if not installee(): raise N.Erreur("Cette copie d'Atelier n'a pas été posée par l'installateur. Ouvre le fichier de mise à jour directement.")
    r = subprocess.run(["sh", f, "--sans-question", "--vers", N.ICI], capture_output=True, text=True, timeout=600)
    if r.returncode: raise N.Erreur("La mise à jour n'a pas abouti : "+(r.stdout+r.stderr)[-300:])
    return dict(version=v)
def revenir():
    if not os.path.isdir(ANCIENNE): raise N.Erreur("Il n'y a pas de version précédente.")
    t = N.ICI+".echange"; os.rename(N.ICI, t); os.rename(ANCIENNE, N.ICI); os.rename(t, ANCIENNE); return {}
JOURNAL = os.path.expanduser("~/.local/share/atelier/journal.txt")
def rapport(x, ecrire):
    """montré en entier avant d'être écrit ; sans nom, ni chemin, ni contenu de projet"""
    L = [f"Atelier {outils.VERSION}", "Système : "+platform.platform(), "Bureau : "+os.environ.get("XDG_CURRENT_DESKTOP", "?"), "Logiciels : "+", ".join(f"{y['nom']} {'oui' if y['ok'] else 'non'}" for y in outils.logiciels()), "", "Ce qui s'est passé :", x or "(rien d'écrit)", "", "Dernières erreurs :"]
    try: L += open(JOURNAL, encoding="utf-8", errors="replace").read().splitlines()[-60:]
    except OSError: L.append("(aucune)")
    t = "\n".join(L); noms = {y["nom"] for y in N.lister()} | set(N.dossiers())
    for a in sorted({N.RACINE, os.path.expanduser("~")}, key=len, reverse=True): t = t.replace(a, "[dossier]")
    for n in sorted(noms, key=len, reverse=True):
        if len(n) > 3: t = t.replace(n, "[projet]")
    for n in (os.environ.get("USER"), platform.node()):
        if n and len(n) > 2: t = re.sub(re.escape(n), "[nom]", t, flags=re.I)
    t = re.sub(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", "[adresse]", t)
    if not ecrire: return dict(x=t)
    import partage; f = partage._libre("Problème Atelier", ".txt"); open(f, "w", encoding="utf-8").write(t); outils.ouvrir(os.path.dirname(f)); return dict(f=f, x=t)
def desinstaller():
    if not installee(): raise N.Erreur("Cette copie n'a pas été posée par l'installateur.")
    import shlex; outils.terminal(f"sh {shlex.quote(N.ICI+'/desinstaller.sh')}; echo; read -rp 'Entrée pour fermer.'")
if __name__ == "__main__" and sys.argv[1:] == ["desinstaller"]: desinstaller()
