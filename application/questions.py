# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Questions et commentaires de Claude, avec l'endroit du projet qu'ils désignent."""
import os
import noyau as N
AIDE = "CIBLE : croquis:Page ; croquis:Page:idforme ; croquis:Page:x,y ; 3d:Nom de la pièce ; 3d:x,y,z (mm) ; scene:3.5 (secondes) ; scene:Nom de l'objet ; montage:12.5 (secondes) ; code:fichier ; ou simplement un onglet : impression, elec, decoupe, affiche, meuble, simulation"
ONG = {"croquis": "Croquis", "3d": "3D", "scene": "Scène", "montage": "Montage", "code": "Code", "impression": "Impression", "elec": "Électronique", "decoupe": "Découpe", "affiche": "Affiche", "meuble": "Meuble", "simulation": "Simulation"}
def nb(s, n):
    try: v = [float(x) for x in s.split(",")]
    except ValueError: return None
    return v if len(v) == n and all(abs(x) < 1e6 for x in v) else None
def cible(p, s):
    """« croquis:Face:12,30 » -> ce que l'app sait montrer"""
    if not s: return None
    k, _, r = s.partition(":"); k = k.strip().lower(); r = r.strip()
    if k not in ONG: raise N.Erreur(f"Cible inconnue « {s} ». "+AIDE)
    d = dict(o=ONG[k])
    if k == "croquis" and r:
        C = (N.lire_json(p+"/croquis.json") or {"pages": []})["pages"]; g = next((g for g in sorted(C, key=lambda g: -len(g["nom"])) if r.lower() == g["nom"].lower() or r.lower().startswith(g["nom"].lower()+":")), None)
        if not g: raise N.Erreur("Page introuvable. Pages : "+", ".join(g["nom"] for g in C))
        d.update(pg=g["id"], nom=g["nom"]); r = r[len(g["nom"])+1:]; q = nb(r, 2)
        if q: d["p"] = q
        elif r:
            f = next((f for f in g["formes"] if f["id"] == r), None)
            if not f: raise N.Erreur(f"Pas de forme « {r} » dans la page « {g['nom']} ».")
            b = N.boite(f); d.update(f=r, p=[(b[0]+b[2])/2, (b[1]+b[3])/2])
    elif k == "3d" and r:
        V = N.versions(p); P = (N.lire_json(f"{p}/versions/{V[-1]}/meta.json") or {}).get("pieces", []) if V else []; q = nb(r, 3)
        if q: d["p"] = q
        else:
            x = next((x for x in P if x["nom"].lower() == r.lower()), None)
            if not x: raise N.Erreur("Pièce introuvable. Pièces : "+", ".join(x["nom"] for x in P))
            b = x["boite"]; d.update(nom=x["nom"], p=[(b[0]+b[3])/2, (b[1]+b[4])/2, b[5]])
    elif k in ("scene", "montage") and r:
        q = nb(r, 1)
        if q: d["t"] = q[0]
        else: d["nom"] = r[:60]
    elif r:
        if k == "code" and not os.path.isfile(p+"/code/"+r): raise N.Erreur("Fichier introuvable dans code/ : "+r)
        d["nom"] = r[:120]
    return d
def poser(p, x, choix, ou): N.dire(p, "claude", x, quest=True, choix=choix[:6], **({"ou": cible(p, ou)} if ou else {}))
def commenter(p, x, ou):
    if not ou: raise N.Erreur("Il manque l'endroit : --ou CIBLE. "+AIDE)
    N.dire(p, "claude", x, com=True, ou=cible(p, ou))
def repondre(p, k, rep):
    with N.verrou(p):
        s = N.suivi(p); m = s["fil"][int(k)]
        if m["q"] != "claude" or not (m.get("quest") or m.get("choix") or m.get("com")): raise N.Erreur("Ce message n'attend pas de réponse.")
        m["rep"] = str(rep)[:2000]; N.ecrire_json(p+"/suivi.json", s)
    if not m.get("com"): N.dire(p, "toi", f"Réponse à « {m['x']} » : {rep}", re=True)
