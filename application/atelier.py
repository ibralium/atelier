#!/usr/bin/env python3
# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Atelier, côté Claude. PROJET = nom ou dossier/nom.
  projets                              liste
  lire PROJET [--tout]                 dessins, cotes, notes, messages (seulement les changements)
  texte PROJET "Page" travail/x.md     écrit ou remplace une page de texte dans les croquis
  image PROJET                         chemin de l'aperçu PNG (à n'ouvrir que si le texte ne suffit pas)
  etapes PROJET "a" "b" …              annonce le plan ;  suivant PROJET  /  fini PROJET
  dire PROJET "texte"                  message affiché dans l'app
  question PROJET "texte" "choix" … [--ou CIBLE]   question ;  la réponse arrive par « lire »
  commenter PROJET "texte" --ou CIBLE  remarque épinglée à un endroit du projet ;  commenter aide : les cibles
  montage PROJET travail/video.json | voir 1 4.5 | kdenlive    timeline vidéo ;  montage aide
  construire PROJET script.py "texte" [--suite]   exécute le script dans FreeCAD, publie une version
                                       (--suite : modifie la pièce existante au lieu de repartir de zéro)
  publier PROJET "texte"               republie piece.FCStd après une modification dans FreeCAD
  traite PROJET 1 2 …|tout             marque les notes et dessins 3D comme traités (s1 s2 : notes de simulation)
  nouveau NOM [DOSSIER] [CATÉGORIES]   séparées par des virgules : 3d impression app site firmware elec decoupe affiche meuble autre
  elec PROJET [travail/montage.json]   vérifie le montage, place et trace la carte dans KiCad ;  elec aide : composants
  composant PROJET travail/composants.json   crée ou remplace des composants électroniques du projet ;  composant aide
  empreintes MOT…                      cherche une empreinte KiCad (mots anglais) ;  empreintes Lib:Nom : ses pastilles
  decoupe|affiche|meuble PROJET travail/x.json   vérifie et remplace la découpe, l'affiche ou le meuble ;  decoupe aide… : les formats
  dessiner PROJET travail/dessin.txt   dessine dans les croquis de l'utilisateur ;  dessiner aide : la liste des opérations
  tache PROJET "texte" | fait 3 | refaire 3 | jete 3    ajoute, coche ou enlève une tâche du projet
  carte PROJET clé "Nom" code          ajoute une carte à la liste « Envoyer vers un appareil » ;  carte aide
  scene PROJET "texte"                 construit la scène de film/*.py dans Blender, avec une photo à chaque étape ;  scene aide
  --suivant avec n'importe quelle commande : coche la tâche en cours
  verifier PROJET                      contrôle la syntaxe du code (dossier code/), sans l'exécuter
  commande PROJET "nom" "commande"     bouton que l'utilisateur pourra cliquer pour lancer le code"""
import json, os, sys, time
import noyau as N
def main(a):
    if not a or a[0] in ("-h", "--help", "aide"): print(__doc__); return
    if os.environ.get("ATELIER_RELAIS"): return relais(a)
    ou = ""
    if "--ou" in a: k = a.index("--ou"); ou = a[k+1] if k+1 < len(a) else ""; a = a[:k]+a[k+2:]
    c, a = a[0], a[1:]; op = [x for x in a if x in ("--tout", "--suite", "--suivant")]; a = [x for x in a if x not in op]
    if c == "projets": print("\n".join(f"{x['id']}  v{x['versions']}"+("  question en attente" if x["question"] else "") for x in N.lister()) or "Aucun projet."); return
    if c in ("commenter", "question") and a[:1] == ["aide"]: import questions; print(questions.AIDE); return
    if c == "montage" and a[:1] == ["aide"]: import video; print(video.AIDE); return
    if c == "nouveau" and "ATELIER_JOB" in os.environ: raise N.Erreur("Reste dans le projet ouvert.")
    if c == "nouveau": print(N.creer(*a[:3])); return
    if c in ("decoupe", "affiche", "meuble") and a[:1] == ["aide"]: import plat; print(plat.AIDE[c]); return
    if c == "elec" and a[:1] == ["aide"]: import elec; print(elec.AIDE); return
    if c == "composant" and a[:1] == ["aide"]: import composants; print(composants.AIDE); return
    if c == "carte" and a[:1] == ["aide"]: import televerser; print(televerser.AIDE); return
    if c == "scene" and a[:1] == ["aide"]: import film; print(film.AIDE); return
    if c == "empreintes": import composants; print(composants.chercher(a) if a else "Donne un ou plusieurs mots."); return
    if c == "dessiner" and a[:1] == ["aide"]: import dessin; print(dessin.AIDE); return
    if not a: raise N.Erreur("Il manque le nom du projet.")
    i = N.trouver(a[0]); p = N.chemin(i); a = a[1:]
    if os.environ.get("ATELIER_PROJET", i) != i: raise N.Erreur("Reste dans le projet ouvert.")
    if c not in ("lire", "image", "dire"): N.confiance(p)
    q = PARTIE.get(c); moi = os.environ.get("ATELIER_PARTIE", ""); pris = N.lire_json(p+"/.occupe.json") or {}
    if q and "ATELIER_JOB" in os.environ and (moi and q != moi or q in pris and pris[q] != N.JOB): raise N.Erreur("Un autre Claude travaille en ce moment sur ce projet et s'occupe de cette partie. "+("Ne fais que la tienne." if moi else "Fais le reste, et dis-le à l'utilisateur."))
    if "--suivant" in op and c not in ("suivant", "fini"): faire(c, i, p, a, op, ou); N.etape_suivante(p)
    else: faire(c, i, p, a, op, ou)
def relais(a):
    """l'agent est enfermé : la commande passe par l'app"""
    d = os.environ["ATELIER_RELAIS"]; n = time.monotonic_ns(); t = time.time(); N.ecrire_json(f"{d}/{n}.json", a); r = f"{d}/{n}.rep"
    while not os.path.exists(r):
        if time.time()-t > 900 or not os.path.isdir(d): print("REFUSÉ : l'app ne répond pas."); sys.exit(1)
        time.sleep(.1)
    k, s = N.lire_json(r); print(s, end=""); sys.exit(k)
PARTIE = {"construire": "3d", "publier": "3d", "elec": "elec", "composant": "elec", "decoupe": "decoupe", "affiche": "affiche", "meuble": "meuble", "dessiner": "croquis", "texte": "croquis", "scene": "film", "montage": "video"}
def montage(p, a):
    import film, video
    if a[:1] == ["voir"]: print(video.voir(p, a[1:] or ["0"])); return
    if a[:1] == ["kdenlive"]: r = video.kdenlive(p); print("Projet Kdenlive refait. "+" ".join(r["alertes"])); return
    f = os.path.realpath(p+"/"+(a[0] if a else "travail/video.json"))
    if not f.startswith(p+"/travail/"): raise N.Erreur("Le fichier doit être dans travail/.")
    try: x = json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError) as e: raise N.Erreur(f"Fichier illisible : {e}")
    print(video.recevoir(p, x)); film.coche(p, "video.json", "v")
def faire(c, i, p, a, op, ou=""):
    if c == "lire":
        import elec, film, plat, trois, video  # leurs résumés s'ajoutent à la lecture
        print(f"{i} ({p})\n"+N.lire(p, "--tout" in op))
    elif c == "texte":
        f = os.path.realpath(p+"/"+a[1])
        if not f.startswith(p+"/travail/"): raise N.Erreur("Le fichier doit être dans travail/.")
        import dessin; dessin.page_texte(p, a[0], open(f, encoding="utf-8").read()); print("ok")
    elif c == "image": print(p+"/apercu.png")
    elif c == "etapes": N.etapes(p, a); print("ok")
    elif c in ("suivant", "fini"): N.etape_suivante(p, c == "fini"); print("ok")
    elif c == "dire": N.dire(p, "claude", a[0]); print("ok")
    elif c == "question": import questions; questions.poser(p, a[0], a[1:], ou); print("ok")
    elif c == "commenter": import questions; questions.commenter(p, a[0], ou); print("ok")
    elif c == "montage": montage(p, a)
    elif c in ("construire", "publier"):
        import freecad
        v, P = freecad.version(p, a[-1], (a[0] if os.path.exists(a[0]) else p+"/"+a[0]) if c == "construire" else None, "--suite" in op)
        print(f"v{v} publiée"); [print(f"{x['nom']}: {x['boite'][3]-x['boite'][0]:.1f}x{x['boite'][4]-x['boite'][1]:.1f}x{x['boite'][5]-x['boite'][2]:.1f} mm, {x['volume']/1000:.1f} cm³"+("" if x["valide"] else " INVALIDE")) for x in P]
    elif c == "dessiner":
        import dessin
        f = os.path.realpath(a[0] if os.path.exists(a[0]) else p+"/"+a[0])
        if not f.startswith(p+"/travail/"): raise N.Erreur("Le fichier doit être dans travail/.")
        print("Fait : "+" ".join(dessin.appliquer(p, open(f, encoding="utf-8").read())))
    elif c in ("elec", "decoupe", "affiche", "meuble", "composant"):
        import elec, plat; x = None
        if a:
            f = os.path.realpath(a[0] if os.path.exists(a[0]) else p+"/"+a[0])
            if not f.startswith(p+"/travail/"): raise N.Erreur("Le fichier doit être dans travail/.")
            try: x = json.load(open(f, encoding="utf-8"))
            except (OSError, ValueError) as e: raise N.Erreur(f"Fichier illisible : {e}")
        if c == "composant":
            if x is None: raise N.Erreur("Il manque le fichier : travail/composants.json")
            import composants; R = composants.recevoir(p, x); print("Prêts : "+", ".join(f"{k} ({len(v['pins'])} broches)" for k, v in R.items())); return
        if c != "elec":
            if x is None: raise N.Erreur("Il manque le fichier : travail/%s.json" % c)
            print(plat.recevoir(p, c, x)); return
        elec.ecrire(p, elec.montage(p) if x is None else {**x, "pose": x.get("pose") or elec.montage(p).get("pose")}); v = elec.construire(p); print(f"Carte {v['w']:.1f} x {v['h_']:.1f} mm, {len(v['pistes'])} segments. "+("Non tracé : "+", ".join(v["reste"]) if v["reste"] else "Tout est tracé.")+("\nKiCad signale : "+"\n".join(v["pb"][:8]) if v["pb"] else " Contrôle KiCad réussi."))
        import televerser; C = televerser.cartes(); K = elec.cata(p); [print(f"« {K[t]['nom']} » n'est pas encore dans la liste des cartes à téléverser : ajoute-la avec  carte PROJET {t} \"Nom\" code") for t in dict.fromkeys(m["type"] for m in elec.montage(p)["composants"]) if t not in C and televerser.est_carte(t, K.get(t))]
    elif c == "carte":
        import televerser
        if not a: print("\n".join(f"{k} = {v[0]} ({v[1]})" for k, v in televerser.cartes().items()))
        elif a[0] == "chercher": print(televerser.chercher_carte(a[1:]))
        elif a[0] == "enlever": print(televerser.enlever_carte(a[1]))
        elif len(a) < 3: raise N.Erreur(televerser.AIDE)
        else: print(televerser.ajouter_carte(*a[:3]))
    elif c == "scene":
        import film
        print(film.construire(p, a[-1] if a else "Scène")); film.coche(p)
    elif c == "tache":
        if len(a) > 1 and a[0] in ("fait", "refaire"): [N.tache(p, "coche", int(x), a[0] == "fait") for x in a[1:]]
        elif len(a) > 1 and a[0] == "jete": [N.tache(p, "jete", int(x)) for x in a[1:]]
        else: N.tache(p, "ajoute", t=a[0])
        print("ok")
    elif c == "verifier":
        import fichiers; e = fichiers.verifier(p); print("\n".join(e) or "Syntaxe correcte.")
    elif c == "commande":
        import fichiers; fichiers.commande(p, a[0], a[1]); print("ok")
    elif c == "traite":
        x = N.lire_json(p+"/notes3d.json", {"notes": [], "traits": []}); k = 0
        for m in x["notes"]+x["traits"]:
            if a == ["tout"] or str(m["id"]) in a: m["etat"] = "ok"; k += 1
        N.ecrire_json(p+"/notes3d.json", x); y = N.lire_json(p+"/simu.json")
        if y:
            for m in y["notes"]:
                if a == ["tout"] or "s%d" % m["id"] in a: m["etat"] = "ok"; k += 1
            N.ecrire_json(p+"/simu.json", y)
        y = N.lire_json(p+"/film.json")
        if y:
            for m in y.get("notes", []):
                if a == ["tout"] or "f%s" % m["id"] in a: m["etat"] = "ok"; k += 1
            N.ecrire_json(p+"/film.json", y)
        y = N.lire_json(p+"/video.json")
        if y:
            for m in y.get("notes", []):
                if a == ["tout"] or "v%s" % m["id"] in a: m["etat"] = "ok"; k += 1
            N.ecrire_json(p+"/video.json", y)
        print(k, "traités")
    else: raise N.Erreur("Commande inconnue : "+c)
if __name__ == "__main__":
    try: main(sys.argv[1:])
    except N.Erreur as e: print("REFUSÉ :", e); sys.exit(1)
