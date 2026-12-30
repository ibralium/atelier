# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Claude dessine dans les croquis : une opération par ligne, mm, Y vers le haut."""
import math, random, re, shlex
import noyau as N
AIDE = """Une opération par ligne (mm ; Y vers le haut ; x,y sans espace) :
page "Nom" [px]                     va sur cette page, la crée si besoin (px : maquette d'écran en pixels)
origine X,Y                         décale tout ce qui suit (« lire » donne l'origine de chaque vue)
rect X,Y LxH [r=3] [cotes]          coin bas gauche ;  cotes : ajoute largeur et hauteur
cercle X,Y d=20 [cotes]             arc X,Y r=10 0 90        ellipse X,Y LxH
ligne X,Y X,Y …                     contour X,Y X,Y X,Y … (fermé)
texte X,Y "mot" [t=5]               note X,Y "remarque"      fleche X,Y X,Y
cote X,Y X,Y [d=10] | cote ID bord N [d=10]
ui TYPE X,Y LxH "texte"             types : """
UI = "fenetre telephone titre etiquette bouton champ recherche case inter curseur deroulant menu onglets liste carte tableau image avatar barre dialogue".split()
AIDE += " ".join(UI)+""" ; menu, onglets, liste, tableau : « a|b|c »
vue X,Y LxH "Face"                  cadre d'une vue
efface ID …   deplace ID … DX,DY    modifie ID [LxH] [d=] [r=] ["texte"]
Options d'une forme : id=nom (4 lettres au plus) construction pointille rempli orange|bleu|vert|gris"""
CO = {"orange": "#c8562b", "bleu": "#1570d6", "vert": "#1d8a4e", "gris": "#8a929c"}
def pt(s, o=(0, 0)):
    m = re.fullmatch(r"(-?[\d.]+),(-?[\d.]+)", s)
    if not m: raise N.Erreur(f"point attendu (x,y), reçu « {s} »")
    return [round(float(m[1])+o[0], 4), round(float(m[2])+o[1], 4)]
def taille(s):
    m = re.fullmatch(r"([\d.]+)x([\d.]+)", s)
    if not m or not float(m[1]) or not float(m[2]): raise N.Erreur(f"taille attendue (LxH), reçu « {s} »")
    return float(m[1]), float(m[2])
def uid(P):
    pris = {f["id"] for f in P["formes"]}
    while True:
        i = "".join(random.choice("abcdefghijkmnpqrstuvwxyz0123456789") for _ in range(4))
        if i not in pris: return i
def attache(f, l):
    k = str(l[1])
    if k[0] == "p" and k[1:].isdigit() and f.get("pts"): return f["pts"][int(k[1:])]
    if k == "c": return f.get("c")
    if k == "x" and "c" in f: r = f.get("rx") or f.get("r"); a = math.radians(l[2]); return [f["c"][0]+r*math.cos(a), f["c"][1]+r*math.sin(a)]
def valeur(c):
    a, b = c["pts"]; return abs(a[0]-b[0]) if c.get("k") == "h" else abs(a[1]-b[1]) if c.get("k") == "v" else math.dist(a, b)
def recote(P, ids):
    """les cotes suivent les formes que Claude vient de changer"""
    M = {f["id"]: f for f in P["formes"]}
    for c in P["formes"]:
        if c["t"] != "cote" or not c.get("l") or c.get("k") == "ang" or not any(l and l[0] in ids for l in c["l"]): continue
        for i, l in enumerate(c["l"]):
            q = l and l[0] in M and attache(M[l[0]], l)
            if q: c["pts"][i] = list(q)
        if c.get("pi"): c["v"] = valeur(c); c.pop("x", None)
def appliquer(p, texte):
    C = N.lire_json(p+"/croquis.json") or {"pages": []}; P = None; o = (0, 0); fait = []; touche = {}
    def garde(P):
        if P["id"] in touche: return
        touche[P["id"]] = []; P.setdefault("avant", dict(formes=[dict(f) for f in P["formes"]], calques=list(P["calques"]), liens=P.get("liens")))
        if not any(c["id"] == "claude" for c in P["calques"]): P["calques"] = P["calques"]+[{"id": "claude", "nom": "Claude"}]
    for num, l in enumerate(texte.splitlines(), 1):
        l = l.strip()
        if not l or l[0] == "#": continue
        try:
            a = shlex.split(l); q, a = a[0].lower(), a[1:]
            if q == "page":
                P = next((g for g in C["pages"] if g["nom"].lower() == a[0].lower() and "txt" not in g), None)
                if not P: P = dict(id="".join(random.choice("abcdefghijkmnpqrstuvwxyz") for _ in range(5)), nom=a[0], grille=10, calques=[{"id": "a", "nom": "Dessin"}], formes=[]); P.update({"u": "px"} if "px" in a[1:] else {}); C["pages"].append(P)
                o = (0, 0); continue
            if q == "origine": o = pt(a[0]); continue
            if not P: P = next((g for g in C["pages"] if "txt" not in g), None)
            if not P: raise N.Erreur("commence par : page \"Nom\"")
            garde(P); M = {f["id"]: f for f in P["formes"]}
            if q in ("efface", "deplace", "modifie"):
                ids = [x for x in a if x in M]
                if not ids: raise N.Erreur("aucune forme avec cet identifiant")
                if q == "efface":
                    P["formes"] = [f for f in P["formes"] if f["id"] not in ids and not (f["t"] == "cote" and any(l and l[0] in ids for l in f.get("l") or []))]
                    if P.get("liens"): P["liens"] = [k for k in P["liens"] if not any(l and l[0] in ids for l in k["l"])]
                elif q == "deplace":
                    d = pt(a[-1])
                    for i in ids:
                        f = M[i]
                        for k in ("p", "c", "b"):
                            if isinstance(f.get(k), list): f[k] = [f[k][0]+d[0], f[k][1]+d[1]]
                        if "pts" in f: f["pts"] = [[x+d[0], y+d[1]] for x, y in f["pts"]]
                    if P.get("liens"): P["liens"] = [k for k in P["liens"] if len({l[0] in ids for l in k["l"] if l}) < 2]
                    recote(P, ids)
                else:
                    f = M[ids[0]]
                    for x in a[1:]:
                        if re.fullmatch(r"[\d.]+x[\d.]+", x):
                            w, h = taille(x); b = N.boite(f)
                            if "w" in f: f["w"], f["h"] = w, h
                            elif f["t"] == "ell": f["rx"], f["ry"] = w/2, h/2
                            elif "pts" in f and b[2] > b[0] and b[3] > b[1]: f["pts"] = [[b[0]+(u-b[0])*w/(b[2]-b[0]), b[1]+(v-b[1])*h/(b[3]-b[1])] for u, v in f["pts"]]
                        elif x[:2] == "d=" and f["t"] == "ell": f["rx"] = f["ry"] = float(x[2:])/2
                        elif x[:2] == "r=":
                            if f["t"] == "arc": f["r"] = float(x[2:])
                            elif "pts" in f: f["r"] = [float(x[2:])]*len(f["pts"])
                        elif f["t"] in ("texte", "note", "ui"): f["s"] = x
                        else: raise N.Erreur(f"je ne sais pas changer « {x} » sur cette forme")
                    recote(P, ids)
                fait.append(q); continue
            f = dict(id=uid(P), k="claude", co="#2b323b", e=2); cotes = False; r = []
            for x in a:
                if x in CO: f["co"] = CO[x]
                elif x == "construction": f["cs"] = True
                elif x == "pointille": f["ti"] = True
                elif x == "rempli": f["rp"] = True
                elif x == "cotes": cotes = True
                elif x.startswith("id="):
                    if x[3:] in M or not re.fullmatch(r"\w{1,8}", x[3:]): raise N.Erreur("identifiant déjà pris ou non valable")
                    f["id"] = x[3:]
                else: r.append(x)
            op = {x.split("=")[0]: float(x.split("=")[1]) for x in r if re.fullmatch(r"[a-z]=-?[\d.]+", x)}; r = [x for x in r if not re.fullmatch(r"[a-z]=-?[\d.]+", x)]; plus = []
            def cote(k, a, b, l, d): plus.append(dict(t="cote", k=k, pts=[a, b], l=l, d=d, co="#1570d6", e=1.5, id=""))
            if q == "rect":
                (x, y), (w, h) = pt(r[0], o), taille(r[1]); f.update(t="poly", ferme=True, pts=[[x, y], [x+w, y], [x+w, y+h], [x, y+h]])
                if op.get("r"): f["r"] = [min(op["r"], w/2, h/2)]*4
                if cotes: g = max(w, h)*.12+5; cote("h", f["pts"][0], f["pts"][1], [[f["id"], "p0"], [f["id"], "p1"]], -g); cote("v", f["pts"][1], f["pts"][2], [[f["id"], "p1"], [f["id"], "p2"]], -g)
            elif q == "cercle":
                c = pt(r[0], o); d = op["d"]; f.update(t="ell", c=c, rx=d/2, ry=d/2, a=0)
                if cotes: cote("dia", [c[0]-d/2, c[1]], [c[0]+d/2, c[1]], [[f["id"], "x", 180], [f["id"], "x", 0]], 0); plus[-1]["g"] = d*.7+6
            elif q == "ellipse": w, h = taille(r[1]); f.update(t="ell", c=pt(r[0], o), rx=w/2, ry=h/2, a=0)
            elif q == "arc": f.update(t="arc", c=pt(r[0], o), r=op["r"], a0=float(r[1]), a1=float(r[2]))
            elif q in ("ligne", "contour"):
                f.update(t="poly", pts=[pt(x, o) for x in r])
                if q == "contour": f["ferme"] = True
                if len(f["pts"]) < (3 if q == "contour" else 2): raise N.Erreur("il manque des points")
            elif q == "fleche": f.update(t="fleche", pts=[pt(r[0], o), pt(r[1], o)])
            elif q == "texte": f.update(t="texte", p=pt(r[0], o), s=r[1], taille=op.get("t", 5 if P.get("u") != "px" else 18))
            elif q == "note": c = pt(r[0], o); g = 60 if P.get("u") == "px" else 14; f.update(t="note", p=c, b=[c[0]+g, c[1]+g], s=r[1], co="#c8562b")
            elif q == "vue": w, h = taille(r[1]); f.update(t="vue", p=pt(r[0], o), w=w, h=h, nom=r[2])
            elif q == "ui":
                if r[0] not in UI: raise N.Erreur("type inconnu : "+r[0])
                w, h = taille(r[2]); f.update(t="ui", g=r[0], p=pt(r[1], o), w=w, h=h, s=r[3] if len(r) > 3 else "")
            elif q == "cote":
                if len(r) == 3 and r[1] == "bord":
                    g = M[r[0]]; i = int(r[2]); j = (i+1) % len(g["pts"]); A, B, L = g["pts"][i], g["pts"][j], [[g["id"], "p%d" % i], [g["id"], "p%d" % j]]
                else: A, B, L = pt(r[0], o), pt(r[1], o), None
                f.update(t="cote", k="lin", pts=[A, B], d=op.get("d", -10), co="#1570d6", e=1.5)
                if L: f["l"] = L
            else: raise N.Erreur("opération inconnue : "+q)
            P["formes"].append(f); touche[P["id"]].append(f["id"])
            for c in plus: c["id"] = uid(P); c["k_"] = 1; del c["k_"]; P["formes"].append(c); touche[P["id"]].append(c["id"])
            fait.append(f["id"])
        except N.Erreur as e: raise N.Erreur(f"ligne {num} : {e}. Rien n'a été dessiné.")
        except (IndexError, KeyError, ValueError) as e: raise N.Erreur(f"ligne {num} incomplète ou mal écrite : {l}. Rien n'a été dessiné.")
    for P in C["pages"]:
        if touche.get(P["id"]) and P.get("liens") is not None: P["neuf"] = [*P.get("neuf", []), *touche[P["id"]]]
    N.ecrire_json(p+"/croquis.json", C); return fait

def page_texte(p, nom, t):
    """écrit une page de texte dans les croquis ; l'ancienne version reste récupérable dans l'app"""
    C = N.lire_json(p+"/croquis.json") or {"pages": []}; P = next((g for g in C["pages"] if g["nom"].lower() == nom.lower() and "txt" in g), None)
    if not P: P = dict(id="".join(random.choice("abcdefghijkmnpqrstuvwxyz") for _ in range(5)), nom=nom[:60], grille=10, calques=[{"id": "a", "nom": "Dessin"}], formes=[], txt=""); C["pages"].append(P)
    if P["txt"].strip() and P["txt"] != t: P["avtxt"] = P["txt"]
    P["txt"] = t[:60000]; N.ecrire_json(p+"/croquis.json", C)
