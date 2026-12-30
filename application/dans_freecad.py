# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Exécuté par FreeCAD, sans fenêtre : construit ou relit piece.FCStd, puis en tire l'affichage 3D de l'application."""
import array, json, math, os, sys, time, traceback
import FreeCAD as App, FreeCADGui as Gui, Part
from FreeCAD import Vector as V, Placement, Rotation
T = json.load(open(os.environ["ATELIER_TACHE"])); R = {"ok": False}; open(T["sortie"]+"/.parti", "w").close()
def rd(*v): return [round(float(x), 5) for x in v]
def surface(f):
    """nature exacte d'une face, pour mesurer : type, aire, rayon, point, direction, bords tous droits"""
    u, t = f.Surface, type(f.Surface).__name__; ra, c, a = 0, None, None
    try:
        if t == "Plane": m = f.ParameterRange; c = f.CenterOfMass; a = f.normalAt((m[0]+m[1])/2, (m[2]+m[3])/2)
        elif t == "Cylinder": ra, c, a = u.Radius, u.Center, u.Axis
        elif t == "Cone": c, a = u.Apex, u.Axis
        elif t == "Sphere": ra, c = u.Radius, u.Center
        elif t == "Toroid": ra, c, a = u.MinorRadius, u.Center, u.Axis
    except Exception: t = "Autre"
    return dict(t=t, aire=round(f.Area, 4), r=round(ra, 5), R=round(getattr(u, "MajorRadius", 0), 5) if t == "Toroid" else 0, c=rd(*c) if c else None, a=rd(*a) if a else None, droit=all(type(e.Curve).__name__ in ("Line", "LineSegment") for e in f.Edges if not e.Degenerated))
def courbe(e):
    u, t = e.Curve, type(e.Curve).__name__; ra, c, a = 0, None, None
    if t in ("Line", "LineSegment"): t = "Line"; p, q = e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter); a = (q-p).normalize(); c = p
    elif t == "Circle": ra, c, a = u.Radius, u.Center, u.Axis
    return dict(t=t, l=round(e.Length, 4), r=round(ra, 5), c=rd(*c) if c else None, a=rd(*a) if a else None, plein=e.isClosed())
def exporter(doc, d):
    bin_, pieces = open(d+"/maillage.bin", "wb"), []
    def met(a): o = bin_.tell(); a.tofile(bin_); return [o, len(a)]
    for o in doc.Objects:
        s = getattr(o, "Shape", None)
        if s is None or not hasattr(s, "Faces") or not s.Faces or not o.ViewObject.Visibility or o.TypeId in ("App::Part",): continue
        g = o.getParentGeoFeatureGroup()
        if g is not None and g.TypeId == "PartDesign::Body": continue
        if any(i.TypeId.startswith(("Part::", "PartDesign::")) and hasattr(i, "Shape") and i.TypeId != "Part::Part2DObjectPython" for i in o.InList): continue
        s = s.copy(); s.Placement = o.getGlobalPlacement() if hasattr(o, "getGlobalPlacement") else s.Placement
        tol = min(.25, max(.015, s.BoundBox.DiagonalLength/2500)); s.tessellate(tol); so, ix, ar, faces = array.array("f"), array.array("I"), array.array("f"), []; vol = 0; cote, vues = [], {}
        for k, f in enumerate(s.Faces):
            P, Q = f.tessellate(tol); base = len(so)//6; N = [[0, 0, 0] for _ in P]; de = len(ix)
            for a, b, c in Q:
                x = (P[b]-P[a]).cross(P[c]-P[a]); vol += P[a].dot(P[b].cross(P[c]))/6
                for i in (a, b, c): N[i][0] += x.x; N[i][1] += x.y; N[i][2] += x.z
                ix.extend((base+a, base+b, base+c))
            for p, m in zip(P, N): l = math.hypot(*m) or 1; so.extend((p.x, p.y, p.z, m[0]/l, m[1]/l, m[2]/l))
            faces.append([de//3, (len(ix)-de)//3, type(f.Surface).__name__, surface(f)])
            for e in f.Edges:
                if e.Degenerated or e.isSeam(f): continue
                m = vues.setdefault(e.hashCode(), [])
                if any(e.isSame(x) for x in m): continue
                m.append(e)
                try: q = e.discretize(Deflection=min(tol*2, .02)); g = courbe(e)
                except Exception: continue
                cote.append([len(ar)//6, len(q)-1, g])
                for a, b in zip(q, q[1:]): ar.extend((a.x, a.y, a.z, b.x, b.y, b.z))
        c = o.ViewObject.ShapeColor; bb = s.BoundBox
        pieces.append(dict(nom=o.Label, objet=o.Name, couleur=[round(v, 3) for v in c[:3]], opacite=1-o.ViewObject.Transparency/100, sommets=met(so), triangles=met(ix), aretes=met(ar), faces=faces, cotes=cote, points=[rd(*x.Point) for x in s.Vertexes],
            boite=[round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)], volume=round(s.Volume, 1), valide=s.isValid(), sens=round(vol/s.Volume, 2) if s.Volume else 0))
    bin_.close(); return pieces
try:
    f = T["piece"]
    if T.get("script") and not (T.get("suite") and os.path.exists(f)): doc = App.newDocument("Piece")
    else: doc = App.openDocument(f)
    def piece(nom, forme, couleur=(.8, .8, .82), transparence=0):
        """ajoute ou remplace une pièce (forme Part, couleur 0-1)"""
        o = next((x for x in doc.Objects if x.Label == nom), None) or doc.addObject("Part::Feature", "".join(c if c.isalnum() and c.isascii() else "_" for c in nom))
        o.Label = nom; o.Shape = forme; colorer(o, couleur, transparence); return o
    def colorer(o, couleur, transparence=0): o.ViewObject.ShapeColor = tuple(float(c) for c in couleur); o.ViewObject.Transparency = int(transparence)
    COTES = []; VAL = T.get("valeurs") or {}; GARDE = T.get("gardees") or {}
    def cote(nom, valeur, quoi=None, axe=None, mini=None, maxi=None):
        """une cote que l'utilisateur peut changer dans les dessins techniques ; renvoie sa valeur du moment"""
        nom = str(nom); x = float(VAL.get(nom, valeur)); g = GARDE.get(nom)
        if g and abs(g[1]-valeur) < 1e-9: x = float(g[0])  # réglée par l'utilisateur, et le script n'y a pas touché
        if any(c["nom"] == nom for c in COTES): raise ValueError(f"deux cotes s'appellent « {nom} »")
        if mini is not None and x < mini or maxi is not None and x > maxi: raise ValueError(f"« {nom} » doit rester entre {mini if mini is not None else '…'} et {maxi if maxi is not None else '…'}")
        COTES.append(dict(nom=nom, v=x, de=float(valeur), piece=quoi, axe=axe, mini=mini, maxi=maxi)); return x
    for f_ in T.get("scripts") or ([T["script"]] if T.get("script") else []):
        T["script"] = f_; exec(compile(open(f_).read(), f_, "exec"), dict(App=App, Gui=Gui, Part=Part, V=V, Placement=Placement, Rotation=Rotation, doc=doc, piece=piece, colorer=colorer, cote=cote, math=math))
    if T.get("script"):
        doc.recompute(); mal = [o.Label for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
        if mal: raise RuntimeError("Objets en erreur : "+", ".join(mal))
    pieces = exporter(doc, T["sortie"])
    if not pieces: raise RuntimeError("Aucune pièce visible dans le document.")
    if T.get("script"): doc.saveAs(f)
    if T.get("formats"):
        import MeshPart
        L = [o for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and o.ViewObject.Visibility and o.Shape.Faces]; net = lambda s: "".join(c if c.isalnum() or c in " -_" else "_" for c in s).strip() or "piece"
        Part.export(L, T["formats"]+"/"+net(T["nom"])+".step")
        for o in L: MeshPart.meshFromShape(Shape=o.Shape, LinearDeflection=.05, AngularDeflection=.3).write(T["formats"]+"/"+net(T["nom"]+" - "+o.Label)+".stl")
    R = dict(ok=True, pieces=pieces, cotes=COTES)
except BaseException as e:
    tb = [x for x in traceback.extract_tb(e.__traceback__) if x.filename == T.get("script")]; R["erreur"] = (f"ligne {tb[-1].lineno} : " if tb else "")+f"{type(e).__name__}: {e}"
json.dump(R, open(T["sortie"]+"/resultat.json", "w")); os._exit(0)
