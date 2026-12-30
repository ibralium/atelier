# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Exécuté par FreeCAD, sans fenêtre : calcule la déformation et les zones fragiles d'une pièce (Gmsh + CalculiX)."""
import array, json, math, os, sys, traceback
import FreeCAD as App, Part, ObjectsFem
T = json.load(open(os.environ["ATELIER_TACHE"])); R = {"ok": False}
def dit(x): open(T["sortie"]+"/avance.txt", "w").write(x)
class Souci(Exception): pass
def lire_frd(f):
    """déplacements et contrainte équivalente (von Mises) par point, du dernier pas de calcul"""
    D, S, q = {}, {}, None
    if not f: return D, S
    for l in open(f):
        c = l[:5]
        if c == " -4  ": q = l[5:13].strip(); (D if q == "DISP" else S if q == "STRESS" else {}).clear()
        elif c[:3] == " -3": q = None
        elif c[:3] == " -1" and q in ("DISP", "STRESS"):
            v = [float(l[13+12*k:25+12*k]) for k in range(3 if q == "DISP" else 6)]; n = int(l[3:13])
            if q == "DISP": D[n] = v
            else: x, y, z, a, b, c_ = v; S[n] = math.sqrt(.5*((x-y)**2+(y-z)**2+(z-x)**2)+3*(a*a+b*b+c_*c_))
    return D, S
try:
    src = App.openDocument(T["piece"]); o = next(o for o in src.Objects if o.Name == T["objet"]); s = o.Shape.copy(); s.Placement = o.getGlobalPlacement(); App.closeDocument(src.Name)
    if len(s.Solids) != 1: raise Souci("Cette pièce est faite de plusieurs morceaux séparés : le calcul demande un seul bloc.")
    doc = App.newDocument("Calcul"); b = doc.addObject("Part::Feature", "Piece"); b.Shape = s; an = ObjectsFem.makeAnalysis(doc, "Analyse")
    so = ObjectsFem.makeSolverCalculiXCcxTools(doc); an.addObject(so); so.AnalysisType = "static"; so.GeometricalNonlinearity = False; so.ThermoMechSteadyState = False; so.IterationsControlParameterTimeUse = False; so.SplitInputWriter = False
    try: so.MatrixSolverType = T.get("resolution", "default")
    except Exception: pass
    m = ObjectsFem.makeMaterialSolid(doc, "Matiere"); m.Material = {"Name": "Matiere", "YoungsModulus": "%g MPa" % T["E"], "PoissonRatio": "%g" % T["nu"], "Density": "%g kg/m^3" % T["rho"]}; an.addObject(m)
    fx = ObjectsFem.makeConstraintFixed(doc, "Fixe"); fx.References = [(b, "Face%d" % f) for f in T["fixes"]]; an.addObject(fx)
    for k, f in enumerate(T["forces"]):
        c = ObjectsFem.makeConstraintForce(doc, "Force%d" % k); c.References = [(b, "Face%d" % f["face"])]; c.Force = "%g N" % abs(f["N"]); L = doc.addObject("Part::Feature", "Dir%d" % k); d = App.Vector(*f["d"]); d.normalize()
        L.Shape = Part.makeLine(App.Vector(0, 0, 0), d*10); doc.recompute(); c.Direction = (L, ["Edge1"]); c.Reversed = False; doc.recompute()
        if c.DirectionVector.dot(d) < 0: c.Reversed = True
        an.addObject(c)
    ms = ObjectsFem.makeMeshGmsh(doc, "Maillage"); ms.Shape = b; bb = s.BoundBox; ms.CharacteristicLengthMax = "%g mm" % T["maille"]; ms.CharacteristicLengthMin = "%g mm" % (T["maille"]/6); ms.ElementOrder = "2nd"; ms.SecondOrderLinear = True; an.addObject(ms); doc.recompute()
    try: ms.MeshSizeFromCurvature = 8
    except Exception: pass
    dit("Découpage de la pièce en petits morceaux")
    from femmesh import gmshtools
    e = gmshtools.GmshTools(ms).create_mesh(); fm = ms.FemMesh
    if not fm.VolumeCount: raise Souci("La pièce n'a pas pu être découpée. "+str(e)[-200:])
    if fm.NodeCount > 260000: raise Souci("Pièce trop détaillée pour ce PC. Choisis une précision plus basse.")
    dit("Calcul des efforts (%d points)" % fm.NodeCount)
    from femtools import ccxtools
    d = T["sortie"]+"/ccx"; os.makedirs(d, exist_ok=True); fea = ccxtools.FemToolsCcx(an, so, test_mode=False); fea.update_objects(); fea.setup_working_dir(d); fea.setup_ccx(); msg = fea.check_prerequisites()
    if msg: raise Souci(msg)
    fea.purge_results(); fea.write_inp_file()
    os.environ["OMP_NUM_THREADS"] = "4"; fea.ccx_run(); N = fm.Nodes; Dd, Sd = lire_frd(next((d+"/"+x for x in os.listdir(d) if x.endswith(".frd")), None))
    if not Dd or not Sd: raise Souci("Le calcul n'a pas abouti. Vérifie que la pièce est bien fixée, ou choisis une précision plus basse.")
    nn = [n for n in N if n in Dd and n in Sd]; I = {n: k for k, n in enumerate(nn)}; D = [App.Vector(*Dd[n]) for n in nn]; S = [Sd[n] for n in nn]
    # peau de la pièce : les faces de tétraèdres vues une seule fois
    F = {}
    for v in fm.Volumes:
        e = fm.getElementNodes(v)
        for a, b_, c, d_ in ((0, 1, 2, 3), (0, 1, 3, 2), (0, 2, 3, 1), (1, 2, 3, 0)):
            t = (e[a], e[b_], e[c]); k = tuple(sorted(t)); F[k] = None if k in F else (t, e[d_])
    out = array.array("f")
    for q in F.values():
        if not q: continue
        (a, b_, c), op = q; A, B, C, O = N[a], N[b_], N[c], N[op]
        if (B-A).cross(C-A).dot(O-A) > 0: b_, c = c, b_
        for n in (a, b_, c): p, u = N[n], D[I[n]]; out.extend((p.x, p.y, p.z, u.x, u.y, u.z, S[I[n]]))
    out.tofile(open(T["sortie"]+"/calcul.bin", "wb")); k = max(range(len(S)), key=lambda i: S[i]); u = [v.Length for v in D]; j = max(range(len(u)), key=lambda i: u[i]); tri = sorted(S); p, q = N[nn[k]], N[nn[j]]
    R = dict(ok=True, max=tri[-1], p99=tri[int(len(tri)*.995)], ou=[p.x, p.y, p.z], bouge=u[j], ou2=[q.x, q.y, q.z], points=len(S), triangles=len(out)//21)
except Souci as e: R["erreur"] = str(e)
except BaseException as e: R["erreur"] = f"{type(e).__name__}: {e}"; R["trace"] = traceback.format_exc()[-1500:]
json.dump(R, open(T["sortie"]+"/resultat.json", "w")); os._exit(0)
