# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Projets d'Atelier : fichiers, échanges, et résumé court pour Claude. Tout est en mm, Y vers le haut."""
import contextlib, fcntl, json, math, os, re, shutil, time
ICI = os.path.dirname(os.path.realpath(__file__))
class Erreur(Exception): pass
REGLAGES = os.path.expanduser(os.environ.get("ATELIER_REGLAGES") or "~/.config/atelier.json")
def reglages():
    try: return lire_json(REGLAGES, {})
    except ValueError: return {}
CATS = {"3d": "Pièces 3D", "impression": "Impression 3D", "app": "Application", "site": "Site web", "firmware": "Firmware", "elec": "Électronique", "decoupe": "Découpe", "affiche": "Logo et affiche", "meuble": "Meuble", "film": "Scène et film 3D", "video": "Montage vidéo", "autre": "Autre"}
ANCIENS = {"piece": ["3d", "impression"], "objet": ["3d", "impression", "firmware"]}  # projets d'avant les catégories
def trier(c): return [k for k in CATS if k in c]
def cats(p): j = lire_json(p+"/projet.json", {}); return j["cats"] if "cats" in j else ANCIENS.get(j.get("type", "piece"), [j.get("type")])
def a_code(p): return bool({"app", "site", "firmware", "autre"} & set(cats(p)))
def changer_cats(p, c):
    c = trier(c)
    if not c: raise Erreur("Choisis au moins une catégorie.")
    j = lire_json(p+"/projet.json"); j["cats"] = c; ecrire_json(p+"/projet.json", j)
def lire_json(f, defaut=None):
    try:
        with open(f, encoding="utf-8") as h: return json.load(h)
    except FileNotFoundError: return defaut
def ecrire_json(f, d):
    t = f"{f}.{os.getpid()}.{time.monotonic_ns()}.tmp"
    with open(t, "w", encoding="utf-8") as h: json.dump(d, h, ensure_ascii=False, separators=(",", ":"))
    os.replace(t, f)
def _racine():
    """le dossier choisi dans les réglages, sinon celui d'origine s'il existe, sinon Documents/Atelier"""
    v = os.path.expanduser("~/Documents/Projet/Atelier/projets"); return os.path.realpath(os.environ.get("ATELIER_PROJETS") or os.path.expanduser(reglages().get("projets") or (v if os.path.isdir(v) else "~/Documents/Atelier")))
RACINE = _racine()
@contextlib.contextmanager
def verrou(p, n="echanges"):
    """plusieurs Claude et l'app peuvent écrire en même temps : chacun son tour"""
    with open(f"{p}/.verrou-{n}", "w") as h: fcntl.flock(h, fcntl.LOCK_EX); yield
def propre(nom):
    n = re.sub(r"[/\\\x00-\x1f]", " ", str(nom)).strip().strip(".")[:80].strip()
    if not n: raise Erreur("Il faut un nom.")
    return n
def chemin(i):
    p = os.path.realpath(os.path.join(RACINE, i))
    if not p.startswith(RACINE+os.sep) or not os.path.exists(p+"/projet.json"): raise Erreur("Projet introuvable : %s" % i)
    return p
def projet_de(f):
    """le dossier du projet auquel appartient ce fichier"""
    d = os.path.realpath(os.path.dirname(f))
    while d.startswith(RACINE+os.sep):
        if os.path.exists(d+"/projet.json"): return d
        d = os.path.dirname(d)
    raise Erreur("Ce fichier n'appartient à aucun projet.")
def recu(p): return bool((lire_json(p+"/projet.json") or {}).get("recu"))
def confiance(p):
    if recu(p): raise Erreur("Ce projet vient de quelqu'un d'autre. Clique d'abord sur « Je fais confiance » en haut de la fenêtre.")
def lister():
    r = []
    if not os.path.isdir(RACINE): return r
    for d in sorted(os.listdir(RACINE)):
        if d.startswith(".") or not os.path.isdir(f"{RACINE}/{d}"): continue
        for n in sorted(os.listdir(f"{RACINE}/{d}")):
            p = f"{RACINE}/{d}/{n}"
            try: j = lire_json(p+"/projet.json")
            except ValueError: j = dict(cats=["autre"], abime=True)
            if j is None: continue
            try: s = lire_json(p+"/suivi.json", {})
            except ValueError: s = {}
            q = [m for m in s.get("fil", []) if (m.get("choix") or m.get("quest")) and "rep" not in m]
            en = next((k for k, e in enumerate(s.get("etapes", [])) if e["etat"] == "encours"), None)
            r.append(dict(id=f"{d}/{n}", nom=n, cats=j["cats"] if "cats" in j else ANCIENS.get(j.get("type", "piece"), [j.get("type")]), dossier=d, favori=j.get("favori", False), maj=max(os.path.getmtime(p+"/"+f) for f in os.listdir(p) if f.endswith(".json")),
                question=len(q), recu=bool(j.get("recu")), encours=None if en is None else [en+1, len(s["etapes"])], versions=len(versions(p)), vignette="vignette.png" if os.path.exists(p+"/vignette.png") else None))
    return sorted(r, key=lambda x: -x["maj"])
def trouver(nom):
    """id exact, ou nom de projet s'il est unique"""
    t = lister(); c = [x["id"] for x in t if x["id"] == nom] or [x["id"] for x in t if x["nom"].lower() == nom.lower()] or [x["id"] for x in t if nom.lower() in x["nom"].lower()]
    if len(c) != 1: raise Erreur(("Plusieurs projets : " if c else "Projet introuvable. Projets : ")+", ".join(c or [x["id"] for x in t]))
    return c[0]
def dossiers(): return sorted((d for d in os.listdir(RACINE) if not d.startswith(".") and os.path.isdir(f"{RACINE}/{d}")), key=str.lower) if os.path.isdir(RACINE) else []
def dossier(d):
    d = propre(d); p = f"{RACINE}/{d}"
    if d not in dossiers(): raise Erreur("Dossier introuvable.")
    return p
def creer_dossier(nom):
    p = f"{RACINE}/{propre(nom)}"
    if os.path.exists(p): raise Erreur("Ce dossier existe déjà.")
    os.makedirs(p); return os.path.basename(p)
def renommer_dossier(d, nom):
    a = dossier(d); b = f"{RACINE}/{propre(nom)}"
    if a != b:
        if os.path.exists(b): raise Erreur("Un dossier porte déjà ce nom.")
        os.rename(a, b)
    return os.path.basename(b)
def jeter_dossier(d):
    """les projets vont un par un dans la corbeille, d'où on peut les reprendre"""
    p = dossier(d)
    for n in os.listdir(p):
        if os.path.exists(f"{p}/{n}/projet.json"): jeter(f"{d}/{n}")
    if os.listdir(p): c = f"{RACINE}/.corbeille"; os.makedirs(c, exist_ok=True); shutil.move(p, f"{c}/{os.path.basename(p)} {time.strftime('%Y-%m-%d %H-%M-%S')}")
    else: os.rmdir(p)
def corbeille():
    c = f"{RACINE}/.corbeille"; return sorted((dict(f=f, nom=re.sub(r" \d{4}-\d\d-\d\d \d\d-\d\d-\d\d(-\d+)?$", "", f), h=os.path.getctime(f"{c}/{f}"), d=lire_json(f"{c}/{f}/projet.json", {}).get("venait")) for f in os.listdir(c) if os.path.exists(f"{c}/{f}/projet.json")), key=lambda x: -x["h"]) if os.path.isdir(c) else []
def reprendre(f):
    x = next((x for x in corbeille() if x["f"] == f), None)
    if not x: raise Erreur("Projet introuvable dans la corbeille.")
    d = f"{RACINE}/{propre(x['d'] or 'Mes projets')}"; os.makedirs(d, exist_ok=True); q, k = f"{d}/{propre(x['nom'])}", 2
    while os.path.exists(q): q = f"{d}/{propre(x['nom'])} ({k})"; k += 1
    shutil.move(f"{RACINE}/.corbeille/{f}", q); return os.path.relpath(q, RACINE)
def creer(nom, dossier="Mes projets", cats=("3d", "impression")):
    c = trier(ANCIENS.get(cats, cats.split(",")) if isinstance(cats, str) else cats)
    if not c: raise Erreur("Choisis au moins une catégorie : "+", ".join(CATS))
    p = f"{RACINE}/{propre(dossier)}/{propre(nom)}"
    if os.path.exists(p): raise Erreur("Ce projet existe déjà.")
    os.makedirs(p+"/versions"); ecrire_json(p+"/projet.json", dict(cree=time.time(), cats=c)); a_code(p) and os.makedirs(p+"/code"); return os.path.relpath(p, RACINE)
def deplacer(i, nom=None, dossier=None):
    p = chemin(i); d, n = os.path.split(i); q = f"{RACINE}/{propre(dossier or d)}/{propre(nom or n)}"
    if q != p:
        if os.path.exists(q): raise Erreur("Un projet porte déjà ce nom.")
        os.makedirs(os.path.dirname(q), exist_ok=True); shutil.move(p, q)
    return os.path.relpath(q, RACINE)
def jeter(i):
    p = chemin(i); c = f"{RACINE}/.corbeille"; os.makedirs(c, exist_ok=True); ecrire_json(p+"/projet.json", {**lire_json(p+"/projet.json"), "venait": os.path.dirname(i)}); q = f"{c}/{os.path.basename(p)} {time.strftime('%Y-%m-%d %H-%M-%S')}"; b, k = q, 2
    while os.path.exists(q): q = f"{b}-{k}"; k += 1
    shutil.move(p, q)
def versions(p):
    try: return sorted(int(v) for v in os.listdir(p+"/versions") if v.isdigit() and os.path.exists(f"{p}/versions/{v}/meta.json"))
    except FileNotFoundError: return []

# ---------- échanges
def suivi(p): return lire_json(p+"/suivi.json", {"etapes": [], "fil": []})
def dire(p, qui, texte, **k):
    with verrou(p): s = suivi(p); s["fil"].append(dict(q=qui, x=texte, h=time.time(), **k)); ecrire_json(p+"/suivi.json", s)
JOB = os.environ.get("ATELIER_JOB", "")  # plusieurs Claude peuvent travailler dans le même projet : chacun ses étapes
def etapes(p, noms, j=None):
    j = JOB if j is None else j
    with verrou(p): s = suivi(p); s["etapes"] = [e for e in s["etapes"] if e.get("j", "") != j]+[dict(t=n[:120], etat="encours" if k == 0 else "", j=j) for k, n in enumerate(noms)]; ecrire_json(p+"/suivi.json", s)
def etape_suivante(p, fin=False, j=None):
    with verrou(p): _suivante(p, fin, JOB if j is None else j)
def _suivante(p, fin, j):
    s = suivi(p); e = [x for x in s["etapes"] if x.get("j", "") == j]; k = next((k for k, x in enumerate(e) if x["etat"] == "encours"), None)
    if k is not None: e[k]["etat"] = "ok"
    if fin:
        for x in e: x["etat"] = "ok"
    elif k is not None and k+1 < len(e): e[k+1]["etat"] = "encours"
    ecrire_json(p+"/suivi.json", s)

def taches(p): return lire_json(p+"/taches.json", {"liste": []})["liste"]
def tache(p, op, i=None, t=None):
    with verrou(p): return _tache(p, op, i, t)
def _tache(p, op, i, t):
    L = taches(p); x = next((x for x in L if x["id"] == i), None)
    if op == "ajoute":
        if str(t).strip(): L.append(dict(id=1+max([x["id"] for x in L], default=0), t=str(t).strip()[:200], h=time.time()))
    elif not x: raise Erreur("Tâche introuvable.")
    elif op == "coche": x["ok"] = not x.get("ok") if t is None else bool(t)
    elif op == "texte": x["t"] = str(t).strip()[:200] or x["t"]
    elif op == "jete": L.remove(x)
    ecrire_json(p+"/taches.json", {"liste": L}); return L
# ---------- résumé pour Claude
def n(v): return ("%.1f" % v).rstrip("0").rstrip(".").replace("-0", "0") if abs(v) < .05 else ("%.1f" % v).rstrip("0").rstrip(".")
def pt(p, o=(0, 0)): return n(p[0]-o[0])+","+n(p[1]-o[1])
def boite(f):
    t = f["t"]
    if t == "ell":
        a = math.radians(f.get("a", 0)); w = math.hypot(f["rx"]*math.cos(a), f["ry"]*math.sin(a)); h = math.hypot(f["rx"]*math.sin(a), f["ry"]*math.cos(a)); c = f["c"]
        return c[0]-w, c[1]-h, c[0]+w, c[1]+h
    if t == "arc":
        a0, a1 = f["a0"], f["a1"]
        while a1 < a0: a1 += 360
        q = [a0+(a1-a0)*k/24 for k in range(25)]; P = [(f["c"][0]+f["r"]*math.cos(math.radians(a)), f["c"][1]+f["r"]*math.sin(math.radians(a))) for a in q]
    elif "pts" in f: P = f["pts"]
    elif t in ("image", "vue", "ui"): P = [f["p"], (f["p"][0]+f["w"], f["p"][1]+f["h"])]
    else: P = [f.get("p") or f.get("a")]
    return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)
def reduire(P, eps):
    if len(P) < 3: return P
    a, b = P[0], P[-1]; L = math.dist(a, b); m, k = 0, 0
    for i in range(1, len(P)-1):
        d = abs((b[0]-a[0])*(a[1]-P[i][1])-(a[0]-P[i][0])*(b[1]-a[1]))/L if L > 1e-9 else math.dist(a, P[i])
        if d > m: m, k = d, i
    return reduire(P[:k+1], eps)[:-1]+reduire(P[k:], eps) if m > eps else [a, b]
EXTRA = []  # résumés ajoutés par les autres parties (électronique, meuble, simulation…)
LIENS = dict(coin="mêmes points", mil="au milieu", sur="sur la ligne", par="parallèles", perp="perpendiculaires", colin="alignés", egal="égaux", conc="même centre", tan="tangents", sym="symétriques")
COUL = {"#c8562b": "orange", "#1570d6": "bleu", "#1d8a4e": "vert", "#8a929c": "gris"}
def decrire(f, o):
    t = f["t"]; x = ""
    if t == "poly":
        P = f["pts"]; r = [v for v in f.get("r", []) if v]; b = boite(f)
        if f.get("ferme") and len(P) == 4 and all(any(abs(p[0]-u) < .01 for u in (b[0], b[2])) and any(abs(p[1]-v) < .01 for v in (b[1], b[3])) for p in P): x = f"rect {n(b[2]-b[0])}x{n(b[3]-b[1])} @{pt(b, o)}"
        else: x = ("contour " if f.get("ferme") else "ligne ")+" ".join(pt(p, o) for p in P)
        if r: x += " coins r="+(n(r[0]) if len(set(f["r"])) == 1 else "/".join(n(v or 0) for v in f["r"]))
    elif t == "ell": x = f"cercle d={n(2*f['rx'])} c={pt(f['c'], o)}" if abs(f["rx"]-f["ry"]) < .01 else f"ellipse {n(2*f['rx'])}x{n(2*f['ry'])} c={pt(f['c'], o)}"+(f" angle={n(f['a'])}" if f.get("a") else "")
    elif t == "arc": x = f"arc r={n(f['r'])} c={pt(f['c'], o)} {n(f['a0'])}→{n(f['a1'])}°"
    elif t == "courbe":
        b = boite(f); x = ("courbe fermée " if f.get("ferme") else "courbe ")+" ".join(pt(p, o) for p in reduire(f["pts"], max(.3, max(b[2]-b[0], b[3]-b[1])/60)))
    elif t == "fleche": x = f"flèche {pt(f['pts'][0], o)}→{pt(f['pts'][1], o)}"
    elif t == "pt": x = f"point {pt(f['p'], o)}"
    elif t == "texte": x = f"texte @{pt(f['p'], o)} « {f['s']} »"
    elif t == "note": x = f"NOTE @{pt(f['p'], o)} « {f['s']} »"
    elif t == "image": x = f"photo {f.get('src')} {n(f['w'])}x{n(f['h'])} @{pt(f['p'], o)}"
    elif t == "ui": x = f"élément {f['g']} {n(f['w'])}x{n(f['h'])} @{pt(f['p'], o)}"+(f" « {f['s']} »" if f.get("s") else "")
    elif t == "cote":
        if f.get("k") == "ang":
            q, a, b = f["pts"]; m = math.degrees(abs(math.atan2((a[0]-q[0])*(b[1]-q[1])-(a[1]-q[1])*(b[0]-q[0]), (a[0]-q[0])*(b[0]-q[0])+(a[1]-q[1])*(b[1]-q[1])))); return f"ANGLE {'IMPOSÉ '+f['s']+'° (dessin '+n(m)+'°)' if f.get('s') else n(m)+'°'} sommet {pt(q, o)}"
        a, b = f["pts"]; k = f.get("k", "lin"); m = math.dist(a, b) if k in ("lin", "ray") else abs(b[0]-a[0]) if k == "h" else abs(b[1]-a[1])
        if k == "dia": m = math.dist(a, b)
        x = f"COTE {'IMPOSÉE '+f['s']+' (dessin '+n(m)+')' if f.get('s') else n(m)} {pt(a, o)}–{pt(b, o)}"+({"h": " horizontale", "v": " verticale", "dia": " diamètre", "ray": " rayon"}.get(k, ""))+(f" = {f['x']}" if f.get("x") else "")
    if f.get("cs"): x += " (construction)"
    elif f.get("ti"): x += " pointillé"
    if f.get("rp"): x += " rempli"
    if COUL.get(f.get("co")) and t not in ("cote", "note"): x += " "+COUL[f["co"]]
    return x
def resume(p):
    """dictionnaire ordonné clé → ligne"""
    R = {}; c = lire_json(p+"/croquis.json", {"pages": []}); t = cats(p); R["cats"] = "# Catégories : "+", ".join(CATS[k] for k in t)
    M = c.get("mesures") or []
    if M: R["mesures"] = "Mesures nommées : "+" ; ".join(f"{m['n']} = {m['x']}" for m in M)
    if a_code(p):
        import fichiers; L = fichiers.liste(p); R["type"] = f"# Code dans {p}/code : "+(", ".join(x["f"] for x in L[:40])+(f" … ({len(L)} fichiers)" if len(L) > 40 else "") if L else "vide")
    for g in c["pages"]:
        F = g["formes"]
        if g.get("txt"):
            R["p"+g["id"]] = f"# Texte « {g['nom']} »"
            for l in g["txt"].splitlines():
                if l.strip(): R[g["id"]+"#"+l.strip()] = "| "+l.rstrip()
        if "txt" in g:
            for f in F:
                if f["t"] == "image": R[g["id"]+f["id"]] = f"image jointe au texte « {g['nom']} » : {f['src']} (à ouvrir avec Read si elle aide)"
            continue
        if not F: continue
        K = {k["id"]: k["nom"] for k in g.get("calques", [])}; R["p"+g["id"]] = f"# Page « {g['nom']} »"+(" (écran, en pixels)" if g.get("u") == "px" else "")
        vues = [f for f in F if f["t"] == "vue"]; groupes = {}
        for f in F:
            if f["t"] == "vue": continue
            b = boite(f); m = ((b[0]+b[2])/2, (b[1]+b[3])/2)
            v = next((v for v in vues if v["p"][0] <= m[0] <= v["p"][0]+v["w"] and v["p"][1] <= m[1] <= v["p"][1]+v["h"]), None); groupes.setdefault(v["id"] if v else "", []).append(f)
        for v in vues+[None]:
            G = groupes.get(v["id"] if v else "")
            if not G: continue
            S = [boite(f) for f in G if f["t"] not in ("cote", "note", "texte", "fleche", "image", "ui") and not f.get("cs")] or [boite(f) for f in G]; o = (min(b[0] for b in S), min(b[1] for b in S)); d = (max(b[2] for b in S)-o[0], max(b[3] for b in S)-o[1])
            R[g["id"]+"v"+(v["id"] if v else "")] = f"## {'Vue '+v['nom'] if v else 'Hors vue'} (ensemble {n(d[0])}x{n(d[1])}, origine en bas à gauche = {pt(o)} de la page)"
            for f in G: R[g["id"]+f["id"]] = f["id"]+" "+decrire(f, o)+(f" [calque {K[f['k']]}]" if len(K) > 1 and f.get("k") in K else "")
        for k in g.get("liens") or []:
            if k["t"] not in ("hor", "ver") and not any(l and l[0] == "O" for l in k["l"]): R[g["id"]+"l"+k["id"]] = f"lien {LIENS.get(k['t'], k['t'])} : "+" / ".join(".".join(str(x) for x in l) for l in k["l"] if l)
    T = taches(p)
    if T: R["taches"] = "# Tâches"; R.update({"T%d" % x["id"]: f"tâche {x['id']} [{'x' if x.get('ok') else ' '}] {x['t']}" for x in T})
    Z = [x for x in lire_json(p+"/simu.json", {"notes": []})["notes"] if x.get("etat") != "ok"]
    if Z: R["simu"] = "# Notes sur l'application simulée"; R.update({"s%d" % x["id"]: f"NOTE s{x['id']} {x['page']} <{x['quoi']}> {x['sel']} « {x['texte']} » ({x['app']}) : {x['s']}" for x in Z})
    for f in EXTRA: f(p, t, R)
    N = lire_json(p+"/notes3d.json", {"notes": [], "traits": []})
    if N["notes"] or N["traits"]: R["3d"] = "# Retours sur la 3D"
    for x in N["notes"]:
        if x.get("etat") != "ok": R["n%s" % x["id"]] = f"NOTE {x['id']} (v{x['v']}) {x.get('piece') or 'hors pièce'}{'.'+x['face'] if x.get('face') else ''} @{','.join(n(v) for v in x['p'])}{' normale '+','.join(n(v) for v in x['n']) if x.get('n') else ''} « {x['s']} »"+(" (à vérifier)" if x.get("etat") == "verif" else "")
    for x in N["traits"]:
        if x.get("etat") != "ok":
            P = x["pts"]; pas = max(1, len(P)//10); q = P[::pas]+([P[-1]] if (len(P)-1) % pas else [])
            R["t%s" % x["id"]] = f"DESSIN 3D {x['id']} (v{x['v']}) {'sur '+x['piece']+('.'+x['face'] if x.get('face') else '') if x.get('piece') else 'plan '+x.get('plan', 'libre')} "+" ".join(",".join(n(v) for v in t) for t in q)+(f" « {x['s']} »" if x.get("s") else "")
    I = lire_json(p+"/impression.json")
    if I and I.get("imprimante"): R["i"] = "# Impression : "+", ".join(f"{k}={v}" for k, v in I.items() if k in ("imprimante", "priorite", "filament", "couche", "parois", "remplissage", "supports"))
    return R
def lire(p, tout=False, marquer=True):
    R = resume(p); A = {} if tout else lire_json(p+"/.lu.json", {}); ava = A.get("lignes", {}); s = suivi(p); L = []
    if ava:
        ch = [("+ " if k not in ava else "~ ")+v for k, v in R.items() if ava.get(k) != v and v[0] != "#"]; mo = ["- supprimé "+v[:60] for k, v in ava.items() if k not in R and v[0] != "#"]
        L.append("Changements depuis ta dernière lecture :" if ch or mo else "Aucun changement de dessin ni de note."); L += ch+mo
    else: L += R.values() or ["(projet vide)"]
    nv = [m for m in s["fil"][A.get("fil", 0):] if m["q"] == "toi" and not m.get("j")]  # les demandes en parallèle ont déjà leur Claude
    if not ava:  # lecture complète : ce qui a déjà eu sa réponse n'est plus à faire
        k = max((k for k, m in enumerate(s["fil"]) if m["q"] == "claude" and not m.get("j")), default=-1); vieux = [m for m in s["fil"][:k+1] if m["q"] == "toi"][-6:]; nv = [m for m in s["fil"][k+1:] if m["q"] == "toi" and not m.get("j")]
        if vieux: L.append("# Anciens messages, déjà traités (contexte seulement)"); L += ["- "+m["x"][:400] for m in vieux]
    if nv: L.append("# Messages"); L += ["- "+m["x"] for m in nv]
    V = versions(p)
    if V: L.append(f"# Dernière version : v{V[-1]} « {lire_json(p+'/versions/%d/meta.json' % V[-1])['texte']} »"+(" — FreeCAD modifié depuis" if modifie(p) else ""))
    if marquer: ecrire_json(p+"/.lu.json", dict(lignes=R, fil=len(s["fil"])))
    return "\n".join(L)
def modifie(p):
    """la pièce a-t-elle été enregistrée dans FreeCAD depuis la dernière version ?"""
    V = versions(p); f = p+"/piece.FCStd"
    return bool(V) and os.path.exists(f) and os.path.getmtime(f) > lire_json(f"{p}/versions/{V[-1]}/meta.json").get("source", 0)+1
