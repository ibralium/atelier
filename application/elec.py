# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Électronique : catalogue de composants, montage (electronique/montage.json), échanges avec KiCad."""
import json, os, re, shutil, subprocess, time
import noyau as N, limite, composants
def _mod(nom, g, d, ecart, w, h, z=4, **k): return dict(nom=nom, f="Cartes", pins=g+d, rangs=[g, d], ecart=ecart, w=w, h=h, z=z, lettre="U", **k)
def _bar(nom, pins, f, **k): return dict(nom=nom, f=f, pins=pins, barre=1, **{"lettre": "J", "z": 8, "w": 2.54*len(pins)+1, "h": 5, **k})
def _emp(nom, pins, f, emp, lettre, z, **k): return dict(nom=nom, f=f, pins=pins, emp=emp, lettre=lettre, z=z, **k)
# broche → numéro utilisé dans le code
_n = lambda *a: {x: int(re.sub(r"\D", "", x)) for x in a}
_eg, _ed = "EN VP VN D34 D35 D32 D33 D25 D26 D27 D14 D12 D13 GND VIN".split(), "D23 D22 TX0 RX0 D21 D19 D18 D5 TX2 RX2 D4 D2 D15 GND2 3V3".split()
_cg, _cd = "5V GND 3V3 IO4 IO3 IO2 IO1 IO0".split(), "IO5 IO6 IO7 IO8 IO9 IO10 IO20 IO21".split()
_ng, _nd = "D13 3V3 AREF A0 A1 A2 A3 A4 A5 A6 A7 5V RST GND VIN".split(), "D12 D11 D10 D9 D8 D7 D6 D5 D4 D3 D2 GND2 RST2 RX0 TX1".split()
_pg = "GP0 GP1 GND GP2 GP3 GP4 GP5 GND2 GP6 GP7 GP8 GP9 GND3 GP10 GP11 GP12 GP13 GND4 GP14 GP15".split(); _pd = "VBUS VSYS GND5 3V3EN 3V3 VREF GP28 AGND GP27 GP26 RUN GP22 GND6 GP21 GP20 GP19 GP18 GND7 GP17 GP16".split()
CATA = {
 "esp32": _mod("ESP32 DevKit", _eg, _ed, 25.4, 28.3, 51.5, num={**_n(*[x for x in _eg+_ed if x[0] == "D"]), "VP": 36, "VN": 39, "TX0": 1, "RX0": 3, "TX2": 17, "RX2": 16}, v=3.3, sda=21, scl=22, led=2),
 "c3": _mod("ESP32-C3 Super Mini", _cg, _cd, 15.24, 18, 22.5, num=_n(*[x for x in _cg+_cd if x[:2] == "IO"]), v=3.3, sda=8, scl=9, led=8, inv=1),
 "nano": _mod("Arduino Nano", _ng, _nd, 15.24, 17.8, 43.2, num={**_n(*[x for x in _ng+_nd if x[0] == "D"]), **{"A%d" % k: 14+k for k in range(8)}, "RX0": 0, "TX1": 1}, v=5, sda=18, scl=19, led=13, avr=1),
 "pico": _mod("Raspberry Pi Pico", _pg, _pd, 17.78, 21, 51, num=_n(*[x for x in _pg+_pd if x[:2] == "GP"]), v=3.3, sda=4, scl=5, led=25),
 "led": _emp("LED 5 mm", ["K", "A"], "Lumière", "LED_THT:LED_D5.0mm", "D", 8.6, val="rouge", vals=["rouge", "vert", "bleu", "jaune", "blanc", "orange"]),
 "ws2812": _emp("LED couleur WS2812B", ["5V", "DOUT", "GND", "DIN"], "Lumière", "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", "D", 1.6),
 "bande": _bar("Bande de LED WS2812B", ["GND", "DIN", "5V"], "Lumière", val="8", champ="Nombre de LED"),
 "oled": _bar("Écran OLED 128×64 (I²C)", ["GND", "VCC", "SCL", "SDA"], "Affichage", w=27.3, h=27.8, z=11, lettre="DS"),
 "lcd": _bar("Écran LCD 16×2 (I²C)", ["GND", "VCC", "SDA", "SCL"], "Affichage", lettre="DS"),
 "bouton": _emp("Bouton poussoir", ["1", "2"], "Commande", "Button_Switch_THT:SW_PUSH_6mm", "SW", 5),
 "pot": _emp("Potentiomètre", ["1", "C", "3"], "Commande", "Potentiometer_THT:Potentiometer_Bourns_3386P_Vertical", "RV", 9, val="10k"),
 "ldr": _emp("Capteur de lumière (LDR)", ["1", "2"], "Capteurs", "OptoDevice:R_LDR_5.1x4.3mm_P3.4mm_Vertical", "R", 4),
 "dht": _bar("Température et humidité DHT22", ["VCC", "DATA", "NC", "GND"], "Capteurs", lettre="U"),
 "ds18b20": _emp("Température DS18B20", ["GND", "DATA", "VCC"], "Capteurs", "Package_TO_SOT_THT:TO-92_Inline_Wide", "U", 5),
 "pir": _bar("Détecteur de mouvement PIR", ["VCC", "OUT", "GND"], "Capteurs", lettre="U"),
 "ultrason": _bar("Distance HC-SR04", ["VCC", "TRIG", "ECHO", "GND"], "Capteurs", lettre="U"),
 "bme280": _bar("Module I²C (BME280, MPU6050…)", ["VCC", "GND", "SCL", "SDA"], "Capteurs", lettre="U"),
 "servo": _bar("Servomoteur", ["GND", "5V", "SIG"], "Action"), "relais": _bar("Module relais", ["VCC", "GND", "IN"], "Action", lettre="K"),
 "buzzer": _emp("Buzzer", ["+", "-"], "Action", "Buzzer_Beeper:Buzzer_12x9.5RM7.6", "BZ", 9.5),
 "moteur": _bar("Moteur ou ventilateur", ["+", "-"], "Action", lettre="M"),
 "mosfet": _emp("MOSFET IRLZ44N", ["G", "D", "S"], "Base", "Package_TO_SOT_THT:TO-220-3_Vertical", "Q", 19), "npn": _emp("Transistor 2N2222", ["E", "B", "C"], "Base", "Package_TO_SOT_THT:TO-92_Inline_Wide", "Q", 5),
 "resistance": _emp("Résistance", ["1", "2"], "Base", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R", 2.5, val="330", champ="Valeur (Ω)"),
 "condo": _emp("Condensateur 100 nF", ["1", "2"], "Base", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm", "C", 5, val="100n"), "chimique": _emp("Condensateur chimique", ["+", "-"], "Base", "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", "C", 11, val="100u"),
 "diode": _emp("Diode 1N4007", ["K", "A"], "Base", "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "D", 2.7),
 "bornier": _emp("Bornier d’alimentation", ["+", "-"], "Base", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", "J", 10, val="5V"),
 "broches": _bar("Rangée de broches", ["1", "2", "3", "4"], "Base")}
def dossier(p): d = p+"/electronique"; os.makedirs(d, exist_ok=True); return d
def nom_f(p): return re.sub(r"[^\w-]+", "_", os.path.basename(p)).strip("_") or "carte"
def montage(p): return N.lire_json(p+"/electronique/montage.json") or {"composants": [], "liens": {}, "carte": None}
def cata(p): return {**CATA, **composants.persos(p)}
def valider(m, CATA=CATA):
    """remet d'aplomb un montage écrit à la main ou par Claude ; refuse ce qui n'existe pas"""
    C, vus = [], set()
    for c in m.get("composants", []):
        t = c.get("type")
        if t not in CATA: raise N.Erreur(f"composant inconnu « {t} ». Connus : "+" ".join(CATA))
        r = str(c.get("ref") or "")
        if not re.fullmatch(r"[A-Za-z]{1,3}\d{1,3}", r) or r in vus: k = 1; r = next(CATA[t]["lettre"]+str(k) for k in range(1, 999) if CATA[t]["lettre"]+str(k) not in vus and not any(x.get("ref") == CATA[t]["lettre"]+str(k) for x in m["composants"]))
        vus.add(r); C.append({**{k: v for k, v in c.items() if k in ("x", "y", "r", "sx", "sy", "nom")}, "ref": r, "type": t, "val": str(c.get("val") or CATA[t].get("val", ""))})
    P = {c["ref"]+"."+q for c in C for q in CATA[c["type"]]["pins"]}; L, pris = {}, {}
    for n, b in (m.get("liens") or {}).items():
        n = re.sub(r"[^\w+.-]", "_", str(n))[:30] or "FIL"
        for q in dict.fromkeys(b):
            if q not in P:
                r = q.split(".")[0]; t = next((c["type"] for c in C if c["ref"] == r), None); raise N.Erreur(f"broche inconnue « {q} ». "+(f"Broches de {r} : "+" ".join(CATA[t]["pins"]) if t else "Ce composant n'existe pas."))
            if q in pris and pris[q] != n: raise N.Erreur(f"la broche {q} est à la fois dans {pris[q]} et {n}")
            pris[q] = n; L.setdefault(n, []).append(q)
    k = m.get("carte"); return {"composants": C, "liens": {n: b for n, b in L.items() if b}, "carte": k if isinstance(k, dict) else None, "pose": m.get("pose")}
def ecrire(p, m): m = valider(m, cata(p)); N.ecrire_json(dossier(p)+"/montage.json", m); return m
def kicad(p, quoi, av=None, **k):
    d = dossier(p); t = d+"/.tache.json"; r = d+"/.resultat.json"
    if os.path.exists(r): os.remove(r)
    N.ecrire_json(t, dict(quoi=quoi, dossier=d, nom=nom_f(p), montage=montage(p), cata=cata(p), **k)); av and av("KiCad travaille")
    code, s = limite.lancer(["timeout", "240", "python3", N.ICI+"/elec_kicad.py", t], go=4); x = N.lire_json(r)
    for f in (t, r):
        if os.path.exists(f): os.remove(f)
    if not x: raise N.Erreur("KiCad n'a pas répondu : "+s.strip()[-250:])
    if not x["ok"]: raise N.Erreur(x["erreur"])
    N.ecrire_json(d+"/vue.json", {**x["vue"], "h": os.path.getmtime(f"{d}/{nom_f(p)}.kicad_pcb")}); return x["vue"]
def construire(p, av=None):
    if not montage(p)["composants"]: raise N.Erreur("Ajoute d'abord des composants.")
    return kicad(p, "construire", av)
def etat(p):
    d = p+"/electronique"; f = f"{d}/{nom_f(p)}.kicad_pcb"; v = N.lire_json(d+"/vue.json"); return dict(montage=montage(p), vue=v, carte=os.path.exists(f), change=bool(v) and os.path.exists(f) and os.path.getmtime(f) > v.get("h", 0)+1, schema=os.path.exists(d+"/schema.svg"), exports=sorted(os.listdir(d+"/fabrication")) if os.path.isdir(d+"/fabrication") else [])
def cli(*a, cwd=None):
    r = subprocess.run(["timeout", "90", "kicad-cli", *a], cwd=cwd, capture_output=True, text=True)
    if r.returncode not in (0, 5): raise N.Erreur("KiCad : "+(r.stderr or r.stdout).strip()[-250:])
def fabrication(p, av=None):
    """fichiers à envoyer à un fabricant de circuits, dans electronique/fabrication"""
    d = dossier(p); n = nom_f(p); f = d+"/fabrication"; g = f+"/gerbers"
    if not os.path.exists(f"{d}/{n}.kicad_pcb"): raise N.Erreur("Fais d'abord la carte.")
    shutil.rmtree(f, ignore_errors=True); os.makedirs(g)
    cli("pcb", "export", "gerbers", "-o", g+"/", f"{d}/{n}.kicad_pcb"); cli("pcb", "export", "drill", "-o", g+"/", f"{d}/{n}.kicad_pcb"); shutil.make_archive(f"{f}/{n}-gerbers", "zip", g); shutil.rmtree(g)
    cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "-o", f"{f}/{n}-positions.csv", f"{d}/{n}.kicad_pcb"); cli("sch", "export", "pdf", "-o", f"{f}/{n}-schema.pdf", f"{d}/{n}.kicad_sch"); cli("pcb", "export", "step", "--force", "-o", f"{f}/{n}.step", f"{d}/{n}.kicad_pcb")
    L = {}; CATA = cata(p)
    for c in montage(p)["composants"]: L.setdefault((CATA[c["type"]]["nom"], c["val"]), []).append(c["ref"])
    open(f"{f}/{n}-pieces.csv", "w", encoding="utf-8").write("Quantité;Composant;Valeur;Repères\n"+"".join(f"{len(r)};{a};{v};{' '.join(r)}\n" for (a, v), r in L.items())); return dict(fichiers=sorted(os.listdir(f)))
def resume(p, c, R):
    if "elec" not in c: return
    for k, v in composants.persos(p).items(): R["p"+k] = f"composant du projet : {k} = {v['nom']} ({' '.join(v['pins'])})"
    m = montage(p); R["elec"] = "# Électronique (electronique/montage.json)"+("" if m["composants"] else " : vide")
    for k in m["composants"]: R["e"+k["ref"]] = f"{k['ref']} {k['type']}"+(f" {k['val']}" if k["val"] else "")
    for n, b in m["liens"].items(): R["l"+n] = f"fil {n} : "+" ".join(b)
    v = N.lire_json(p+"/electronique/vue.json")
    if v: R["ev"] = f"Carte KiCad {v['w']:.0f}x{v['h_']:.0f} mm, {len(v['reste'])} liaison(s) non tracée(s), {len(v.get('pb') or [])} remarque(s)"
N.EXTRA.append(resume)
AIDE = """montage.json : {"composants":[{"ref":"U1","type":"c3"},{"ref":"D1","type":"led","val":"rouge"},{"ref":"R1","type":"resistance","val":"330"}],"liens":{"GND":["U1.GND","D1.K"],"LED":["U1.IO4","R1.1"],"LED_A":["R1.2","D1.A"]},"carte":{"w":60,"h":40}}
« carte » et les positions x,y,r (mm) sont facultatives : l'app place et trace les pistes. Types (broches) :
"""+"\n".join(f"{k} : {v['nom']} ({' '.join(v['pins'])})" for k, v in CATA.items())
