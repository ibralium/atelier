# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Pièces courantes : le catalogue (pour l'app) et leur forme (dans FreeCAD). Z = 0 est la face d'appui, Z+ sort de la matière. mm."""
D = [2, 2.5, 3, 4, 5, 6, 8]
VIS = {2: (3.8, 4, 1.4, 4), 2.5: (4.5, 5, 1.7, 5), 3: (5.5, 5.5, 2, 6), 4: (7, 7, 2.8, 8), 5: (8.5, 8, 3.5, 10), 6: (10, 10, 4, 12), 8: (13, 13, 5.3, 16)}  # tête cylindrique, sur plats, hauteur hexagonale, tête fraisée
ECROU = {2: 1.6, 2.5: 2, 3: 2.4, 4: 3.2, 5: 4.7, 6: 5.2, 8: 6.8}
RONDELLE = {2: (5, .3), 2.5: (6, .5), 3: (7, .5), 4: (9, .8), 5: (10, 1), 6: (12, 1.6), 8: (16, 1.6)}
INSERT = {2: (3.2, 3.6, 4), 2.5: (4, 4.6, 5.7), 3: (4, 4.6, 5.7), 4: (5.6, 6.3, 8.1), 5: (6.4, 7.1, 9.5)}  # perçage, extérieur, longueur
ROUL = {"623": (3, 10, 4), "624": (4, 13, 5), "625": (5, 16, 5), "608": (8, 22, 7), "688": (8, 16, 5), "6000": (10, 26, 8), "6001": (12, 28, 8), "6200": (10, 30, 9)}
CARTES = {"esp32": ("ESP32 DevKit (30 broches)", 51.5, 28.3, [(2.4, 2.4), (49.1, 2.4), (2.4, 25.9), (49.1, 25.9)], 3, [(1, 5, 25.5, 18, 3.2), (45.5, 10.1, 7, 8, 2.8)]),
 "c3": ("ESP32-C3 Super Mini", 22.5, 18, [], 0, [(-1.2, 4.5, 7.3, 9, 3.2), (10, 6, 6, 6, 1)]),
 "nano": ("Arduino Nano", 43.2, 17.8, [(1.3, 1.3), (41.9, 1.3), (1.3, 16.5), (41.9, 16.5)], 1.6, [(-1.5, 5, 8, 7.8, 3.9), (18, 5.4, 7, 7, 1)]),
 "uno": ("Arduino Uno", 68.6, 53.3, [(13.97, 2.54), (15.24, 50.8), (66.04, 7.62), (66.04, 35.56)], 3.2, [(-6.3, 32, 16, 12, 10.9), (-1.8, 3, 13.5, 9, 10.9), (28, 14, 35, 8, 4)]),
 "pico": ("Raspberry Pi Pico", 51, 21, [(2, 4.8), (2, 16.2), (49, 4.8), (49, 16.2)], 2.1, [(-1.3, 6.5, 5.6, 8, 2.8), (22, 7, 7, 7, 1)]),
 "oled": ("Écran OLED 0,96 pouce", 27.3, 27.8, [(2, 2.2), (25.3, 2.2), (2, 25.6), (25.3, 25.6)], 2.2, [(.3, 4.6, 26.7, 19.3, 1.5)]),
 "charge": ("Chargeur TP4056 USB-C", 28, 17.3, [], 0, [(-1.5, 4.2, 7.3, 9, 3.2)])}
M = [[d, "M"+str(d).replace(".", ",")] for d in D]
CATALOGUE = [
 dict(id="vis", nom="Vis", f="Visserie", p=[["d", "Diamètre", 3, M], ["L", "Longueur (mm)", 12], ["tete", "Tête", "cyl", [["cyl", "Cylindrique"], ["hex", "Hexagonale"], ["fraisee", "Fraisée"]]], ["noyee", "Tête", "oui", [["oui", "Noyée dans la pièce"], ["non", "Posée dessus"]]]]),
 dict(id="ecrou", nom="Écrou", f="Visserie", p=[["d", "Diamètre", 3, M]]), dict(id="rondelle", nom="Rondelle", f="Visserie", p=[["d", "Diamètre", 3, M]]),
 dict(id="insert", nom="Insert laiton à chaud", f="Visserie", p=[["d", "Filetage", 3, M[:5]]]),
 dict(id="roulement", nom="Roulement", f="Mécanique", p=[["t", "Modèle", "608", [[k, f"{k} ({v[0]} × {v[1]} × {v[2]})"] for k, v in ROUL.items()]]]),
 dict(id="aimant", nom="Aimant rond", f="Mécanique", p=[["D", "Diamètre (mm)", 10], ["h", "Épaisseur (mm)", 2]]), dict(id="servo", nom="Servomoteur SG90", f="Mécanique", p=[]),
 dict(id="led", nom="LED", f="Électronique", p=[["d", "Diamètre", 5, [[3, "3 mm"], [5, "5 mm"]]]]),
 *[dict(id=k, nom=v[0], f="Électronique", p=[["prof", "Profondeur du logement", 3]], env=True) for k, v in CARTES.items()]]
COUL = dict(vis=(.55, .57, .6), ecrou=(.6, .62, .65), rondelle=(.7, .72, .75), insert=(.8, .62, .25), roulement=(.62, .65, .7), aimant=(.75, .77, .8), servo=(.15, .35, .75), led=(.9, .2, .2))
def nom(i, v):
    c = next(c for c in CATALOGUE if c["id"] == i); d = str(v.get("d", "")).replace(".", ",")
    return {"vis": f"Vis M{d}x{v.get('L')}", "ecrou": "Écrou M"+d, "rondelle": "Rondelle M"+d, "insert": "Insert M"+d, "roulement": f"Roulement {v.get('t')}", "aimant": f"Aimant {v.get('D')}x{v.get('h')}", "led": f"LED {d} mm"}.get(i, c["nom"])
def formes(i, v, jeu):
    """(objet, logement à creuser)"""
    import math, Part
    from FreeCAD import Vector as V
    cyl = lambda d, z0, z1: Part.makeCylinder(d/2, z1-z0, V(0, 0, z0)); boite = lambda x, y, z0, z1: Part.makeBox(x, y, z1-z0, V(-x/2, -y/2, z0))
    def hexa(s, z0, z1): r = s/math.sqrt(3); P = [V(r*math.cos(math.radians(60*k)), r*math.sin(math.radians(60*k)), z0) for k in range(7)]; return Part.Face(Part.makePolygon(P)).extrude(V(0, 0, z1-z0))
    j, HAUT = 2*jeu, 60
    if i == "vis":
        d, L = float(v["d"]), float(v["L"]); dk, s, k6, df = VIS[d]; t = v.get("tete", "cyl"); q = .4 if d > 2 else .3
        if t == "fraisee":
            k = (df-d)/2; tete = Part.makeCone(d/2, df/2, k, V(0, 0, -k)); return tete.fuse(cyl(d, -L, -k)).removeSplitter(), Part.makeCone((d+q)/2, (df+j)/2, k, V(0, 0, -k)).fuse([cyl(df+j, 0, HAUT), cyl(d+q, -L-1, -k)])
        k = d if t == "cyl" else k6; z = -k if v.get("noyee") == "oui" else 0; te = cyl(dk, z, z+k) if t == "cyl" else hexa(s, z, z+k)
        if t == "cyl": te = te.cut(hexa(d*.82, z+k*.5, z+k+1))
        return te.fuse(cyl(d, z-L, z)).removeSplitter(), cyl(d+q, z-L-1, z).fuse(cyl(dk+j, z, HAUT) if t == "cyl" else hexa(s+j, z, HAUT)) if z else cyl(d+q, -L-1, HAUT)
    if i == "ecrou": d = float(v["d"]); m, s = ECROU[d], VIS[d][1]; return hexa(s, -m, 0).cut(cyl(d, -m-1, 1)), hexa(s+j, -m-jeu, HAUT)
    if i == "rondelle": d = float(v["d"]); D_, e = RONDELLE[d]; return cyl(D_, 0, e).cut(cyl(d+.4, -1, e+1)), cyl(D_+j, 0, HAUT)
    if i == "insert": d = float(v["d"]); t, D_, L = INSERT[d]; return cyl(D_, -L, 0).cut(cyl(d, -L-1, 1)), cyl(t, -L-1, HAUT).fuse(Part.makeCone(t/2, t/2+.4, .6, V(0, 0, -.6)))
    if i == "roulement":
        a, D_, B = ROUL[str(v["t"])]; e = (D_-a)/2; c = cyl(D_, -B, 0).cut(cyl(a, -B-1, 1))
        for z0, z1 in ((-B-1, -B+.4), (-.4, 1)): c = c.cut(cyl(D_-e*.6, z0, z1).cut(cyl(a+e*.6, z0-1, z1+1)))
        return c, cyl(D_+jeu, -B, HAUT).fuse(cyl(D_-e*.7, -B-2, -B))
    if i == "aimant": D_, h_ = float(v["D"]), float(v["h"]); return cyl(D_, -h_, 0), cyl(D_+j, -h_-jeu, HAUT)
    if i == "led": d = float(v["d"]); return cyl(d, -1, d*.9).fuse([Part.makeSphere(d/2, V(0, 0, d*.9)), cyl(d*1.16, -2, -1)]).removeSplitter(), cyl(d+.3, -30, HAUT)
    if i == "servo": c = boite(22.8, 12.2, -15.9, 6.8).fuse([boite(32.2, 12.2, 0, 2.5), Part.makeCylinder(5.9, 4, V(5.3, 0, 6.8)), Part.makeCylinder(2.4, 7.2, V(5.3, 0, 6.8))]).removeSplitter(); lo = boite(22.8+j, 12.2+j, -40, HAUT); return c, lo.fuse([Part.makeCylinder(.9, 12, V(x, 0, -11)) for x in (-13.9, 13.9)])
    n, L, w, T, dt, B = CARTES[i]; o = V(-L/2, -w/2, 0); pr = float(v.get("prof", 0)); z = -pr
    pcb = Part.makeBox(L, w, 1.6, V(-L/2, -w/2, z)); trous = [Part.makeCylinder(dt/2, 4, V(x, y, z-1)+o) for x, y in T]
    if trous: pcb = pcb.cut(trous)
    pcb = pcb.fuse([Part.makeBox(a, b, h_, V(x, y, z+1.6)+o) for x, y, a, b, h_ in B]); lo = [Part.makeCylinder(max(.8, dt/2-.3), 8, V(x, y, z-8)+o) for x, y in T]
    if pr > 0:
        lo.append(boite(L+j, w+j, z, HAUT)); x, y, a, b, h_ = B[0]
        if x < 0: lo.append(Part.makeBox(14, b+1.6, h_+1.6, V(-12, y-.8, z+.8)+o))  # passage de la prise
    return pcb, lo[0].fuse(lo[1:]) if len(lo) > 1 else lo[0] if lo else None
