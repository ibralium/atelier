# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Montage vidéo : les médias du projet, la timeline (video.json), et sa traduction en vrai projet Kdenlive."""
import copy, json, math, os, re, shutil, subprocess, sys, threading, time
import noyau as N, limite, outils
EXT = {"video": ("mp4", "mov", "mkv", "webm", "avi", "m4v", "mpg", "mpeg", "ts", "mts", "gif"), "image": ("png", "jpg", "jpeg", "webp", "bmp"), "son": ("mp3", "wav", "ogg", "flac", "m4a", "aac", "opus")}
FORMATS = {"1920x1080": "Écran, 1920 × 1080", "1080x1920": "Téléphone, 1080 × 1920", "1280x720": "Léger, 1280 × 720", "1080x1080": "Carré, 1080 × 1080", "3840x2160": "4K, 3840 × 2160"}
TRANS = {"fondu": "Fondu enchaîné", "rond": "Rond qui s'ouvre", "horloge": "Horloge", "spirale": "Spirale", "glisse": "Glisse", "pousse": "Pousse"}
EFFETS = {"zoom": "Zoom lent", "dezoom": "Dézoom lent", "nb": "Noir et blanc", "chaud": "Couleurs chaudes", "vif": "Couleurs vives", "vignette": "Bords sombres", "flash": "Flashs réguliers", "secousse": "Secousses", "glitch": "Parasites"}
AIDE = """montage PROJET travail/video.json : remplace toute la timeline ; montage PROJET voir 1 4.5 9 : images exactes à ces secondes, réunies dans montage/voir.jpg (8 au plus) ; montage PROJET kdenlive : refait le projet Kdenlive.
Pars de video.json s'il existe : garde les id, les notes et ce que l'utilisateur a déjà placé, sauf s'il demande autre chose. Temps en secondes.
{"format":[1920,1080],"ips":30,"pistes":[{"nom":"Images","type":"video","elements":[…]},{"nom":"Titres","type":"video","elements":[…]},{"nom":"Musique","type":"audio","elements":[…]}]}
Pistes vidéo de la plus basse à la plus haute (une piste plus haute passe devant). Sur une même piste, deux éléments ne se chevauchent pas ; colle-les bord à bord pour éviter un trou noir.
Élément : {"m":"id du média","debut":0,"duree":4,"depuis":2.5} ; depuis = point de départ dans le média. Au choix : "vitesse":0.5 à 4, "volume":0 à 2 (son d'une vidéo ou d'une musique, 0 = muet), "fe"/"fs" : fondu d'entrée / de sortie en secondes, "cadre":{"x":0,"y":0,"z":0.4} (coin haut gauche et taille, en fraction de l'écran), "effets":[…] parmi """+", ".join(EFFETS)+""".
Transition avec l'élément collé juste avant : "tr":{"type":"fondu","duree":0.6} ; types : """+", ".join(TRANS)+""". Il faut de la matière en plus des deux côtés dans les vidéos (depuis > 0, fin avant la fin du média).
Titre : {"titre":"Mon texte","debut":0,"duree":3,"taille":120,"couleur":"#ffffff","place":"haut|milieu|bas"} (\\n pour une 2e ligne). Fond uni : {"couleur":"#102030","debut":0,"duree":2}.
Sous-titres, au niveau du projet : "sous":[{"debut":0,"fin":2,"texte":"…"}].
Le son des vidéos est gardé tout seul. MÉDIAS : la liste avec leurs id est dans ta lecture ; medias/.apercus/ID.planche.jpg montre 8 images de la vidéo, de gauche à droite puis de haut en bas : regarde celles dont tu as besoin pour choisir les bons moments. Tu ne peux pas écouter les sons : dis-le si le rythme de la musique compte. Après le montage, vérifie une fois avec « voir ». L'utilisateur lance lui-même le rendu."""
VER = threading.RLock(); FAITS = {}; REND = {"etat": "libre"}
def dos(p): d = p+"/medias"; os.makedirs(d+"/.apercus", exist_ok=True); return d
def vide(): return dict(format=[1920, 1080], ips=30, medias=[], pistes=[dict(id="v1", nom="Images", type="video", elements=[]), dict(id="v2", nom="Titres", type="video", elements=[]), dict(id="a1", nom="Musique", type="audio", elements=[])], notes=[], sous=[])
def genre(f): e = f.rsplit(".", 1)[-1].lower(); return next((k for k, L in EXT.items() if e in L), None)
def sonde(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_entries", "format=duration:stream=codec_type,width,height:stream_disposition=attached_pic", "-of", "json", f], capture_output=True, text=True, timeout=60)
    try: j = json.loads(r.stdout); S = [s for s in j["streams"] if not (s.get("disposition") or {}).get("attached_pic")]
    except (ValueError, KeyError): raise N.Erreur("Ce fichier n'est pas une vidéo, une image ou un son lisible.")
    v = next((s for s in S if s["codec_type"] == "video"), {}); return dict(duree=round(float((j.get("format") or {}).get("duration") or 0), 3), w=v.get("width", 0), h=v.get("height", 0), son=any(s["codec_type"] == "audio" for s in S), image=bool(v))
def lire(p): return N.lire_json(p+"/video.json") or vide()
def scruter(p):
    """les fichiers déposés dans le dossier medias/ entrent dans la liste, même glissés depuis le gestionnaire de fichiers"""
    with N.verrou(p, "video"):
        x = lire(p); d = dos(p); C = {m["f"] for m in x["medias"]}; ch = not os.path.exists(p+"/video.json")
        for f in sorted(os.listdir(d)):
            g = genre(f); q = d+"/"+f
            if f in C or f.startswith(".") or not g or not os.path.isfile(q) or os.path.islink(q) or time.time()-os.path.getmtime(q) < .5: continue
            try: s = sonde(q)
            except (N.Erreur, subprocess.TimeoutExpired): continue
            if g != "image" and s["duree"] <= 0: continue
            if g == "video" and not s["image"]: g = "son"
            k = 1+max([int(m["id"][1:]) for m in x["medias"] if m["id"][1:].isdigit()], default=0); x["medias"].append(dict(id=f"m{k}", nom=f.rsplit(".", 1)[0][:80], f=f, type=g, duree=0 if g == "image" else s["duree"], w=s["w"], h=s["h"], son=s["son"])); ch = True
        for m in x["medias"]:
            a = not os.path.exists(d+"/"+m["f"])
            if a != bool(m.get("absent")): m["absent"] = a; ch = True
        if ch: N.ecrire_json(p+"/video.json", x)
    for m in x["medias"]: m.get("absent") or preparer(p, m)
    return x
def pret(p, m): return os.path.exists(f"{p}/medias/.apercus/{m['id']}.ok")
SEM = threading.Semaphore(2)
def preparer(p, m):
    """copies légères pour la timeline : l'original n'est jamais modifié"""
    c = p+m["id"]
    with VER:
        if c in FAITS or pret(p, m): return
        FAITS[c] = 1
    def go():
        d = dos(p); f = d+"/"+m["f"]; a = f"{d}/.apercus/{m['id']}"; E = ["ffmpeg", "-y", "-v", "error", "-protocol_whitelist", "file", "-i", f]
        def r(*x): return limite.lancer(["timeout", "3600", "nice", "-n", "10", *E, *x], go=2)[0] == 0
        with SEM:
            try:
                t = max(.1, m["duree"])
                if m["type"] == "image": r("-vf", "scale='min(960,iw)':-2", "-frames:v", "1", a+".jpg")
                if m["type"] == "video":
                    n = max(1, min(60, math.ceil(t/2))); r("-vf", f"fps={n/t:.6f},scale=-2:72,tile={n}x1", "-frames:v", "1", "-q:v", "5", a+".jpg"); r("-vf", f"fps={8/t:.6f},scale=320:-2,tile=4x2", "-frames:v", "1", "-q:v", "4", a+".planche.jpg")
                if m["son"]: r("-filter_complex", "aformat=channel_layouts=mono,showwavespic=s=1600x60:colors=#6aa9e9", "-frames:v", "1", a+".png")
                if m["type"] == "video": ok = r("-vf", "scale='trunc(min(640,iw)/2)*2':-2,fps=30", "-c:v", "libvpx", "-b:v", "1500k", "-deadline", "realtime", "-cpu-used", "8", "-g", "12", "-threads", "4", "-c:a", "libopus", "-b:a", "96k", "-ac", "2", a+".webm")
                elif m["type"] == "son": ok = r("-vn", "-c:a", "libopus", "-b:a", "112k", "-ac", "2", a+".webm")
                else: ok = os.path.exists(a+".jpg")
                if ok: open(a+".ok", "w").close()
            finally: FAITS.pop(c, None)
    threading.Thread(target=go, daemon=True).start()
def nom_libre(d, nom):
    b, e = os.path.splitext(N.propre(os.path.basename(nom))); f, k = b+e, 2
    while os.path.exists(f"{d}/{f}"): f = f"{b} ({k}){e}"; k += 1
    return f
def recevoir_fichier(p, nom, flux, taille):
    """un fichier glissé dans l'app, écrit au fur et à mesure"""
    if not genre(nom): raise N.Erreur(f"« {nom} » n'est pas une vidéo, une image ou un son que je connais.")
    d = dos(p)
    if taille <= 0 or taille > shutil.disk_usage(d).free*.95: raise N.Erreur("Il n'y a pas assez de place sur le disque.")
    t = f"{d}/.arrive-{time.monotonic_ns()}"; r = taille
    try:
        with open(t, "wb") as o:
            while r:
                b = flux.read(min(1 << 20, r))
                if not b: raise N.Erreur("L'envoi a été coupé.")
                o.write(b); r -= len(b)
        sonde(t); f = nom_libre(d, nom); os.rename(t, d+"/"+f); os.utime(d+"/"+f, (time.time()-1,)*2)
    finally:
        if os.path.exists(t): os.remove(t)
    return dict(f=f)
def ailleurs(p):
    """ce que les autres projets de l'app peuvent donner au montage"""
    R = []
    for y in N.lister():
        q = f"{N.RACINE}/{y['id']}"; L = []
        for f, n in (("film/film.mp4", "Film"), ("film/film-rapide.mp4", "Film rapide"), ("montage/montage.mp4", "Montage")):
            if os.path.exists(f"{q}/{f}") and not (q == p and f.startswith("montage")): L.append((f, n))
        try: P = [json.loads(l) for l in open(q+"/film/photos.jsonl", encoding="utf-8") if l.strip()]
        except (OSError, ValueError): P = []
        L += [("film/photos/"+x["f"], x["x"]) for x in P if x["v"] == P[-1]["v"] and os.path.exists(f"{q}/film/photos/{x['f']}")][:12]
        for d in ("exports", "images")+(("medias",) if q != p else ()):
            if os.path.isdir(f"{q}/{d}"): L += [(f"{d}/{f}", f.rsplit(".", 1)[0]) for f in sorted(os.listdir(f"{q}/{d}")) if genre(f)][:12]
        if y.get("vignette") and "3d" in y["cats"]: L.append(("vignette.png", "Vue de la pièce"))
        if L: R.append(dict(id=y["id"], nom=y["nom"], ici=q == p, L=[dict(f=f, nom=n, type=genre(f)) for f, n in L]))
    return sorted(R, key=lambda r: not r["ici"])
def prendre(p, i, F):
    import sauvegardes
    q = N.chemin(i); ok = {x["f"]: x["nom"] for r in ailleurs(p) if r["id"] == i for x in r["L"]}; d = dos(p); R = []
    for f in F:
        if f not in ok: raise N.Erreur("Ce fichier n'est plus dans le projet.")
        n = nom_libre(d, f"{os.path.basename(i)} - {ok[f]}".replace("/", " ")+"."+f.rsplit(".", 1)[1]); sauvegardes._copie(f"{q}/{f}", f"{d}/{n}"); os.utime(f"{d}/{n}", (time.time()-1,)*2); R.append(n)
    x = scruter(p); return dict(ids=[m["id"] for m in x["medias"] if m["f"] in R])
# ---------- contrôle
def fin(x): return max([e["debut"]+e["duree"] for t in x["pistes"] for e in t["elements"]], default=0)
def controler(x, medias):
    """refuse ce qui ne peut pas se monter, avec une phrase claire"""
    M = {m["id"]: m for m in medias}; num = lambda v, a, b, n: v if isinstance(v, (int, float)) and not isinstance(v, bool) and a <= v <= b else (_ for _ in ()).throw(N.Erreur(f"{n} : valeur {v!r}, attendue entre {a} et {b}."))
    f = x.get("format") or [1920, 1080]
    if f"{f[0]}x{f[1]}" not in FORMATS: raise N.Erreur("format inconnu. Possibles : "+", ".join(FORMATS))
    ids = set(); P = []; k = 0
    for t in x.get("pistes") or []:
        if t.get("type") not in ("video", "audio"): raise N.Erreur("piste : type video ou audio.")
        L = []
        for e in t.get("elements") or []:
            k += 1; q = f"« {t.get('nom', 'piste')} », élément {len(L)+1}"; e = {a: b for a, b in e.items() if b is not None}; e["debut"] = round(num(e.get("debut"), 0, 36000, q+", debut"), 3); e["duree"] = round(num(e.get("duree"), .04, 36000, q+", duree"), 3)
            if "m" in e:
                m = M.get(e["m"])
                if not m: raise N.Erreur(f"{q} : média « {e['m']} » inconnu. Médias : "+", ".join(M))
                if t["type"] == "audio" and not m["son"]: raise N.Erreur(f"{q} : « {m['nom']} » n'a pas de son.")
                if t["type"] == "video" and m["type"] == "son": raise N.Erreur(f"{q} : « {m['nom']} » est un son, mets-le sur une piste audio.")
                v = num(e.get("vitesse", 1), .1, 10, q+", vitesse"); e["depuis"] = round(num(e.get("depuis", 0), 0, 36000, q+", depuis"), 3)
                if m["type"] != "image" and e["depuis"]+e["duree"]*v > m["duree"]+.06: raise N.Erreur(f"{q} : « {m['nom']} » ne dure que {N.n(m['duree'])} s, il faudrait aller jusqu'à {N.n(e['depuis']+e['duree']*v)} s.")
            elif t["type"] == "audio" or not ("titre" in e or "couleur" in e): raise N.Erreur(q+" : il faut un média (m), un titre ou une couleur.")
            num(e.get("volume", 1), 0, 4, q+", volume"); [num(e.get(a, 0), 0, e["duree"], q+", "+a) for a in ("fe", "fs")]
            if any(z not in EFFETS for z in e.get("effets") or []): raise N.Erreur(q+" : effets possibles : "+", ".join(EFFETS))
            if e.get("tr") and e["tr"].get("type") not in TRANS: raise N.Erreur(q+" : transitions possibles : "+", ".join(TRANS))
            if e.get("couleur") and not re.fullmatch(r"#[0-9a-fA-F]{6}", e["couleur"]): raise N.Erreur(q+" : couleur en #rrggbb.")
            while not e.get("id") or e["id"] in ids: e["id"] = "e%d%s" % (k, os.urandom(2).hex())
            ids.add(e["id"]); L.append(e)
        L.sort(key=lambda e: e["debut"])
        for a, b in zip(L, L[1:]):
            if b["debut"] < a["debut"]+a["duree"]-.02: raise N.Erreur(f"« {t.get('nom')} » : deux éléments se chevauchent vers {N.n(b['debut'])} s.")
        P.append(dict(id=t.get("id") or "p%d%s" % (len(P), os.urandom(2).hex()), nom=str(t.get("nom") or "Piste")[:40], type=t["type"], elements=L, **{a: t[a] for a in ("muet",) if t.get(a)}))
    if not any(t["type"] == "video" for t in P): raise N.Erreur("Il faut au moins une piste vidéo.")
    return dict(format=f, ips=int(num(x.get("ips", 30), 24, 60, "ips")), pistes=P, sous=[dict(debut=float(s["debut"]), fin=float(s["fin"]), texte=str(s["texte"])[:300]) for s in x.get("sous") or []])
def recevoir(p, x):
    with N.verrou(p, "video"):
        av = lire(p); y = controler(x, av["medias"]); N.ecrire_json(p+"/video.json", {**av, **y, "avant": {k: av[k] for k in ("format", "ips", "pistes", "sous") if k in av}})
    r = kdenlive(p); return f"Montage prêt : {sum(len(t['elements']) for t in y['pistes'])} éléments, {N.n(fin(y))} s."+(" "+" ".join(r["alertes"]) if r["alertes"] else "")+" Contrôle avec : montage PROJET voir 1 4 8"
# ---------- vers Kdenlive
FORME = {"rond": "radial", "horloge": "clock", "spirale": "spiral"}
def traduire(p, x):
    """video.json -> le format de l'outil Kdenlive"""
    M = {m["id"]: m for m in x["medias"]}; w, h = x["format"]; ips = x["ips"]; C, V, S, al = {}, [], [], []; im = 1/ips; ar = lambda t: round(round(t*ips)/ips, 6)
    def media(k): m = M[k]; C[m["nom"]+" · "+k] = {"fichier": "../medias/"+m["f"]}; return m["nom"]+" · "+k
    def effets(e, haut, son=False):
        R = []
        if son:
            v = e.get("volume", 1)
            if v != 1: R.append(dict(nom="brut", id="volume", params={"level": f"0={20*math.log10(max(v, 1e-5)):.2f}", "window": 75, "max_gain": "20dB"}))
        else:
            c = e.get("cadre")
            if c: R.append(dict(nom="incrustation", cles=[[0, c.get("x", 0), c.get("y", 0), c.get("z", 1), c.get("op", 1), 0]]))
            for z in e.get("effets") or []: R.append({"zoom": dict(nom="zoom_lent", de=1, a=1.18), "dezoom": dict(nom="zoom_lent", de=1.18, a=1), "nb": dict(nom="couleurs", saturation=0), "chaud": dict(nom="brut", id="avfilter.colorbalance", params={"av.rm": .12, "av.bm": -.12, "av.rh": .06, "av.bh": -.08}), "vif": dict(nom="couleurs", saturation=1.45, contraste=1.08), "vignette": dict(nom="vignette"), "flash": dict(nom="flash", tous_les=1), "secousse": dict(nom="secousse", tous_les=1, force=18), "glitch": dict(nom="glitch", tous_les=1.5)}[z])
        for a, b in (("fe", "entree"), ("fs", "sortie")):
            if e.get(a, 0) >= 2*im: R.append(dict(nom=("son_" if son else "")+"fondu_"+b, duree=ar(e[a]), **({"transparent": True} if haut and not son else {})))
        return R
    for n, t in enumerate(x["pistes"]):
        if not t["elements"]: continue
        L, A, av = [], [], None
        for e in t["elements"]:
            b, d = ar(e["debut"]), ar(e["debut"]+e["duree"])-ar(e["debut"]); m = M.get(e.get("m")); v = e.get("vitesse", 1)
            if av and b < av["fin"]: d -= av["fin"]-b; b = av["fin"]
            if m and m.get("absent"): raise N.Erreur(f"« {m['nom']} » n'est plus dans le dossier medias.")
            if d < im: continue
            y = dict(debut=round(b, 6), duree=round(d, 6)); dispo = 1e9
            if m:
                y["clip"] = media(e["m"])
                if m["type"] != "image":
                    y["depuis"] = ar(e.get("depuis", 0)/v); dispo = int(m["duree"]*ips+.01)/ips/v-y["depuis"]
                    if v != 1: y["vitesse"] = v
                    if d > dispo-1e-6: y["duree"] = d = round(max(im, math.floor(dispo*ips+1e-6)/ips), 6)
            elif "titre" in e:
                T = e["titre"].split("\n"); g = e.get("taille", 120)*h/1080 if h <= w else e.get("taille", 120)*w/1080; g = int(g); y0 = {"haut": h*.1, "bas": h*.86-g*1.3*len(T)}.get(e.get("place"), h/2-g*1.3*len(T)/2); q = e.get("couleur", "#ffffff"); k = f"Titre {e['id']}"
                C[k] = dict(titre=[dict(texte=z or " ", taille=g, y=int(y0+i*g*1.3), couleur=",".join(str(int(q[a:a+2], 16)) for a in (1, 3, 5))+",255") for i, z in enumerate(T)]); y["clip"] = k
            else: k = "Fond "+e["couleur"]; C[k] = dict(couleur="0x"+e["couleur"][1:]+"ff"); y["clip"] = k
            tr = e.get("tr")
            if tr and av and abs(av["fin"]-b) < im/2:  # assez de matière de part et d'autre ? sinon plus court
                q = min(float(tr.get("duree", .6))/2, av["reste"], d/2, av["d"]/2, y.get("depuis", 1e9) if m and m["type"] != "image" else 1e9); q = math.floor(q*ips+1e-6)/ips
                if q < 2*im and t["type"] == "video": al.append(f"Transition retirée à {N.n(b)} s : il n'y a pas assez d'images en trop de part et d'autre.")
                elif t["type"] == "video": T_ = tr["type"]; y["transition"] = dict(type="forme" if T_ in FORME else T_, duree=round(2*q, 6), **({"forme": FORME[T_]} if T_ in FORME else {})); av["mel"] = q
                else: q = 0
            av = dict(fin=round(b+d, 6), reste=dispo-d, d=d)
            y["effets"] = effets(e, n > 0 and t["type"] == "video", t["type"] == "audio"); L.append(y)
            if t["type"] == "video" and m and m["type"] == "video" and m["son"] and e.get("volume", 1) > 0:
                g = max(0, .04 if not e.get("fe") else 0); A.append({**{a: b_ for a, b_ in y.items() if a not in ("transition", "effets")}, "effets": effets({**e, "fe": e.get("fe") or 3*im, "fs": e.get("fs") or 3*im}, False, True)})
        if t.get("muet"): L, A = (L, []) if t["type"] == "video" else ([], [])
        if L: (V if t["type"] == "video" else S).append(dict(nom=t["nom"], type=t["type"], elements=L))
        if A: S.append(dict(nom="Son de "+t["nom"], type="audio", elements=A))
    if not V and not S: raise N.Erreur("La timeline est vide : pose d'abord une image ou une vidéo.")
    if not V: k = "Fond noir"; C[k] = dict(couleur="0x000000ff"); V = [dict(nom="Images", type="video", elements=[dict(clip=k, debut=0, duree=ar(fin(x)), effets=[])])]
    y = dict(projet="montage.kdenlive", nom=os.path.basename(p), format=x["format"], ips=ips, bpm=120, clips=C, pistes=S+V, reperes=[dict(a=n["t"], texte=n["s"][:200]) for n in x.get("notes") or [] if n.get("etat") != "ok" and n.get("t") is not None])
    if x.get("sous"): y["sous_titres"] = dict(lignes=[dict(debut=s["debut"], fin=s["fin"], texte=s["texte"]) for s in x["sous"]], style=dict(taille=int(h*.052), marge=int(h*.07)))
    return y, al
ENV = {**os.environ, "LC_ALL": "C.UTF-8", "QT_QPA_PLATFORM": "offscreen"}  # le moteur de Kdenlive lit mal « 1.0 » quand le PC est en français
def _outil(*a, t=600): return subprocess.run([sys.executable, N.ICI+"/kdenlive_outil.py", *a], capture_output=True, text=True, timeout=t, env={**ENV, "PYTHONDONTWRITEBYTECODE": "1"})
def kdenlive(p, forcer=False):
    if not outils.present("kdenlive"): raise N.Erreur("Kdenlive n'est pas installé. Regarde dans Réglages › Logiciels.")
    with N.verrou(p, "kdenlive"):
        y, al = traduire(p, lire(p)); d = p+"/montage"; os.makedirs(d, exist_ok=True); N.ecrire_json(d+"/montage.json", y); r = _outil("creer", d+"/montage.json", *(["--forcer"] if forcer else []))
        if r.returncode:
            if "a été modifié dans Kdenlive" in r.stderr: raise N.Erreur("RETOUCHE Le montage a été retouché dans Kdenlive. Je n'ai rien écrasé.")
            if ".lock" in r.stderr: raise N.Erreur("Le montage est ouvert dans Kdenlive. Ferme-le d'abord.")
            raise N.Erreur("Kdenlive : "+r.stderr.strip()[-400:].removeprefix("Erreur : "))
        return dict(f=d+"/montage.kdenlive", alertes=al)
def voir(p, T):
    """images exactes, faites par le moteur de Kdenlive"""
    kdenlive(p); d = p+"/montage"; x = lire(p); F = []
    for k, t in enumerate(T[:8]):
        f = f"{d}/.voir{k}.png"; r = _outil("image", d+"/montage.kdenlive", str(max(0, min(float(t), fin(x)-2/x["ips"]))), f, t=120)
        if r.returncode or not os.path.exists(f): raise N.Erreur("Image impossible : "+r.stderr[-200:])
        F.append(f)
    n = len(F); c = min(n, 4 if x["format"][0] < x["format"][1] else 2); e = "".join(f"[{i}:v]scale=480:-2,setsar=1[v{i}];" for i in range(n)); hh = round(480*x["format"][1]/x["format"][0]/2)*2
    s = subprocess.run(["ffmpeg", "-y", "-v", "error", *[z for f in F for z in ("-i", f)], "-filter_complex", e+("".join(f"[v{i}]" for i in range(n))+f"xstack=inputs={n}:layout="+"|".join(f"{i % c*480}_{i//c*hh}" for i in range(n))+":fill=black" if n > 1 else "[v0]null"), "-frames:v", "1", "-q:v", "4", d+"/voir.jpg"], capture_output=True, text=True, stdin=subprocess.DEVNULL); [os.remove(f) for f in F]
    if s.returncode: raise N.Erreur("Image impossible : "+s.stderr[-200:])
    return "Images réunies dans montage/voir.jpg, "+("une seule" if n == 1 else f"{c} par ligne")+" : "+", ".join(str(t)+" s" for t in T[:8])
# ---------- rendu
SORTIE = {"rapide": "montage-rapide.mp4", "haute": "montage.mp4"}
def etat(p):
    d = p+"/montage"; R = {k: os.path.getmtime(f"{d}/{f}") for k, f in SORTIE.items() if os.path.exists(f"{d}/{f}")}
    return dict(rendu=dict(REND) if REND.get("projet") == p else None, video=R, prets=[m["id"] for m in lire(p)["medias"] if pret(p, m)], kdenlive=os.path.exists(d+"/montage.kdenlive"))
def rendre(p, q, kd=False):
    """kd : rend le projet tel qu'il est dans Kdenlive, retouches comprises"""
    if q not in SORTIE: raise N.Erreur("Qualité inconnue.")
    with VER:
        if REND["etat"] == "encours": raise N.Erreur("Un rendu est déjà en cours.")
        al = [] if kd else kdenlive(p)["alertes"]; x = lire(p); d = p+"/montage"; REND.clear(); REND.update(etat="encours", projet=p, q=q, i=0, debut=time.time(), x="Kdenlive démarre", stop=False, alertes=al)
    neuf = f"{d}/.neuf.mp4"; jr = d+"/.avance.txt"; open(jr, "w").close()
    vu = [0, time.time()]
    def suit():
        try:
            with open(jr, "rb") as f: f.seek(max(0, os.path.getsize(jr)-300)); m = re.findall(rb"percentage:\s*(\d+)", f.read())
            if m: REND.update(i=int(m[-1]), x=f"{int(m[-1])} %")
        except OSError: pass
        if REND["i"] != vu[0]: vu[:] = [REND["i"], time.time()]
        return REND["stop"] or time.time()-vu[1] > 300  # plus rien ne bouge depuis 5 minutes
    def go():
        try:
            c = outils.encodeur(); w, h = x["format"]; r = 640/max(w, h) if q == "rapide" else 1; ww, hh = (int(z*r/2)*2 for z in (w, h))
            for cod in dict.fromkeys((c[0], "libopenh264", "mpeg4")):
             vu[:] = [0, time.time()]; REND.update(i=0)
             a = [outils.melt(), "-progress2", "xml:"+d+"/montage.kdenlive", "-consumer", "avformat:"+neuf, "vcodec="+cod, f"vb={'2M' if q == 'rapide' else '14M'}", f"s={ww}x{hh}", "pix_fmt=yuv420p", "acodec=aac", "ab=192k", "movflags=+faststart", "real_time=-4"]
             k, s = limite.lancer(["timeout", "14400", "bash", "-c", 'f="$1"; shift; exec "$@" 2>"$f"', "_", jr, *a], go=6, veille=suit, marge=40 if "nvenc" in cod else limite.MARGE, env=ENV)
             if REND["stop"] or not k and os.path.exists(neuf) and os.path.getsize(neuf) > 1000: break
            if REND["stop"]: raise N.Erreur("Arrêté.")
            if k or not os.path.exists(neuf) or os.path.getsize(neuf) < 1000: raise N.Erreur("Le rendu demandait trop de mémoire." if k == -99 else "Le rendu n'a pas abouti : "+open(jr, errors="replace").read()[-200:])
            v = sonde(neuf)
            if not v["image"]: raise N.Erreur("La vidéo est sortie sans image.")
            os.replace(neuf, f"{d}/{SORTIE[q]}"); REND.update(etat="ok", x="Prêt"); outils.notifier("Montage prêt", os.path.basename(p))
        except Exception as z: REND.update(etat="erreur", x=str(z)); os.path.exists(neuf) and os.remove(neuf)
        finally: os.path.exists(jr) and os.remove(jr)
    threading.Thread(target=go, daemon=True).start(); return dict(REND)
def stop(): REND.update(stop=True); return dict(REND)
def ouvrir(p, q, k="haute"):
    if q == "kdenlive":
        f = p+"/montage/montage.kdenlive"
        if not os.path.exists(f): kdenlive(p)
        return outils.muet([outils.ou("kdenlive"), f])
    f = {"video": f"{p}/montage/{SORTIE.get(k, SORTIE['haute'])}", "dossier": p+"/montage", "medias": dos(p)}[q]
    if not os.path.exists(f): raise N.Erreur("Pas encore de fichier.")
    outils.ouvrir(f)
def signe(p):
    r = 0
    for f in ("montage/montage.mp4", "montage/montage-rapide.mp4", "medias"):
        try: r += os.stat(f"{p}/{f}").st_mtime_ns/1e6
        except OSError: pass
    return round(r, 2)
def resume(p, c, R):
    if "video" not in c: return
    x = lire(p); R["video"] = "# Montage vidéo : "+(f"{N.n(fin(x))} s, format {x['format'][0]}x{x['format'][1]}" if fin(x) else "timeline vide")
    for m in x["medias"]:
        if not m.get("absent"): R["M"+m["id"]] = f"média {m['id']} « {m['nom']} » {m['type']}"+(f" {N.n(m['duree'])} s" if m["duree"] else "")+(f" {m['w']}x{m['h']}" if m["w"] else "")+("" if m["type"] != "video" or m["son"] else " sans son")
    for m in x.get("notes") or []:
        if m.get("etat") == "ok": continue
        t = m.get("t"); E = [M["nom"] for u in x["pistes"] for e in u["elements"] if t is not None and e["debut"] <= t < e["debut"]+e["duree"] for M in x["medias"] if M["id"] == e.get("m")]
        R["v%s" % m["id"]] = f"NOTE v{m['id']}"+(f" sur la timeline à {N.n(round(t, 2))} s" if t is not None else "")+(f" ({', '.join(E)})" if E else "")+(f" ({m['x']:.0f} % depuis la gauche, {m['y']:.0f} % depuis le haut de l'image)" if "x" in m else "")+f" « {m['s']} »"
N.EXTRA.append(resume)
