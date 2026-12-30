#!/usr/bin/env python3
# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Fabrique Atelier-VERSION.run, le fichier à envoyer. Les essais passent d'abord : un seul raté, et rien n'est fabriqué."""
import hashlib, io, os, re, subprocess, sys, tarfile
ICI = os.path.dirname(os.path.realpath(__file__)); APP = os.path.join(os.path.dirname(ICI), "application")
if "--sans-essais" not in sys.argv and subprocess.run([sys.executable, APP+"/essais.py"]).returncode: sys.exit("Des essais ont raté : je ne fabrique rien.")
v = re.search(r'VERSION = "([0-9.]+)"', open(APP+"/outils.py", encoding="utf-8").read())[1]; b = io.BytesIO()
def propre(i): i.uid = i.gid = 0; i.uname = i.gname = ""; i.mtime = 0; i.mode = 0o755 if i.isdir() or i.name.endswith(("fenetre.py", "atelier.py", ".sh")) else 0o644; return i
import gzip
with gzip.GzipFile(fileobj=b, mode="wb", mtime=0) as z, tarfile.open(fileobj=z, mode="w") as t:
    for r, D, F in os.walk(APP):
        D[:] = sorted(d for d in D if d != "__pycache__" and not d.startswith("."))
        for f in sorted(F):
            if f.endswith((".py", ".json", ".sh", ".md", ".txt", ".js", ".css", ".html", ".svg")): t.add(r+"/"+f, os.path.relpath(r+"/"+f, APP), filter=propre)
x = b.getvalue(); s = open(ICI+"/tete.sh", encoding="utf-8").read().replace("@VERSION@", v).replace("@SOMME@", hashlib.sha256(x).hexdigest()); n = 0
while True:
    y = s.replace("@DEBUT@", str(n)).encode()
    if len(y) == n: break
    n = len(y)
o = f"{ICI}/Atelier-{v}.run"; open(o, "wb").write(y+x); os.chmod(o, 0o755); print(o, round((len(y)+len(x))/1e3), "ko")
