# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Scènes et films : lance Blender sans fenêtre, mémoire limitée, et suit les photos et le rendu."""
import hashlib, json, math, os, re, shutil, subprocess, threading, time
import noyau as N, limite, outils
ETAPES = ("decor", "personnages", "mouvements"); FILM = {"etat": "libre"}; VER = threading.Lock()
AIDE = """La scène tient dans trois petits scripts Python, joués dans l'ordre : film/decor.py, film/personnages.py, film/mouvements.py. Écris-les directement avec Write (ou Read puis Edit), puis : A scene PROJET "ce qui change". Blender refait tout en quelques secondes et prend les photos, visibles aussitôt dans l'app.
Mètres, Z vers le haut, l'avant regarde vers -Y (caméra de face : y négatif). p = milieu du dessous de l'objet (sphère : centre). m = "#rrggbb" ou matiere("#rrggbb", rugosite=.6, metal=0, lumiere=0, verre=0). r = degrés autour de Z, ou (x,y,z).
DÉCOR : ambiance("jour|matin|soir|nuit|studio|interieur", ciel="#…", force=1) ; brume(distance=40, couleur=None) : les lointains s'effacent, petite distance = brume épaisse ; sol("#…", taille=60, relief=0) ; cube(nom, p, (l,prof,h), m, arrondi=0, r=0) ; sphere(nom, p, rayon, m, (ex,ey,ez)) ; cylindre(nom, p, rayon, h, m) ; cone(nom, p, r1, r2, h, m) ; anneau(nom, p, rayon, epais, m) ; extrude(nom, [(x,y)…], h, m, p) ; forme(nom, points, faces, m) ; texte(nom, p, "mot", taille, m) ; arbre(nom, p, h, sapin=False) ; nuage(nom, p, e) ; lampe(nom, p, "#…", watts) ; groupe(nom, [objets], p, r) ; copie(o, p, r, e) ; disperse(lambda x, y, h: …, n, (x0,y0,x1,y1), vide=(x,y,rayon)) ; pieces3d(p, echelle=10) : les pièces FreeCAD du projet.
PERSONNAGES (et objets importants) : a = personnage(nom, p, peau="#…", haut="#…", bas="#…", cheveux="#…", taille=1.7, coiffure="courts|longs|queue|herisses|aucune", r=0) ; a.tient(objet, main="d"). Les noms créés dans un script servent dans les suivants.
MOUVEMENTS, en secondes : a.marche(de, a, (x,y)) ; a.court(…) ; a.tourne(de, a, angle) ; a.salue(de, a) ; a.montre(de, a) ; a.saute(t) ; a.parle(de, a) ; a.cligne(t1, t2) ; a.assis(t, hauteur) ; a.debout(t) ; a.repos(t) ; a.pose(t, bras_g=(avant,écart), coude_g=…, jambe_g=…, genou_g=…, tete=(x,y,z), corps=…) ; bouge(objet, t, p=…, r=…, e=…) ; lumiere(lampe, t, watts). plan(nom, de, a, oeil=(x,y,z), vise=(x,y,z) ou objet ou personnage, vers=(x,y,z), focale=35) : un cadrage ; les plans se suivent sans trou à partir de 0 et donnent la durée du film.
photo("texte", sur=objet) : photo en plus, de près sur un objet ou un personnage. À éviter : deux photos par plan suffisent. bpy, math et random sont disponibles. Reste léger : moins de 300 objets.
Méthode : l'utilisateur a écrit l'histoire dans ses croquis texte ; construis TOUTE la scène d'un coup : écris les trois scripts dans la même réponse, puis un seul A scene. L'app fait deux petites photos par plan et les rassemble dans film/planche.jpg : regarde cette seule image, corrige une fois s'il le faut, puis réponds. Ses commentaires sont datés en secondes, avec le plan et l'objet visés : corrige seulement ce qu'ils demandent, avec Edit ; A scene les coche tout seul. Personnages simples et stylisés, films courts (5 à 30 s, 1 à 6 plans). C'est lui qui lance le film."""
def d_(p): d = p+"/film"; os.makedirs(d, exist_ok=True); return d
def _md5(f): return hashlib.md5(open(f, "rb").read()).hexdigest()
def photos(p):
    try: L = [json.loads(x) for x in open(p+"/film/photos.jsonl", encoding="utf-8") if x.strip()]
    except OSError: return []
    return [x for x in L[-80:] if os.path.exists(f"{p}/film/photos/{x['f']}")]
def etat(p):
    e = N.lire_json(p+"/film/etat.json") or {}; r = {k: N.lire_json(f"{p}/film/{k}/rendu.json") for k in ("apercu", "images")}
    return dict(plans=e.get("plans", []), duree=e.get("duree", 0), v=e.get("v", 0), h=e.get("h", 0), scene=os.path.exists(p+"/film/scene.bin"), scripts=[k for k in ETAPES if os.path.exists(f"{p}/film/{k}.py")], photos=photos(p), apercu=r["apercu"], film=r["images"], video=[k for k, f in VIDEO.items() if os.path.exists(f"{p}/film/{f}")], est={k: round(4+e.get("duree", 0)*24*((r[DOS[k]]["s"]-3)/r[DOS[k]]["n"] if r[DOS[k]] and r[DOS[k]].get("q") == k and r[DOS[k]]["n"] > 40 else QUAL[k][3])) for k in QUAL}, rendu=dict(FILM) if FILM.get("projet") == p else None)
def signe(p):
    r = 0
    for f in ("photos.jsonl", "etat.json", "apercu/rendu.json", "images/rendu.json"):
        try: r += os.stat(f"{p}/film/{f}").st_mtime_ns/1e6
        except OSError: pass
    return round(r, 2)
def blender(t, f, go, temps, veille=None):
    N.ecrire_json(f, t)
    return limite.lancer(["timeout", str(temps), *outils.programme("blender", ["-b", "--factory-startup", "-P", N.ICI+"/dans_blender.py", "--", f], {}, [N.projet_de(f)])], go=go, veille=veille)
def construire(p, texte, muet=False):
    """muet : seulement les mouvements pour la scène 3D, sans nouvelle version ni photo"""
    with N.verrou(p, "film"): return _construire(p, texte, muet)
def planche(d, L):
    """les photos d'une version en une seule image, à regarder d'un coup"""
    k = 1 if len(L) == 1 else 2; n = math.ceil(len(L)/k); e = "".join(f"[{i}:v]scale=480:270[v{i}];" for i in range(len(L))); pos = "|".join(f"{i % k*480}_{i//k*270}" for i in range(len(L)))
    f = e+("".join(f"[v{i}]" for i in range(len(L)))+f"xstack=inputs={len(L)}:layout={pos}:fill=black" if len(L) > 1 else "[v0]null")
    return not subprocess.run(["ffmpeg", "-y", "-v", "error", *[x for q in L for x in ("-i", f"{d}/photos/{q['f']}")], "-filter_complex", f, "-frames:v", "1", "-q:v", "4", d+"/planche.jpg"], capture_output=True, stdin=subprocess.DEVNULL).returncode
def _construire(p, texte, muet):
    d = d_(p); av = N.lire_json(d+"/etat.json") or {}; L = []; ch = False; md = {}
    for k in ETAPES:
        f = f"{d}/{k}.py"
        if os.path.exists(f): md[k] = _md5(f); ch = ch or av.get("md", {}).get(k) != md[k]; L.append([k, f, av.get("md", {}).get(k) != md[k]])
    if not L: raise N.Erreur("Il n'y a encore aucun script : commence par film/decor.py.")
    if not ch: L[-1][2] = True
    V = N.versions(p); v = av.get("v", 0)+(not muet); res = d+"/.resultat.json"
    if os.path.exists(res): os.remove(res)
    c, s = blender(dict(quoi="scene", dossier=d, scripts=L, resultat=res, v=v, muet=muet, maillage=f"{p}/versions/{V[-1]}" if V else None), d+"/.tache.json", 5, 400); r = N.lire_json(res)
    if not r or not r["ok"]: raise N.Erreur("Blender : "+(r["erreur"] if r else "la scène demandait trop de mémoire, allège-la." if c == -99 else s.strip()[-300:] or f"arrêté (code {c})"))
    if muet: r["texte"] = av.get("texte", ""); texte = r["texte"]
    r.pop("ok"); N.ecrire_json(d+"/etat.json", {**r, "v": v, "md": md, "h": time.time(), "texte": texte[:140]}); P = photos(p)
    if len(P) >= 80:
        g = {x["f"] for x in P}
        for f in os.listdir(d+"/photos"): f in g or os.remove(f"{d}/photos/{f}")
    ici = [x for x in P if x["v"] == v]
    return f"Scène {v} prête : {r['objets']} objets"+(", "+str(len(r["plans"]))+" plans, "+N.n(r["duree"])+" s" if r["plans"] else ", pas encore de plan")+(". Photos réunies dans film/planche.jpg, deux par ligne : "+", ".join(f"{x['x']} à {N.n(x['t'])} s" for x in ici) if ici and planche(d, ici) else "")
QUAL = dict(rapide=(960, 540, 6, .06), haute=(1920, 1080, 48, .62)); DOS = dict(rapide="apercu", haute="images"); VIDEO = dict(rapide="film-rapide.mp4", haute="film.mp4")  # largeur, hauteur, finesse, secondes par image
def rendre(p, q):
    """film rapide ou haute qualité ; l'avancement et la dernière image se suivent dans l'app"""
    if q not in QUAL: raise N.Erreur("Qualité inconnue.")
    d = d_(p); e = N.lire_json(d+"/etat.json") or {}
    if not e.get("plans"): raise N.Erreur("Il faut d'abord des mouvements et au moins un plan de caméra.")
    with VER:
        if FILM["etat"] == "encours": raise N.Erreur("Un rendu est déjà en cours.")
        w, h, ech, _ = QUAL[q]; ips = 24; nom = DOS[q]; s = f"{d}/{nom}.neuf"; shutil.rmtree(s, ignore_errors=True); os.makedirs(s); shutil.copyfile(d+"/scene.blend", d+"/rendu.blend"); n = max(1, round(e["duree"]*24)); FILM.clear(); FILM.update(etat="encours", projet=p, q=q, i=0, n=n, debut=time.time(), x="Blender démarre", stop=False)
    def suit():
        i = -1+len([f for f in os.listdir(s) if re.fullmatch(r"\d{5}\.jpg", f)]) if os.path.isdir(s) else 0
        if i > 0: FILM.update(i=i, x=f"Image {i} sur {n}")
        return FILM["stop"]
    def go():
        try:
            c, t = blender(dict(quoi="film", dossier=d, sortie=s, w=w, h=h, ech=ech, haute=q == "haute", resultat=s+"/.r.json"), s+"/.t.json", 6, 14400, suit); r = N.lire_json(s+"/.r.json")
            if FILM["stop"]: raise N.Erreur("Arrêté.")
            if not r or not r["ok"]: raise N.Erreur(r["erreur"] if r else "Le rendu demandait trop de mémoire." if c == -99 else "Blender s'est arrêté : "+t.strip()[-200:])
            FILM.update(x="Assemblage de la vidéo"); mp4 = d+"/film.neuf.mp4"
            for cod in (outils.encodeur(), ["mpeg4", "-q:v", "3"]):
                z = subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(ips), "-i", s+"/%05d.jpg", "-c:v", *cod, "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4], capture_output=True, text=True, stdin=subprocess.DEVNULL)
                if not z.returncode: break
            else: raise N.Erreur("La vidéo n'a pas pu être assemblée : "+z.stderr[-200:])
            os.replace(mp4, d+"/"+VIDEO[q])
            shutil.rmtree(f"{d}/{nom}", ignore_errors=True); N.ecrire_json(s+"/rendu.json", dict(n=r["n"], ips=ips, w=w, h=h, v=e["v"], q=q, t=time.time(), s=round(time.time()-FILM["debut"]))); os.rename(s, f"{d}/{nom}"); FILM.update(etat="ok", x="Prêt")
        except Exception as z: shutil.rmtree(s, ignore_errors=True); FILM.update(etat="erreur", x=str(z))
    threading.Thread(target=go, daemon=True).start(); return dict(FILM)
def stop(): FILM.update(stop=True); return dict(FILM)
def ouvrir(p, q, k="haute"):
    f = {"video": f"{p}/film/{VIDEO.get(k, VIDEO['haute'])}", "blender": p+"/film/scene.blend", "dossier": p+"/film"}[q]
    if not os.path.exists(f): raise N.Erreur("Pas encore de fichier.")
    if q == "blender": outils.ouvre_prog("blender", f)
    else: outils.ouvrir(f)
def coche(p, fichier="film.json", pre="f"):
    """la scène vient d'être refaite par Claude : les commentaires qu'il avait lus sont traités"""
    lus = (N.lire_json(p+"/.lu.json") or {}).get("lignes", {}); f = N.lire_json(p+"/"+fichier); k = 0
    if not f: return
    for x in f.get("notes", []):
        c = pre+str(x["id"])
        if x.get("etat") != "ok" and c in lus and x["s"] in lus[c]: x["etat"] = "ok"; k += 1
    if k: N.ecrire_json(p+"/"+fichier, f)
def resume(p, c, R):
    if "film" not in c: return
    e = etat(p); f = N.lire_json(p+"/film.json") or {}; va = f.get("valide") or {}; R["film"] = "# Scène Blender : "+("scripts écrits : "+", ".join(e["scripts"]) if e["scripts"] else "pas encore construite")+(" ; plans : "+", ".join(f"{x['nom']} {N.n(x['de'])}–{N.n(x['a'])} s" for x in e["plans"]) if e["plans"] else "")
    if va.get("scene") or va.get("mouvements"): R["filmv"] = "L'utilisateur a validé la scène : ne change que ce qu'il demande."
    for x in f.get("notes", []):
        if x.get("etat") == "ok": continue
        t = x.get("t"); q = next((k["nom"] for k in e["plans"] if t is not None and k["de"] <= t < k["a"]), None)
        R["f%s" % x["id"]] = f"NOTE f{x['id']}"+(f" à {N.n(round(t, 2))} s" if t is not None else "")+(f", plan « {q} »" if q else "")+(f", objet « {x['objet']} »" if x.get("objet") else "")+(f" vers @{','.join('%.2f' % k for k in x['p'])} m" if x.get("p") else "")+(f" ({x['x']:.0f} % depuis la gauche, {x['y']:.0f} % depuis le haut de l'image)" if "x" in x else "")+f" « {x['s']} »"
N.EXTRA.append(resume)
