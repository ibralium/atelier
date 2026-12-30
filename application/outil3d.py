# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Opérations de l'app exécutées dans FreeCAD, sans passer par Claude : mettre un croquis en volume, poser une pièce courante."""
import math
import FreeCAD as App, Part
from FreeCAD import Vector as V, Placement, Rotation
import biblio
def fil(S, pt):
    E = []
    for s in S:
        t, a = s[0], s[1:]
        if t == "l": E.append(Part.makeLine(pt(*a[:2]), pt(*a[2:])))
        elif t == "a": E.append(Part.Arc(pt(*a[:2]), pt(*a[2:4]), pt(*a[4:])).toShape())
        elif t == "c": c, u, w = pt(a[0], a[1]), pt(a[0]+a[2], a[1]), pt(a[0], a[1]+a[2]); E.append(Part.Edge(Part.Circle(c, (u-c).cross(w-c).normalize(), a[2])))
        elif t == "e":
            r = math.radians(a[4]); x, y = a[0], a[1]; g = (a[2], a[3], r) if a[2] >= a[3] else (a[3], a[2], r+math.pi/2)
            E.append(Part.Edge(Part.Ellipse(pt(x+g[0]*math.cos(g[2]), y+g[0]*math.sin(g[2])), pt(x-g[1]*math.sin(g[2]), y+g[1]*math.cos(g[2])), pt(x, y))))
        elif t == "s": b = Part.BSplineCurve(); P = [pt(*p) for p in a[0]]; b.interpolate(P[:-1] if a[1] and P[0].distanceToPoint(P[-1]) < 1e-6 else P, PeriodicFlag=bool(a[1])); E.append(b.toShape())
    w = Part.Wire(Part.__sortEdges__(E))
    if not w.isClosed(): raise ValueError("un contour n'est pas fermé")
    return w
def volume(d):
    e = float(d.get("dec") or 0); pl = d["plan"]; pt = {"dessus": lambda x, y: V(x, y, e), "face": lambda x, y: V(x, -e, y), "cote": lambda x, y: V(e, x, y)}[pl]; n = {"dessus": V(0, 0, 1), "face": V(0, -1, 0), "cote": V(1, 0, 0)}[pl]
    f = Part.makeFace([fil(s, pt) for s in d["boucles"]], "Part::FaceMakerBullseye"); h = float(d.get("h") or 0)
    if d.get("tour"): s = f.revolve(pt(float(d.get("axe") or 0), 0), pt(0, 1)-pt(0, 0), float(d["tour"]))
    elif d.get("travers"): L = 5000; f.translate(n*-L/2); s = f.extrude(n*L)
    else:
        if d.get("centre"): f.translate(n*(-h/2))
        s = f.extrude(n*(-h if d.get("inverse") else h))
    if s.Volume < 0: s = s.reversed()
    return s
def cibles(doc, nom): return [o for o in doc.Objects if hasattr(o, "Shape") and o.Shape.Solids and o.ViewObject.Visibility and (nom in ("", None, "*") or o.Label == nom) and o.getParentGeoFeatureGroup() is None and not o.InList]
def change(doc, o, forme, piece, colorer):
    if not forme.Solids: raise ValueError("il ne resterait plus de matière dans « %s »" % o.Label)
    try: forme = forme.removeSplitter()
    except Exception: pass
    c, t, nom = o.ViewObject.ShapeColor[:3], o.ViewObject.Transparency, o.Label
    if o.TypeId == "Part::Feature": o.Placement = Placement(); o.Shape = forme; return o
    o.Label = nom+" (avant)"; o.ViewObject.Visibility = False; return piece(nom, forme, c, t)
def fonction(d, doc, piece, colorer):
    """fonctions de l'onglet 3D : les arêtes sont retrouvées par un point posé dessus, les faces par leur numéro"""
    k = d["f"]; A = {"x": V(1, 0, 0), "y": V(0, 1, 0), "z": V(0, 0, 1)}.get(d.get("axe"), V(0, 0, 1)); L = [o for n in d["pieces"] for o in cibles(doc, n)[:1]]
    if len(L) < len(d["pieces"]): raise ValueError("pièce introuvable")
    o = L[0]; s = o.Shape.copy(); fin = lambda f: change(doc, o, f, piece, colorer)
    def controle(f, plus=None):
        if not f.isValid() or f.Volume <= 0 or not f.Solids: raise ValueError("BRep : résultat invalide")
        return f
    def libre(n):
        pris = {x.Label for x in doc.Objects}; i = 2
        while "%s %d" % (n, i) in pris: i += 1
        return "%s %d" % (n, i)
    copie = lambda f: piece(libre(o.Label), f, o.ViewObject.ShapeColor[:3], o.ViewObject.Transparency)
    if k in ("conge", "chanfrein"):
        E = []
        for p in d["aretes"]:
            v = Part.Vertex(V(*p)); e = min(s.Edges, key=lambda e: e.distToShape(v)[0])
            if not any(e.isSame(x) for x in E): E.append(e)
        r = float(d["r"]); fin(controle(s.makeFillet(r, E) if k == "conge" else s.makeChamfer(r, E)))
    elif k == "coque": F = [s.Faces[i-1] for i in d["faces"]]; r = controle(s.makeThickness(F, -float(d["e"]), 1e-3)); fin(r)
    elif k == "tirer":
        n, v = V(*d["n"]).normalize(), float(d["v"]); f = s.Faces[d["faces"][0]-1]
        if abs(v) < 1e-6: raise ValueError("donne une distance")
        b = f.extrude(n*v); b = b if b.Volume > 0 else b.reversed(); fin(controle(s.fuse(b) if v > 0 else s.cut(b)))
    elif k == "trou":
        n, p, r = V(*d["n"]).normalize(), V(*d["p"]), float(d["d"])/2; h = s.BoundBox.DiagonalLength+2 if d.get("trav") else float(d["h"]); t = Part.makeCylinder(r, h+1, p+n, n*-1)
        if d["tete"] == "lam": t = t.fuse(Part.makeCylinder(float(d["d2"])/2, float(d["h2"])+1, p+n, n*-1))
        elif d["tete"] == "fra":
            R2 = float(d["d2"])/2
            if R2 <= r: raise ValueError("la tête doit être plus large que le trou")
            t = t.fuse(Part.makeCone(R2, r, R2-r, p, n*-1)).fuse(Part.makeCylinder(R2, 1, p, n))
        if s.common(t).Volume < 1e-4: raise ValueError("ce trou ne touche pas la pièce")
        fin(controle(s.cut(t)))
    elif k == "deplacer":
        if d.get("a"): s.rotate(s.BoundBox.Center, A, float(d["a"]))
        s.translate(V(float(d["x"]), float(d["y"]), float(d["z"]))); c, t = o.ViewObject.ShapeColor[:3], o.ViewObject.Transparency
        if o.TypeId == "Part::Feature": o.Placement = Placement(); o.Shape = s
        else: fin(s)
    elif k == "repeter":
        n = min(60, int(d["n"]))
        for i in range(1, n):
            c = s.copy()
            if d.get("cer"): a = float(d["a"]); c.rotate(V(0, 0, 0), A, a*i/(n if abs(a) >= 359.9 else n-1))
            else: c.translate(A*(float(d["pas"])*i))
            copie(c)
    elif k == "miroir": b = s.BoundBox; m = {"x": b.XMax, "y": b.YMax, "z": b.ZMax}[d["axe"]] if d["bord"] == "fin" else 0; copie(s.mirror(A*m, A))
    elif k == "combiner":
        t = L[1].Shape
        if s.distToShape(t)[0] > 1e-6: raise ValueError("ces pièces ne se touchent pas")
        fin(controle(s.fuse(t) if d["op"] == "ajoute" else s.cut(t) if d["op"] == "creuse" else s.common(t)))
        if not d.get("garde"): doc.removeObject(L[1].Name)
    elif k == "apparence":
        h = d["co"].lstrip("#"); colorer(o, [int(h[i:i+2], 16)/255 for i in (0, 2, 4)], 100-min(100, max(5, float(d["op"])))); n = str(d["nom"])[:60]
        if n != o.Label and any(x.Label == n for x in doc.Objects): raise ValueError("ce nom est déjà pris")
        o.Label = n
    elif k == "supprimer":
        if len(L) >= len([x for x in cibles(doc, "*") if x.ViewObject.Visibility]): raise ValueError("il doit rester au moins une pièce")
        [doc.removeObject(x.Name) for x in L]
def faire(d, doc, piece, colorer):
    q = d["quoi"]
    if q == "volume":
        s = volume(d); op = d["op"]
        if op == "neuf":
            nom, k = d.get("nom") or "Pièce", 2; pris = {o.Label for o in doc.Objects}
            while nom in pris: nom = "%s %d" % (d.get("nom") or "Pièce", k); k += 1
            return piece(nom, s, d.get("couleur") or (.35, .56, .84))
        L = cibles(doc, d.get("cible"))
        if not L: raise ValueError("pièce introuvable")
        if op == "ajoute": return change(doc, L[0], L[0].Shape.fuse(s), piece, colorer)
        n = 0
        for o in L:
            if o.Shape.common(s).Volume > 1e-4: change(doc, o, o.Shape.cut(s), piece, colorer); n += 1
        if not n: raise ValueError("ce contour ne touche aucune pièce : vérifie le plan, le sens et le décalage")
    if q == "poser":
        n = V(*d["n"]).normalize(); x = V(1, 0, 0) if abs(n.z) > .9 else V(0, 0, 1).cross(n).normalize(); y = n.cross(x); r = Placement(App.Matrix(x.x, y.x, n.x, 0, x.y, y.y, n.y, 0, x.z, y.z, n.z, 0, 0, 0, 0, 1)); r.Base = V(*d["p"]); r = r.multiply(Placement(V(), Rotation(V(0, 0, 1), float(d.get("a") or 0))))
        s, lo = biblio.formes(d["id"], d["v"], float(d.get("jeu", .2)))
        if d["mode"] in ("logement", "deux") and lo is not None:
            lo.Placement = r; L = cibles(doc, d.get("cible"))
            for o in L: change(doc, o, o.Shape.cut(lo), piece, colorer)
        if d["mode"] in ("piece", "deux"):
            s.Placement = r; b = biblio.nom(d["id"], d["v"]); nom, k = b, 2; pris = {o.Label for o in doc.Objects}
            while nom in pris: nom = "%s (%d)" % (b, k); k += 1
            piece(nom, s, biblio.COUL.get(d["id"], (.1, .42, .3)))
    if q == "carte":
        x0, y0, z0 = d["pose"]; H = d["h"]; e = 1.6; P = lambda x, y, z=0: V(x0+x, y0+H-y, z0+z); s = Part.Face(Part.makePolygon([P(*c) for c in d["contour"]]+[P(*d["contour"][0])])).extrude(V(0, 0, e)); T = [Part.makeCylinder(t[2]/2, e+2, P(t[0], t[1], -1)) for c in d["comps"] for t in c["trous"] if t[2] > 2]
        if T: s = s.cut(T)
        B = []
        for c in d["comps"]:
            if not c["type"]: continue
            a, b, u, w = c["l"]; k = .35; x, y = c["p"]
            f = Part.makeCylinder(2.5, c["z"], V(1.27, 0, 0)) if c["type"] == "led" else Part.makeBox(u-a-2*k, w-b-2*k, c["z"], V(a+k, -w+k, 0)); f.Placement = Placement(P(x, y, e), Rotation(V(0, 0, 1), c["r"])); B.append(f)
        o = piece("Carte électronique", s.fuse(B) if B else s, (.07, .42, .28))
    if q == "fonction": fonction(d, doc, piece, colorer)
    if q == "meuble":
        N_ = {b["nom"] for b in d["P"]}; [doc.removeObject(x.Name) for x in list(doc.Objects) if x.Label in N_]
        for b in d["P"]: x, y, z, u, v, w = b["b"]; piece(b["nom"], Part.makeBox(u, v, w, V(x, y, z)), tuple(b["co"]))
