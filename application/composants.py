# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Composants créés pour un projet : electronique/composants.json, contrôlés puis mêlés au catalogue."""
import glob, os, re
import noyau as N, limite
FP = "/usr/share/kicad/footprints"
COMME = "led ws2812 bande oled lcd bouton pot ldr dht ds18b20 pir ultrason bme280 servo relais buzzer moteur mosfet npn resistance condo chimique diode".split()
def persos(p): return N.lire_json(p+"/electronique/composants.json") or {}
def pastilles(emp):
    l, n = emp.split(":", 1); f = f"{FP}/{l}.pretty/{n}.kicad_mod"
    if not re.fullmatch(r"[\w.+-]+", l) or "/" in n or not os.path.exists(f): raise N.Erreur(f"empreinte inconnue « {emp} ». Cherche avec : empreintes mot mot")
    return sorted({int(x) for x in re.findall(r'\(pad "(\d+)"', open(f, encoding="utf-8").read())})
def chercher(mots):
    if len(mots) == 1 and ":" in mots[0]: P = pastilles(mots[0]); return f"{mots[0]} : {len(P)} pastilles, numéros {' '.join(map(str, P[:60]))}"
    M = [m.lower() for m in mots]; L = sorted((f"{os.path.basename(os.path.dirname(f))[:-7]}:{os.path.basename(f)[:-10]}" for f in glob.iglob(FP+"/*/*.kicad_mod")), key=len); R = [x for x in L if all(m in x.lower() for m in M)]
    return "\n".join(R[:40])+(f"\n… {len(R)-40} autres : précise" if len(R) > 40 else "") if R else "Aucune empreinte. Essaie d'autres mots (en anglais)."
def valider(k, c, base):
    E = lambda t: N.Erreur(f"{k} : {t}")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", k): raise N.Erreur(f"clé « {k} » : minuscules, chiffres et _ seulement")
    if k in base: raise E("ce nom est déjà pris par le catalogue")
    if not isinstance(c, dict): raise E("il faut un objet")
    num = lambda n, d, a, b: min(b, max(a, float(c.get(n) if c.get(n) is not None else d)))
    try:
        P = [str(x) for x in (sum(c["rangs"], []) if c.get("rangs") else c.get("pins") or [])]
        if not 1 <= len(P) <= 80 or len(set(P)) < len(P) or any(not re.fullmatch(r"[^\s.]{1,10}", x) for x in P): raise E("« pins » : 1 à 80 broches, noms tous différents, sans espace ni point")
        r = dict(nom=str(c.get("nom") or k)[:40], f="Mes composants", pins=P, lettre=re.sub(r"[^A-Z]", "", str(c.get("lettre") or "U").upper())[:3] or "U", z=num("z", 8, .5, 80), perso=1)
        for x in ("val", "champ", "note"):
            if c.get(x): r[x] = str(c[x])[:120]
        if c.get("emp"):
            n = pastilles(str(c["emp"])); r["emp"] = str(c["emp"])
            if any(i not in n for i in range(1, len(P)+1)): raise E(f"l'empreinte a les pastilles {n[:40]} et le composant {len(P)} broches")
        elif c.get("rangs"):
            if len(c["rangs"]) != 2 or not all(c["rangs"]): raise E("« rangs » : deux listes, gauche et droite, de haut en bas")
            e = num("ecart", 15.24, 2.54, 120); r.update(rangs=[[str(x) for x in L] for L in c["rangs"]], ecart=e, w=num("w", e+2.6, e+2, 150), h=num("h", 2.54*max(map(len, c["rangs"]))+1, 2.54*max(map(len, c["rangs"])), 200))
        else: r.update(barre=1, w=num("w", 2.54*len(P)+1, 2.54*len(P), 200), h=num("h", 5, 3, 200))
        if c.get("comme"):
            t = str(c["comme"]); b = c.get("broches") or {}
            if t not in COMME: raise E("« comme » : un de ceux-ci : "+" ".join(COMME))
            b = {q: str(b.get(q, q)) for q in base[t]["pins"]}; faux = [f"{q} → {x}" for q, x in b.items() if x not in P and q not in ("NC", "DOUT")]
            if faux: raise E(f"« broches » doit relier chaque broche de {t} à une broche du composant ; à corriger : "+", ".join(faux))
            r.update(comme=t, broches={q: x for q, x in b.items() if x in P}); r.setdefault("val", base[t].get("val", "")) if base[t].get("val") else None
        if c.get("num"):
            r["num"] = {str(a): int(b) for a, b in c["num"].items()}
            if set(r["num"])-set(P): raise E("« num » cite des broches absentes")
            r["v"] = num("v", 3.3, 1.8, 5)
            for x in ("sda", "scl", "led", "inv", "avr"):
                if c.get(x) is not None: r[x] = int(c[x])
    except (TypeError, ValueError, KeyError, AttributeError) as e: raise E(f"valeur illisible ({e})")
    return r
def recevoir(p, x):
    """ajoute, remplace ou enlève (null) des composants, puis demande leur forme à KiCad"""
    import elec
    if not isinstance(x, dict) or not x: raise N.Erreur("il faut un objet { clé : composant }")
    A = persos(p); neuf = dict(A)
    for k, c in x.items():
        if c is None:
            if any(q["type"] == k for q in elec.montage(p)["composants"]): raise N.Erreur(f"« {A.get(k, {}).get('nom', k)} » est utilisé dans le montage : retire-le d'abord.")
            neuf.pop(k, None)
        else: neuf[k] = valider(k, c, elec.CATA)
    for c in elec.montage(p)["composants"]:  # un composant posé garde ses broches reliées
        if c["type"] in x and x[c["type"]]:
            pris = {q.split(".", 1)[1] for b in elec.montage(p)["liens"].values() for q in b if q.split(".", 1)[0] == c["ref"]}-set(neuf[c["type"]]["pins"])
            if pris: raise N.Erreur(f"{c['ref']} est déjà relié par {', '.join(sorted(pris))} : garde ces broches")
    d = elec.dossier(p); fo = {k: v for k, v in (N.lire_json(d+"/formes.json") or {}).items() if k in neuf and k not in x}; F = [k for k in neuf if k not in fo]
    if F:
        t, r = d+"/.tache.json", d+"/.resultat.json"
        if os.path.exists(r): os.remove(r)
        N.ecrire_json(t, dict(quoi="formes", dossier=d, nom="f", types=F, montage={"composants": [], "liens": {}}, cata=neuf)); _, s = limite.lancer(["timeout", "90", "python3", N.ICI+"/elec_kicad.py", t], go=4); R = N.lire_json(r)
        for f in (t, r):
            if os.path.exists(f): os.remove(f)
        if not R or not R["ok"]: raise N.Erreur("KiCad : "+(R["erreur"] if R else s.strip()[-250:]))
        fo.update(R["formes"])
    N.ecrire_json(d+"/formes.json", fo); N.ecrire_json(d+"/composants.json", neuf); return neuf
AIDE = """travail/composants.json : { "clé" : composant, … } ; null enlève. Une clé en minuscules, ensuite utilisée comme « type » dans le montage.
Boîtier, au choix :
  "emp":"Bibliothèque:Empreinte" et "pins":["VCC","OUT",…]   empreinte KiCad ; la 1re broche est la pastille 1, etc. Cherche avec : empreintes sot 223   puis vérifie : empreintes Lib:Nom
  "rangs":[["gauche haut",…],["droite haut",…]], "ecart":15.24, "w":18, "h":25   module sur deux rangées au pas de 2,54 mm (dimensions en mm)
  "pins":[…] seul (avec "w","h")   une rangée de broches au pas de 2,54 mm
Aussi : "nom", "lettre" (repère : U, D, Q, J…), "z" hauteur en mm, "val" et "champ" (valeur modifiable et son nom), "note".
Simulation : "comme":"led" et "broches":{"A":"ANODE","K":"CATHODE"} (broche du modèle → broche du composant) le fait réagir comme ce modèle : """+" ".join(COMME)+""". Sans « comme », il est posé et câblé mais reste inerte en simulation : dis-le.
Carte programmable : "num":{"IO4":4,…} (broche → numéro dans le code), "v":3.3, "sda","scl","led".
Exemple : {"tmp36":{"nom":"Température TMP36","emp":"Package_TO_SOT_THT:TO-92_Inline","pins":["VCC","OUT","GND"],"lettre":"U","z":5}}
Prends les broches et les dimensions dans la fiche technique si l'utilisateur la donne ; sinon dis que c'est à vérifier avant de fabriquer."""
