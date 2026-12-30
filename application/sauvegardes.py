# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Sauvegardes automatiques des projets entiers. Chaque contenu n'est gardé qu'une fois : une sauvegarde de plus ne prend que la place de ce qui a changé."""
import hashlib, json, os, re, shutil, threading, time
import noyau as N
VER = threading.Lock(); SAUTE = re.compile(r"^(\.verrou-.*|.*\.tmp|\.occupe\.json|\.partage)$"); LOURD = re.compile(r"^(film/(images|apercu)(\.neuf)?/|medias/\.apercus/|montage/\.|travail/avant/)")
def _d(): return N.RACINE+"/.sauvegardes"
def _cle(p):
    j = N.lire_json(p+"/projet.json") or {}
    if not j.get("uid"): j["uid"] = hashlib.md5(os.urandom(16)).hexdigest()[:16]; N.ecrire_json(p+"/projet.json", j)
    return re.sub(r"[^0-9a-f]", "", str(j["uid"]))[:16] or "0"
def fichiers(p):
    for r, D, F in os.walk(p):
        D[:] = [d for d in D if d not in ("__pycache__", ".encours", ".apercus", ".demandes", "node_modules", ".git", ".venv", "venv") and not os.path.islink(r+"/"+d)]
        for f in F:
            q = r+"/"+f; k = os.path.relpath(q, p)
            if not SAUTE.match(f) and not LOURD.match(k) and not os.path.islink(q): yield k, q
def liste(p):
    d = f"{_d()}/{_cle(p)}"
    R = [N.lire_json(f"{d}/{f}") for f in os.listdir(d) if f.endswith(".json")] if os.path.isdir(d) else []
    return sorted((r for r in R if r), key=lambda x: -x["h"])
def _copie(a, b):
    """copie instantanée quand le disque le permet (btrfs, xfs), normale sinon"""
    try:
        import fcntl
        with open(a, "rb") as x, open(b, "wb") as y: fcntl.ioctl(y.fileno(), 0x40049409, x.fileno())
    except OSError: shutil.copyfile(a, b)
def sauver(p, texte="Automatique", ecart=0):
    """ecart : pas de nouvelle sauvegarde si la dernière a moins de tant de secondes"""
    with VER:
        L = liste(p); av = L[0] if L else None
        if av and ecart and time.time()-av["h"] < ecart: return None
        F = {}; vus = {k: v for k, v in (av or {}).get("f", {}).items()}; O = _d()+"/contenus"; os.makedirs(O, exist_ok=True)
        for k, q in fichiers(p):
            try: s = os.stat(q)
            except OSError: continue
            if k in vus and vus[k][1:] == [s.st_size, s.st_mtime_ns] and os.path.exists(f"{O}/{vus[k][0][:2]}/{vus[k][0]}"): F[k] = vus[k]; continue
            try:
                with open(q, "rb") as h_: x = hashlib.file_digest(h_, "blake2b").hexdigest()[:40]
                b = f"{O}/{x[:2]}/{x}"
                if not os.path.exists(b): os.makedirs(os.path.dirname(b), exist_ok=True); _copie(q, b+".tmp"); os.replace(b+".tmp", b)
            except OSError: continue
            F[k] = [x, s.st_size, s.st_mtime_ns]
        if av and {k: v[0] for k, v in F.items()} == {k: v[0] for k, v in av["f"].items()}: return None
        n = int(time.time()*1000); d = f"{_d()}/{_cle(p)}"; os.makedirs(d, exist_ok=True); N.ecrire_json(f"{d}/{n}.json", dict(n=n, h=time.time(), x=texte[:120], nom=os.path.basename(p), chemin=p, f=F)); _trier(p); return n
def _trier(p):
    """garde les 20 dernières, puis une par jour pendant un mois, puis une par semaine"""
    vus = set()
    for i, r in enumerate(liste(p)):
        a = (time.time()-r["h"])/86400; t = time.localtime(r["h"]); c = ("j", t.tm_year, t.tm_yday) if a < 31 else ("s", t.tm_year, t.tm_yday//7)
        if i >= 20 and c in vus: os.remove(f"{_d()}/{_cle(p)}/{r['n']}.json")
        vus.add(c)
def revenir(p, n):
    r = N.lire_json(f"{_d()}/{_cle(p)}/{int(n)}.json")
    if not r: raise N.Erreur("Sauvegarde introuvable.")
    O = _d()+"/contenus"; manque = [k for k, v in r["f"].items() if not os.path.exists(f"{O}/{v[0][:2]}/{v[0]}")]
    if manque: raise N.Erreur("Cette sauvegarde est incomplète : il manque "+", ".join(manque[:3])+". Rien n'a été changé.")
    sauver(p, "Avant le retour en arrière"); cle = _cle(p); ici = dict(fichiers(p)); s = []
    for k, v in r["f"].items():
        q = os.path.realpath(p+"/"+k)
        if not q.startswith(p+os.sep): continue
        os.makedirs(os.path.dirname(q), exist_ok=True); _copie(f"{O}/{v[0][:2]}/{v[0]}", q+".tmp"); os.replace(q+".tmp", q); os.utime(q, ns=(v[2], v[2])); s.append(k)
    for k in set(ici)-set(s): os.remove(ici[k])
    j = N.lire_json(p+"/projet.json"); j["uid"] = cle; N.ecrire_json(p+"/projet.json", j)
def reparer(p):
    """un fichier illisible (coupure de courant) est remplacé par sa dernière bonne sauvegarde ; l'abîmé est gardé à côté"""
    R = []
    for f in [x for x in os.listdir(p) if x.endswith(".json")]:
        try:
            with open(f"{p}/{f}", encoding="utf-8") as h: json.load(h); continue
        except (ValueError, OSError): pass
        os.replace(f"{p}/{f}", f"{p}/{f}.abime")
        for d in [f"{_d()}/{x}" for x in os.listdir(_d()) if x != "contenus"] if os.path.isdir(_d()) else []:
            L = sorted((x for x in os.listdir(d) if x.endswith(".json")), reverse=True); r = N.lire_json(f"{d}/{L[0]}") if L else None
            if not r or r.get("chemin") and r["chemin"] != p: continue
            if f == "projet.json" and not r.get("nom") == os.path.basename(p): continue
            if f != "projet.json" and os.path.basename(d) != _cle(p): continue
            b = next((v for x in L for v in [(N.lire_json(f"{d}/{x}") or {}).get("f", {}).get(f)] if v), None)
            if b and os.path.exists(f"{_d()}/contenus/{b[0][:2]}/{b[0]}"): _copie(f"{_d()}/contenus/{b[0][:2]}/{b[0]}", f"{p}/{f}"); break
        if not os.path.exists(f"{p}/{f}") and f == "projet.json": N.ecrire_json(p+"/projet.json", dict(cree=time.time(), cats=deviner(p)))
        R.append(f)
    return R
def deviner(p):
    c = [k for k, f in (("3d", "piece.FCStd"), ("film", "film"), ("elec", "electronique"), ("decoupe", "decoupe.json"), ("affiche", "affiche.json"), ("meuble", "meuble.json"), ("video", "video.json"), ("autre", "code")) if os.path.exists(p+"/"+f)]; return c or ["autre"]
# ---------- place utilisée et ménage
def poids(d):
    n = 0
    for r, _, F in os.walk(d):
        for f in F:
            try: n += os.lstat(r+"/"+f).st_size
            except OSError: pass
    return n
MENAGE = (("Images calculées des films", ("film/images", "film/apercu"), "Les vidéos sont gardées. L'app ne pourra plus montrer le film image par image avant un nouveau rendu."), ("Brouillons de Claude", ("travail/avant",), "Anciens fichiers de travail, déjà utilisés."), ("Aperçus du montage", ("medias/.apercus",), "Refaits à la prochaine ouverture."))
def place():
    T = [dict(k=i, nom=n, x=x, o=sum(poids(f"{N.RACINE}/{y['id']}/{d}") for y in N.lister() for d in D)) for i, (n, D, x) in enumerate(MENAGE)]
    return dict(projets=sum(poids(f"{N.RACINE}/{d}") for d in N.dossiers()), sauvegardes=poids(_d()), corbeille=poids(N.RACINE+"/.corbeille"), libre=shutil.disk_usage(N.RACINE).free, menage=T)
def menage(k):
    for y in N.lister():
        for d in MENAGE[int(k)][1]:
            q = f"{N.RACINE}/{y['id']}/{d}"
            if os.path.isdir(q) and not os.path.islink(q): shutil.rmtree(q)
    nettoyer_contenus(); return place()
def nettoyer_contenus():
    """retire les contenus qu'aucune sauvegarde n'utilise plus"""
    with VER:
        if not os.path.isdir(_d()+"/contenus"): return
        g = {v[0] for d in os.listdir(_d()) if d != "contenus" for f in os.listdir(f"{_d()}/{d}") if f.endswith(".json") for v in (N.lire_json(f"{_d()}/{d}/{f}") or {}).get("f", {}).values()}
        for r, _, F in os.walk(_d()+"/contenus"):
            for f in F: f in g or os.remove(r+"/"+f)
