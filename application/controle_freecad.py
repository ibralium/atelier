# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Exécuté par FreeCAD, sans fenêtre : cherche les pièces qui se rentrent dedans ou qui frottent."""
import json, os
import FreeCAD as App
T = json.load(open(os.environ["ATELIER_TACHE"])); R = {"ok": False}
try:
    doc = App.openDocument(T["piece"]); L = []
    for o in doc.Objects:
        if o.Name in T["objets"]: s = o.Shape.copy(); s.Placement = o.getGlobalPlacement(); L.append((o.Label, s))
    P = []
    for i, (a, s) in enumerate(L):
        for b, t in L[i+1:]:
            x, y = s.BoundBox, t.BoundBox; x.enlarge(.3)
            if not x.intersect(y): continue
            d, pts, _ = s.distToShape(t)
            if d > .25: continue
            c = s.common(t) if d < 1e-6 else None; v = c.Volume if c else 0; q = c.BoundBox.Center if v > 1e-3 else pts[0][0]
            P.append(dict(a=a, b=b, d=round(d, 3), v=round(v, 2), p=[round(z, 2) for z in q]))
    R = dict(ok=True, paires=P, invalides=[a for a, s in L if not s.isValid()])
except BaseException as e: R["erreur"] = f"{type(e).__name__}: {e}"
json.dump(R, open(T["sortie"]+"/resultat.json", "w")); os._exit(0)
