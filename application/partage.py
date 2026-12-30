# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Un projet dans un seul fichier « .atelier », à envoyer ; et l'ouverture, prudente, de ceux que l'on reçoit."""
import base64, html, io, json, os, re, shutil, stat, time, zipfile
import noyau as N, outils, sauvegardes
JAMAIS = re.compile(r"(^|/)(\.claude\.json|\.agent\.json|\.lu\.json|\.occupe\.json|\.usage\.json|\.verrou-.*|\.tache\.json|\.resultat\.json|\.parti|.*\.tmp|.*\.abime|.*\.FCBak|.*\.lock|\.env.*)$|^travail/|^medias/\.apercus/|^film/(images|apercu)(\.neuf)?/|^\.demandes/")
CONV = re.compile(r"^(suivi|taches)\.json$"); HIST = re.compile(r"^historique/|^versions/"); VIDEO = re.compile(r"\.(mp4|mov|mkv|webm|avi)$", re.I)
SECRETS = (("clé privée", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY")), ("clé d'un service", re.compile(rb"\b(sk-[A-Za-z0-9_\-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_\-]{30,}|AKIA[0-9A-Z]{16}|xox[baprs]-[0-9A-Za-z\-]{20,})")),
 ("mot de passe", re.compile(rb"""(?i)\b(pass(word|wd|phrase)?|mot_?de_?passe|mdp|secret|api_?key|token|wifi_?pass\w*)\b["']?\s*[:=,]?\s*["'][^"'\s]{6,}["']""")), ("adresse e-mail", re.compile(rb"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")), ("dossier personnel", re.compile(rb"/home/[A-Za-z0-9._\-]+")))
TEXTE = re.compile(r"\.(json|jsonl|py|ino|h|hpp|c|cpp|js|ts|css|html?|md|txt|toml|ya?ml|qml|sh|svg|csv|ini|cfg|kicad_\w+|kdenlive)$", re.I)
MAXO, MAXN = 8*2**30, 60000
def choisis(p, o):
    V = N.versions(p)
    for k, q in sauvegardes.fichiers(p):
        if JAMAIS.search(k) or not o.get("conversation") and CONV.match(k) or not o.get("videos", True) and VIDEO.search(k): continue
        if not o.get("historique") and HIST.match(k) and not (V and k.startswith(f"versions/{V[-1]}/")): continue
        yield k, q
def examiner(p, o):
    """ce qui partirait : le poids, et ce qui ressemble à une information privée"""
    R, n, t = [], 0, 0
    for k, q in choisis(p, o):
        n += 1; s = os.path.getsize(q); t += s
        if TEXTE.search(k) and s < 5e6:
            b = open(q, "rb").read()
            for nom, r in SECRETS:
                m = r.search(b)
                if m and not (nom == "dossier personnel" and k.endswith((".json", ".kdenlive", ".jsonl"))): R.append(dict(f=k, quoi=nom, ligne=b[:m.start()].count(b"\n")+1))
    return dict(n=n, poids=t, alertes=R[:40])
def _sorties(): d = os.path.expanduser("~/Documents"); d = d if os.path.isdir(d) else os.path.expanduser("~"); d += "/Atelier partagé"; d = os.environ.get("ATELIER_PARTAGE", d); os.makedirs(d, exist_ok=True); return d
def _libre(nom, ext):
    f, k = f"{_sorties()}/{nom}{ext}", 2
    while os.path.exists(f): f = f"{_sorties()}/{nom} ({k}){ext}"; k += 1
    return f
def _neutre(b, p):
    """les chemins de ce PC n'ont rien à faire chez les autres"""
    return b.replace(p.encode(), b"PROJET").replace(json.dumps(p)[1:-1].encode(), b"PROJET").replace(os.path.expanduser("~").encode(), b"~")
def exporter(p, o):
    nom = os.path.basename(p); f = _libre(nom, ".atelier"); V = N.versions(p); j = N.lire_json(p+"/projet.json"); saute = set(o.get("sans") or [])
    with zipfile.ZipFile(f+".tmp", "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        z.writestr("atelier.json", json.dumps(dict(format=1, app=outils.VERSION, nom=nom, h=time.time(), auteur=str(o.get("auteur") or "")[:60]), ensure_ascii=False))
        for k, q in choisis(p, o):
            if k in saute: continue
            if k == "projet.json": z.writestr("projet/"+k, json.dumps({x: j[x] for x in ("cats", "cree", "commandes") if x in j}, ensure_ascii=False)); continue
            if TEXTE.search(k) and os.path.getsize(q) < 2e7: z.writestr("projet/"+k, _neutre(open(q, "rb").read(), p)); continue
            z.write(q, "projet/"+k, zipfile.ZIP_STORED if re.search(r"\.(mp4|webm|jpg|png|webp|zip|3mf|FCStd|mp3|ogg|flac|m4a)$", k, re.I) else None)
    os.replace(f+".tmp", f); return dict(f=f, nom=os.path.basename(f), poids=os.path.getsize(f))
def importer(f, dossier="Reçus"):
    """rien n'est exécuté ; le projet reste bloqué tant que l'utilisateur ne lui fait pas confiance"""
    try: z = zipfile.ZipFile(f)
    except (zipfile.BadZipFile, OSError): raise N.Erreur("Ce fichier n'est pas un projet Atelier, ou il est abîmé.")
    with z:
        try: e = json.loads(z.read("atelier.json")) if z.getinfo("atelier.json").file_size < 1e5 else None
        except (KeyError, ValueError): e = None
        if not isinstance(e, dict): raise N.Erreur("Ce fichier n'est pas un projet Atelier.")
        if int(e.get("format", 0)) > 1: raise N.Erreur("Ce projet vient d'une version plus récente d'Atelier. Mets d'abord l'app à jour.")
        L = [i for i in z.infolist() if i.filename != "atelier.json" and not i.is_dir()]; tot = sum(i.file_size for i in L)
        if len(L) > MAXN or tot > MAXO: raise N.Erreur("Ce projet est anormalement gros. Je ne l'ai pas ouvert.")
        if tot > shutil.disk_usage(N.RACINE).free*.9: raise N.Erreur("Il n'y a pas assez de place sur le disque.")
        vus = set()
        for i in L:
            n = i.filename; m = n.split("/")
            if not n.startswith("projet/") or "\\" in n or "\0" in n or n.startswith("/") or any(x in ("", ".", "..") for x in m) or len(n.encode()) > 700 or stat.S_ISLNK(i.external_attr >> 16) or n.lower() in vus: raise N.Erreur("Ce fichier contient un chemin interdit. Par prudence, je ne l'ai pas ouvert.")
            if i.file_size > 1e6 and i.file_size > 400*max(1, i.compress_size): raise N.Erreur("Ce fichier est piégé (compression anormale). Je ne l'ai pas ouvert.")
            vus.add(n.lower())
        if "projet/projet.json" not in vus: raise N.Erreur("Il manque le cœur du projet dans ce fichier.")
        nom = N.propre(e.get("nom") or os.path.basename(f).rsplit(".", 1)[0]); d = f"{N.RACINE}/{N.propre(dossier)}"; os.makedirs(d, exist_ok=True); q, k = f"{d}/{nom}", 2
        while os.path.exists(q): q = f"{d}/{nom} ({k})"; k += 1
        t = f"{N.RACINE}/.arrivee-{time.monotonic_ns()}"; os.makedirs(t)
        try:
            for i in L:
                c = i.filename[7:]
                if JAMAIS.search(c): continue
                s = t+"/"+c; os.makedirs(os.path.dirname(s), exist_ok=True)
                with z.open(i) as a, open(s, "xb") as b:  # jamais plus que la taille annoncée
                    r = i.file_size
                    while x := a.read(min(1 << 20, r+1)):
                        r -= len(x)
                        if r < 0: raise N.Erreur("Ce fichier ment sur sa taille. Je ne l'ai pas ouvert.")
                        b.write(x)
            for g in os.listdir(t):
                if g.endswith(".json"):
                    if not isinstance(json.load(open(f"{t}/{g}", encoding="utf-8")), dict): raise ValueError
            j = json.load(open(t+"/projet.json", encoding="utf-8")); c = N.trier(j.get("cats") or []) or ["autre"]
            N.ecrire_json(t+"/projet.json", dict(cree=time.time(), cats=c, recu=dict(h=time.time(), de=str(e.get("auteur") or "")[:60]), commandes=[dict(nom=str(x["nom"])[:40], cmd=str(x["cmd"])[:500]) for x in (j.get("commandes") or [])[:6]])); os.makedirs(t+"/versions", exist_ok=True); os.rename(t, q)
        except (ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile, UnicodeError): raise N.Erreur("Ce projet est abîmé. Je ne l'ai pas ouvert.")
        finally: shutil.rmtree(t, ignore_errors=True)
    return dict(id=os.path.relpath(q, N.RACINE))
def programmes(p):
    """ce qui pourrait s'exécuter dans un projet reçu, à montrer avant de faire confiance"""
    R = [k for k, _ in sauvegardes.fichiers(p) if k.endswith((".py", ".sh", ".js", ".ino", ".html"))]
    return dict(scripts=R[:60], n=len(R), commandes=(N.lire_json(p+"/projet.json") or {}).get("commandes", []), recu=(N.lire_json(p+"/projet.json") or {}).get("recu"))
def croire(p): j = N.lire_json(p+"/projet.json"); j["venu"] = j.pop("recu", None); N.ecrire_json(p+"/projet.json", j)
# ---------- tout ce qui sort du projet, réuni
def exports(p):
    R = []; V = N.versions(p)
    for k, q in sauvegardes.fichiers(p):
        if k.startswith(("exports/", "electronique/fabrication/")) or k in ("film/film.mp4", "film/film-rapide.mp4", "montage/montage.mp4", "impression/pret.gcode.3mf", "piece.FCStd"): R.append((k, q))
        elif V and k.startswith("versions/%d/" % V[-1]) and k.endswith((".stl", ".step", ".3mf")): R.append((k, q))
    return R
def tout_exporter(p):
    import freecad
    d = _libre(os.path.basename(p)+" - fichiers", ""); os.makedirs(d); V = N.versions(p)
    if V and not N.recu(p) and outils.present("freecad"): freecad.formats(p, V[-1], p+"/exports")
    E = exports(p)
    if not E: os.rmdir(d); raise N.Erreur("Il n'y a encore rien à exporter dans ce projet.")
    for k, q in E:
        s = f"{d}/{os.path.basename(k)}"; s = s if not os.path.exists(s) else f"{d}/{k.replace('/', ' - ')}"; shutil.copyfile(q, s)
    outils.ouvrir(d); return dict(f=d, n=len(E))
# ---------- une page à consulter sans l'app
def _data(f, t): return f"data:{t};base64,"+base64.b64encode(open(f, "rb").read()).decode()
def page(p, d):
    """une seule page web, sans Internet : images des croquis (envoyées par l'app), pièce 3D, photos et film"""
    e = html.escape; nom = os.path.basename(p); B = []; V = N.versions(p); S = []
    c = N.lire_json(p+"/croquis.json") or {"pages": []}
    for i in d.get("images", [])[:12]:
        if re.fullmatch(r"data:image/png;base64,[A-Za-z0-9+/=]+", str(i.get("d", ""))): B.append(f'<figure><img src="{i["d"]}" alt=""><figcaption>{e(str(i.get("nom", "")))}</figcaption></figure>')
    if V:
        v = f"{p}/versions/{V[-1]}"; m = N.lire_json(v+"/meta.json"); m = {k: m[k] for k in ("pieces",) if k in m}; js = "".join(open(f"{N.ICI}/ui/{f}.js", encoding="utf-8").read()+"\n" for f in ("commun", "vue3d")).replace("'use strict';", "")
        B.insert(0, '<div id="v3" class="v3"></div><p class="g">Fais tourner la pièce avec la souris ou le doigt.</p>'); S = [js, "const M_=%s,B_=Uint8Array.from(atob('%s'),c=>c.charCodeAt(0)).buffer;const v_=new Vue3D(document.getElementById('v3'));v_.surOutil=()=>{};setTimeout(()=>{v_.charger(M_,B_);v_.cadrer()},60);" % (json.dumps(m).replace("<", "\\u003c"), base64.b64encode(open(v+"/maillage.bin", "rb").read()).decode())]
    F = next((f"{p}/{f}" for f in ("montage/montage.mp4", "film/film.mp4", "film/film-rapide.mp4", "montage/montage-rapide.mp4") if os.path.exists(f"{p}/{f}")), None)
    if F and os.path.getsize(F) < 2e8: B.insert(0, f'<video controls playsinline src="{_data(F, "video/mp4")}"></video>')
    import film
    P = film.photos(p); B += [f'<figure><img src="{_data(p+"/film/photos/"+x["f"], "image/jpeg")}" alt=""><figcaption>{e(x["x"])}</figcaption></figure>' for x in P if x["v"] == P[-1]["v"]][:16]
    T = [f'<section><h2>{e(g["nom"])}</h2><p>{e(g["txt"]).replace(chr(10), "<br>")}</p></section>' for g in c["pages"] if g.get("txt", "").strip()]
    if not B and not T: raise N.Erreur("Ce projet est encore vide : il n'y a rien à montrer.")
    x = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'"><title>{e(nom)}</title><style>:root{{color-scheme:light dark;--b:#1570d6;--c:#c8562b;--l:#8884;--g:#8882;--p:#fff;--d:#777;--bt:#fff}}body{{font:17px/1.55 Inter,system-ui,sans-serif;max-width:1080px;margin:auto;padding:28px 18px}}h1{{font-size:30px}}img,video{{max-width:100%;border-radius:14px;display:block}}video{{width:100%;margin:18px 0}}figure{{margin:0}}.gr{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}}figcaption,.g{{opacity:.7;font-size:14.5px;padding:6px 2px}}.v3{{position:relative;height:min(68vh,620px);border-radius:14px;overflow:hidden;background:#8881}}canvas{{width:100%;height:100%;display:block;touch-action:none}}</style></head><body><h1>{e(nom)}</h1>{"".join(b for b in B if "<figure>" not in b)}<div class="gr">{"".join(b for b in B if "<figure>" in b)}</div>{"".join(T)}{"".join("<script>"+s.replace("</script", "<"+chr(92)+"/script")+"</script>" for s in S)}</body></html>"""
    f = _libre(nom, ".html"); open(f, "w", encoding="utf-8").write(x); return dict(f=f, nom=os.path.basename(f), poids=os.path.getsize(f))
