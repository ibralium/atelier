# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Exécuté à part, avec le module Python de KiCad : montage → schéma, carte placée et tracée, puis lecture de la carte."""
import heapq, json, math, os, subprocess, sys, uuid
T = json.load(open(sys.argv[1])); D, NOM, M, CATA = T["dossier"], T["nom"], T["montage"], T["cata"]; PCB = f"{D}/{NOM}.kicad_pcb"; SCH = f"{D}/{NOM}.kicad_sch"
import pcbnew as K
mm, V = K.FromMM, lambda x, y: K.VECTOR2I(K.FromMM(float(x)), K.FromMM(float(y))); PAS = .3175; LARG, CL, VIA = .3, .2, .8
FP = "/usr/share/kicad/footprints"
NET = {q: n for n, b in M["liens"].items() for q in b}
def u(): return str(uuid.uuid4())
def q(s): return '"'+str(s).replace("\\", "\\\\").replace('"', '\\"')+'"'
# ---------- schéma
def symbole(t):
    """symbole simple : broches réparties à gauche et à droite, coordonnées en mm (pas de 2,54)"""
    c = CATA[t]; g, d = c.get("rangs") or (c["pins"][:(len(c["pins"])+1)//2], c["pins"][(len(c["pins"])+1)//2:]); n = max(len(g), len(d)); l = 10.16 if len(c["pins"]) > 6 else 7.62 if len(c["pins"]) > 2 else 5.08; h = (n+1)*1.27; P = {}
    for k, L, s in ((0, g, -1), (1, d, 1)):
        for i, x in enumerate(L): P[x] = (s*(l+2.54), round(((n-1)/2-i)*2.54*1, 2) if n % 2 else round((n/2-i-1)*2.54, 2), 0 if s < 0 else 180)
    y1 = max(v[1] for v in P.values())+2.54; y0 = min(v[1] for v in P.values())-2.54; tr = lambda w=.254: f"(stroke (width {w}) (type default))"
    lig = lambda *p: "(polyline (pts "+" ".join(f"(xy {a} {b})" for a, b in p)+f") {tr()} (fill (type none)))"
    z = next(iter(P.values()))[1]
    if t == "resistance": des = f"(rectangle (start -2.54 {z+1.016}) (end 2.54 {z-1.016}) {tr()} (fill (type none)))"+lig((-5.08, z), (-2.54, z))+lig((2.54, z), (5.08, z))
    elif t in ("led", "diode"): des = lig((1.27, z+1.27), (1.27, z-1.27), (-1.27, z), (1.27, z+1.27))+lig((-1.27, z+1.27), (-1.27, z-1.27))+lig((-5.08, z), (-1.27, z))+lig((1.27, z), (5.08, z))+(lig((0, z+1.6), (1.2, z+2.8))+lig((1, z+1.4), (2.2, z+2.6)) if t == "led" else "")
    elif t in ("condo", "chimique"): des = lig((-.6, z+1.8), (-.6, z-1.8))+lig((.6, z+1.8), (.6, z-1.8))+lig((-5.08, z), (-.6, z))+lig((.6, z), (5.08, z))
    elif t == "bouton": des = lig((-5.08, z), (-2.54, z))+lig((2.54, z), (5.08, z))+lig((-2.54, z+1.3), (2.54, z+1.3))+lig((0, z+1.3), (0, z+2.8))
    else: des = f"(rectangle (start {-l} {y1}) (end {l} {y0}) {tr()} (fill (type background)))"
    cache = "(pin_numbers (hide yes)) (pin_names (offset 0.5)"+(" (hide yes)" if len(c["pins"]) == 2 else "")+")"; eff = "(effects (font (size 1.27 1.27)))"
    pro = lambda n, v, y, hide="": f"(property {q(n)} {q(v)} (at 0 {y} 0) (effects (font (size 1.27 1.27)){hide}))"
    pins = "".join(f"(pin passive line (at {x} {y} {a}) (length 2.54) (name {q(n)} {eff}) (number {q(i+1)} {eff}))" for i, n in enumerate(c["pins"]) for x, y, a in [P[n]])
    corps = lambda pre: f"(symbol {q(pre+t)} {cache} (exclude_from_sim no) (in_bom yes) (on_board yes) {pro('Reference', c['lettre'], y1+1.27)} {pro('Value', c['nom'], y0-1.27)} {pro('Footprint', '', 0, ' (hide yes)')} {pro('Datasheet', '', 0, ' (hide yes)')} (symbol {q(t+'_0_1')} {des}) (symbol {q(t+'_1_1')} {pins}))"
    return corps, P, (l+2.54, y0-2.54, y1+2.54)
def schema():
    C = M["composants"]; ty = list(dict.fromkeys(c["type"] for c in C)); SY = {t: symbole(t) for t in ty}; R = u(); out = []; x, y, hm = 50.8, 38.1, 0
    for c in sorted(C, key=lambda c: -len(CATA[c["type"]]["pins"])):
        co, P, (l, y0, y1) = SY[c["type"]]; w = l+30.48
        if x+w > 390: x = 50.8; y += hm+7.62; hm = 0
        X = round(x/2.54)*2.54; Y = round((y+y1)/2.54)*2.54; x += 2*w+2.54; hm = max(hm, y1-y0); e = "(effects (font (size 1.27 1.27)))"
        out.append(f"(symbol (lib_id {q('Atelier:'+c['type'])}) (at {X:.2f} {Y:.2f} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {q(u())}) (property \"Reference\" {q(c['ref'])} (at {X:.2f} {Y-y1+1.27:.2f} 0) {e}) (property \"Value\" {q(c['val'] or CATA[c['type']]['nom'])} (at {X:.2f} {Y-y0-1.27:.2f} 0) {e}) (property \"Footprint\" {q('')} (at {X:.2f} {Y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes))) (property \"Datasheet\" \"\" (at {X:.2f} {Y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes))) "+"".join(f"(pin {q(i+1)} (uuid {q(u())}))" for i in range(len(P)))+f" (instances (project {q(NOM)} (path {q('/'+R)} (reference {q(c['ref'])}) (unit 1)))))")
        for n, (a, b, s) in P.items():
            px, py = X+a, Y-b; net = NET.get(c["ref"]+"."+n)
            if net: out.append(f"(global_label {q(net)} (shape passive) (at {px:.2f} {py:.2f} {180 if s == 0 else 0}) (effects (font (size 1.27 1.27)) (justify {'right' if s == 0 else 'left'})) (uuid {q(u())}))")
            else: out.append(f"(no_connect (at {px:.2f} {py:.2f}) (uuid {q(u())}))")
    fo = "A3" if y+hm < 280 else "A2"
    open(SCH, "w").write(f"(kicad_sch (version 20231120) (generator \"atelier\") (generator_version \"8.0\") (uuid {q(R)}) (paper {q(fo)}) (title_block (title {q(NOM.replace('_', ' '))})) (lib_symbols {''.join(SY[t][0]('Atelier:') for t in ty)}) {''.join(out)} (sheet_instances (path \"/\" (page \"1\"))))\n")
    open(D+"/Atelier.kicad_sym", "w").write(f"(kicad_symbol_lib (version 20231120) (generator \"atelier\") (generator_version \"8.0\") {''.join(SY[t][0]('') for t in ty)})\n")
    open(D+"/sym-lib-table", "w").write('(sym_lib_table (version 7) (lib (name "Atelier")(type "KiCad")(uri "${KIPRJMOD}/Atelier.kicad_sym")(options "")(descr "")))\n')
    f = f"{D}/{NOM}.kicad_pro"
    if not os.path.exists(f): json.dump({"board": {"design_settings": {"rules": {"min_clearance": .15, "min_track_width": .2}}}, "meta": {"filename": NOM+".kicad_pro", "version": 1}, "schematic": {}}, open(f, "w"))
def dessins():
    """le schéma en image, pour l'app"""
    t = D+"/.svg"; os.makedirs(t, exist_ok=True); subprocess.run(["timeout", "60", "kicad-cli", "sch", "export", "svg", "--no-background-color", "--exclude-drawing-sheet", "-o", t+"/", SCH], capture_output=True)
    L = [f for f in os.listdir(t) if f.endswith(".svg")]
    if L: os.replace(t+"/"+L[0], D+"/schema.svg")
    for f in os.listdir(t): os.remove(t+"/"+f)
    os.rmdir(t)
# ---------- carte
def empreinte(b, c):
    t = CATA[c["type"]]
    if t.get("emp"):
        l, n = t["emp"].split(":"); f = K.FootprintLoad(f"{FP}/{l}.pretty", n)
        if f is None: raise RuntimeError("empreinte absente : "+t["emp"])
        f.SetFPID(K.LIB_ID(l, n))
    else:
        f = K.FOOTPRINT(b); f.SetFPID(K.LIB_ID("Atelier", c["type"])); R = t.get("rangs"); pos = []
        if R:
            for k, L in enumerate(R):
                for i in range(len(L)): pos.append(((k-.5)*t["ecart"], (i-(len(L)-1)/2)*2.54))
            x0, y0, x1, y1 = -t["w"]/2, -t["h"]/2, t["w"]/2, t["h"]/2
        else: pos = [((i-(len(t["pins"])-1)/2)*2.54, 0) for i in range(len(t["pins"]))]; x0, x1 = -t["w"]/2, t["w"]/2; y0, y1 = (-1.6, 1.6) if t["h"] < 6 else (-2, t["h"]-2)
        for i, (x, y) in enumerate(pos):
            p = K.PAD(f); p.SetNumber(str(i+1)); p.SetAttribute(K.PAD_ATTRIB_PTH); p.SetShape(K.PAD_SHAPE_RECT if not i else K.PAD_SHAPE_CIRCLE); p.SetSize(V(1.7, 1.7)); p.SetDrillSize(V(1, 1)); p.SetLayerSet(p.PTHMask()); p.SetPosition(V(x, y)); f.Add(p)
        for lay, e, w in ((K.F_SilkS, .15, .15), (K.F_CrtYd, .35, .05)):
            s = K.PCB_SHAPE(f, K.SHAPE_T_RECT); s.SetStart(V(x0-e, y0-e)); s.SetEnd(V(x1+e, y1+e)); s.SetLayer(lay); s.SetWidth(mm(w)); f.Add(s)
        f.Reference().SetPosition(V(0, y0-1.4)); f.Reference().SetLayer(K.F_SilkS); f.Value().SetPosition(V(0, y1+1.4)); f.Value().SetLayer(K.F_Fab)
    f.SetReference(c["ref"]); f.SetValue(c["val"] or t["nom"]); return f
def cour(f):
    """place prise par une empreinte, en mm"""
    B = [i.GetBoundingBox() for i in f.GraphicalItems() if i.GetLayer() == K.F_CrtYd] or [f.GetBoundingBox(False)]
    return [K.ToMM(min(b.GetLeft() for b in B)), K.ToMM(min(b.GetTop() for b in B)), K.ToMM(max(b.GetRight() for b in B)), K.ToMM(max(b.GetBottom() for b in B))]
def placer(F):
    """places libres remplies une à une, au plus près des composants déjà reliés"""
    G = 1.27; mis = []; pads = {}; fixe = [c for c in M["composants"] if c.get("x") is not None]; reste = [c for c in M["composants"] if c.get("x") is None]
    def pose(c, x, y, r):
        f = F[c["ref"]]; f.SetOrientationDegrees(r); f.SetPosition(V(x, y)); mis.append(cour(f)); c.update(x=round(x, 3), y=round(y, 3), r=r)
        for p in f.Pads():
            if p.GetNetname(): pads.setdefault(p.GetNetname(), []).append((K.ToMM(p.GetPosition().x), K.ToMM(p.GetPosition().y)))
    for c in fixe: pose(c, c["x"], c["y"], c.get("r") or 0)
    while reste:
        lie = lambda c: sum(1 for p in F[c["ref"]].Pads() if p.GetNetname() in pads and p.GetNetname() != "GND"); taille = lambda c: (lambda b: (b[2]-b[0])*(b[3]-b[1]))(cour(F[c["ref"]]))
        c = max(reste, key=lambda c: (lie(c) if mis else 0, taille(c))); reste.remove(c); f = F[c["ref"]]
        if not mis: pose(c, 50.8, 50.8, 0); continue
        A = [min(b[0] for b in mis), min(b[1] for b in mis), max(b[2] for b in mis), max(b[3] for b in mis)]; best = None
        for r in ((0, 90) if len(CATA[c["type"]]["pins"]) < 6 and c["type"] != "oled" else (0,)):
            f.SetOrientationDegrees(r); f.SetPosition(V(0, 0)); b = cour(f); w, h = b[2]-b[0], b[3]-b[1]; P = [(K.ToMM(p.GetPosition().x), K.ToMM(p.GetPosition().y), p.GetNetname()) for p in f.Pads()]
            x = math.floor((A[0]-w-3)/G)*G
            while x < A[2]+3:
                y = math.floor((A[1]-h-3)/G)*G
                while y < A[3]+3:
                    B = [x, y, x+w, y+h]
                    if not any(B[0] < m[2]+1.6 and B[2] > m[0]-1.6 and B[1] < m[3]+1.6 and B[3] > m[1]-1.6 for m in mis):
                        X, Y = round((x-b[0])/G)*G, round((y-b[1])/G)*G; W, H = max(A[2], B[2])-min(A[0], B[0]), max(A[3], B[3])-min(A[1], B[1])
                        s = sum(min(abs(X+a-p[0])+abs(Y+d-p[1]) for p in pads[n])*(.3 if n == "GND" else 1) for a, d, n in P if n in pads)+(W*H)**.5*1.6+max(W, H)/min(W, H)*4
                        if best is None or s < best[0]: best = (s, X, Y, r)
                    y += G
                x += G
        pose(c, *best[1:])
    return mis
def tracer(b, cadre):
    """relie les pastilles sur deux faces, en évitant tout le reste ; recommence dans un autre ordre si ça coince"""
    x0, y0, x1, y1 = cadre; nx, ny = int((x1-x0)/PAS)+1, int((y1-y0)/PAS)+1; N_ = nx*ny; pads = {}; tous = []
    for f in b.GetFootprints():
        for p in f.Pads():
            c = p.GetPosition(); bb = p.GetBoundingBox(); L = [p.IsOnLayer(K.F_Cu), p.IsOnLayer(K.B_Cu)]; trou = p.GetAttribute() == K.PAD_ATTRIB_NPTH; q_ = dict(x=K.ToMM(c.x), y=K.ToMM(c.y), b=[K.ToMM(bb.GetLeft()), K.ToMM(bb.GetTop()), K.ToMM(bb.GetRight()), K.ToMM(bb.GetBottom())], L=[1, 1] if trou else L, n="" if trou else p.GetNetname(), t=trou); tous.append(q_)
            if q_["n"]: pads.setdefault(q_["n"], []).append(q_)
    def zone(bb, r, o=0):
        """cases (ou milieux de diagonales, o = un demi-pas) à moins de r de ce rectangle"""
        a0, b0 = x0+o, y0+o
        for j in range(max(0, math.ceil((bb[1]-r-b0)/PAS)), min(ny-1, math.floor((bb[3]+r-b0)/PAS))+1):
            for i in range(max(0, math.ceil((bb[0]-r-a0)/PAS)), min(nx-1, math.floor((bb[2]+r-a0)/PAS))+1):
                X, Y = a0+i*PAS, b0+j*PAS; dx, dy = max(bb[0]-X, 0, X-bb[2]), max(bb[1]-Y, 0, Y-bb[3])
                if dx*dx+dy*dy <= r*r: yield j*nx+i
    base = [{}, {}]; diag = [{}, {}]; bvia = {}  # case → ensemble des fils qui la bloquent
    for p in tous:
        e = .25 if p["t"] else 0
        for l in (0, 1):
            if p["L"][l]:
                for k in zone(p["b"], LARG/2+CL+.02+e): base[l].setdefault(k, set()).add(p["n"])
                for k in zone(p["b"], LARG/2+CL+.02+e, PAS/2): diag[l].setdefault(k, set()).add(p["n"])
                for k in zone(p["b"], VIA/2+CL+.02+e): bvia.setdefault(k, set()).add(p["n"])
    bord = int(math.ceil(.55/PAS)); noms = [n for n in pads if len(pads[n]) > 1]
    lib = lambda S, k, n: k not in S or S[k] <= {n}
    def essai(ordre):
        O = [{k: set(v) for k, v in base[l].items()} for l in (0, 1)]; Ov = {k: set(v) for k, v in bvia.items()}; pistes, vias, rate = [], [], []
        def prend(l, i, j, n, r):
            for dj in range(-r, r+1):
                for di in range(-r, r+1):
                    if di*di+dj*dj <= (r+.45)**2 and 0 <= i+di < nx and 0 <= j+dj < ny: O[l].setdefault((j+dj)*nx+i+di, set()).add(n)
        def prendv(i, j, n, r):
            R = int(r)+1
            for dj in range(-R, R+1):
                for di in range(-R, R+1):
                    if di*di+dj*dj <= r*r and 0 <= i+di < nx and 0 <= j+dj < ny: Ov.setdefault((j+dj)*nx+i+di, set()).add(n)
        for n in ordre:
            P = pads[n]; cel = lambda p: (min(nx-1, max(0, round((p["x"]-x0)/PAS))), min(ny-1, max(0, round((p["y"]-y0)/PAS)))); fait = [P[0]]; reste = P[1:]; src = {(l, *cel(P[0])) for l in (0, 1) if P[0]["L"][l]}; att = {(l, *cel(P[0])): P[0] for l in (0, 1)}
            while reste:
                but = {}
                for p in reste:
                    for l in (0, 1):
                        if p["L"][l]: but[(l, *cel(p))] = p
                bx = [k[1] for k in but]; by = [k[2] for k in but]; bb = (min(bx), min(by), max(bx), max(by))
                h = lambda i, j: (lambda a, d: max(a, d)+.414*min(a, d))(max(bb[0]-i, 0, i-bb[2]), max(bb[1]-j, 0, j-bb[3]))
                g = {s: 0 for s in src}; av = {}; Q = [(h(s[1], s[2]), s) for s in src]; heapq.heapify(Q); fin = None; vu = set()
                while Q:
                    _, s = heapq.heappop(Q)
                    if s in vu: continue
                    vu.add(s)
                    if s in but: fin = s; break
                    l, i, j = s; c0 = g[s]
                    for di, dj, co in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
                        a, d = i+di, j+dj; t = (l, a, d)
                        if t in vu or not (bord <= a < nx-bord and bord <= d < ny-bord): continue
                        if not lib(O[l], d*nx+a, n) or di and dj and not lib(diag[l], min(j, d)*nx+min(i, a), n): continue
                        co *= 1.25 if (dj and not di) == (l == 0) and (di or dj) else 1; c = c0+co
                        if c < g.get(t, 1e9): g[t] = c; av[t] = s; heapq.heappush(Q, (c+h(a, d), t))
                    t = (1-l, i, j); k = j*nx+i
                    if t not in vu and lib(Ov, k, n) and lib(O[1-l], k, n) and c0+9 < g.get(t, 1e9): g[t] = c0+9; av[t] = s; heapq.heappush(Q, (c0+9+h(i, j), t))
                if fin is None: rate.append((n, reste)); break
                ch = [fin]
                while ch[-1] in av: ch.append(av[ch[-1]])
                ch.reverse(); pt = lambda s: (x0+s[1]*PAS, y0+s[2]*PAS); deb = att.get(ch[0]); p = but[fin]; seg = []
                if deb: seg.append(((deb["x"], deb["y"]), pt(ch[0]), ch[0][0]))
                k = 0
                while k < len(ch)-1:
                    s, t = ch[k], ch[k+1]
                    if s[0] != t[0]:
                        th = any(z["L"][0] and z["L"][1] and math.dist((z["x"], z["y"]), pt(s)) < .3 for z in P)
                        if not th: vias.append((*pt(s), n)); prendv(s[1], s[2], n, (VIA+CL)/PAS+.1); [prend(l, s[1], s[2], n, int((VIA/2+LARG/2+CL)/PAS)) for l in (0, 1)]
                        k += 1; continue
                    d = (t[1]-s[1], t[2]-s[2]); m = k+1
                    while m+1 < len(ch) and ch[m+1][0] == s[0] and (ch[m+1][1]-ch[m][1], ch[m+1][2]-ch[m][2]) == d: m += 1
                    seg.append((pt(s), pt(ch[m]), s[0])); k = m
                seg.append((pt(fin), (p["x"], p["y"]), fin[0]))
                for s in ch: prend(s[0], s[1], s[2], n, 1); prendv(s[1], s[2], n, (LARG/2+VIA/2+CL)/PAS+.1); src.add(s)
                pistes += [(a, c, l, n) for a, c, l in seg if math.dist(a, c) > 1e-6]; reste = [z for z in reste if z is not p]; fait.append(p)
                for l in (0, 1):
                    if p["L"][l]: src.add((l, *cel(p))); att[(l, *cel(p))] = p
        return pistes, vias, rate
    lon = lambda n: (n == "GND", sum(math.dist((a["x"], a["y"]), (pads[n][0]["x"], pads[n][0]["y"])) for a in pads[n])); ordre = sorted(noms, key=lon); best = None
    for _ in range(7):
        r = essai(ordre); m = sum(len(x[1]) for x in r[2])
        if best is None or m < sum(len(x[1]) for x in best[2]): best = r
        if not m: break
        t = [x[0] for x in r[2]]; ordre = t+[n for n in ordre if n not in t]
    return best
def construire():
    schema(); b = K.NewBoard(PCB) if not os.path.exists(PCB) else K.LoadBoard(PCB)
    for L in (b.GetTracks(), b.GetFootprints(), b.GetDrawings(), b.Zones()):
        for i in list(L): b.Delete(i)
    F = {}; N_ = {}
    for n in M["liens"]:
        x = b.FindNet(n)
        if not x or not n: x = K.NETINFO_ITEM(b, n); b.Add(x)
        N_[n] = x
    for c in M["composants"]:
        f = empreinte(b, c); b.Add(f); F[c["ref"]] = f; pins = CATA[c["type"]]["pins"]
        for p in f.Pads():
            i = p.GetNumber(); n = NET.get(c["ref"]+"."+pins[int(i)-1]) if i.isdigit() and int(i) <= len(pins) else None
            if n: p.SetNet(N_[n])
    R = placer(F); k = M.get("carte") or {}; m = 3.2; x0, y0, x1, y1 = min(r[0] for r in R)-m, min(r[1] for r in R)-m, max(r[2] for r in R)+m, max(r[3] for r in R)+m; tr = k.get("trous", True)
    if tr: x0 -= 3.5; x1 += 3.5
    w, h = max(x1-x0, float(k.get("w") or 0)), max(y1-y0, float(k.get("h") or 0)); w, h = math.ceil(w*2)/2, math.ceil(h*2)/2; cx, cy = (x0+x1)/2, (y0+y1)/2; x0, y0, x1, y1 = cx-w/2, cy-h/2, cx+w/2, cy+h/2; r = 2
    def tr_(*p, arc=None):
        s = K.PCB_SHAPE(b, K.SHAPE_T_ARC if arc else K.SHAPE_T_SEGMENT)
        if arc: s.SetArcGeometry(V(*p[0]), V(*arc), V(*p[1]))
        else: s.SetStart(V(*p[0])); s.SetEnd(V(*p[1]))
        s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
    e = r*(1-math.sqrt(.5)); tr_((x0+r, y0), (x1-r, y0)); tr_((x1, y0+r), (x1, y1-r)); tr_((x1-r, y1), (x0+r, y1)); tr_((x0, y1-r), (x0, y0+r))
    tr_((x1-r, y0), (x1, y0+r), arc=(x1-e, y0+e)); tr_((x1, y1-r), (x1-r, y1), arc=(x1-e, y1-e)); tr_((x0+r, y1), (x0, y1-r), arc=(x0+e, y1-e)); tr_((x0, y0+r), (x0+r, y0), arc=(x0+e, y0+e))
    if tr:
        for i, (x, y) in enumerate(((x0+3.6, y0+3.6), (x1-3.6, y0+3.6), (x1-3.6, y1-3.6), (x0+3.6, y1-3.6))):
            if any(a[0]-3.4 < x < a[2]+3.4 and a[1]-3.4 < y < a[3]+3.4 for a in R): continue
            f = K.FootprintLoad(FP+"/MountingHole.pretty", "MountingHole_3.2mm_M3"); f.SetFPID(K.LIB_ID("MountingHole", "MountingHole_3.2mm_M3")); f.SetReference("H%d" % (i+1)); f.Reference().SetVisible(False); f.Value().SetVisible(False); f.SetPosition(V(x, y)); b.Add(f)
    pistes, vias, rate = tracer(b, (x0, y0, x1, y1)); L = (K.F_Cu, K.B_Cu)
    for a, c, l, n in pistes: t = K.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(mm(LARG)); t.SetLayer(L[l]); t.SetNet(N_[n]); b.Add(t)
    for x, y, n in vias: t = K.PCB_VIA(b); t.SetPosition(V(x, y)); t.SetDrill(mm(.4)); t.SetWidth(mm(VIA)); t.SetNet(N_[n]); b.Add(t)
    if "GND" in N_:
        for l in L:
            z = K.ZONE(b); z.SetLayer(l); z.SetNet(N_["GND"]); o = z.Outline(); o.NewOutline(); [o.Append(mm(x), mm(y)) for x, y in ((x0+.5, y0+.5), (x1-.5, y0+.5), (x1-.5, y1-.5), (x0+.5, y1-.5))]; z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetPadConnection(K.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.4)); z.SetIslandRemovalMode(K.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z)
    K.SaveBoard(PCB, b)
    if "GND" in N_:  # rechargée, la carte connaît ses règles : le remplissage respecte trous et bords
        b = K.LoadBoard(PCB); b.BuildListOfNets(); b.BuildConnectivity(); ds = b.GetDesignSettings(); ds.m_CopperEdgeClearance = mm(.5); ds.m_HoleClearance = mm(.25); g = K.ZONE_FILLER(b); g.Fill(b.Zones()); K.SaveBoard(PCB, b)
    dessins(); return [n+" : "+", ".join(sorted({"%s" % p["n"] for p in r})) if 0 else n for n, r in rate]
def lire():
    b = K.LoadBoard(PCB); T_ = {c["ref"]: c for c in M["composants"]}; bb = b.GetBoardEdgesBoundingBox(); x0, y0 = K.ToMM(bb.GetLeft()), K.ToMM(bb.GetTop()); C = []; f2 = lambda v: round(K.ToMM(v), 3); P = lambda p: [round(K.ToMM(p.x)-x0, 3), round(K.ToMM(p.y)-y0, 3)]
    o = K.SHAPE_POLY_SET(); ok = b.GetBoardPolygonOutlines(o, False) if True else 0; ct = [P(o.Outline(0).CPoint(i)) for i in range(o.Outline(0).PointCount())] if ok and o.OutlineCount() else [[0, 0], [f2(bb.GetWidth()), 0], [f2(bb.GetWidth()), f2(bb.GetHeight())], [0, f2(bb.GetHeight())]]
    for f in b.GetFootprints():
        r = f.GetReference(); c = T_.get(r); a = f.GetOrientationDegrees(); pins = CATA[c["type"]]["pins"] if c else []; pa = []
        for p in f.Pads():
            i = p.GetNumber(); s = p.GetSize(); pa.append(dict(n=pins[int(i)-1] if i.isdigit() and int(i) <= len(pins) else i, p=P(p.GetPosition()), s=[f2(s.x), f2(s.y)], a=p.GetOrientationDegrees(), t=f2(p.GetDrillSize().x), rond=p.GetShape() == K.PAD_SHAPE_CIRCLE, net=p.GetNetname()))
        u_ = cour(f); f.SetOrientationDegrees(0); v = cour(f); o_ = f.GetPosition(); C.append(dict(ref=r, type=c["type"] if c else None, val=c["val"] if c else f.GetValue(), p=P(o_), r=a, dessous=f.IsFlipped(), pads=pa, b=[round(z, 2) for z in (u_[0]-x0, u_[1]-y0, u_[2]-x0, u_[3]-y0)], l=[round(z, 2) for z in (v[0]-K.ToMM(o_.x), v[1]-K.ToMM(o_.y), v[2]-K.ToMM(o_.x), v[3]-K.ToMM(o_.y))], z=CATA[c["type"]]["z"] if c else 1))
        if c: c.update(x=round(K.ToMM(o_.x), 3), y=round(K.ToMM(o_.y), 3), r=a)
    pi, vi = [], []
    for t in b.GetTracks():
        if isinstance(t, K.PCB_VIA) or t.Type() == K.PCB_VIA_T: vi.append(P(t.GetPosition()))
        else: pi.append([*P(t.GetStart()), *P(t.GetEnd()), f2(t.GetWidth()), int(t.GetLayer() == K.B_Cu), t.GetNetname()])
    return dict(w=f2(bb.GetWidth()), h_=f2(bb.GetHeight()), contour=ct, comps=C, pistes=pi, vias=vi)
def verifier():
    f = D+"/.drc.json"; subprocess.run(["timeout", "60", "kicad-cli", "pcb", "drc", "--format", "json", "--severity-error", "-o", f, PCB], capture_output=True); g = D+"/.erc.json"; subprocess.run(["timeout", "60", "kicad-cli", "sch", "erc", "--format", "json", "--severity-error", "-o", g, SCH], capture_output=True); R = []
    try: d = json.load(open(f)); R += [x["description"]+" : "+" / ".join(i["description"] for i in x["items"][:2]) for x in d.get("violations", [])+d.get("unconnected_items", [])]
    except (OSError, ValueError): pass
    try: d = json.load(open(g)); R += [x["description"]+" : "+" / ".join(i["description"] for i in x["items"][:2]) for s in d.get("sheets", []) for x in s.get("violations", [])]
    except (OSError, ValueError): pass
    for x in (f, g):
        if os.path.exists(x): os.remove(x)
    return R
def formes():
    R = {}
    for t in T["types"]:
        c = dict(ref="X1", type=t, val=""); b = K.CreateEmptyBoard(); f = empreinte(b, c); b.Add(f); f.SetPosition(V(0, 0)); pins = CATA[t]["pins"]; P = []
        for p in f.Pads():
            i = p.GetNumber(); q_ = p.GetPosition(); z = p.GetSize(); r2 = lambda v: round(K.ToMM(v), 2)
            if i.isdigit() and int(i) <= len(pins): P.append(dict(n=pins[int(i)-1], p=[r2(q_.x), r2(q_.y)], s=[r2(z.x), r2(z.y)], a=0, t=r2(p.GetDrillSize().x), rond=p.GetShape() == K.PAD_SHAPE_CIRCLE))
        R[t] = dict(pads=P, l=[round(v, 2) for v in cour(f)])
    return R
try:
    if T["quoi"] == "formes": json.dump(dict(ok=True, formes=formes()), open(D+"/.resultat.json", "w")); sys.stdout.flush(); os._exit(0)
    reste = construire() if T["quoi"] == "construire" else []
    v = lire(); v["reste"] = reste; v["pb"] = verifier(); json.dump(dict(ok=True, vue=v), open(D+"/.resultat.json", "w"))
except BaseException as e:
    import traceback; traceback.print_exc(); json.dump(dict(ok=False, erreur=f"{type(e).__name__}: {e}"), open(D+"/.resultat.json", "w"))
sys.stdout.flush(); os._exit(0)
