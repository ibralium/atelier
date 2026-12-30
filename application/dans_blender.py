# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Exécuté par Blender, sans fenêtre : joue les scripts de la scène dans l'ordre, photographie chaque étape, ou rend le film."""
import array, json, math, os, random, sys, time, traceback
import bmesh, bpy
from mathutils import Matrix, Vector
T = json.load(open(sys.argv[sys.argv.index("--")+1])); D = T["dossier"]; R = {"ok": False}; IPS = 24; S = None; PLANS = []; ETAPE = ["decor"]; PHOTOS = [0]
def fr(t): return 1+round(float(t)*IPS)
# ---------- matières et formes : mètres, Z vers le haut, l'avant est vers -Y
def lin(c):
    if isinstance(c, str): c = c.lstrip("#"); c = [int(c[i:i+2], 16)/255 for i in (0, 2, 4)]
    return [x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in c[:3]]
def matiere(couleur, rugosite=.6, metal=0, lumiere=0, verre=0, nom=None):
    """couleur « #rrggbb » ; lumiere : brille tout seul (1 à 20) ; verre : 0 à 1"""
    if isinstance(couleur, bpy.types.Material): return couleur
    k = nom or f"m {couleur} {rugosite} {metal} {lumiere} {verre}"; m = bpy.data.materials.get(k)
    if m: return m
    m = bpy.data.materials.new(k); m.use_nodes = True; c = [*lin(couleur), 1]; b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); i = b.inputs; i["Base Color"].default_value = c; i["Roughness"].default_value = rugosite; i["Metallic"].default_value = metal
    if lumiere: i["Emission Color"].default_value = c; i["Emission Strength"].default_value = lumiere
    if verre: i["Transmission Weight"].default_value = verre; i["Roughness"].default_value = min(rugosite, .15); m.surface_render_method = "DITHERED"
    m.diffuse_color = [*c[:3], 1-.6*verre]; return m
def objet(nom, bm, m, p=(0, 0, 0), r=0, lisse=True):
    d = bpy.data.meshes.new(nom); bm.normal_update(); bm.to_mesh(d); bm.free()
    if lisse: d.shade_smooth(); d.set_sharp_from_angle(angle=math.radians(38))
    o = bpy.data.objects.new(nom, d); S.collection.objects.link(o); d.materials.append(matiere(m)); o.location = p; o.rotation_euler = tourne3(r); return o
def tourne3(r): return [math.radians(x) for x in (r if hasattr(r, "__len__") else (0, 0, r))]
def cube(nom, p, taille, m, arrondi=0, r=0):
    """p : milieu de la face du dessous ; taille (largeur x, profondeur y, hauteur z)"""
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1); bmesh.ops.scale(b, vec=taille, verts=b.verts); bmesh.ops.translate(b, vec=(0, 0, taille[2]/2), verts=b.verts)
    if arrondi: bmesh.ops.bevel(b, geom=b.edges[:], offset=min(arrondi, min(taille)*.49), segments=4, profile=.5, affect="EDGES")
    return objet(nom, b, m, p, r)
def sphere(nom, p, rayon, m, etire=(1, 1, 1), r=0):
    """p : centre"""
    b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=32, v_segments=20, radius=rayon); bmesh.ops.scale(b, vec=etire, verts=b.verts); return objet(nom, b, m, p, r)
def cone(nom, p, r1, r2, h, m, cotes=32, r=0):
    """p : milieu du dessous ; r1 en bas, r2 en haut"""
    b = bmesh.new(); bmesh.ops.create_cone(b, cap_ends=True, segments=cotes, radius1=r1, radius2=r2, depth=h); bmesh.ops.translate(b, vec=(0, 0, h/2), verts=b.verts); return objet(nom, b, m, p, r)
def cylindre(nom, p, rayon, h, m, cotes=32, r=0): return cone(nom, p, rayon, rayon, h, m, cotes, r)
def gelule(nom, p, rayon, h, m, r=0, r2=None):
    """cylindre aux bouts ronds, qui descend de p sur la hauteur h"""
    b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=24, v_segments=16, radius=1); r2 = r2 or rayon
    for v in b.verts:
        k = rayon if v.co.z > 0 else r2; bas = v.co.z <= 1e-6; v.co = v.co*k; v.co.z += -h if bas else 0
    return objet(nom, b, m, p, r)
def anneau(nom, p, rayon, epais, m, r=0):
    b = bmesh.new(); n, k = 40, 14; V = [[b.verts.new(((rayon+epais*math.cos(j/k*math.tau))*math.cos(i/n*math.tau), (rayon+epais*math.cos(j/k*math.tau))*math.sin(i/n*math.tau), epais*math.sin(j/k*math.tau))) for j in range(k)] for i in range(n)]
    for i in range(n):
        for j in range(k): b.faces.new((V[i][j], V[(i+1) % n][j], V[(i+1) % n][(j+1) % k], V[i][(j+1) % k]))
    return objet(nom, b, m, p, r)
def forme(nom, points, faces, m, p=(0, 0, 0), r=0, lisse=False):
    b = bmesh.new(); V = [b.verts.new(x) for x in points]; [b.faces.new([V[i] for i in f]) for f in faces]; bmesh.ops.recalc_face_normals(b, faces=b.faces); return objet(nom, b, m, p, r, lisse)
def extrude(nom, contour, h, m, p=(0, 0, 0), r=0):
    """contour [(x, y), …] fermé, épaissi vers le haut"""
    n = len(contour); return forme(nom, [(x, y, 0) for x, y in contour]+[(x, y, h) for x, y in contour], [list(range(n))[::-1], list(range(n, 2*n))]+[(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)], m, p, r)
def texte(nom, p, s, taille, m, epais=.03, r=(90, 0, 0)):
    c = bpy.data.curves.new(nom, "FONT"); c.body = s; c.size = taille; c.extrude = epais*taille; c.align_x = "CENTER"; o = bpy.data.objects.new(nom, c); S.collection.objects.link(o); c.materials.append(matiere(m)); o.location = p; o.rotation_euler = tourne3(r); return o
def groupe(nom, objets, p=(0, 0, 0), r=0):
    """réunit des objets : on déplace ensuite le groupe d'un bloc"""
    g = bpy.data.objects.new(nom, None); S.collection.objects.link(g); g.empty_display_size = .1
    for o in objets: (o.g if isinstance(o, Perso) else o).parent = g
    g.location = p; g.rotation_euler = tourne3(r); return g
def copie(o, p, r=0, e=1):
    """copie légère d'un objet ou d'un groupe"""
    def c(x, pere):
        y = x.copy(); S.collection.objects.link(y); y.parent = pere; [c(z, y) for z in x.children]; return y
    y = c(o, None); y.location = p; y.rotation_euler = tourne3(r); y.scale = [e]*3 if not hasattr(e, "__len__") else e; return y
def sol(couleur="#7fa36b", taille=60, relief=0, graine=1):
    """un sol ; relief : hauteur des collines autour, le milieu reste plat"""
    b = bmesh.new(); bmesh.ops.create_grid(b, x_segments=70, y_segments=70, size=taille/2); h = random.Random(graine); A = [(h.uniform(.5, 1.6)*6/taille, h.uniform(0, 6), h.uniform(0, 6)) for _ in range(6)]
    if relief:
        for v in b.verts: d = math.hypot(v.co.x, v.co.y)/(taille/2); k = max(0, min(1, (d-.22)/.35)); v.co.z = k*k*relief*(.55+.45*sum(math.sin(v.co.x*a+q)*math.cos(v.co.y*a+w) for a, q, w in A)/3)
    return objet("Sol", b, matiere(couleur, .95), lisse=bool(relief))
def disperse(fait, n, zone, vide=None, graine=1):
    """appelle fait(x, y, hasard) n fois dans zone (x0, y0, x1, y1), hors du cercle vide (x, y, rayon)"""
    h = random.Random(graine); k = 0
    for _ in range(n*20):
        if k >= n: break
        x, y = h.uniform(zone[0], zone[2]), h.uniform(zone[1], zone[3])
        if vide and math.hypot(x-vide[0], y-vide[1]) < vide[2]: continue
        fait(x, y, h); k += 1
def arbre(nom, p, h=4, feuilles="#4d8a4a", tronc="#7a5a3c", sapin=False):
    x = [cone(nom+" tronc", (0, 0, 0), h*.045, h*.03, h*.45, tronc, 10)]
    if sapin: x += [cone(nom+" %d" % i, (0, 0, h*(.18+.22*i)), h*(.26-.06*i), h*.02, h*.36, feuilles, 14) for i in range(3)]
    else: x += [sphere(nom+" %d" % i, (h*a, h*b, h*c), h*d, feuilles) for i, (a, b, c, d) in enumerate(((0, 0, .68, .24), (.15, .05, .56, .17), (-.14, .06, .58, .18), (.02, -.13, .6, .16)))]
    return groupe(nom, x, p)
def nuage(nom, p, e=1): return groupe(nom, [sphere(nom+" %d" % i, (a*e, 0, b*e), c*e, matiere("#ffffff", 1), (1, .8, .75)) for i, (a, b, c) in enumerate(((0, 0, 1), (1.1, -.1, .75), (-1.1, -.15, .7), (.45, .4, .7)))], p)
def pieces3d(p=(0, 0, 0), echelle=10, r=0):
    """les pièces 3D du projet (FreeCAD), agrandies : échelle 10 = une pièce de 60 mm fait 60 cm"""
    if not T.get("maillage"): raise ValueError("ce projet n'a pas de pièce 3D")
    M = json.load(open(T["maillage"]+"/meta.json")); B = open(T["maillage"]+"/maillage.bin", "rb").read(); L = []
    for q in M["pieces"]:
        s = array.array("f"); s.frombytes(B[q["sommets"][0]:q["sommets"][0]+q["sommets"][1]*4]); t = array.array("I"); t.frombytes(B[q["triangles"][0]:q["triangles"][0]+q["triangles"][1]*4]); k = echelle/1000
        d = bpy.data.meshes.new(q["nom"]); d.from_pydata([(s[i]*k, s[i+1]*k, s[i+2]*k) for i in range(0, len(s), 6)], [], [tuple(t[i:i+3]) for i in range(0, len(t), 3)]); b = bmesh.new(); b.from_mesh(d); bmesh.ops.remove_doubles(b, verts=b.verts, dist=k*.01)
        c = "#"+"".join("%02x" % round(255*x) for x in q["couleur"]); L.append(objet(q["nom"], b, matiere(c, .45, verre=0 if q["opacite"] > .98 else 1-q["opacite"]))); bpy.data.meshes.remove(d)
    return groupe("Pièces", L, p, r)
# ---------- lumière
AMB = dict(jour=("#8fc4ee", 1.0, "#fff3dd", 4.0, (50, 0, 35)), matin=("#e8cdbd", .85, "#ffe0bd", 3.0, (70, 0, 60)), soir=("#c9a0a8", .7, "#ffc79a", 2.6, (74, 0, -60)), nuit=("#0e1a36", .5, "#9db8ff", .7, (45, 0, -40)), studio=("#e9edf2", .9, "#ffffff", 2.4, (42, 0, 30)), interieur=("#cfd6de", .35, "#fff0da", 1.2, (55, 0, 25)))
def ambiance(quoi="jour", ciel=None, force=1):
    c, f, s, e, a = AMB[quoi]; w = S.world; b = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); b.inputs["Color"].default_value = [*lin(ciel or c), 1]; b.inputs["Strength"].default_value = f*force
    o = bpy.data.objects.get("Soleil") or bpy.data.objects.new("Soleil", bpy.data.lights.new("Soleil", "SUN")); o.name in S.collection.objects or S.collection.objects.link(o); o.data.color = lin(s); o.data.energy = e*force; o.data.angle = .06; o.rotation_euler = tourne3(a); return o
def lampe(nom, p, couleur="#ffd9a0", watts=60, taille=.15):
    d = bpy.data.lights.new(nom, "POINT"); d.color = lin(couleur); d.energy = watts; d.shadow_soft_size = taille; o = bpy.data.objects.new(nom, d); S.collection.objects.link(o); o.location = p; return o
# ---------- mouvements : t en secondes
def cle(o, champ, t, doux=True):
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER" if doux else "LINEAR"; o.keyframe_insert(champ, frame=fr(t))
def bouge(o, t, p=None, r=None, e=None, doux=True):
    """à la seconde t, l'objet est à la place p, tourné de r (degrés), à la taille e"""
    o = o.g if isinstance(o, Perso) else o
    if p is not None: o.location = p; cle(o, "location", t, doux)
    if r is not None: o.rotation_euler = tourne3(r); cle(o, "rotation_euler", t, doux)
    if e is not None: o.scale = [e]*3 if not hasattr(e, "__len__") else e; cle(o, "scale", t, doux)
    return o
def lumiere(l, t, watts): l.data.energy = watts; l.data.keyframe_insert("energy", frame=fr(t))
class Perso:
    """personnage simple : articulations épaules, coudes, hanches, genoux, tête ; il regarde vers -Y"""
    def __init__(s, nom, p, peau, haut, bas, cheveux, taille, tete, coiffure, chaussures, r):
        T_ = s.T = taille; J = lambda n, q, pere: s._j(nom+" "+n, q, pere); s.nom = nom; s.g = J("", (0, 0, 0), None); s.g.name = nom; jb, tr = T_*.40, T_*.27; s.jb = jb
        s.corps = J("corps", (0, 0, jb), s.g); m = matiere(haut, .8); pn = matiere(bas, .85); pe = matiere(peau, .55)
        s._o(gelule(nom+" buste", (0, 0, tr*.72), T_*.095, tr*.5, m, r2=T_*.105), s.corps, (1, .78, 1)); s._o(gelule(nom+" bassin", (0, 0, T_*.02), T_*.1, T_*.012, pn), s.corps, (1, .78, 1)); s._o(cylindre(nom+" cou", (0, 0, tr*.86), T_*.035, T_*.08, pe), s.corps)
        R_ = T_*.105*tete; s.tete = J("tête", (0, 0, tr+T_*.045), s.corps); z = R_*.92; s._o(sphere(nom+" visage", (0, 0, z), R_, pe, (.94, .92, 1)), s.tete); no = matiere("#1c1a1e", .25); s.yeux = []
        for x in (-1, 1): s.yeux.append(s._o(sphere(nom+" œil", (x*R_*.36, -R_*.82, z+R_*.06), R_*.115, no, (.85, .5, 1.25)), s.tete)); s._o(sphere(nom+" oreille", (x*R_*.92, 0, z), R_*.18, pe, (.5, .8, 1)), s.tete); s._o(cube(nom+" sourcil", (x*R_*.36, -R_*.86, z+R_*.3), (R_*.26, R_*.07, R_*.06), matiere(cheveux, .9), R_*.02), s.tete)
        s._o(sphere(nom+" nez", (0, -R_*.93, z-R_*.12), R_*.09, pe), s.tete); s.bouche = s._o(sphere(nom+" bouche", (0, -R_*.83, z-R_*.38), R_*.17, matiere("#8a2f35", .6), (1.15, .4, .28)), s.tete)
        if coiffure != "aucune":
            c = matiere(cheveux, .85); s._o(sphere(nom+" cheveux", (0, R_*.12, z+R_*.17), R_*1.03, c, (.98, .95, .92)), s.tete)
            if coiffure == "longs": s._o(gelule(nom+" longueur", (0, R_*.42, z+R_*.1), R_*.82, R_*1.25, c, r2=R_*.6), s.tete, (1, .55, 1))
            if coiffure == "queue": s._o(gelule(nom+" queue", (0, R_*1.05, z+R_*.45), R_*.26, R_*1.1, c, r2=R_*.14), s.tete)
            if coiffure == "herisses": [s._o(cone(nom+" mèche", (math.sin(a)*R_*.55, R_*.1+math.cos(a)*R_*.4, z+R_*.72), R_*.26, .002, R_*.62, c, 8, (-math.degrees(math.cos(a))*.5, math.degrees(math.sin(a))*.5, 0)), s.tete) for a in [i/7*math.tau for i in range(7)]]
        s.b, s.a, s.j, s.k = {}, {}, {}, {}
        for q, x in (("g", 1), ("d", -1)):
            s.b[q] = J("épaule "+q, (x*T_*.115, 0, tr*.74), s.corps); s._o(gelule(nom+" bras "+q, (0, 0, 0), T_*.038, T_*.115, m, r2=T_*.034), s.b[q]); s.a[q] = J("coude "+q, (0, 0, -T_*.13), s.b[q]); s._o(gelule(nom+" avant-bras "+q, (0, 0, 0), T_*.032, T_*.1, pe, r2=T_*.026), s.a[q]); s._o(sphere(nom+" main "+q, (0, 0, -T_*.135), T_*.038, pe, (.8, .9, 1.1)), s.a[q])
            s.j[q] = J("hanche "+q, (x*T_*.055, 0, 0), s.corps); s._o(gelule(nom+" cuisse "+q, (0, 0, 0), T_*.052, jb*.42, pn, r2=T_*.043), s.j[q]); s.k[q] = J("genou "+q, (0, 0, -jb*.48), s.j[q]); s._o(gelule(nom+" jambe "+q, (0, 0, 0), T_*.043, jb*.38, pn, r2=T_*.036), s.k[q]); s._o(cube(nom+" pied "+q, (0, -T_*.028, -jb*.52), (T_*.075, T_*.15, T_*.05), matiere(chaussures, .7), T_*.02), s.k[q])
        for q, x in (("g", 1), ("d", -1)): s.b[q].rotation_euler = tourne3((0, -7*x, 0))
        s.g.location = p; s.g.rotation_euler = tourne3(r)
    def _j(s, n, q, pere): o = bpy.data.objects.new(n, None); S.collection.objects.link(o); o.empty_display_size = .03; o.parent = pere; o.location = q; return o
    def _o(s, o, pere, e=(1, 1, 1)): o.parent = pere; o.scale = e; return o
    def pose(s, t, **k):
        """à la seconde t : corps, tete=(avant, côté, tour) ; bras_g, bras_d=(avant, écart) ; coude_g… ; jambe_g… ; genou_g… en degrés"""
        for n, v in k.items():
            v = v if hasattr(v, "__len__") else (v,); a, b, c = (*v, 0, 0)[:3]; x, _, q = n.partition("_"); u = 1 if q == "g" else -1
            o, r = {"corps": lambda: (s.corps, (a, b, c)), "tete": lambda: (s.tete, (a, b, c)), "bras": lambda: (s.b[q], (-a, -(b+7)*u, c)), "coude": lambda: (s.a[q], (-a, 0, 0)), "jambe": lambda: (s.j[q], (-a, -b*u, 0)), "genou": lambda: (s.k[q], (a, 0, 0))}[x]()
            o.rotation_euler = tourne3(r); cle(o, "rotation_euler", t)
        return s
    def repos(s, t): return s.pose(t, corps=0, tete=0, bras_g=0, bras_d=0, coude_g=8, coude_d=8, jambe_g=0, jambe_d=0, genou_g=0, genou_d=0)
    def marche(s, de, a, vers, court=False):
        """va jusqu'à vers=(x, y) entre les secondes de et a"""
        p = Vector(s.g.location); q = Vector((*vers[:2], vers[2] if len(vers) > 2 else p.z)); d = q-p; ang = math.atan2(d.x, -d.y) if d.length > .01 else s.g.rotation_euler.z; r0 = s.g.rotation_euler.z; ang += round((r0-ang)/math.tau)*math.tau
        cle(s.g, "rotation_euler", de); s.g.rotation_euler.z = ang; cle(s.g, "rotation_euler", min(a, de+.35)); s.repos(de); s.g.location = p; cle(s.g, "location", de, False); s.g.location = q; cle(s.g, "location", a, False)
        n = max(2, round(d.length/(s.T*(.62 if court else .42)))); A = 46 if court else 27
        for i in range(n):
            t = de+(a-de)*(i+.5)/n; g, h = ("g", "d") if i % 2 else ("d", "g")
            s.pose(t, corps=8 if court else 2, **{"jambe_"+g: A, "jambe_"+h: -A*.8, "genou_"+g: 12, "genou_"+h: 45 if court else 22, "bras_"+g: -A*.9, "bras_"+h: A*.9, "coude_"+g: 70 if court else 18, "coude_"+h: 80 if court else 25}); s.corps.location.z = s.jb*.965; cle(s.corps, "location", t); s.corps.location.z = s.jb; cle(s.corps, "location", de+(a-de)*i/n)
        s.corps.location.z = s.jb; cle(s.corps, "location", a); return s.repos(a)
    def court(s, de, a, vers): return s.marche(de, a, vers, True)
    def tourne(s, de, a, angle):
        """se tourne : 0 vers la caméra de face (-Y), 90 vers la droite (+X), 180 de dos"""
        cle(s.g, "rotation_euler", de); s.g.rotation_euler.z = math.radians(angle); cle(s.g, "rotation_euler", a); return s
    def salue(s, de, a, bras="d"):
        s.repos(de); t = de+.35; k = 0; s.pose(t, **{"bras_"+bras: (20, 135), "coude_"+bras: 25})
        while t+.25 < a-.35: t += .25; k += 1; s.pose(t, **{"bras_"+bras: (20, 135+(18 if k % 2 else -12)), "coude_"+bras: 25})
        return s.pose(a, **{"bras_"+bras: 0, "coude_"+bras: 8})
    def montre(s, de, a, bras="d", haut=85): s.pose(de, **{"bras_"+bras: 0, "coude_"+bras: 8}); s.pose(de+.4, **{"bras_"+bras: (haut, 5), "coude_"+bras: 0}); s.pose(max(de+.4, a-.4), **{"bras_"+bras: (haut, 5), "coude_"+bras: 0}); return s.pose(a, **{"bras_"+bras: 0, "coude_"+bras: 8})
    def saute(s, t, hauteur=.45):
        z = s.g.location.z
        for q, u, j, g, b in ((0, 0, 0, 0, 0), (.18, -.12, 45, 85, -35), (.42, 1, 8, 12, 150), (.68, 0, 25, 45, 60), (.95, 0, 0, 0, 0)): s.g.location.z = z+hauteur*max(0, u); cle(s.g, "location", t+q); s.corps.location.z = s.jb*(1+min(0, u)*1.3); cle(s.corps, "location", t+q); s.pose(t+q, jambe_g=j, jambe_d=j, genou_g=g, genou_d=g, bras_g=b, bras_d=b)
        return s
    def parle(s, de, a):
        t, k = de, 0; h = random.Random(int(de*100)); e = s.bouche.scale[:]
        while t < a: s.bouche.scale = (e[0]*h.uniform(.8, 1.1), e[1], e[2]*(h.uniform(1.8, 3.6) if k % 2 else .8)); cle(s.bouche, "scale", t); s.pose(t, tete=(h.uniform(-5, 4), h.uniform(-3, 3), h.uniform(-6, 6))) if k % 3 == 0 else None; t += .13; k += 1
        s.bouche.scale = e; cle(s.bouche, "scale", a); return s
    def cligne(s, *ts):
        for t in ts:
            for o in s.yeux:
                for q, v in ((0, 1), (.07, .1), (.16, 1)): o.scale.z = v; cle(o, "scale", t+q)
        return s
    def assis(s, t, hauteur=.45): s.corps.location.z = hauteur; cle(s.corps, "location", t); return s.pose(t, jambe_g=88, jambe_d=88, genou_g=88, genou_d=88, bras_g=30, bras_d=30, coude_g=35, coude_d=35)
    def debout(s, t): s.corps.location.z = s.jb; cle(s.corps, "location", t); return s.repos(t)
    def tient(s, o, main="d", p=(0, -.03, -.02)): o.parent = s.a[main]; o.location = (p[0], p[1], p[2]-s.T*.15); return s
def personnage(nom, p=(0, 0, 0), peau="#e8b48f", haut="#2f6fb5", bas="#2b3342", cheveux="#3b2a20", taille=1.7, tete=1.25, coiffure="courts", chaussures="#f2f2f2", r=0): return Perso(nom, p, peau, haut, bas, cheveux, taille, tete, coiffure, chaussures, r)
# ---------- caméra : un plan = un cadrage, de telle à telle seconde
def plan(nom, de, a, oeil, vise, vers=None, vise_vers=None, focale=35):
    """oeil : place de la caméra ; vise : point ou objet suivi ; vers, vise_vers : où elle finit"""
    c = bpy.data.cameras.new(nom); c.lens = focale; o = bpy.data.objects.new("Caméra "+nom, c); S.collection.objects.link(o); o.location = oeil; b = bpy.data.objects.new("Visée "+nom, None); S.collection.objects.link(b); b.empty_display_size = .05; q = o.constraints.new("TRACK_TO"); q.target = b; q.track_axis = "TRACK_NEGATIVE_Z"; q.up_axis = "UP_Y"
    if hasattr(vise, "__len__"):
        b.location = vise
        if vise_vers: cle(b, "location", de); b.location = vise_vers; cle(b, "location", a)
    else: s = vise.tete if isinstance(vise, Perso) else vise; k = b.constraints.new("COPY_LOCATION"); k.target = s
    if vers: cle(o, "location", de); o.location = vers; cle(o, "location", a)
    m = S.timeline_markers.new(nom, frame=fr(de)); m.camera = o; PLANS.append(dict(nom=nom, de=float(de), a=float(a), cam=o)); return o
def cadre_auto(sur=None):
    """vue d'ensemble, ou de près sur les objets donnés"""
    o = bpy.data.objects.get("Caméra auto")
    if not o: o = bpy.data.objects.new("Caméra auto", bpy.data.cameras.new("auto")); S.collection.objects.link(o)
    bpy.context.view_layer.update(); P = [x.matrix_world @ Vector(c) for x in S.objects if x.type in ("MESH", "FONT") and x.name != "Sol" and not x.name.startswith("Sol.") for c in x.bound_box]; P = [p for p in P if max(map(abs, p)) < 25]; Q = [x.matrix_world @ Vector(c) for r in sur or [] for x in [r, *r.children_recursive] if x.type in ("MESH", "FONT") for c in x.bound_box]; P = Q or P or [Vector((-2, -2, 0)), Vector((2, 2, 2))]
    a = Vector([min(p[i] for p in P) for i in range(3)]); b = Vector([max(p[i] for p in P) for i in range(3)]); m = (a+b)/2; d = max((b.z-a.z)*2.1, math.hypot(b.x-a.x, b.y-a.y)*1.35, .6) if Q else max((b-a).length*1.05, 1.2); o.location = m+Vector((.35, -1, .14) if Q else (.42, -1, .42)).normalized()*d; o.rotation_euler = (m-o.location).to_track_quat("-Z", "Y").to_euler(); o.data.lens = 35; return o
def mesure_cam(o):
    m = o.matrix_world; return dict(o=[round(v, 4) for v in m.translation], x=[round(v, 5) for v in m.col[0][:3]], y=[round(v, 5) for v in m.col[1][:3]], z=[round(v, 5) for v in m.col[2][:3]], f=round(o.data.lens/o.data.sensor_width*2, 5))
def rendu(f, w, h, ech):
    r = S.render; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 90; r.filepath = f; S.eevee.taa_render_samples = ech; bpy.ops.render.render(write_still=True)
BRUME = {}
def brume(distance=40, couleur=None):
    """tout s'efface peu à peu avec l'éloignement ; distance en mètres : petite = brume épaisse"""
    BRUME.update(d=distance, c=couleur)
def embrume():
    if not BRUME: return
    b = next(n for n in S.world.node_tree.nodes if n.type == "BACKGROUND"); f = b.inputs["Strength"].default_value; c = [*lin(BRUME["c"]), 1] if BRUME["c"] else [min(1, x*f) for x in b.inputs["Color"].default_value[:3]]+[1]
    for m in bpy.data.materials:
        if not m.use_nodes or m.node_tree.nodes.get("brume"): continue
        N = m.node_tree; s = next((n for n in N.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not s or not s.inputs["Surface"].links: continue
        a = s.inputs["Surface"].links[0].from_socket; k = N.nodes.new("ShaderNodeCameraData"); q = N.nodes.new("ShaderNodeMath"); q.operation = "DIVIDE"; q.inputs[1].default_value = -BRUME["d"]; x = N.nodes.new("ShaderNodeMath"); x.operation = "EXPONENT"; e = N.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = c; g = N.nodes.new("ShaderNodeMixShader"); g.name = "brume"
        N.links.new(k.outputs["View Distance"], q.inputs[0]); N.links.new(q.outputs[0], x.inputs[0]); N.links.new(x.outputs[0], g.inputs[0]); N.links.new(e.outputs[0], g.inputs[1]); N.links.new(a, g.inputs[2]); N.links.new(g.outputs[0], s.inputs["Surface"])
def photo(dit, t=None, nom=None, sur=None):
    """une image de la scène telle qu'elle est, visible tout de suite dans l'app"""
    PHOTOS[0] += 1
    if PHOTOS[0] > 30 or T.get("muet"): return
    embrume(); sur = [getattr(x, "g", x) for x in (sur if isinstance(sur, (list, tuple)) else [sur])] if sur is not None else None
    p = None if sur else next((x for x in PLANS if x["nom"] == nom), None) or (next((x for x in PLANS if x["de"] <= (t or 0) < x["a"]), PLANS[0]) if PLANS else None); t = t if t is not None else (p["de"]+p["a"])/2 if p else 0
    S.frame_set(fr(t)); S.camera = p["cam"] if p else cadre_auto(sur); bpy.context.view_layer.update(); n = "%d.jpg" % (time.time()*1000); os.makedirs(D+"/photos", exist_ok=True); rendu(D+"/photos/."+n, 960, 540, 24); os.replace(D+"/photos/."+n, D+"/photos/"+n)
    with open(D+"/photos.jsonl", "a") as h: h.write(json.dumps(dict(f=n, x=str(dit)[:140], e=ETAPE[0], t=round(t, 2), plan=p["nom"] if p else None, h=time.time(), cam=mesure_cam(S.camera), v=T["v"]), ensure_ascii=False)+"\n")
def exporter():
    """la scène en volumes simples pour l'app, en centimètres : une pièce par objet principal, matière et partie mobile, puis les mouvements image par image"""
    fin = max([1]+[fr(p["a"])-1 for p in PLANS]); S.frame_set(1); dg = bpy.context.evaluated_depsgraph_get(); G = {}; MOB = []; total = 0
    def mobile(o):
        while o:
            if o.animation_data and o.animation_data.action or len(o.constraints): return o
            o = o.parent
    for o in S.objects:
        if o.type not in ("MESH", "FONT") or total > 900000: continue
        e = o.evaluated_get(dg); m = e.to_mesh()
        if not m: continue
        m.calc_loop_triangles(); q = o; b_ = mobile(o) if PLANS else None
        while q.parent: q = q.parent
        if b_:  # position dans la partie qui bouge
            M = Matrix(); x = o
            while x != b_: M = x.matrix_local @ M; x = x.parent
            if b_ not in MOB: MOB.append(b_)
        else: M = o.matrix_world
        mt = o.active_material; c = tuple(mt.diffuse_color) if mt else (.8, .8, .8, 1); c = (*c[:3], .12) if mt and mt.use_nodes and any(n.type in ("BSDF_TRANSPARENT", "VOLUME_SCATTER", "PRINCIPLED_VOLUME") for n in mt.node_tree.nodes) else c; so, ix, ar = G.setdefault((q.name, c, MOB.index(b_) if b_ else -1), (array.array("f"), array.array("I"), array.array("f"))); N = M.to_3x3().inverted_safe().transposed(); V = [M @ v.co*100 for v in m.vertices]; nl = m.corner_normals; inv = M.determinant() < 0
        for t in m.loop_triangles:
            b = len(so)//6
            for v, l in zip(t.vertices, t.loops): n = (N @ nl[l].vector).normalized(); so.extend((*V[v], *n))
            ix.extend((b, b+2, b+1) if inv else (b, b+1, b+2))
        if len(m.polygons) < 4000:
            F = {}
            for p in m.polygons:
                for k in p.edge_keys: F.setdefault(k, []).append(p.normal)
            for (a, b), n in F.items():
                if len(n) != 2 or n[0].dot(n[1]) < .7: ar.extend((*V[a], *V[b]))
        total += len(m.loop_triangles); e.to_mesh_clear()
    P = []; pas = max(1, math.ceil(fin/1500)); L = list(range(1, fin+1, pas)) if PLANS else []; pi = array.array("f"); ca = array.array("f"); srgb = lambda c: [round(min(1, x*12.92 if x < .0031308 else 1.055*x**(1/2.4)-.055), 3) for x in c[:3]]
    for f in L:
        S.frame_set(f); bpy.context.view_layer.update()
        for o in MOB:
            for r in o.matrix_world[:3]: pi.extend((r[0], r[1], r[2], r[3]*100))
        o = next((p["cam"] for p in reversed(PLANS) if fr(p["de"]) <= f), PLANS[0]["cam"]); c = mesure_cam(o); ca.extend((*[v*100 for v in c["o"]], *c["x"], *c["y"], *c["z"], c["f"]))
    with open(D+"/scene.neuf", "wb") as h:
        def met(a): o = h.tell(); a.tofile(h); return [o, len(a)]
        for (n, c, k), (so, ix, ar) in G.items():
            if not ix: continue
            X = [so[i::6] for i in range(3)]; P.append(dict(nom=n, couleur=srgb(c), opacite=c[3], piste=k, sommets=met(so), triangles=met(ix), aretes=met(ar), faces=[[0, len(ix)//3, "Autre", None]], cotes=[], boite=[round(min(x), 2) for x in X]+[round(max(x), 2) for x in X]))
        anim = dict(n=len(L), ips=IPS/pas, m=len(MOB), pistes=met(pi), cams=met(ca)) if L else None
    b = next(n for n in S.world.node_tree.nodes if n.type == "BACKGROUND"); f = b.inputs["Strength"].default_value
    json.dump(dict(pieces=P, anim=anim, fond=srgb([min(1, x*f) for x in b.inputs["Color"].default_value[:3]])), open(D+"/scene.json", "w"), ensure_ascii=False); os.replace(D+"/scene.neuf", D+"/scene.bin")
def reglages():
    global S
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.world = S.world or bpy.data.worlds.new("Monde"); S.world.use_nodes = True; N = S.world.node_tree
    if not any(n.type == "BACKGROUND" for n in N.nodes): b = N.nodes.new("ShaderNodeBackground"); o = N.nodes.new("ShaderNodeOutputWorld"); N.links.new(b.outputs[0], o.inputs[0])
    S.render.engine = "BLENDER_EEVEE"; S.render.fps = IPS
    try: S.view_settings.view_transform = "Khronos PBR Neutral"
    except TypeError: S.view_settings.view_transform = "Standard"
    ambiance("jour")
def construire():
    reglages(); G = {k: v for k, v in globals().items() if k in "matiere cube sphere cone cylindre gelule anneau forme extrude texte groupe copie sol disperse arbre nuage pieces3d brume ambiance lampe lumiere bouge personnage plan photo bpy math random Vector".split()}
    complet = any(e == "mouvements" for e, _, _ in T["scripts"])  # la scène entière : les photos se font plan par plan
    for e, f, neuf in T["scripts"]:
        ETAPE[0] = e; T["script"] = f; random.seed(1); avant = set(S.objects); exec(compile(open(f, encoding="utf-8").read(), f, "exec"), G); bpy.context.view_layer.update()
        if neuf and not complet and e != "mouvements": photo({"decor": "Le décor", "personnages": "Les personnages et les objets"}[e]); racines = [o for o in S.objects if o not in avant and not o.parent and o.type in ("MESH", "FONT", "EMPTY")] if e == "personnages" and not complet else []; [photo(o.name+", de près", sur=o) for o in sorted(racines, key=lambda o: -len(o.children_recursive))[:4]]
    T["script"] = None; S.frame_start = 1; S.frame_end = max(1, *[fr(p["a"])-1 for p in PLANS]) if PLANS else 1
    if complet:
        ETAPE[0] = "scene"
        for p in PLANS[:12]:
            for k in ((.2, .82) if len(PLANS) < 7 else (.5,)): photo(p["nom"], p["de"]+(p["a"]-p["de"])*k, p["nom"])
    embrume(); exporter(); S.frame_set(1); S.camera = PLANS[0]["cam"] if PLANS else cadre_auto(); bpy.ops.wm.save_as_mainfile(filepath=D+"/scene.blend", compress=True, copy=True)
    if os.path.exists(D+"/scene.blend1"): os.remove(D+"/scene.blend1")
    R.update(ok=True, plans=[{k: v for k, v in p.items() if k != "cam"} for p in PLANS], duree=max([p["a"] for p in PLANS], default=0), objets=len({p.name for p in S.objects if not p.parent and p.type in ("MESH", "FONT", "EMPTY") and not p.name.startswith("Visée")}))
def filmer():
    """toutes les images à la suite : deux fois plus rapide qu'une par une ; les repères de la scène changent de caméra"""
    global S
    bpy.ops.wm.open_mainfile(filepath=D+"/rendu.blend"); S = bpy.context.scene; r = S.render; r.resolution_x, r.resolution_y, r.resolution_percentage = T["w"], T["h"], 100; r.image_settings.file_format = "JPEG"; r.image_settings.quality = 94 if T["haute"] else 86; S.eevee.taa_render_samples = T["ech"]; r.filepath = T["sortie"]+"/#####"
    if T["haute"]: S.eevee.use_raytracing = True; r.use_motion_blur = True; r.motion_blur_shutter = .35
    else: S.eevee.shadow_ray_count = 1; S.eevee.shadow_step_count = 2; S.eevee.use_raytracing = False
    bpy.ops.render.render(animation=True); R.update(ok=True, n=S.frame_end)
try: construire() if T["quoi"] == "scene" else filmer()
except BaseException as e:
    tb = [x for x in traceback.extract_tb(e.__traceback__) if x.filename == T.get("script")]; R["erreur"] = (f"{os.path.basename(T['script'])}, ligne {tb[-1].lineno} : " if tb else "")+f"{type(e).__name__}: {e}"+("" if tb else "\n"+traceback.format_exc()[-600:])
json.dump(R, open(T["resultat"], "w"), ensure_ascii=False); sys.stdout.flush(); os._exit(0)
