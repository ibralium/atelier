# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Découpe à plat, affiche et meuble : fichiers decoupe.json, affiche.json, meuble.json, et exports dans exports/."""
import base64, os, re, subprocess, sys
import noyau as N
AIDE = {
"decoupe": """decoupe.json, en mm, Y vers le haut : {"matiere":{"nom":"Contreplaqué","ep":3,"w":600,"h":400,"kerf":0.15,"ecart":2},"pieces":[{"nom":"Façade","n":2,"tourne":true,"c":{"rect":[0,0,120,60,4]},"t":[{"cercle":[20,30,2.5]}],"g":[{"pts":[[10,10],[50,10]],"ouvert":true}]}]}
c = contour extérieur, t = trous, g = gravure. Une forme : {"rect":[x,y,l,h,rayon]}, {"cercle":[x,y,r]} ou {"pts":[[x,y],…]}. kerf = largeur du trait de coupe (compensée par l'app). Cotes réelles : l'app range et exporte.""",
"affiche": """affiche.json, en mm, origine en haut à gauche : {"w":210,"h":297,"fond":"#ffffff","el":[{"t":"rect","x":0,"y":0,"w":210,"h":90,"co":"#1570d6","r":0},{"t":"ell","x":80,"y":20,"w":50,"h":50,"co":"#ffffff"},{"t":"texte","x":20,"y":110,"tx":"Grand titre","ta":24,"po":"Noto Sans","gr":true,"al":"left","co":"#1b2027"}]}
Communs : x y w h rot op (0 à 1) co (remplissage, "" = aucun) ct (contour) ep (épaisseur). Autres : {"t":"ligne","x","y","w","h","ct","ep"}, {"t":"trace","P":[[[0,0],[1,0],[0.5,1]]],…} (points de 0 à 1 dans la boîte), {"t":"img","src":"images/1.png"}. « ta » est la hauteur des lettres en mm, « al » : left, center, right ; x est le point d'accroche du texte.""",
"meuble": """meuble.json, en mm : {"trait":3.2,"panneaux":[{"nom":"Mélaminé blanc","L":2500,"l":1250,"ep":18,"prix":45}],"planches":[{"nom":"Côté","L":720,"l":400,"ep":18,"mat":"Mélaminé blanc","fil":true,"ou":[[0,0,0,18,400,720],[582,0,0,18,400,720]]}],"quincaillerie":[{"nom":"Vis 4×40","n":24,"prix":0.05}]}
fil = L reste dans le sens de la longueur du panneau. ou = une boîte [x,y,z,dx,dy,dz] par exemplaire dans le meuble monté ; leur nombre donne la quantité (sinon "n"). Un prix inconnu se laisse vide : n'invente pas."""}
def _n(v, q, a=0, b=1e5):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not a <= v <= b: raise N.Erreur(f"{q} : nombre attendu entre {a} et {b:g}, reçu {v!r}")
    return v
def _forme(c, q):
    if not isinstance(c, dict): raise N.Erreur(q+" : forme attendue (rect, cercle ou pts)")
    if "rect" in c: r = c["rect"]; [_n(v, q, -1e5) for v in r]; ok = len(r) in (4, 5) and r[2] > 0 and r[3] > 0
    elif "cercle" in c: r = c["cercle"]; [_n(v, q, -1e5) for v in r]; ok = len(r) == 3 and r[2] > 0
    else: r = c.get("pts") or []; [_n(v, q, -1e5) for p in r for v in p]; ok = len(r) >= (2 if c.get("ouvert") else 3) and all(len(p) == 2 for p in r)
    if not ok: raise N.Erreur(q+" : forme incomplète")
def recevoir(p, q, d):
    """vérifie un fichier préparé par Claude, puis remplace celui du projet ; l'ancien reste dans travail/"""
    if not isinstance(d, dict): raise N.Erreur("Un objet JSON est attendu.")
    if q == "decoupe":
        m = {"nom": "Autre", "ep": 3, "w": 600, "h": 400, "kerf": .15, "ecart": 2, **(d.get("matiere") or {})}; [_n(m[k], "matiere."+k, 0, 4000) for k in ("ep", "w", "h", "kerf", "ecart")]; d["matiere"] = m
        for x in d.setdefault("pieces", []):
            n = str(x.setdefault("nom", "Pièce")); x["n"] = int(_n(x.get("n", 1), n+" n", 1, 200)); _forme(x.get("c"), n); [_forme(t, n+" trou") for t in x.setdefault("t", [])]; [_forme(t, n+" gravure") for t in x.setdefault("g", [])]
        r = f"{sum(x['n'] for x in d['pieces'])} pièces"
    elif q == "affiche":
        _n(d.get("w"), "w", 5, 3000); _n(d.get("h"), "h", 5, 3000)
        for i, e in enumerate(d.setdefault("el", [])):
            k = f"élément {i+1}"
            if e.get("t") not in ("rect", "ell", "ligne", "trace", "img", "texte"): raise N.Erreur(k+" : type inconnu")
            _n(e.get("x"), k+" x", -1e4); _n(e.get("y"), k+" y", -1e4)
            if e["t"] == "texte": _n(e.get("ta"), k+" ta", .5, 3000); e["tx"] = str(e.get("tx", ""))
            else: _n(e.get("w"), k+" w", -1e4 if e["t"] == "ligne" else 0); _n(e.get("h"), k+" h", -1e4 if e["t"] == "ligne" else 0)
            if e["t"] == "img" and not (re.fullmatch(r"images/\d+\.(png|jpg|webp)", str(e.get("src"))) and os.path.exists(p+"/"+e["src"])): raise N.Erreur(k+" : image absente du projet")
            for c in ("co", "ct"):
                if e.get(c) and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(e[c])): raise N.Erreur(f"{k} {c} : couleur #rrggbb attendue")
        r = f"{len(d['el'])} éléments"
    else:
        d["trait"] = _n(d.get("trait", 3.2), "trait", 0, 20)
        for x in d.setdefault("planches", []):
            n = str(x.setdefault("nom", "Planche")); [_n(x.get(k), n+" "+k, .1, 2e4) for k in ("L", "l", "ep")]; x.setdefault("mat", "Panneau %g mm" % x["ep"])
            for b in x.get("ou") or []:
                if len(b) != 6 or [_n(v, n+" ou", -1e5) for v in b] and min(b[3:]) <= 0: raise N.Erreur(n+" ou : [x,y,z,dx,dy,dz] attendu")
        for x in d.setdefault("panneaux", []): [_n(x.get(k), str(x.get("nom"))+" "+k, 1, 2e4) for k in ("L", "l", "ep")]
        for x in d["planches"]:
            if not any(y["nom"] == x["mat"] for y in d["panneaux"]): d["panneaux"].append(dict(nom=x["mat"], L=2500, l=1250, ep=x["ep"], prix=None))
        for x in d.setdefault("quincaillerie", []): x["n"] = int(_n(x.get("n", 1), str(x.get("nom")), 1, 1e5))
        r = f"{sum(len(x.get('ou') or []) or x.get('n', 1) for x in d['planches'])} planches"
    f = f"{p}/{q}.json"
    if os.path.exists(f): N.ecrire_json(f"{p}/travail/{q}-avant.json", N.lire_json(f))
    N.ecrire_json(f, d); return f"Enregistré : {r}. Visible dans l'app."
def exporter(p, nom, x, fmt):
    """fmt : svg, dxf, csv (texte), png (base64), pdf (fabriqué depuis le svg)"""
    if fmt not in ("svg", "dxf", "csv", "png", "pdf"): raise N.Erreur("Format inconnu.")
    d = p+"/exports"; os.makedirs(d, exist_ok=True); n = re.sub(r"[^\w -]+", "_", nom).strip()[:60] or "export"; f = f"{d}/{n}.{fmt}"
    if fmt == "png": open(f, "wb").write(base64.b64decode(x.split(",")[-1]))
    elif fmt == "pdf":
        r = subprocess.run(["timeout", "60", sys.executable, "-c", PDF, f], input=x.encode(), capture_output=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        if r.returncode: raise N.Erreur("Le PDF n'a pas pu être fait : "+r.stderr.decode()[-200:])
    else: open(f, "w", encoding="utf-8-sig" if fmt == "csv" else "utf-8", newline="").write(x)
    return dict(f=os.path.relpath(f, p))
PDF = """import re, sys
from PySide6.QtCore import QByteArray, QMarginsF, QRectF, QSizeF
from PySide6.QtGui import QGuiApplication, QPageSize, QPainter, QPdfWriter
from PySide6.QtSvg import QSvgRenderer
a = QGuiApplication([]); x = sys.stdin.buffer.read(); w, h = (float(re.search(rb'<svg[^>]* '+k+rb'="([\\d.]+)mm"', x)[1]) for k in (b'width', b'height'))
r = QSvgRenderer(QByteArray(x)); assert r.isValid(), 'dessin illisible'
o = QPdfWriter(sys.argv[1]); o.setPageSize(QPageSize(QSizeF(w, h), QPageSize.Millimeter, '', QPageSize.ExactMatch)); o.setPageMargins(QMarginsF(0, 0, 0, 0)); o.setResolution(600); p = QPainter(o); r.render(p, QRectF(0, 0, w/25.4*600, h/25.4*600)); p.end()"""
def polices():
    r = subprocess.run(["fc-list", ":lang=fr", "family"], capture_output=True, text=True).stdout; return sorted({l.split(",")[0].strip() for l in r.splitlines() if l.strip()}-{""})
def resume(p, c, R):
    if "decoupe" in c:
        d = N.lire_json(p+"/decoupe.json") or {}; m = d.get("matiere") or {}; R["dc"] = "# Découpe (decoupe.json) : "+(f"{m.get('nom', '?')} {m.get('ep', '?')} mm ; "+", ".join(f"{x.get('n', 1)}× {x['nom']}" for x in d["pieces"]) if d.get("pieces") else "vide")
    if "affiche" in c:
        d = N.lire_json(p+"/affiche.json") or {}; R["af"] = "# Affiche (affiche.json) : "+(f"{d['w']}×{d['h']} mm, {len(d['el'])} éléments, textes : "+" / ".join(e["tx"].replace("\n", " ") for e in d["el"] if e.get("t") == "texte")[:300] if d.get("el") else "vide")
    if "meuble" in c:
        d = N.lire_json(p+"/meuble.json") or {}; R["mb"] = "# Meuble (meuble.json) : "+("; ".join(f"{len(x.get('ou') or []) or x.get('n', 1)}× {x['nom']} {x['L']}x{x['l']}x{x['ep']}" for x in d["planches"]) if d.get("planches") else "vide")
N.EXTRA.append(resume)
