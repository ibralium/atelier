# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Impression 3D avec Bambu Studio : imprimantes, filaments, préparation et aperçu des couches.
Les listes viennent des profils de Bambu Studio lui-même : elles suivent ses mises à jour."""
import array, functools, glob, json, math, os, re, shutil, struct, subprocess, zipfile
import noyau as N, limite, outils
APP = "com.bambulab.BambuStudio"
CONF = os.path.expanduser(f"~/.var/app/{APP}/config/BambuStudio")
@functools.lru_cache(1)
def profils():
    """le dossier de profils le plus récent : celui téléchargé par Bambu Studio, sinon celui installé avec lui"""
    c = [CONF+"/system", os.path.expanduser("~/.config/BambuStudio/system"), "/usr/share/BambuStudio/profiles", "/opt/bambu-studio/resources/profiles"]
    r = subprocess.run(["flatpak", "info", "--show-location", APP], capture_output=True, text=True) if outils.ou("flatpak") else None
    if r and r.returncode == 0: c.append(r.stdout.strip()+"/files/share/BambuStudio/profiles")
    c = [(tuple(int(x) for x in re.findall(r"\d+", (N.lire_json(d+"/BBL.json") or {}).get("version", "0"))), d+"/BBL") for d in c if os.path.isdir(d+"/BBL/machine")]
    if not c: raise N.Erreur("Bambu Studio n'est pas installé, ou ses profils sont introuvables.")
    return max(c)[1]
@functools.lru_cache(None)
def brut(genre, nom): return N.lire_json(f"{profils()}/{genre}/{nom}.json")
def plat(genre, nom):
    """profil complet : Bambu Studio en ligne de commande ne suit pas les héritages tout seul"""
    d = brut(genre, nom)
    if d is None: raise N.Erreur(f"Profil introuvable : {nom}")
    r = plat(genre, d["inherits"]) if d.get("inherits") else {}
    for i in d.get("include", []): r.update({k: v for k, v in plat(genre, i).items() if k not in ("name", "type", "from", "instantiation", "setting_id")})
    r.update(d); return r
def mes_modeles():
    """imprimantes déjà choisies dans Bambu Studio (modèle seulement ; aucun identifiant de compte n'est lu)"""
    try:
        t = open(CONF+"/BambuStudio.conf", encoding="utf-8").read(); d = json.loads(t[:t.rindex("}")+1]); r = []
        for m in d.get("models", []): r += [f"{m['model']} {b} nozzle" for b in re.findall(r"[\d.]+", str(m.get("nozzle_diameter", "")))]
        return r
    except (OSError, ValueError, KeyError, TypeError): return []
@functools.lru_cache(1)
def imprimantes():
    r = []
    for f in glob.glob(profils()+"/machine/*nozzle.json"):
        d = N.lire_json(f)
        if d.get("instantiation") != "true": continue
        c = plat("machine", d["name"]); a = [tuple(float(v) for v in re.split("x", q)) for q in c["printable_area"]]; m = brut("machine", c["printer_model"]) or {}
        r.append(dict(nom=d["name"], modele=c["printer_model"].replace("Bambu Lab ", ""), buse=c["printer_variant"], plateau=[min(x for x, _ in a), min(y for _, y in a), max(x for x, _ in a), max(y for _, y in a)], hauteur=float(c.get("printable_height", 250)),
            tole=m.get("default_bed_type", "Textured PEI Plate"), interdit=[t for t in m.get("not_support_bed_type", "").split(";") if t]))
    return sorted(r, key=lambda x: (x["modele"], x["buse"] != "0.4", x["buse"]))
@functools.lru_cache(1)
def index():
    F, P = {}, {}
    for genre, X in (("filament", F), ("process", P)):
        for f in glob.glob(f"{profils()}/{genre}/*.json"):
            d = brut(genre, os.path.basename(f)[:-5])
            if d.get("instantiation") != "true": continue
            c = d.get("compatible_printers")
            if c is None: c = plat(genre, d["name"]).get("compatible_printers", [])
            for m in c: X.setdefault(m, []).append(d["name"])
    return F, P
TOLES = {"Textured PEI Plate": "PEI texturé", "Supertack Plate": "Cool Plate SuperTack", "Cool Plate": "Cool Plate", "Engineering Plate": "Engineering", "High Temp Plate": "PEI lisse / haute température"}
def options(nom):
    m = next((x for x in imprimantes() if x["nom"] == nom), None)
    if not m: raise N.Erreur("Imprimante inconnue : "+nom)
    F, P = index(); c = plat("machine", nom); h = {}
    for x in sorted(P.get(nom, []), key=lambda x: ("Standard" not in x, x)):
        q = re.match(r"([\d.]+)mm", x)
        if q: h.setdefault(float(q[1]), x)
    f = sorted(F.get(nom, []), key=lambda x: (not x.startswith("Bambu PLA"), not x.startswith("Bambu"), not x.startswith("Generic"), x))
    return dict(**m, couches=sorted(h), filaments=[[x, x.split(" @")[0]] for x in f], filament=(c.get("default_filament_profile") or [""])[0], toles=[[k, v] for k, v in TOLES.items() if k not in m["interdit"]], couche=float(re.match(r"[\d.]+", c.get("default_print_profile", "0.2"))[0]))
# valeurs proposées selon la priorité : [facteur de couche, parois, remplissage %, motif, couches pleines]
PRIORITES = dict(equilibre=[1, 2, 15, "grid", 4], solide=[1, 5, 40, "gyroid", 6], rapide=[1.4, 2, 10, "grid", 3], beau=[.6, 3, 15, "gyroid", 6], economie=[1.2, 2, 8, "lightning", 3], leger=[1, 2, 5, "gyroid", 3])

def lire_maillage(p, v):
    m = N.lire_json(f"{p}/versions/{v}/meta.json"); b = open(f"{p}/versions/{v}/maillage.bin", "rb").read(); r = {}
    for x in m["pieces"]:
        s = array.array("f"); o, k = x["sommets"]; s.frombytes(b[o:o+4*k]); t = array.array("I"); o, k = x["triangles"]; t.frombytes(b[o:o+4*k]); r[x["nom"]] = (s, t)
    return r
def stl(f, s, t, M):
    """écrit la pièce tournée (M : 9 nombres, par lignes) et renvoie la surface en porte-à-faux, en mm²"""
    P = [(M[0]*s[i]+M[1]*s[i+1]+M[2]*s[i+2], M[3]*s[i]+M[4]*s[i+1]+M[5]*s[i+2], M[6]*s[i]+M[7]*s[i+1]+M[8]*s[i+2]) for i in range(0, len(s), 6)]; z0 = min(P[i][2] for i in t); vide = 0
    with open(f, "wb") as h:
        h.write(b"\0"*80+struct.pack("<I", len(t)//3))
        for i in range(0, len(t), 3):
            a, b, c = P[t[i]], P[t[i+1]], P[t[i+2]]; u = [b[k]-a[k] for k in range(3)]; w = [c[k]-a[k] for k in range(3)]
            x = (u[1]*w[2]-u[2]*w[1], u[2]*w[0]-u[0]*w[2], u[0]*w[1]-u[1]*w[0]); l = math.hypot(*x)
            if l and x[2]/l < -.72 and min(a[2], b[2], c[2]) > z0+.4: vide += l/2
            h.write(struct.pack("<12fH", *(k/(l or 1) for k in x), *a, *b, *c, 0))
    return vide
def preparer(p, r, avance=lambda t: None):
    o = options(r["imprimante"]); v = r.get("version") or (N.versions(p) or [0])[-1]
    if not v: raise N.Erreur("Il n'y a pas encore de pièce à imprimer.")
    d = p+"/impression"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); M = lire_maillage(p, v); ident = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    avance("Mise en place des pièces"); F, vide = [], 0
    for k, x in enumerate(r["pieces"]):
        if x["nom"] not in M: raise N.Erreur("Pièce absente de cette version : "+x["nom"])
        f = f"{d}/{k+1} {re.sub(r'[^A-Za-z0-9_-]', '_', x['nom'])}.stl"; w = stl(f, *M[x["nom"]], x.get("rot") or ident); vide += w; F += [f]*max(1, min(50, int(x.get("nb", 1))))
    if not F: raise N.Erreur("Choisis au moins une pièce.")
    _, Pr = index(); H = {}
    for x in sorted(Pr.get(o["nom"], []), key=lambda x: ("Standard" not in x, x)):
        q = re.match(r"([\d.]+)mm", x)
        if q: H.setdefault(float(q[1]), x)
    couche = min(H, key=lambda h: abs(h-float(r["couche"]))); m, q, f = plat("machine", o["nom"]), plat("process", H[couche]), plat("filament", r["filament"])
    sup = r.get("supports", "auto"); oui = sup == "oui" or (sup == "auto" and vide > 40)
    regle = dict(wall_loops=int(r["parois"]), sparse_infill_density=f"{int(r['remplissage'])}%", sparse_infill_pattern=r["motif"], top_shell_layers=int(r["pleines"]), bottom_shell_layers=max(3, int(r["pleines"])-1), enable_support=int(oui),
        support_type="tree(auto)", brim_type={"auto": "auto_brim", "oui": "outer_only", "non": "no_brim"}[r.get("bordure", "auto")], curr_bed_type=r.get("tole") or o["tole"])
    for k, x in regle.items(): q[k] = [str(x)]*len(q[k]) if isinstance(q.get(k), list) else str(x)
    for x, nom in ((m, "machine"), (q, "process"), (f, "filament")): x.pop("inherits", None); x.pop("include", None); x["from"] = "system"; N.ecrire_json(f"{d}/{nom}.json", x)
    avance("Bambu Studio prépare les couches")
    code, s = limite.lancer(["timeout", "600", *outils.programme("bambu", ["--load-settings", f"{d}/machine.json;{d}/process.json", "--load-filaments", f"{d}/filament.json", "--ensure-on-bed", "--arrange", "1", "--slice", "0", "--export-3mf", "pret.gcode.3mf", "--outputdir", d]+F)], go=6, cwd=d)
    j = N.lire_json(d+"/result.json", {}); g = d+"/plate_1.gcode"
    if code or j.get("return_code") or not os.path.exists(g): raise N.Erreur("Bambu Studio refuse : "+(j.get("error_string") or s.strip()[-250:] or f"code {code}"))
    G = sorted(glob.glob(d+"/plate_*.gcode"), key=lambda x: int(re.search(r"(\d+)\.gcode", x)[1])); L = []
    for k, g in enumerate(G): avance(f"Lecture de l'aperçu, plateau {k+1} sur {len(G)}"); L.append(apercu(g, f"{d}/couches-{k+1}.bin")); os.remove(g)
    e = dict(duree=sum(secondes(q["duree"]) for q in L), poids=round(sum(q["poids"] for q in L), 1), metres=round(sum(q["metres"] for q in L), 2), modele=L[0]["modele"], plaques=L)
    if not all(q["poids"] for q in L) or e["modele"] != m["printer_model"]: raise N.Erreur("Les réglages de l'imprimante n'ont pas été pris en compte ; le fichier n'est pas utilisable.")
    x = dict(ok=True, version=v, imprimante=o["nom"], couche=couche, supports=oui, vide=round(vide), plateaux=len(L), fichier="impression/pret.gcode.3mf", reglages=regle, **e)
    for y in [*set(F), d+"/machine.json", d+"/process.json", d+"/filament.json", d+"/result.json"]: os.path.exists(y) and os.remove(y)
    N.ecrire_json(d+"/bilan.json", x); return x
def secondes(t): return sum(int(n)*{"d": 86400, "h": 3600, "m": 60, "s": 1}[u] for n, u in re.findall(r"(\d+)([dhms])", t))
TYPES = {"Outer wall": 0, "Inner wall": 1, "Overhang wall": 1, "Sparse infill": 2, "Internal solid infill": 3, "Bottom surface": 3, "Top surface": 4, "Bridge": 3, "Support": 5, "Support interface": 5, "Support transition": 5, "Brim": 6, "Skirt": 6}
def apercu(g, sortie):
    """trajets d'extrusion → lignes (x1 y1 z x2 y2 z), rangées par couche et par type"""
    e = dict(duree="", poids=0, metres=0, modele=""); couches, x, y, z, t = [], 0., 0., 0., 7; T = [array.array("f") for _ in range(8)]; dedans = False; total = 0
    def clore():
        if any(T): couches.append([z, [a[:] for a in T]]); [a.__delitem__(slice(None)) for a in T]
    for L in open(g, encoding="utf-8", errors="replace"):
        c = L[0]
        if c == ";":
            if L.startswith("; FEATURE: "): t = TYPES.get(L[11:].strip(), 7)
            elif L.startswith("; CHANGE_LAYER"): clore(); dedans = True
            elif L.startswith("; Z_HEIGHT: "): z = float(L[12:])
            elif "total estimated time: " in L: e["duree"] = L.split("total estimated time: ")[1].strip()
            elif L.startswith("; total filament weight [g] :"): e["poids"] = round(sum(float(k) for k in L.split(":")[1].split(",")), 1)
            elif L.startswith("; total filament length [mm] :"): e["metres"] = round(sum(float(k) for k in L.split(":")[1].split(","))/1000, 2)
            elif L.startswith("; printer_model = "): e["modele"] = L[18:].strip()
        elif c == "G" and L[1:3] in ("0 ", "1 ", "2 ", "3 "):
            a = {k[0]: k[1:] for k in L.split(";")[0].split()[1:]}
            try: nx, ny, E = float(a.get("X", x)), float(a.get("Y", y)), float(a.get("E", 0))
            except ValueError: continue
            if dedans and t < 7 and E > 0 and (nx != x or ny != y or "I" in a):
                A = T[t]
                if L[1] in "01": A.extend((x, y, z, nx, ny, z)); total += 1
                else:
                    cx, cy = x+float(a.get("I", 0)), y+float(a.get("J", 0)); r = math.hypot(x-cx, y-cy); u, w = math.atan2(y-cy, x-cx), math.atan2(ny-cy, nx-cx)
                    if L[1] == "3" and w <= u+1e-6: w += 2*math.pi
                    if L[1] == "2" and w >= u-1e-6: w -= 2*math.pi
                    k = max(1, min(64, int(abs(w-u)*math.sqrt(r)/.35))); px, py = x, y; total += k
                    for i in range(1, k+1):
                        q = u+(w-u)*i/k; qx, qy = cx+r*math.cos(q), cy+r*math.sin(q); A.extend((px, py, z, qx, qy, z)); px, py = qx, qy
            x, y = nx, ny
    clore(); leger = total > 1500000; I = []; o = 0
    with open(sortie, "wb") as h:
        for z, C in couches:
            l = [round(z, 3)]
            for k, a in enumerate(C[:7]):
                if leger and k in (1, 2): a = array.array("f")
                a.tofile(h); l.append(len(a)//6); o += len(a)
            I.append(l)
    e["couches"] = I; e["leger"] = leger; return e
def ouvrir(p):
    f = p+"/impression/pret.gcode.3mf"
    if not os.path.exists(f): raise N.Erreur("Prépare d'abord l'impression.")
    outils.ouvre_prog("bambu", f)
