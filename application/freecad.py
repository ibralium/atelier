# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Lance FreeCAD en arrière-plan (sans fenêtre, mémoire limitée) et range chaque résultat comme une version."""
import os, re, shutil, subprocess, time
import noyau as N, limite, outils
APP = "org.freecad.FreeCAD"
def lance(t, d):
    """FreeCAD reste parfois bloqué à l'ouverture : s'il n'a pas commencé au bout de 40 s, ou s'il a planté, on le relance une fois"""
    for k in range(2):
        t0 = time.time(); bloque = lambda: time.time()-t0 > 40 and not os.path.exists(d+"/.parti")
        code, s = limite.lancer(["timeout", "300", *outils.programme("freecad", [N.ICI+"/dans_freecad.py"], dict(QT_QPA_PLATFORM="offscreen", ATELIER_TACHE=t), [N.projet_de(t)])], go=5, veille=bloque)
        if os.path.exists(d+"/.parti"): os.remove(d+"/.parti")
        if code == -99 or os.path.exists(d+"/resultat.json"): break
    return code, s
def version(p, texte, script=None, suite=False, **k):
    with N.verrou(p, "3d"): return _version(p, texte, script, suite, **k)
def meta(p, v): return N.lire_json(f"{p}/versions/{v}/meta.json") or {}
def suite_de(p, v):
    """la version v ajoute-t-elle quelque chose à la précédente, ou repart-elle de zéro ?"""
    m = meta(p, v)
    if "suite" in m: return m["suite"]
    s = open(f"{p}/versions/{v}/script.py", encoding="utf-8").read(); return "opération faite dans l'app" in s or "doc.getObject" in s or "doc.Objects" in s
def chaine(p, v=None):
    """les scripts qui, à la suite, refont la pièce ; vide si elle a été retouchée à la main"""
    V = N.versions(p); v = v or (V or [None])[-1]; L = []
    while v:
        m = meta(p, v)
        if m.get("scripts"): return [f"{p}/versions/{v}/{x}" for x in m["scripts"]]+L
        if m.get("de"): v = m["de"]; continue
        f = f"{p}/versions/{v}/script.py"
        if not os.path.exists(f): return []
        L.insert(0, f)
        a = max((x for x in V if x < v), default=None)
        if not a or not suite_de(p, v): return L
        v = a
    return []
def cotes(p):
    """cotes modifiables de la dernière version, réunies depuis tous ses scripts"""
    V = N.versions(p); v = V[-1] if V else None; R = {}
    while v:
        m = meta(p, v)
        for c in m.get("cotes") or []: R.setdefault(c["nom"], c)
        if m.get("scripts"): break
        if m.get("de"): v = m["de"]; continue
        if not os.path.exists(f"{p}/versions/{v}/script.py") or not suite_de(p, v): break
        v = max((x for x in V if x < v), default=None)
    return list(R.values())
def changer(p, valeurs):
    """refait la pièce avec d'autres cotes, sans Claude ; plusieurs essais de suite ne font qu'une version"""
    C = {c["nom"]: c for c in cotes(p)}; L = chaine(p)
    if N.modifie(p): raise N.Erreur("La pièce a été retouchée dans FreeCAD. Mets-la d'abord à jour, sinon tes retouches seraient perdues.")
    if not L or not C: raise N.Erreur("Cette pièce n'a pas de cote modifiable. Demande à Claude de les ajouter.")
    ch = {}
    for n, v in valeurs.items():
        if n not in C: raise N.Erreur("Cote inconnue : "+str(n))
        v = float(v)
        if not abs(v) < 1e5: raise N.Erreur("Valeur trop grande.")
        ch[n] = v
    V = N.versions(p); m = meta(p, V[-1]); base = m.get("cotesde") or {n: c["v"] for n, c in C.items()}; T = {**{n: c["v"] for n, c in C.items()}, **ch}; dif = [f"{n} {N.n(base[n])} → {N.n(x)}" for n, x in T.items() if n in base and abs(base[n]-x) > 1e-6]
    try: return version(p, ("Cotes : "+", ".join(dif))[:120] if dif else "Cotes d'origine", scripts=L, valeurs=T, plus=dict(cotesde=base), remplace=V[-1] if m.get("cotesde") else None)
    except N.Erreur as e: raise N.Erreur(re.sub(r"^FreeCAD : (ligne \d+ : )?ValueError: ", "", str(e)) if "ValueError: «" in str(e) else "La pièce ne peut pas se construire avec cette valeur, rien n'a changé. Essaie une valeur plus proche de l'ancienne.")
def _version(p, texte, script=None, suite=False, scripts=None, valeurs=None, plus=None, remplace=None):
    if not script and not os.path.exists(p+"/piece.FCStd"): raise N.Erreur("Il n'y a pas encore de pièce FreeCAD dans ce projet.")
    # ne jamais écraser une retouche faite à la main dans FreeCAD
    if script and N.modifie(p): raise N.Erreur("La pièce a été retouchée dans FreeCAD depuis la dernière version. Lance d'abord : publier PROJET \"retouches à la main\".")
    if script and not os.path.isfile(script): raise N.Erreur("Script introuvable : "+script)
    d = p+"/versions/.encours"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); t = d+"/tache.json"
    if script: shutil.copyfile(script, d+"/script.py")  # FreeCAD ne voit pas /tmp
    if scripts:
        plus = {**(plus or {}), "scripts": []}
        for k, f in enumerate(scripts): shutil.copyfile(f, f"{d}/script{k or ''}.py"); plus["scripts"].append(f"script{k or ''}.py")
        script = d+"/script.py"
    N.ecrire_json(t, dict(piece=p+"/piece.FCStd", sortie=d, script=d+"/script.py" if script else None, scripts=[d+"/"+x for x in plus["scripts"]] if scripts else None, suite=suite, valeurs=valeurs, gardees={c["nom"]: [c["v"], c["de"]] for c in cotes(p)} if script and not scripts else None))
    code, s = lance(t, d)
    r = N.lire_json(d+"/resultat.json")
    if not r or not r["ok"]: shutil.rmtree(d, ignore_errors=True); raise N.Erreur("FreeCAD : "+(r["erreur"] if r else s.strip()[-300:] or "arrêté (code %s)" % code))
    os.remove(d+"/resultat.json"); os.remove(t); v = remplace or (N.versions(p) or [0])[-1]+1; shutil.copy2(p+"/piece.FCStd", d+"/piece.FCStd")
    N.ecrire_json(d+"/meta.json", dict(n=v, texte=texte, h=time.time(), source=os.path.getmtime(p+"/piece.FCStd"), pieces=r["pieces"], cotes=r.get("cotes") or [], **(dict(suite=bool(suite)) if script else {}), **(plus or {})))
    b = f"{p}/versions/{v}"; shutil.rmtree(b, ignore_errors=True); os.rename(d, b)
    # une note posée sur une pièce qui a disparu ou changé de place doit être revue
    x = N.lire_json(p+"/notes3d.json")
    if x:
        B = {q["nom"]: q["boite"] for q in r["pieces"]}
        for m in x["notes"]:
            if m.get("etat") == "ok" or not m.get("piece"): continue
            c = B.get(m["piece"])
            if not c or any(m["p"][k] < c[k]-1 or m["p"][k] > c[k+3]+1 for k in range(3)): m["etat"] = "verif"
        N.ecrire_json(p+"/notes3d.json", x)
    return v, r["pieces"]
def actualiser(p, v):
    """refait l'affichage 3D d'une ancienne version (faite avant les mesures), sans toucher à la pièce"""
    b = f"{p}/versions/{int(v)}"; m = N.lire_json(b+"/meta.json")
    if not m or not os.path.exists(b+"/piece.FCStd"): raise N.Erreur("Version introuvable.")
    d = p+"/versions/.encours"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); t = d+"/tache.json"; shutil.copyfile(b+"/piece.FCStd", d+"/piece.FCStd"); N.ecrire_json(t, dict(piece=d+"/piece.FCStd", sortie=d, script=None, suite=False))
    code, s = lance(t, d); r = N.lire_json(d+"/resultat.json")
    if not r or not r["ok"]: shutil.rmtree(d, ignore_errors=True); raise N.Erreur("FreeCAD : "+(r["erreur"] if r else "arrêté (code %s)" % code))
    os.replace(d+"/maillage.bin", b+"/maillage.bin"); m["pieces"] = r["pieces"]; N.ecrire_json(b+"/meta.json", m); shutil.rmtree(d, ignore_errors=True)
def formats(p, v, dest):
    """la pièce en STEP (tout ensemble) et en STL (une par pièce)"""
    os.makedirs(dest, exist_ok=True); d = p+"/versions/.encours"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); t = d+"/tache.json"; shutil.copyfile(f"{p}/versions/{int(v)}/piece.FCStd", d+"/piece.FCStd"); N.ecrire_json(t, dict(piece=d+"/piece.FCStd", sortie=d, script=None, suite=False, formats=dest, nom=os.path.basename(p)))
    code, s = lance(t, d); r = N.lire_json(d+"/resultat.json"); shutil.rmtree(d, ignore_errors=True)
    if not r or not r["ok"]: raise N.Erreur("FreeCAD : "+(r["erreur"] if r else "arrêté (code %s)" % code))
def revenir(p, v):
    f = f"{p}/versions/{int(v)}/piece.FCStd"
    if not os.path.exists(f): raise N.Erreur("Version introuvable.")
    if N.modifie(p): raise N.Erreur("Mets d'abord à jour la pièce modifiée dans FreeCAD, pour ne pas perdre tes retouches.")
    shutil.copyfile(f, p+"/piece.FCStd")
def ouvrir(p):
    if not os.path.exists(p+"/piece.FCStd"): raise N.Erreur("Il n'y a pas encore de pièce FreeCAD dans ce projet.")
    outils.ouvre_prog("freecad", p+"/piece.FCStd")
