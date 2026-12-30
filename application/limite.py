#!/usr/bin/env python3
# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Lance un calcul lourd sans jamais pouvoir saturer le PC.
Usage : limite.py [--go N] commande...     ou, en Python : limite.lancer([...], cwd=..., env=...)
- plafond : N Go (5 par défaut) de mémoire réellement occupée, et jamais plus que la mémoire libre moins RESERVE ;
- barrière : l'espace réservé, occupé ou non, est borné à N + MARGE (FreeCAD en réserve bien plus qu'il n'en remplit
  et plante au hasard si on la serre trop ; l'encodeur NVIDIA réserve des dizaines de Go sans les remplir : --marge) ;
- surveillance : le calcul est arrêté si la mémoire libre du PC passe sous RESERVE ;
- en dernier recours, Linux arrête ce calcul avant tout autre programme.
Le plafond est hérité par tous les programmes lancés, même à travers flatpak (contrairement à systemd-run)."""
import os, resource, signal, subprocess, sys, threading, time
RESERVE = 3.0; MARGE = 3.0
def libre():
    for l in open("/proc/meminfo"):
        if l.startswith("MemAvailable"): return int(l.split()[1])/2**20
def descendants(pid):
    P = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try: P.setdefault(int(open("/proc/%s/stat" % d).read().rsplit(")", 1)[1].split()[1]), []).append(int(d))
            except OSError: pass
    r, f = [], [pid]
    while f: x = f.pop(); r.append(x); f += P.get(x, [])
    return r
def occupe(L):
    """mémoire vraiment occupée par ces programmes, en Go"""
    n = 0
    for x in L:
        try: n += next((int(l.split()[1]) for l in open("/proc/%d/status" % x) if l.startswith("RssAnon")), 0)
        except OSError: pass
    return n/2**20
def lancer(cmd, go=5.0, veille=None, marge=MARGE, **k):
    """renvoie (code, sortie) ; code -99 si arrêté pour protéger la mémoire"""
    go = min(go, libre()-RESERVE)
    if go < .5: return -99, "Pas lancé : seulement %.1f Go de mémoire libre, il en faut %.1f de réserve." % (libre(), RESERVE)
    def avant():
        n = int((go+marge)*2**30); d = resource.getrlimit(resource.RLIMIT_AS)[1]; n = n if d < 0 else min(n, d); resource.setrlimit(resource.RLIMIT_AS, (n, n)); open("/proc/self/oom_score_adj", "w").write("1000")
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, preexec_fn=avant, start_new_session=True, **k); stop = []
    def tue(L):
        for x in reversed(L):
            try: os.kill(x, signal.SIGKILL)
            except OSError: pass
    def garde():
        while p.poll() is None:
            L = descendants(p.pid); r, l = occupe(L), libre()
            if l < RESERVE*.6: stop.append("il ne restait que %.1f Go de mémoire libre." % l); return tue(L)
            if r > go: stop.append("le calcul dépassait %.1f Go de mémoire." % go); return tue(L)
            if veille and veille(): return tue(L)  # l'appelant demande l'arrêt
            time.sleep(.1)
    threading.Thread(target=garde, daemon=True).start(); s = p.communicate()[0].decode(errors="replace")
    if stop: return -99, s+"\nARRÊTÉ : "+stop[0]
    return p.returncode, s
if __name__ == "__main__":
    a = sys.argv[1:]; g = 5.0; m = MARGE
    if a[:1] == ["--go"]: g = float(a[1]); a = a[2:]
    if a[:1] == ["--marge"]: m = float(a[1]); a = a[2:]
    if not a: sys.exit(__doc__)
    c, s = lancer(a, g, marge=m); print(s, end=""); sys.exit(c if c >= 0 else 99)
