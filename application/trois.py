# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""3D côté application : volumes, pièces courantes, contrôle avant impression, calcul des forces."""
import json, os, shutil, threading, time
import noyau as N, biblio, freecad, limite, outils
# E (MPa), Poisson, masse volumique, résistance (MPa) : valeurs courantes, imprimé bien soudé pour les plastiques
MATIERES = dict(pla=("PLA", 2600, .36, 1240, 45), petg=("PETG", 1900, .38, 1270, 40), abs=("ABS / ASA", 2000, .37, 1050, 35), nylon=("Nylon", 1400, .39, 1120, 45), pc=("Polycarbonate", 2200, .37, 1200, 55), bois=("Contreplaqué", 7000, .3, 650, 30), alu=("Aluminium", 69000, .33, 2700, 240), acier=("Acier", 210000, .3, 7850, 235))
def operation(p, d, texte):
    os.makedirs(p+"/travail", exist_ok=True); f = p+"/travail/operation.py"
    open(f, "w", encoding="utf-8").write(f"# opération faite dans l'app ; à garder si la pièce est reconstruite de zéro\nimport json, sys\nsys.path.insert(0, {N.ICI!r})\nimport outil3d\noutil3d.faire(json.loads({json.dumps(d, ensure_ascii=False)!r}), doc, piece, colorer)\n")
    return dict(v=freecad.version(p, texte, f, True)[0])
def volume(p, d): return operation(p, {**d, "quoi": "volume"}, {"neuf": "Nouvelle pièce : "+(d.get("nom") or "Pièce"), "ajoute": "Matière ajoutée depuis le croquis", "creuse": "Creusé depuis le croquis"}[d["op"]])
def poser(p, d): return operation(p, {**d, "quoi": "poser"}, biblio.nom(d["id"], d["v"])+{"logement": " : logement", "piece": "", "deux": " et son logement"}[d["mode"]])
FN = dict(trou="Perçage", tirer="Appuyer / tirer", conge="Congé", chanfrein="Chanfrein", coque="Coque", deplacer="Déplacement", repeter="Répétition", miroir="Symétrie", combiner="Combinaison", apparence="Nom et couleur", supprimer="Suppression")
def modifier(p, d):
    k = d["f"]
    if k not in FN: raise N.Erreur("Fonction inconnue.")
    x = {"conge": lambda: " de %s mm" % N.n(d["r"]), "chanfrein": lambda: " de %s mm" % N.n(d["r"]), "trou": lambda: " Ø%s" % N.n(d["d"]), "tirer": lambda: " de %s mm" % N.n(d["v"]), "coque": lambda: " de %s mm" % N.n(d["e"])}.get(k, lambda: "")()
    try: return operation(p, d, f"{FN[k]}{x} : {', '.join(d['pieces'][:3])}"[:120])
    except N.Erreur as e:
        t = str(e)
        if k in ("conge", "chanfrein", "coque") and "OCC" in t or "BRep" in t or "Standard_" in t: raise N.Erreur({"conge": "Ce rayon ne passe pas sur ces arêtes : essaie plus petit, ou moins d'arêtes.", "chanfrein": "Ce chanfrein ne passe pas : essaie plus petit.", "coque": "La coque n'est pas possible avec cette épaisseur : essaie plus fin."}.get(k, "FreeCAD n'a pas pu faire cette opération."))
        raise
def carte(p):
    """le circuit imprimé devient une pièce de la 3D, pour dessiner le boîtier autour"""
    v = N.lire_json(p+"/electronique/vue.json")
    if not v: raise N.Erreur("Fais d'abord la carte dans Électronique.")
    m = N.lire_json(p+"/electronique/montage.json"); return operation(p, dict(quoi="carte", w=v["w"], h=v["h_"], contour=v["contour"], comps=[dict(p=c["p"], r=c["r"], l=c["l"], z=c["z"], type=c["type"], trous=[[*a["p"], a["t"]] for a in c["pads"]] if not c["type"] else []) for c in v["comps"]], pose=m.get("pose") or [0, 0, 0]), "Carte électronique")
def calcul(p, script, d, av=None, go=5, temps=600):
    s = p+"/calcul/.encours"; shutil.rmtree(s, ignore_errors=True); os.makedirs(s); N.ecrire_json(s+"/tache.json", {**d, "piece": p+"/piece.FCStd", "sortie": s}); fini = threading.Event()
    def suit():
        while not fini.wait(.4):
            try: av(open(s+"/avance.txt").read())
            except OSError: pass
    if av: threading.Thread(target=suit, daemon=True).start()
    try: code, x = limite.lancer(["timeout", str(temps), *outils.programme("freecad", [N.ICI+"/"+script], dict(QT_QPA_PLATFORM="offscreen", ATELIER_TACHE=s+"/tache.json"), [N.projet_de(s+"/tache.json")])], go=go)
    finally: fini.set()
    r = N.lire_json(s+"/resultat.json")
    if not r: raise N.Erreur("Calcul arrêté : il demandait trop de mémoire ou de temps. Choisis une précision plus basse." if code else "FreeCAD n'a rien répondu.")
    if not r["ok"]: raise N.Erreur(r["erreur"])
    return r, s
def controle(p):
    V = N.versions(p); m = N.lire_json(f"{p}/versions/{V[-1]}/meta.json"); return calcul(p, "controle_freecad.py", dict(objets=[x["objet"] for x in m["pieces"]]), temps=120)[0]
def forces(p, d, av):
    V = N.versions(p); m = N.lire_json(f"{p}/versions/{V[-1]}/meta.json"); q = next((x for x in m["pieces"] if x["nom"] == d["piece"]), None)
    if not q: raise N.Erreur("Cette pièce n'existe plus.")
    if not d["fixes"]: raise N.Erreur("Clique d'abord au moins une face fixée.")
    if not any(f["kg"] for f in d["forces"]): raise N.Erreur("Ajoute au moins une force.")
    n, E, nu, rho, re_ = MATIERES[d["mat"]]; k = 1 if d["mat"] in ("alu", "acier", "bois") else .3+.7*min(100, max(5, float(d.get("plein", 100))))/100
    b = q["boite"]; L = sorted(b[i+3]-b[i] for i in range(3)); dg = sum(x*x for x in L)**.5; maille = dg/{"rapide": 14, "normal": 26, "fin": 42}[d.get("finesse", "normal")]; maille = max(maille, dg/60, .4); maille = min(maille, max(L[0], .8))
    r, s = calcul(p, "fem_freecad.py", dict(objet=q["objet"], E=E*k, nu=nu, rho=rho, fixes=sorted({f["f"] for f in d["fixes"]}), forces=[dict(face=f["f"], N=f["kg"]*9.81, d=f["d"]) for f in d["forces"] if f["kg"]], maille=maille), av)
    os.replace(s+"/calcul.bin", p+"/calcul/calcul.bin"); shutil.rmtree(s, ignore_errors=True); r.pop("ok"); r.update(v=V[-1], h=time.time(), piece=d["piece"], tient=round(re_*k, 1), securite=round(re_*k/max(r["p99"], 1e-9), 2), matiere=n); N.ecrire_json(p+"/calcul/bilan.json", r); return r
def resume(p, c, R):
    d = N.lire_json(p+"/forces.json")
    if d and d.get("piece") and (d.get("fixes") or d.get("forces")):
        R["forces"] = f"# Forces sur {d['piece']} ({MATIERES[d['mat']][0]}, rempli {d.get('plein', 100)} %)"
        for i, f in enumerate(d["fixes"]): R["fx%d" % i] = "FIXÉ Face%d @%s" % (f["f"], ",".join(N.n(v) for v in f["p"]))
        for i, f in enumerate(d["forces"]): R["fo%d" % i] = "FORCE %s kg Face%d @%s direction %s" % (N.n(f["kg"]), f["f"], ",".join(N.n(v) for v in f["p"]), ",".join("%.2g" % v for v in f["d"]))
        b = N.lire_json(p+"/calcul/bilan.json")
        if b: R["fb"] = f"Calcul sur v{b['v']} : contrainte {b['p99']:.1f} MPa (admis {b['tient']}), sécurité {b['securite']}, point faible @{','.join(N.n(v) for v in b['ou'])}, bouge de {b['bouge']:.2f} mm"
N.EXTRA.append(resume)
