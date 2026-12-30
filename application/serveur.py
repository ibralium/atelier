# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Petit serveur local de l'application : n'écoute que sur ce PC et exige une clé tirée au hasard à chaque lancement."""
import base64, binascii, hmac, json, os, re, secrets, subprocess, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import noyau as N, agent, bambu, biblio, elec, fichiers, film, plat, freecad, outils, partage, sauvegardes, televerser, trois, video
CLE = os.environ.get("ATELIER_CLE") or secrets.token_urlsafe(24); TACHE = {"id": 0, "etat": "libre"}; V = threading.RLock()
TYPE = dict(json="application/json", html="text/html; charset=utf-8", js="text/javascript; charset=utf-8", css="text/css; charset=utf-8", png="image/png", jpg="image/jpeg", webp="image/webp", svg="image/svg+xml", bin="application/octet-stream", pdf="application/pdf", webm="video/webm", mp4="video/mp4")
def lancer(i, nom, f):
    with V:
        if TACHE["etat"] == "encours": raise N.Erreur("Un calcul est déjà en cours : "+TACHE["nom"])
        TACHE.clear(); TACHE.update(id=time.time(), projet=i, nom=nom, etat="encours", x=nom)
    def go():
        try: r = f(lambda t: TACHE.update(x=t)); TACHE.update(etat="ok", r=r)
        except N.Erreur as e: TACHE.update(etat="erreur", x=str(e))
        except Exception as e: traceback.print_exc(); TACHE.update(etat="erreur", x=f"{type(e).__name__}: {e}")
    threading.Thread(target=go, daemon=True).start(); return dict(id=TACHE["id"])
def ouvrir(i):
    p = N.chemin(i); rep = sauvegardes.reparer(p); vs = []
    for v in N.versions(p):
        m = N.lire_json(f"{p}/versions/{v}/meta.json"); vs.append(dict(n=v, texte=m["texte"], h=m["h"], pieces=len(m["pieces"])))
    b = N.lire_json(p+"/impression/bilan.json")
    return dict(id=i, repare=rep, recu=(N.lire_json(p+"/projet.json") or {}).get("recu"), nom=os.path.basename(i), cats=N.cats(p), simu=N.lire_json(p+"/simu.json"), **{k: N.lire_json(f"{p}/{k}.json") for k in ("decoupe", "affiche", "meuble", "film", "video")}, scene=film.etat(p) if "film" in N.cats(p) else None, forces=N.lire_json(p+"/forces.json"), bilanF=N.lire_json(p+"/calcul/bilan.json"), taches=N.taches(p), dossier=os.path.dirname(i), croquis=N.lire_json(p+"/croquis.json"), notes3d=N.lire_json(p+"/notes3d.json", {"notes": [], "traits": []}), suivi=N.suivi(p), versions=vs, impression=N.lire_json(p+"/impression.json"), bilan=b, modifie=N.modifie(p), cotes3=freecad.cotes(p) if vs else [], signe=signe(p))
def signe(p):
    r = {}
    for f in ("notes3d.json", "suivi.json", "croquis.json", "taches.json", "projet.json", "simu.json", "decoupe.json", "affiche.json", "meuble.json", "film.json", "video.json"):
        try: r[f] = os.stat(f"{p}/{f}").st_mtime_ns/1e6
        except OSError: r[f] = 0
    V_ = N.versions(p); r["v"] = len(V_); r["vh"] = os.stat(f"{p}/versions/{V_[-1]}/meta.json").st_mtime_ns/1e6 if V_ else 0; c = fichiers.signature(p) if N.a_code(p) else []; r["scene"] = film.signe(p); r["montage"] = video.signe(p); r["code"] = hash(str(c)) % 2**40; r["vide"] = hash("[]") % 2**40; r["modifie"] = N.modifie(p)
    for k, f in (("elec", "montage.json"), ("vue", "vue.json"), ("comp", "composants.json")):
        try: r[k] = os.stat(f"{p}/electronique/{f}").st_mtime_ns/1e6
        except OSError: r[k] = 0
    return r
def image(p, d, nom):
    m = re.match(r"data:image/(png|jpeg|webp);base64,(.+)", d, re.S)
    if not m: raise N.Erreur("Image non reconnue (PNG, JPEG ou WebP).")
    try: b = base64.b64decode(m[2], validate=True)
    except binascii.Error: raise N.Erreur("Image illisible.")
    if len(b) > 25e6: raise N.Erreur("Image trop lourde (25 Mo au plus).")
    f = nom+("" if nom.endswith(".png") else "."+m[1].replace("jpeg", "jpg")); os.makedirs(os.path.dirname(f"{p}/{f}"), exist_ok=True); open(f"{p}/{f}", "wb").write(b); return f
def post(a, d):
    if a == "nouveau": return dict(id=N.creer(d["nom"], d.get("dossier") or "Mes projets", d.get("cats") or "3d,impression"))
    if a == "dossier":
        q = d["quoi"]
        if q in ("renommer", "jeter"): agent.libre(d["dossier"])
        if q == "creer": return dict(nom=N.creer_dossier(d["nom"]))
        if q == "renommer": return dict(nom=N.renommer_dossier(d["dossier"], d["nom"]))
        if q == "jeter": N.jeter_dossier(d["dossier"]); return {}
        if q == "reprendre": return dict(id=N.reprendre(d["f"]))
        raise N.Erreur("Action inconnue.")
    if a == "connecter": agent.agents.connecter(d.get("agent") or agent.choisi(N.reglages().get("modele"))[0]); return {}
    if a == "installer": outils.installer(d["k"]); return {}
    if a == "place": return sauvegardes.menage(d["k"])
    if a == "importer":
        if not CHOISIR: raise N.Erreur("Glisse le fichier « .atelier » dans la fenêtre.")
        f = CHOISIR[0]("Ouvrir un projet reçu", "Projet Atelier (*.atelier)"); return partage.importer(f) if f else {}
    if a == "choisir": f = CHOISIR[1]("Où ranger tes projets ?") if CHOISIR else ""; return dict(f=f or "")
    if a == "maj": import miseajour; f = CHOISIR[0]("Ouvrir une mise à jour d'Atelier", "Atelier (*.run)") if CHOISIR else ""; return miseajour.appliquer(f) if f else {}
    if a == "depot": outils.ouvrir(outils.DEPOT+"/releases/latest"); return {}
    if a == "majretour": import miseajour; return miseajour.revenir()
    if a == "probleme": import miseajour; return miseajour.rapport(str(d.get("x") or ""), bool(d.get("ecrire")))
    if a == "arreter": return agent.arreter(d.get("id"), d.get("job"))
    if a == "attente": return agent.retirer(d["id"], d["n"])
    if a == "reglages":
        ok = ("imprimantes", "derniere", "modele", "fenetres", "carte", "theme", "texte", "langue", "limite", "notifications", "nom", "projets", "vu", "sauvegarde"); r = {**N.reglages(), **{k: v for k, v in d.items() if k in ok}}
        if d.get("projets"):
            q = os.path.realpath(os.path.expanduser(str(d["projets"]))); os.makedirs(q, exist_ok=True)
            if not os.access(q, os.W_OK): raise N.Erreur("Je ne peux pas écrire dans ce dossier.")
            r["projets"] = q
        if not re.fullmatch(r"(\d{0,9})", str(r.get("limite") or 0)): raise N.Erreur("La limite doit être un nombre.")
        os.makedirs(os.path.dirname(N.REGLAGES), exist_ok=True); N.ecrire_json(N.REGLAGES, r); [f(r) for f in SUR_REGLAGES]; return r
    i = d["id"]; p = N.chemin(i)
    if a == "sauver":
        if d["quoi"] not in ("croquis", "notes3d", "impression", "forces", "simu", "decoupe", "affiche", "meuble", "film", "video"): raise N.Erreur("Rien à enregistrer.")
        if d["quoi"] == "video": return enregistrer_video(p, d["data"])
        if "base" in d and abs(signe(p)["croquis.json"]-d["base"]) > .01: return dict(conflit=True)
        N.ecrire_json(f"{p}/{d['quoi']}.json", d["data"]); return signe(p)
    if a == "cats": N.changer_cats(p, d["cats"]); return {}
    if a == "taches": return N.tache(p, d["op"], d.get("i"), d.get("t"))
    if a in ("deplacer", "jeter"): agent.libre(i)
    if a == "deplacer": return dict(id=N.deplacer(i, d.get("nom"), d.get("dossier")))
    if a == "jeter": N.jeter(i); return {}
    if a == "favori": j = N.lire_json(p+"/projet.json"); j["favori"] = bool(d["oui"]); N.ecrire_json(p+"/projet.json", j); return {}
    if a == "message":
        if "rep" in d:
            import questions; questions.repondre(p, d["k"], d["rep"])
        else: N.dire(p, "toi", str(d["x"])[:4000])
        return N.suivi(p)
    if a == "image": return dict(src=image(p, d["data"], "images/%d" % (time.time()*1000)))
    if a == "vignette": image(p, d["data"], "vignette.png"); return {}
    if a == "envoyer":
        if d.get("png"): image(p, d["png"], "apercu.png")
        if d.get("x", "").strip(): N.dire(p, "toi", d["x"].strip()[:4000])
        return dict(x=f"Projet Atelier « {os.path.basename(i)} » : lis-le avec\npython3 \"{N.ICI}/atelier.py\" lire \"{i}\"\npuis fais ce que j'y demande.")
    if a == "partage":
        q, o = d["quoi"], d.get("o") or {}
        if q == "examiner": return partage.examiner(p, o)
        if q == "exporter": return partage.exporter(p, o)
        if q == "page": return partage.page(p, d)
        if q == "tout": return lancer(i, "Tout exporter", lambda av: partage.tout_exporter(p))
        if q == "croire": partage.croire(p); return {}
        if q == "montrer": outils.ouvrir(partage._sorties()); return {}
        raise N.Erreur("Action inconnue.")
    if a == "sauvegarde":
        if d["quoi"] == "faire": return dict(n=sauvegardes.sauver(p, str(d.get("x") or "À ta demande")))
        if d["quoi"] == "revenir": agent.libre(i); sauvegardes.revenir(p, d["n"]); return {}
        raise N.Erreur("Action inconnue.")
    if a not in ("favori", "message", "image", "vignette", "fichiers", "video"): N.confiance(p)
    if a == "video":
        q = d["quoi"]
        if q == "scruter": return dict(film=video.scruter(p), etat=video.etat(p))
        if q == "dossier": video.ouvrir(p, "medias"); return {}
        N.confiance(p)
        if q == "prendre": return video.prendre(p, d["de"], d["f"])
        if q == "kdenlive": return lancer(i, "Kdenlive", lambda av: (video.kdenlive(p, bool(d.get("forcer"))), video.ouvrir(p, "kdenlive"))[0])
        if q == "rouvrir": video.ouvrir(p, "kdenlive"); return {}
        if q == "rendre": return video.rendre(p, d["q"], bool(d.get("kd")))
        if q == "arreter": return video.stop()
        if q == "ouvrir": video.ouvrir(p, "video", str(d.get("q") or "haute")); return {}
        if q == "oublier":
            m = next((m for m in video.lire(p)["medias"] if m["id"] == d["m"]), None); c = N.RACINE+"/.corbeille/medias"; os.makedirs(c, exist_ok=True)
            if m and os.path.exists(f"{p}/medias/{m['f']}"): os.replace(f"{p}/medias/{m['f']}", f"{c}/{int(time.time())}-{m['f']}")
            return {}
        raise N.Erreur("Action inconnue.")
    if a == "freecad":
        if d["quoi"] == "ouvrir": freecad.ouvrir(p); return {}
        if d["quoi"] == "publier": return lancer(i, "Mise à jour depuis FreeCAD", lambda av: dict(v=freecad.version(p, "Modifiée dans FreeCAD")[0]))
        if d["quoi"] == "actualiser": return lancer(i, "Préparation des mesures", lambda av: freecad.actualiser(p, d["v"]))
        if d["quoi"] == "revenir": freecad.revenir(p, d["v"]); return lancer(i, "Retour à la version %d" % d["v"], lambda av: dict(v=freecad.version(p, "Retour à la version %d" % d["v"], plus=dict(de=int(d["v"])))[0]))
    if a == "cotes": return lancer(i, "La pièce se met à jour", lambda av: dict(v=freecad.changer(p, d["valeurs"])[0]))
    if a == "volume": return lancer(i, "Mise en volume", lambda av: trois.volume(p, d["d"]))
    if a == "modifier": return lancer(i, "Modification de la pièce", lambda av: trois.modifier(p, d["d"]))
    if a == "poser": return lancer(i, "Pose de la pièce", lambda av: trois.poser(p, d["d"]))
    if a == "controle": return lancer(i, "Recherche des pièces qui se touchent", lambda av: trois.controle(p))
    if a == "forces": return lancer(i, "Préparation du calcul", lambda av: trois.forces(p, d["d"], av))
    if a == "exporter":
        if d.get("ouvrir"): os.makedirs(p+"/exports", exist_ok=True); outils.ouvrir(p+"/exports"); return {}
        return plat.exporter(p, d["nom"], d["x"], d["fmt"])
    if a == "meuble3d": return lancer(i, "Meuble", lambda av: trois.operation(p, dict(quoi="meuble", P=d["P"][:300]), "Meuble depuis le plan"))
    if a == "elec":
        q = d["quoi"]
        if q == "sauver": m = elec.ecrire(p, d["m"]); return dict(montage=m, h=signe(p)["elec"])
        if q == "construire": return lancer(i, "Carte électronique", lambda av: elec.construire(p, av))
        if q == "lire": return lancer(i, "Lecture de la carte KiCad", lambda av: elec.kicad(p, "lire", av))
        if q == "fabrication": return lancer(i, "Fichiers de fabrication", lambda av: elec.fabrication(p, av))
        if q == "oublier": elec.composants.recevoir(p, {str(d["k"]): None}); return {}
        if q == "3d": return lancer(i, "Carte en 3D", lambda av: trois.carte(p))
        if q == "kicad":
            e = elec.etat(p); f = f"{p}/electronique/{elec.nom_f(p)}.kicad_pro"
            if not os.path.exists(f): raise N.Erreur("Fais d'abord la carte.")
            subprocess.Popen(["kicad", f], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return {}
        if q == "ouvrir": outils.ouvrir(elec.dossier(p)); return {}
        raise N.Erreur("Action inconnue.")
    if a == "scene":
        q = d["quoi"]
        if q == "refaire": return lancer(i, "Blender refait la scène", lambda av: dict(x=film.construire(p, "Refaite")))
        if q == "animer": film.construire(p, "", muet=True); return film.etat(p)
        if q == "rendre": return film.rendre(p, d["q"])
        if q == "arreter": return film.stop()
        if q in ("video", "blender", "dossier"): film.ouvrir(p, q, str(d.get("q") or "haute")); return {}
        raise N.Erreur("Action inconnue.")
    if a == "trancher": return lancer(i, "Préparation de l'impression", lambda av: bambu.preparer(p, d["r"], av))
    if a == "bambu": bambu.ouvrir(p); return {}
    if a == "claude":
        if d.get("png"): image(p, d["png"], "apercu.png")
        return agent.demander(i, str(d.get("x") or ""), N.reglages().get("modele", ""), str(d.get("ou") or "")[:20], bool(d.get("paral")))
    if a == "code":
        q, f = d["quoi"], d.get("f")
        if q == "ecrire": return fichiers.ecrire(p, f, d["x"], d.get("h"))
        if q == "nouveau": return fichiers.nouveau(p, f)
        if q == "jeter": fichiers.jeter(p, f); return {}
        if q == "sauver": return dict(n=fichiers.sauver(p, d.get("x") or "Sauvegarde"))
        if q == "revenir": fichiers.revenir(p, d["n"]); return {}
        if q == "executer": fichiers.executer(p, d["cmd"]); return {}
        if q == "carte": return lancer(i, "Envoi vers la carte", lambda av: televerser.carte(p, d, av))
        if q == "tel": return lancer(i, "Envoi vers le téléphone", lambda av: televerser.telephone(p, {**d, "quoi": d["fait"]}, av))
        if q == "carteoter": return dict(x=televerser.enlever_carte(str(d["k"])))
        if q == "installer": televerser.installer(p, {**d, "quoi": d["fait"]}); return {}
        if q == "navigateur": outils.ouvrir(fichiers.apercu(p)); return {}
        if q == "ouvrir": outils.ouvrir(fichiers.base(p)); return {}
        raise N.Erreur("Action inconnue.")
    if a == "fichiers": outils.ouvrir(p); return {}
    raise N.Erreur("Action inconnue.")
def enregistrer_video(p, x):
    """la timeline vient de l'écran, la liste des médias du disque"""
    with N.verrou(p, "video"):
        av = video.lire(p); C = {m["id"] for m in x.get("medias") or []}; x["medias"] = [m for m in av["medias"] if m["id"] in C or not m.get("absent")]; x = {k: v for k, v in x.items() if k in ("format", "ips", "medias", "pistes", "notes", "sous", "avant")}; N.ecrire_json(p+"/video.json", x)
    return signe(p)
SUR_REGLAGES = []; CHOISIR = []  # la fenêtre y met ses fonctions
def chercher(t):
    """dans les textes, notes, messages et noms de fichiers de tous les projets"""
    t = t.lower().strip(); R = []
    if len(t) < 2: return R
    for y in N.lister():
        p = f"{N.RACINE}/{y['id']}"; L = []
        try:
            for g in (N.lire_json(p+"/croquis.json") or {"pages": []})["pages"]:
                L += [("Croquis", g["nom"], z) for z in [g["nom"], *g.get("txt", "").split("\n"), *[f["s"] for f in g["formes"] if isinstance(f.get("s"), str)]]]
            L += [("Conversation", "", m["x"]) for m in N.suivi(p)["fil"]]; L += [("À faire", "", z["t"]) for z in N.taches(p)]
            if os.path.isdir(p+"/code"): L += [("Code", "", z["f"]) for z in fichiers.liste(p)]
            L += [("Montage", "", z["nom"]) for z in (N.lire_json(p+"/video.json") or {}).get("medias", [])]
        except (ValueError, KeyError, TypeError): continue
        for o, n, z in L:
            k = z.lower().find(t)
            if k >= 0: R.append(dict(id=y["id"], nom=y["nom"], o=o, pg=n, x=("…" if k > 40 else "")+z[max(0, k-40):k+80].replace("\n", " "))); break
        if len(R) > 40: break
    return R
def get(a, q):
    if a == "chercher": return chercher(q.get("t", ""))
    if a == "logiciels": outils.flatpak.cache_clear(); return outils.logiciels()
    if a == "agents": [agent.agents.oublier(k) for k in agent.agents.NOMS if "force" in q]; return agent.agents.liste()
    if a == "place": return sauvegardes.place()
    if a == "usage": G = agent.agents; return dict(jour=G.total(G.F_USAGE, time.strftime("%Y-%m-%d")), tout=G.total(G.F_USAGE), projet=G.total(N.chemin(q["id"])+"/.usage.json") if q.get("id") else None)
    if a == "apropos": import miseajour; return miseajour.apropos()
    if a == "sauvegardes": return [{k: v for k, v in r.items() if k in ("n", "h", "x")} for r in sauvegardes.liste(N.chemin(q["id"]))]
    if a == "programmes": return partage.programmes(N.chemin(q["id"]))
    if a == "ailleurs": return video.ailleurs(N.chemin(q["id"]))
    if a == "video": return video.etat(N.chemin(q["id"]))
    if a == "projets": return N.lister()
    if a == "dossiers": return dict(dossiers=N.dossiers(), corbeille=N.corbeille())
    if a == "claude": return dict(etat=agent.etats(), compte=agent.agents.connecte(agent.choisi(N.reglages().get("modele"))[0], "force" in q), agent=agent.choisi(N.reglages().get("modele"))[0], modele=N.reglages().get("modele", ""))
    if a == "reglages": return N.reglages()
    if a == "polices": return dict(L=plat.polices())
    if a == "elec": return (lambda p: dict(cata=elec.cata(p), formes={**N.lire_json(N.ICI+"/elec_formes.json"), **(N.lire_json(p+"/electronique/formes.json") or {})}, **elec.etat(p)))(N.chemin(q["id"]))
    if a == "biblio": return biblio.CATALOGUE
    if a == "scene": return film.etat(N.chemin(q["id"]))
    if a == "types": return N.CATS
    if a == "code": p = N.chemin(q["id"]); return dict(fichiers=fichiers.liste(p), historique=[{k: v for k, v in x.items() if k != "s"} for x in fichiers.historique(p)], commandes=fichiers.commandes(p))
    if a == "lirecode": return fichiers.lire(N.chemin(q["id"]), q["f"])
    if a == "travail": return agent.etats()
    if a == "appareils": return televerser.etat(N.chemin(q["id"]))
    if a == "apercu": p = N.chemin(q["id"]); N.confiance(p); return dict(url=fichiers.apercu(p))
    if a == "ouvrir": return ouvrir(q["id"])
    if a == "signe": return {**signe(N.chemin(q["id"])), "claude": agent.etats()}
    if a == "tache": return TACHE
    if a == "version": return N.lire_json(f"{N.chemin(q['id'])}/versions/{int(q['v'])}/meta.json")
    if a == "imprimantes": return dict(toutes=bambu.imprimantes(), miennes=bambu.mes_modeles(), priorites=bambu.PRIORITES, reglages=N.reglages())
    if a == "options": return bambu.options(q["imp"])
    raise N.Erreur("Demande inconnue.")
FICHIERS = re.compile(r"(versions/\d+/maillage\.bin|calcul/calcul\.bin|electronique/schema\.svg|impression/couches-\d+\.bin|images/\d+\.(png|jpg|webp)|film/scene\.(bin|json)|film/photos/\d+\.jpg|film/(apercu|images|apercu\.neuf|images\.neuf)/\d{5}\.jpg|medias/\.apercus/m\d+\.(webm|jpg|png)|montage/montage(-rapide)?\.mp4|vignette\.png|apercu\.png)")
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def rendre(self, b, t="application/json", c=200, calcul=False):
        if not isinstance(b, bytes): b = json.dumps(b, ensure_ascii=False).encode()
        self.send_response(c); self.send_header("Content-Type", t); self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-src http://127.0.0.1:*" if not calcul else "default-src 'none'; script-src 'self' 'unsafe-eval'; connect-src 'none'"); self.end_headers(); self.wfile.write(b)
    def sur(self, q): return self.headers.get("Host", "").split(":")[0] == "127.0.0.1" and hmac.compare_digest((self.headers.get("X-Cle") or q.get("cle", "")).encode(), CLE.encode())
    def faire(self, f):
        try: self.rendre(f())
        except N.Erreur as e: self.rendre(dict(erreur=str(e)), c=400)
        except (KeyError, ValueError, TypeError, IndexError) as e: traceback.print_exc(); self.rendre(dict(erreur="Demande incomplète."), c=400)
        except Exception as e: traceback.print_exc(); self.rendre(dict(erreur=f"{type(e).__name__}: {e}"), c=500)
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; f = u.path.strip("/") or "index.html"
        if f.startswith("api/"): return self.faire(lambda: get(f[4:], q)) if self.sur(q) else self.rendre({"erreur": "Accès refusé"}, c=403)
        if f == "fichier":
            if not self.sur(q) or not FICHIERS.fullmatch(q.get("f", "")): return self.rendre({"erreur": "Accès refusé"}, c=403)
            try: return self.morceau(N.chemin(q["id"])+"/"+q["f"], TYPE[q["f"].rsplit(".", 1)[-1]])
            except (OSError, N.Erreur): return self.rendre({"erreur": "Fichier absent"}, c=404)
        if re.fullmatch(r"[a-z0-9_]+\.(html|js|css|svg)", f) and os.path.exists(f"{N.ICI}/ui/{f}"): return self.rendre(open(f"{N.ICI}/ui/{f}", "rb").read(), TYPE[f.rsplit(".", 1)[-1]], calcul=f == "arduino.js")
        self.rendre({"erreur": "Absent"}, c=404)
    def morceau(self, f, t):
        """les vidéos se lisent par morceaux, pour pouvoir avancer et reculer"""
        n = os.path.getsize(f); m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not m or not any(m.groups()) or not n: return self.rendre(open(f, "rb").read(), t)
        a, b = (int(m[1]), int(m[2] or n-1)) if m[1] else (max(0, n-int(m[2])), n-1); b = min(b, n-1, a+(8 << 20))
        if a > b: self.send_response(416); self.send_header("Content-Range", f"bytes */{n}"); self.send_header("Content-Length", "0"); return self.end_headers()
        with open(f, "rb") as h: h.seek(a); x = h.read(b-a+1)
        self.send_response(206); [self.send_header(k, v) for k, v in (("Content-Type", t), ("Content-Length", str(len(x))), ("Content-Range", f"bytes {a}-{a+len(x)-1}/{n}"), ("Accept-Ranges", "bytes"), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"))]; self.end_headers(); self.wfile.write(x)
    def depot(self, u):
        """un gros fichier glissé dans la fenêtre : média d'un montage, ou projet reçu"""
        q = {k: v[0] for k, v in parse_qs(u.query).items()}; n = int(self.headers.get("Content-Length") or 0)
        if u.path == "/depot/media": p = N.chemin(q["id"]); N.confiance(p); return video.recevoir_fichier(p, q["nom"], self.rfile, n)
        if u.path != "/depot/projet" or not 0 < n < partage.MAXO: raise N.Erreur("Fichier refusé.")
        os.makedirs(N.RACINE, exist_ok=True); t = f"{N.RACINE}/.depot-{time.monotonic_ns()}"
        try:
            with open(t, "wb") as o:
                while n:
                    b = self.rfile.read(min(1 << 20, n))
                    if not b: raise N.Erreur("L'envoi a été coupé.")
                    o.write(b); n -= len(b)
            return partage.importer(t)
        finally: os.path.exists(t) and os.remove(t)
    def do_POST(self):
        u = urlparse(self.path)
        if u.path.startswith("/depot/"):
            self.close_connection = True
            return self.faire(lambda: self.depot(u)) if self.sur({}) else self.rendre({"erreur": "Accès refusé"}, c=403)
        b = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 40_000_000)); u = urlparse(self.path)
        if not self.sur({}): return self.rendre({"erreur": "Accès refusé"}, c=403)
        def f():
            q = u.path.removeprefix("/api/"); x = json.loads(b or b"{}")
            if q in ("importer", "choisir", "maj"): return post(q, x)  # attendent l'utilisateur : ne bloquent pas le reste
            with V: return post(q, x)
        self.faire(f)
def veiller():
    """toutes les 10 minutes, une sauvegarde des projets qui ont changé"""
    while True:
        time.sleep(600)
        for y in N.lister()[:6]:
            if time.time()-y["maj"] < 1300 and N.reglages().get("sauvegarde", True):
                try: sauvegardes.sauver(N.chemin(y["id"]), "Automatique", 540)
                except (OSError, ValueError, N.Erreur) as e: print("Sauvegarde :", e, flush=True)
def demarrer(port=0): os.makedirs(N.RACINE, exist_ok=True); threading.Thread(target=veiller, daemon=True).start(); s = ThreadingHTTPServer(("127.0.0.1", port), H); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start(); return s.server_address[1]
if __name__ == "__main__": print("http://127.0.0.1:%d/?cle=%s" % (demarrer(int(os.environ.get("PORT", 0))), CLE), flush=True); threading.Event().wait()
