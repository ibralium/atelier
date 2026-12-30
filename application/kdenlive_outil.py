#!/usr/bin/env python3
# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Génère, vérifie et rend des projets Kdenlive à partir d'un fichier montage.json.

  python3 kdenlive_outil.py creer    montage.json [--forcer]
  python3 kdenlive_outil.py verifier projet.kdenlive
  python3 kdenlive_outil.py image    projet.kdenlive 3.5 sortie.png
  python3 kdenlive_outil.py rendu    projet.kdenlive sortie.mp4
  python3 kdenlive_outil.py effets   [mot]
Voir LISEZMOI.md pour le format. Aucune dépendance hors Python, melt et kdenlive.
"""
import argparse, glob, hashlib, json, os, shutil, signal, subprocess, sys, tempfile, time, uuid
import xml.etree.ElementTree as ET

PARTAGE = "/usr/share/kdenlive"
LUMAS = PARTAGE + "/lumas/HD/"
ESPACE = uuid.UUID("6f1d2c52-6a0e-4c59-9d38-0c8f6f0b7a11")


def erreur(msg):
    sys.exit("Erreur : " + msg)


def prop(parent, nom, valeur):
    e = ET.SubElement(parent, "property", name=nom)
    e.text = str(valeur)
    return e


def catalogue():
    """id -> (service MLT, nom) pour tous les effets et transitions installés."""
    res = {}
    for f in glob.glob(PARTAGE + "/effects/*.xml") + glob.glob(PARTAGE + "/transitions/*.xml"):
        try:
            racine = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for e in racine.iter():
            if e.tag.split("}")[-1] in ("effect", "transition") and e.get("tag"):
                nom = next((c.text for c in e if c.tag.split("}")[-1] == "name"), "") or ""
                res[e.get("id") or e.get("tag")] = (e.get("tag"), nom)
    return res


def trouver_profil(l, h, ips):
    """Kdenlive refuse d'ouvrir un projet dont le profil n'existe pas : on cherche celui qui correspond."""
    for d in (PARTAGE + "/profiles", "/usr/share/mlt-7/profiles"):
        for f in sorted(glob.glob(d + "/*")):
            v = dict(x.strip().split("=", 1) for x in open(f, errors="replace") if "=" in x)
            try:
                if (int(v["width"]), int(v["height"]), int(v["progressive"])) == (l, h, 1) \
                        and int(v["frame_rate_num"]) == ips * int(v["frame_rate_den"]) \
                        and v["sample_aspect_num"] == v["sample_aspect_den"] and v.get("colorspace") == "709":
                    return os.path.basename(f), v
            except (KeyError, ValueError):
                continue
    erreur(f"aucun profil Kdenlive pour {l}x{h} à {ips} i/s")


class Montage:
    def __init__(self, donnees, base):
        self.d, self.base = donnees, base
        self.fps = int(donnees.get("ips", 30))
        self.l, self.h = donnees.get("format", [1920, 1080])
        self.bpm = float(donnees.get("bpm", 120))
        self.cat = catalogue()
        self.n = 0
        self.clips = {}
        self.fin = 0

    # --- temps : secondes (3.5) ou temps musicaux ("8t")
    def im(self, v):
        if isinstance(v, str) and v.endswith("t"):
            v = float(v[:-1]) * 60 / self.bpm
        return round(float(v) * self.fps)

    def ident(self, prefixe):
        self.n += 1
        return f"{prefixe}{self.n}"

    # --- médias
    def charger(self):
        for i, (nom, c) in enumerate(self.d["clips"].items(), start=4):
            c = dict(c, nom=nom, id=str(i))
            if "fichier" in c:
                c["chemin"] = os.path.normpath(os.path.join(self.base, c["fichier"]))
                if not os.path.exists(c["chemin"]):
                    erreur(f"média introuvable : {c['chemin']}")
                if c["chemin"].lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    c["type"], c["long"] = "image", self.fps * 3600
                else:
                    s = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                        "format=duration:stream=codec_type", "-of", "json", c["chemin"]],
                                       capture_output=True, text=True, check=True)
                    info = json.loads(s.stdout)
                    c["flux"] = {x["codec_type"] for x in info["streams"]}
                    c["type"] = "av"
                    c["long"] = int(float(info["format"]["duration"]) * self.fps + 0.01)
            elif "titre" in c:
                c["type"], c["long"] = "titre", self.fps * 3600
            elif "couleur" in c:
                c["type"], c["long"] = "couleur", self.fps * 3600
            else:
                erreur(f"clip « {nom} » : il faut fichier, titre ou couleur")
            self.clips[nom] = c

    def titre_xml(self, c):
        t = ET.Element("kdenlivetitle", width=str(self.l), height=str(self.h), out="150",
                       duration="150", LC_NUMERIC="C")
        try: from PIL import ImageFont
        except ImportError: ImageFont = None  # la largeur est alors estimée
        for z, ligne in enumerate(c["titre"]):
            taille = ligne.get("taille", 120)
            police = ligne.get("police", "Open Sans")
            gras = ligne.get("gras", True)
            fichier = subprocess.run(["fc-match", "-f", "%{file}", police + (":bold" if gras else "")],
                                     capture_output=True, text=True).stdout
            larg = ImageFont.truetype(fichier, taille).getlength(ligne["texte"]) if ImageFont else len(ligne["texte"])*taille*.56
            x = ligne.get("x", (self.l - larg) / 2)
            it = ET.SubElement(t, "item", {"type": "QGraphicsTextItem", "z-index": str(z)})
            pos = ET.SubElement(it, "position", x=f"{x:.0f}", y=str(ligne.get("y", self.h // 2 - taille)))
            ET.SubElement(pos, "transform").text = "1,0,0,0,1,0,0,0,1"
            ET.SubElement(it, "content", {
                "font": police, "font-pixel-size": str(taille), "font-weight": "700" if gras else "400",
                "font-italic": "0", "font-underline": "0", "letter-spacing": "0", "line-spacing": "0",
                "alignment": "4", "font-color": ligne.get("couleur", "255,255,255,255"),
                "font-outline": str(ligne.get("contour", 0)),
                "font-outline-color": ligne.get("couleur_contour", "0,0,0,255"),
                "shadow": ligne.get("ombre", "1;#90000000;12;4;4"),
                "box-width": f"{larg:.0f}", "box-height": str(int(taille * 1.4)),
            }).text = ligne["texte"]
        ET.SubElement(t, "startviewport", rect=f"0,0,{self.l},{self.h}")
        ET.SubElement(t, "endviewport", rect=f"0,0,{self.l},{self.h}")
        ET.SubElement(t, "background", color=c.get("fond", "0,0,0,0"))
        return ET.tostring(t, encoding="unicode")

    def producteur(self, c, vitesse=1.0, muet=None):
        long = int(c["long"] / vitesse)
        p = ET.SubElement(self.racine, "producer", id=self.ident("producer"), **{"in": "0", "out": str(long - 1)})
        prop(p, "length", long)
        prop(p, "eof", "pause")
        if c["type"] == "av":
            if vitesse != 1.0:
                prop(p, "resource", f"{vitesse:.6f}:{c['chemin']}")
                prop(p, "warp_speed", f"{vitesse:.6f}")
                prop(p, "warp_resource", c["chemin"])
                prop(p, "warp_pitch", 0)
                prop(p, "mlt_service", "timewarp")
            else:
                prop(p, "resource", c["chemin"])
                prop(p, "mlt_service", "avformat-novalidate")
                prop(p, "seekable", 1)
            if muet == "audio" or "audio" not in c["flux"]:
                prop(p, "set.test_audio", 1)
            if muet == "video" or "video" not in c["flux"]:
                prop(p, "set.test_image", 1)
        elif c["type"] == "image":
            prop(p, "resource", c["chemin"])
            prop(p, "mlt_service", "qimage")
        elif c["type"] == "couleur":
            prop(p, "resource", c["couleur"])
            prop(p, "mlt_service", "color")
            prop(p, "mlt_image_format", "rgba")
        else:
            prop(p, "resource", "")
            prop(p, "mlt_service", "kdenlivetitle")
            prop(p, "xmldata", self.titre_xml(c))
            prop(p, "force_reload", 0)
        genre = {"av": 0, "couleur": 4, "image": 5, "titre": 6}[c["type"]]
        if c["type"] == "av":
            genre = 3 if {"audio", "video"} <= c["flux"] else 1 if "audio" in c["flux"] else 2
        prop(p, "kdenlive:clip_type", genre)
        prop(p, "kdenlive:id", c["id"])
        prop(p, "kdenlive:control_uuid", "{%s}" % uuid.uuid5(ESPACE, c["nom"]))
        prop(p, "kdenlive:clipname", c["nom"])
        prop(p, "kdenlive:folderid", -1)
        prop(p, "kdenlive:duration", c["long"])
        return p

    # --- effets
    def filtre(self, parent, ident, params, service=None, **attr):
        if service is None:
            if ident not in self.cat:
                erreur(f"effet inconnu : {ident} (essaie la commande « effets »)")
            service = self.cat[ident][0]
        f = ET.SubElement(parent, "filter", id=self.ident("filter"), **attr)
        prop(f, "mlt_service", service)
        prop(f, "kdenlive_id", ident)
        for k, v in params.items():
            prop(f, k, v)
        prop(f, "kdenlive:collapsed", 0)
        return f

    def effet(self, parent, e, debut, duree, entree):
        """Traduit un raccourci en filtre. Les images clés partent du début du clip."""
        nom, l, h = e["nom"], self.l, self.h
        pas = self.im(e.get("tous_les", "1t"))
        decal = (-debut) % pas
        temps = range(decal, duree, pas)
        bref = max(2, round(self.fps * e.get("retombee", 0.25)))

        def cles(paires, sep="="):
            propre = {}
            for k, v in paires:
                propre.setdefault(k, v)
            return ";".join(f"{entree + k}{sep}{v}" for k, v in sorted(propre.items()) if 0 <= k < duree)

        def pulsation(haut, bas):
            p = [(t, haut) for t in temps]
            p += [(t + min(bref, pas - 1), bas) for t in temps]
            p += [(t - 1, bas) for t in temps if t > 0]
            return cles(p + [(0, bas), (duree - 1, bas)])

        def cadre(z, dx=0, dy=0, op=1):
            return f"{(l - l*z)/2 + dx:.1f} {(h - h*z)/2 + dy:.1f} {l*z:.1f} {h*z:.1f} {op}"

        if nom == "zoom_rythme":
            self.filtre(parent, "qtblend", {"rect": pulsation(cadre(e.get("force", 1.12)), cadre(1)),
                                            "rotation": 0, "compositing": 0, "distort": 0})
        elif nom == "zoom_lent":
            self.filtre(parent, "qtblend", {"rect": cles([(0, cadre(e.get("de", 1))), (duree - 1, cadre(e.get("a", 1.2)))]),
                                            "rotation": 0, "compositing": 0, "distort": 0})
        elif nom == "secousse":
            f = e.get("force", 30)
            p = [(0, cadre(1.08)), (duree - 1, cadre(1.08))]
            for t in temps:
                p += [(t + 2*i, cadre(1.08, f*s/(i+1), -f*s/(i+2))) for i, s in enumerate((1, -1, 1, -1))]
                p.append((t + 8, cadre(1.08)))
            self.filtre(parent, "qtblend", {"rect": cles(p), "rotation": 0, "compositing": 0, "distort": 0})
        elif nom == "flash":
            self.filtre(parent, "brightness", {"level": pulsation(e.get("force", 2.2), 1)})
        elif nom == "decalage_rvb":
            f = e.get("force", 24)
            self.filtre(parent, "avfilter.rgbashift", {"av.rh": pulsation(f, 0), "av.bh": pulsation(-f, 0),
                                                       "av.edge": "smear"})
        elif nom == "glitch":
            f = e.get("force", 0.6)
            self.filtre(parent, "frei0r.glitch0r", {"0": pulsation(f, 0), "1": 0.08, "2": 0.35, "3": pulsation(f, 0)})
        elif nom == "couleurs":
            self.filtre(parent, "avfilter.eq", {"av.contrast": e.get("contraste", 1), "av.brightness": e.get("lumiere", 0),
                                                "av.saturation": e.get("saturation", 1), "av.gamma": e.get("gamma", 1)})
        elif nom == "vignette":
            self.filtre(parent, "frei0r.vignette", {"aspect": 0.5, "clearCenter": e.get("centre", 0.1), "soft": 0.6})
        elif nom == "incrustation":
            # positions en fractions de l'écran : [instant, x, y, taille, opacité, rotation]
            r, a = [], []
            for t, x, y, z, op, rot in e["cles"]:
                k = min(self.im(t), duree - 1)
                r.append((k, f"{x*l:.1f} {y*h:.1f} {z*l:.1f} {z*h:.1f} {op}"))
                a.append((k, rot))
            self.filtre(parent, "qtblend", {"rect": cles(r, "~="), "rotation": cles(a, "~="),
                                            "compositing": 0, "distort": 0})
        elif nom == "machine_a_ecrire":
            self.filtre(parent, "typewriter", {"step_length": e.get("images", 2), "step_sigma": 0,
                                               "random_seed": 0, "macro_type": 1})
        elif nom == "fondu_entree":
            n = self.im(e.get("duree", 0.5))
            p = {"level": 1, "alpha": "0=0;-1=1"} if e.get("transparent") else {"level": "0=0;-1=1", "alpha": 1}
            self.filtre(parent, "fade_from_black", p, **{"in": str(entree), "out": str(entree + n - 1)})
        elif nom == "fondu_sortie":
            n = self.im(e.get("duree", 0.5))
            p = {"level": 1, "alpha": "0=1;-1=0"} if e.get("transparent") else {"level": "0=1;-1=0", "alpha": 1}
            self.filtre(parent, "fade_to_black", p, **{"in": str(entree + duree - n), "out": str(entree + duree - 1)})
        elif nom == "son_fondu_entree":
            n = self.im(e.get("duree", 0.5))
            self.filtre(parent, "fadein", {"gain": 0, "end": 1}, **{"in": str(entree), "out": str(entree + n - 1)})
        elif nom == "son_fondu_sortie":
            n = self.im(e.get("duree", 1))
            self.filtre(parent, "fadeout", {"gain": 1, "end": 0},
                        **{"in": str(entree + duree - n), "out": str(entree + duree - 1)})
        elif nom == "brut":
            self.filtre(parent, e["id"], e.get("params", {}))
        else:
            erreur(f"raccourci d'effet inconnu : {nom}")

    # --- transition entre deux clips qui se suivent sur la même piste
    def melange(self, tr, t, debut, fin, inverse):
        genre = t["type"]
        p = {}
        if genre == "fondu":
            ident, serv = "dissolve", "luma"
            p = {"reverse": int(inverse), "softness": 0, "alpha_over": 1, "fix_background_alpha": 1}
        elif genre == "forme":
            res = LUMAS + t["forme"] + ".pgm"
            if not os.path.exists(res):
                erreur("forme inconnue : " + t["forme"])
            ident, serv = "luma", "luma"
            p = {"resource": res, "reverse": int(inverse), "invert": 0, "softness": t.get("douceur", 0.1),
                 "alpha_over": 1, "fix_background_alpha": 1}
        elif genre == "glisse":
            ident, serv = "slide", "affine"
            x, y = {"gauche": (-100, 0), "droite": (100, 0), "haut": (0, -100), "bas": (0, 100)}[t.get("cote", "gauche")]
            hors, plein = f"{x}% {y}% 100% 100% 100%", "0% 0% 100% 100% 100%"
            p = {"rect": f"0={plein};-1={hors}" if inverse else f"0={hors};-1={plein}"}
        elif genre == "pousse":
            sens = t.get("vers", "left")
            if inverse:
                sens = {"left": "right", "right": "left", "up": "down", "down": "up"}[sens]
            ident = serv = "frei0r.sleid0r_push-" + sens
            p = {"position": "0=1;-1=0" if inverse else "0=0;-1=1"}
        else:
            erreur(f"transition inconnue : {genre}")
        e = ET.SubElement(tr, "transition", id=self.ident("transition"), **{"in": str(debut), "out": str(fin)})
        prop(e, "a_track", 0)
        prop(e, "b_track", 1)
        prop(e, "mlt_service", serv)
        prop(e, "kdenlive_id", ident)
        prop(e, "kdenlive:mixcut", (fin - debut + 1) // 2)
        for k, v in p.items():
            prop(e, k, v)

    def piste(self, piste):
        audio = piste["type"] == "audio"
        blocs, prec = [], None
        for b in piste["elements"]:
            c = self.clips.get(b["clip"]) or erreur(f"clip non déclaré : {b['clip']}")
            deb, dur = self.im(b["debut"]), self.im(b["duree"])
            blocs.append(dict(b, c=c, deb=deb, fin=deb + dur, src=self.im(b.get("depuis", 0)), pl=0))
        blocs.sort(key=lambda b: b["deb"])
        melanges = []
        for b in blocs:
            if prec and b["deb"] < prec["fin"]:
                erreur(f"« {b['clip']} » chevauche « {prec['clip']} » sur {piste['nom']}")
            t = b.get("transition")
            if t:
                if not prec or prec["fin"] != b["deb"]:
                    erreur(f"transition sans clip collé avant « {b['clip']} »")
                m = max(1, self.im(t.get("duree", 0.5)) // 2)
                b["pl"] = 1 - prec["pl"]
                melanges.append((t, b["deb"] - m, b["deb"] + m - 1, b["pl"] == 0))
                prec["fin"] += m
                b["deb"] -= m
                b["src"] -= m
                if b["src"] < 0:      # pas de matière avant le début : on démarre à 0
                    b["src"] = 0
            prec = b
        listes = [[], []]
        for b in blocs:
            v = float(b.get("vitesse", 1))
            dur = b["fin"] - b["deb"]
            if b["src"] + dur > int(b["c"]["long"] / v):
                erreur(f"« {b['clip']} » est trop court : {dur} images demandées, "
                       f"{int(b['c']['long'] / v) - b['src']} disponibles")
            b["prod"] = self.producteur(b["c"], v, "video" if audio else "audio").get("id")
            listes[b["pl"]].append(b)
            self.fin = max(self.fin, b["fin"])
        ids = []
        for liste in listes:
            pl = ET.SubElement(self.racine, "playlist", id=self.ident("playlist"))
            ids.append(pl.get("id"))
            if audio:
                prop(pl, "kdenlive:audio_track", 1)
            pos = 0
            for b in liste:
                if b["deb"] > pos:
                    ET.SubElement(pl, "blank", length=str(b["deb"] - pos))
                dur = b["fin"] - b["deb"]
                en = ET.SubElement(pl, "entry", producer=b["prod"],
                                   **{"in": str(b["src"]), "out": str(b["src"] + dur - 1)})
                prop(en, "kdenlive:id", b["c"]["id"])
                for e in b.get("effets", []):
                    self.effet(en, e, b["deb"], dur, b["src"])
                pos = b["fin"]
        tr = ET.SubElement(self.racine, "tractor", id=self.ident("tractor"), **{"in": "0", "out": "0"})
        if audio:
            prop(tr, "kdenlive:audio_track", 1)
        prop(tr, "kdenlive:trackheight", 70)
        prop(tr, "kdenlive:timeline_active", 1)
        prop(tr, "kdenlive:collapsed", 0)
        prop(tr, "kdenlive:track_name", piste["nom"])
        for i in ids:
            ET.SubElement(tr, "track", hide="video" if audio else "audio", producer=i)
        for m in melanges:
            self.melange(tr, *m)
        if audio:
            for serv, extra in (("volume", {"window": 75, "max_gain": "20dB", "channel_mask": -1}),
                                ("panner", {"channel": -1, "start": 0.5}), ("audiolevel", {"iec_scale": 0})):
                f = ET.SubElement(tr, "filter", id=self.ident("filter"))
                for k, v in dict(extra, mlt_service=serv, internal_added=237, disable=1).items():
                    prop(f, k, v)
        return tr

    # --- sous-titres ASS (avec karaoké mot à mot)
    def sous_titres(self, chemin):
        s = self.d["sous_titres"]
        st = s.get("style", {})

        def h(im):
            cs = round(im * 100 / self.fps)
            return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"
        lignes = ["[Script Info]", "; Script generated by kdenlive_outil", "ScriptType: v4.00+", "Collisions: Normal",
                  f"PlayResX: {self.l}", f"PlayResY: {self.h}", f"LayoutResX: {self.l}", f"LayoutResY: {self.h}",
                  "WrapStyle: 0", "ScaledBorderAndShadow: yes", "YCbCr Matrix: None", "",
                  "[V4+ Styles]",
                  "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
                  "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
                  "Alignment, MarginL, MarginR, MarginV, Encoding",
                  f"Style: Default,{st.get('police', 'Open Sans')},{st.get('taille', 76)},{st.get('chante', '&H0000D7FF')},"
                  f"{st.get('attente', '&H00FFFFFF')},{st.get('contour', '&H00301018')},&H80000000,-1,0,0,0,100,100,0,0,1,"
                  f"{st.get('epaisseur', 5)},2,2,80,80,{st.get('marge', 90)},1", "",
                  "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
        for x in s["lignes"]:
            d, f = self.im(x["debut"]), self.im(x["fin"])
            if "mots" in x:       # [[mot, instant de début], ...]
                debs = [self.im(m[1]) for m in x["mots"]] + [f]
                txt = f"{{\\k{round((debs[0] - d) * 100 / self.fps)}}}" if debs[0] > d else ""
                txt += " ".join(f"{{\\kf{round((debs[i+1] - debs[i]) * 100 / self.fps)}}}{m[0]}"
                                for i, m in enumerate(x["mots"]))
            else:
                txt = x["texte"].replace("\n", "\\N")
            lignes.append(f"Dialogue: 0,{h(d)},{h(f)},Default,,0,0,0,,{txt}")
        with open(chemin, "w", encoding="utf-8") as fic:
            fic.write("\n".join(lignes) + "\n")

    # --- projet complet
    def construire(self, sortie):
        self.charger()
        seq_uuid = "{%s}" % uuid.uuid5(ESPACE, os.path.basename(sortie))
        self.racine = r = ET.Element("mlt", LC_NUMERIC="C", producer="main_bin", version="7.42.0", root=self.base)
        profil, infos = trouver_profil(self.l, self.h, self.fps)
        ET.SubElement(r, "profile", description=infos.get("description", ""), width=str(self.l), height=str(self.h), progressive="1",
                      sample_aspect_num="1", sample_aspect_den="1", display_aspect_num=infos["display_aspect_num"],
                      display_aspect_den=infos["display_aspect_den"], frame_rate_num=str(self.fps), frame_rate_den="1",
                      colorspace="709")
        noir = ET.SubElement(r, "producer", id="black_track", **{"in": "0", "out": "0"})
        bin_ids = [(self.producteur(c).get("id"), c["long"]) for c in self.clips.values()]
        pistes = self.d["pistes"]           # dans l'ordre : du bas vers le haut
        audio = [p for p in pistes if p["type"] == "audio"]
        video = [p for p in pistes if p["type"] == "video"]
        tracteurs = [self.piste(p) for p in audio + video]
        fin = self.fin
        for k, v in {"length": 2147483647, "eof": "continue", "resource": "black", "aspect_ratio": 1,
                     "mlt_service": "color", "kdenlive:playlistid": "black_track", "mlt_image_format": "rgba",
                     "set.test_audio": 0}.items():
            prop(noir, k, v)
        noir.set("out", str(fin - 1))
        for t in tracteurs:
            t.set("out", str(fin - 1))
        seq = ET.SubElement(r, "tractor", id=seq_uuid, **{"in": "0", "out": str(fin - 1)})
        guides = [{"comment": g["texte"], "pos": self.im(g["a"]), "type": g.get("type", 0)}
                  for g in self.d.get("reperes", [])]
        for k, v in {"kdenlive:uuid": seq_uuid, "kdenlive:clipname": self.d.get("nom", "Séquence 1"),
                     "kdenlive:sequenceproperties.hasAudio": 1, "kdenlive:sequenceproperties.hasVideo": 1,
                     "kdenlive:sequenceproperties.activeTrack": len(audio),
                     "kdenlive:sequenceproperties.tracksCount": len(pistes),
                     "kdenlive:sequenceproperties.documentuuid": seq_uuid,
                     "kdenlive:duration": fin, "kdenlive:maxduration": fin, "kdenlive:producer_type": 17,
                     "kdenlive:id": 3, "kdenlive:clip_type": 0, "kdenlive:folderid": 2,
                     "kdenlive:sequenceproperties.groups": "[]",
                     "kdenlive:sequenceproperties.guides": json.dumps(guides, ensure_ascii=False)}.items():
            prop(seq, k, v)
        if "sous_titres" in self.d:
            prop(seq, "kdenlive:sequenceproperties.subtitlesList",
                 json.dumps([{"file": os.path.basename(sortie) + ".ass", "id": 0, "name": "Sous-titres"}]))
            prop(seq, "kdenlive:sequenceproperties.kdenlive:activeSubtitleIndex", 0)
        ET.SubElement(seq, "track", producer="black_track")
        for t in tracteurs:
            ET.SubElement(seq, "track", producer=t.get("id"))
        for i in range(1, len(tracteurs) + 1):
            e = ET.SubElement(seq, "transition", id=self.ident("transition"), **{"in": "0", "out": str(fin - 1)})
            commun = {"a_track": 0, "b_track": i, "internal_added": 237, "always_active": 1}
            if i <= len(audio):
                commun.update({"mlt_service": "mix", "kdenlive_id": "mix", "accepts_blanks": 1, "sum": 1})
            else:
                commun.update({"mlt_service": "qtblend", "kdenlive_id": "qtblend", "compositing": 0,
                               "distort": 0, "rotate_center": 0})
            for k, v in commun.items():
                prop(e, k, v)
        for e in self.d.get("effets_globaux", []):
            self.effet(seq, e, 0, fin, 0)
        if "sous_titres" in self.d:
            f = ET.SubElement(seq, "filter", id=self.ident("filter"))
            for k, v in {"mlt_service": "avfilter.subtitles", "internal_added": 237,
                         "av.filename": sortie + ".ass"}.items():
                prop(f, k, v)
        mb = ET.SubElement(r, "playlist", id="main_bin")
        for k, v in {"folder.-1.2": "Séquences", "sequenceFolder": 2, "docproperties.activetimeline": seq_uuid,
                     "docproperties.opensequences": seq_uuid, "docproperties.uuid": seq_uuid,
                     "docproperties.documentid": int(time.time() * 1000), "docproperties.kdenliveversion": "26.12.0",
                     "docproperties.version": "1.1", "docproperties.profile": profil, "docproperties.audioChannels": 2,
                     "docproperties.enableproxy": 0, "docproperties.seekOffset": 30000,
                     "documentnotes": self.d.get("notes", "")}.items():
            prop(mb, "kdenlive:" + k, v)
        prop(mb, "xml_retain", 1)
        ET.SubElement(mb, "entry", producer=seq_uuid, **{"in": "0", "out": "0"})
        for i, long in bin_ids:
            ET.SubElement(mb, "entry", producer=i, **{"in": "0", "out": str(long - 1)})
        fini = ET.SubElement(r, "tractor", id=self.ident("tractor"), **{"in": "0", "out": str(fin - 1)})
        prop(fini, "kdenlive:projectTractor", 1)
        ET.SubElement(fini, "track", producer=seq_uuid, **{"in": "0", "out": str(fin - 1)})
        ET.indent(r)
        return ET.ElementTree(r)


def empreinte(f):
    with open(f, "rb") as x:
        return hashlib.sha256(x.read()).hexdigest()


def creer(a):
    src = os.path.abspath(a.montage)
    base = os.path.dirname(src)
    with open(src, encoding="utf-8") as f:
        d = json.load(f)
    sortie = os.path.join(base, d["projet"])
    memo = os.path.join(base, "versions", ".empreintes.json")
    vus = json.load(open(memo)) if os.path.exists(memo) else {}
    m = Montage(d, base)
    arbre = m.construire(sortie)
    if os.path.exists(sortie + ".lock"):
        erreur("le projet semble ouvert dans Kdenlive : ferme-le d'abord (ou supprime le fichier .lock "
               "s'il reste après un plantage).")
    if os.path.exists(sortie):
        if empreinte(sortie) != vus.get(d["projet"]) and not a.forcer:
            erreur("le projet a été modifié dans Kdenlive depuis la dernière génération.\n"
                   "Rien n'a été écrasé. Change « projet » dans le JSON, ou ajoute --forcer "
                   "(une copie est gardée dans versions/).")
        os.makedirs(os.path.join(base, "versions"), exist_ok=True)
        quand = time.strftime("%Y%m%d-%H%M%S")
        for f in (sortie, sortie + ".ass"):
            if os.path.exists(f):
                shutil.copy2(f, os.path.join(base, "versions", quand + "_" + os.path.basename(f)))
    if "sous_titres" in d:
        m.sous_titres(sortie + ".ass")
    arbre.write(sortie, encoding="utf-8", xml_declaration=True)
    os.makedirs(os.path.dirname(memo), exist_ok=True)
    vus[d["projet"]] = empreinte(sortie)
    json.dump(vus, open(memo, "w"))
    print(f"{sortie}\n{m.fin} images, {m.fin / m.fps:.1f} s")


def verifier(a):
    """Contrôle par Kdenlive, sur une copie temporaire et avec une configuration isolée.

    Kdenlive 26.12 plante en mode sans interface dès qu'il y a des sous-titres, et prend les repères
    pour une incohérence : on retire donc ces deux éléments de la copie."""
    try:
        arbre = ET.parse(a.projet)
    except (OSError, ET.ParseError) as x:
        erreur(f"fichier illisible : {x}")
    seq = next(t for t in arbre.getroot().iter("tractor") if t.find("property[@name='kdenlive:uuid']") is not None)
    for e in list(seq):
        nom = e.get("name", "")
        if nom.endswith(("subtitlesList", "activeSubtitleIndex", "sequenceproperties.guides")):
            seq.remove(e)
        elif e.tag == "filter" and (e.findtext("property[@name='mlt_service']") or "") in ("avfilter.subtitles", "avfilter.ass"):
            seq.remove(e)
    with tempfile.TemporaryDirectory() as tmp:
        copie = os.path.join(tmp, "controle.kdenlive")
        arbre.write(copie, encoding="utf-8", xml_declaration=True)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1",
                   XDG_CONFIG_HOME=tmp + "/c", XDG_DATA_HOME=tmp + "/d", XDG_CACHE_HOME=tmp + "/k")
        for d in "cdk":
            os.mkdir(os.path.join(tmp, d))
        proc = subprocess.Popen(["dbus-run-session", "kdenlive", "--verify-file", copie], env=env, text=True,
                                errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            sortie, _ = proc.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            erreur("Kdenlive attend une réponse à une boîte de dialogue : le projet a un problème.")
    if proc.returncode == 0 and "SUCCESS" in sortie:
        print("Projet valide selon Kdenlive (sous-titres et repères non contrôlés).")
    else:
        erreur("projet refusé par Kdenlive\n" + "\n".join(x for x in sortie.splitlines() if "dbus-daemon" not in x)[-1500:])


def melt(args):
    s = subprocess.run([shutil.which("melt-7") or shutil.which("melt") or erreur("melt n est pas installé"), *args], capture_output=True, text=True,
                       env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
    if s.returncode:
        erreur(s.stderr[-2000:])


def image(a):
    fps = int(ET.parse(a.projet).getroot().find("profile").get("frame_rate_num"))
    n = str(round(float(a.instant) * fps))
    melt(["xml:" + os.path.abspath(a.projet), f"in={n}", f"out={n}", "-consumer", "avformat:" + os.path.abspath(a.sortie),
          "f=image2", "vcodec=png", "update=1", "an=1", "real_time=-1"])
    print(a.sortie)


def rendu(a):
    melt(["xml:" + os.path.abspath(a.projet), "-consumer", "avformat:" + os.path.abspath(a.sortie), "vcodec=" + a.codec,
          "vb=12M", "pix_fmt=yuv420p", "acodec=aac", "ab=192k", "movflags=+faststart", "real_time=-4"])
    print(a.sortie)


def effets(a):
    for i, (serv, nom) in sorted(catalogue().items()):
        if a.mot.lower() in (i + " " + nom).lower():
            print(f"{i:40} {nom}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("creer"); c.add_argument("montage"); c.add_argument("--forcer", action="store_true"); c.set_defaults(f=creer)
    c = sp.add_parser("verifier"); c.add_argument("projet"); c.set_defaults(f=verifier)
    c = sp.add_parser("image"); c.add_argument("projet"); c.add_argument("instant"); c.add_argument("sortie"); c.set_defaults(f=image)
    c = sp.add_parser("rendu"); c.add_argument("projet"); c.add_argument("sortie"); c.add_argument("--codec", default="libopenh264"); c.set_defaults(f=rendu)
    c = sp.add_parser("effets"); c.add_argument("mot", nargs="?", default=""); c.set_defaults(f=effets)
    a = p.parse_args()
    a.f(a)
