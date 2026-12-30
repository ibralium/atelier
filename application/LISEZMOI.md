# Atelier

Croquis → pièce FreeCAD → remarques → nouvelle version → impression. Aussi : applications, sites web, firmwares, électronique (KiCad), découpe, affiches, meubles, scènes et petits films Blender. Un projet peut cocher plusieurs catégories. Linux/KDE.

- Ouvrir : menu KDE « Atelier », ou `python3 fenetre.py`.
- Projets : le dossier se voit et se change dans Réglages › Général (`~/Documents/Atelier` sur un nouveau PC).
- Réglages : `~/.config/atelier.json`.
- Projets supprimés : `projets/.corbeille/`, récupérables depuis l'accueil.
- Envoi direct : l'app lance la commande `claude` du PC avec le compte de l'utilisateur (connexion une fois, bouton dans l'app). Le modèle se choisit dans la conversation.
- Conversation : bulle bleue en bas à droite (touche C). La fenêtre se déplace, se redimensionne, ou sort de l'app pour un autre écran.
- Fenêtres flottantes : tirer par le titre ; leur place est gardée. Double-clic sur une forme : ses dimensions. S : chercher une fonction. Clic droit : actions.
- Croquis texte : « Nouveau texte » dans la liste des pages, pour décrire avec des mots (titres, listes, modèles).
- Dessins techniques : onglet 3D, Inspecter, « Dessin technique » (touche D). Les cotes bleues se changent sur le dessin, la pièce suit sans Claude. Pour une pièce qui n'en a pas encore, demander à Claude de rendre ses dimensions modifiables.
- Plusieurs demandes : « À la suite » attend son tour ; « En parallèle » lance un deuxième Claude, limité à l'onglet ouvert (3 au plus). Les tâches s'affichent en direct et s'effacent à la fin.
- Scène et film, en trois étapes : 1. l'histoire, dans un croquis texte ; 2. Claude fait toute la scène, avec deux photos par plan (en grille, clic pour agrandir, flèches pour passer de l'une à l'autre) ; 3. le film, « Film rapide » (960 × 540) ou « Haute qualité » (1920 × 1080). Les films sont calculés par le PC, sans Claude : `film/film-rapide.mp4` et `film/film.mp4`.
- Timeline : sous le film et sous la scène 3D. Espace : lire ; flèches : image par image (avec Maj : une seconde) ; Entrée : commenter à cet instant. Cliquer sur l'image du film commente un objet précis. « Vue du film » montre la scène 3D par la caméra du film, sans calcul.
- Images : une image collée ou déposée sur une page de texte s'affiche dessous ; collée dans la conversation, elle part avec le message.
- Envoyer vers un appareil (onglets Code et Simulation) : carte par `arduino-cli`, téléphone Android par `adb`. L'app propose de les installer dans un terminal visible. Claude ajoute lui-même les cartes qui manquent à la liste (`~/.local/share/atelier/cartes.json`).

## Nouveautés de la version 6

- Questions : l'agent pose toutes ses questions avant de commencer, dans la conversation et en bulle orange « ? » à l'endroit concerné. Il commence après la dernière réponse. « Fais au mieux » le laisse décider. « ! » : une simple remarque.
- Montage vidéo : catégorie « Montage vidéo ». Glisser vidéos, images et sons dans l'app ou dans le dossier `medias/`, ou « Depuis un projet ». L'agent propose une timeline, puis on corrige : glisser, rogner les bords, X pour couper, transitions, effets, titres. Double-clic en haut de la timeline ou clic sur l'image : commentaire.
- L'aperçu du montage est approché ; la « Version légère » montre le vrai résultat. « Ouvrir dans Kdenlive » donne un vrai projet Kdenlive ; ce qui y est retouché n'est jamais écrasé sans demander, mais ne revient pas dans Atelier.
- Agents : Claude, Codex, Gemini ou un modèle local (Réglages › Agent). Chacun avec son propre compte.
- Partager et sauver : fichier `.atelier`, page à regarder sans Atelier, export de tous les fichiers, retour à une sauvegarde.
- Projet reçu : lecture seule jusqu'à « Je fais confiance ».
- Réglages : couleurs, taille, anglais, limite de tokens, logiciels, place, liste de ce qui tourne en arrière-plan, mise à jour, signaler un problème.

## Installer, mettre à jour, enlever

- Installer : `sh Atelier-6.0.run`. Python 3.12 ou plus récent. Le reste (FreeCAD, Blender…) se propose dans Réglages › Logiciels.
- Mettre à jour : Réglages › À propos, avec le nouveau fichier `.run`. L'ancienne version est gardée, un bouton y revient.
- Enlever : clic droit sur Atelier dans le menu, « Désinstaller ». Les projets restent.
- Fabriquer une version : changer `VERSION` dans `outils.py`, puis `python3 diffusion/construire.py`. Les essais (`essais.py`) passent d'abord.

## Limites connues

- Codex, Gemini et modèles locaux : essayés seulement avec des imitations. En anglais, certains messages d'erreur restent en français.
- Une mise à jour est contrôlée contre les fichiers abîmés, pas signée : n'ouvrir que celles d'une personne de confiance.
- Les programmes de l'onglet Code ne sont pas enfermés, contrairement aux scripts FreeCAD et Blender.

- Simulation d'application : seulement les interfaces web ; elle imite l'apparence, pas le système.
- Simulation de carte : Arduino C++ courant, pas une vraie puce (pas de classes ni de modèles C++, Wi-Fi seulement imité).
- Téléphone : la page s'ouvre dans le navigateur du téléphone, ou se copie en un seul fichier ; un `.apk` présent dans `code/` peut être installé, mais l'app n'en fabrique pas. iPhone : impossible depuis Linux.
- Films : personnages simples et stylisés, sans son, films courts. Une scène de plus de 5 Go de mémoire est arrêtée.
- Forces : indication pour une pièce imprimée, pas une garantie.

## Pour Claude

`python3 atelier.py` affiche l'aide. Ordre habituel :

1. `lire PROJET` : cotes, formes, notes et messages, seulement ce qui a changé. N'ouvrir `image PROJET` que si le texte ne suffit pas.
2. `etapes PROJET "…" "…"`, puis `suivant` à chaque étape : l'avancement s'affiche dans l'app.
3. `construire PROJET script.py "ce qui change"` : le script tourne dans FreeCAD sans fenêtre (mémoire limitée). Disponibles : `piece(nom, forme, couleur=(r,g,b), transparence=0)`, `colorer`, `doc, App, Gui, Part, V, Placement, Rotation, math`. Repartir du `script.py` de la dernière version (`versions/N/script.py`).
4. `traite PROJET 1 2` pour les remarques réglées, puis `fini` et `dire`.

Dimensions réglables : `L = cote("Largeur", 60, "Socle", "x")` dans le script (axes x, y, z, d, r, e) ; garder les cotes existantes, l'app leur redonne la valeur choisie par l'utilisateur.

Scène Blender : écrire `film/decor.py`, `film/personnages.py`, `film/mouvements.py` (aide : `film.py`, variable AIDE) d'un coup, puis `scene PROJET "texte"`, et regarder `film/planche.jpg`, une seule image qui réunit les photos. Les commentaires lus sont cochés tout seuls quand la scène est refaite. Ne pas lancer le film.

Projets de code (catégories app, site, firmware, autre) : le code va dans `code/` ; `verifier PROJET` contrôle la syntaxe ; `commande PROJET "nom" "commande"` ajoute un bouton de lancement, que seul l'utilisateur clique. Sauvegardes dans `historique/`.

Composant électronique absent du catalogue : `composant aide`, `empreintes mot mot` (bibliothèques KiCad), puis `composant PROJET travail/composants.json`.

Autres commandes : `texte` (page de texte), `carte` (ajoute une carte à téléverser), `dessiner` (croquis, calque « Claude », retirable d'un clic), `tache`, `elec`, `decoupe`, `affiche`, `meuble`. Chacune a son format : `elec aide`, `decoupe aide`… Écrire le fichier dans `travail/`, puis lancer la commande, qui vérifie avant d'appliquer. `elec` refait la carte : demander d'abord si elle a été retouchée dans KiCad.

Une cote imposée (orange) prime sur la taille du dessin. « Retouchée dans FreeCAD » : faire `publier` d'abord, ne jamais écraser.
Ne jamais lancer une impression : l'utilisateur la lance depuis Bambu Studio.

## Fichiers

`fenetre.py` fenêtre Qt · `serveur.py` serveur local (127.0.0.1, clé) · `noyau.py` projets et résumé · `freecad.py`/`dans_freecad.py` versions · `agent.py` envoi direct à Claude · `fichiers.py` code, sauvegardes, aperçu · `bambu.py` imprimantes et découpe · `dessin.py` dessins de Claude · `trois.py`/`outil3d.py`/`biblio.py`/`controle_freecad.py`/`fem_freecad.py` volumes, bibliothèque, contrôle, forces · `elec.py`/`elec_kicad.py`/`elec_formes.json` composants, carte KiCad, tracé · `composants.py` composants créés pour un projet · `televerser.py` cartes et téléphone · `plat.py` découpe, affiche, meuble, exports · `film.py`/`dans_blender.py` scènes et films · `ui/arduino.js` programme Arduino imité · `ui/simu*.js` appareils simulés · `ui/fenetres.js` fenêtres flottantes, clic droit, recherche · `ui/proprietes.js` dimensions des formes · `ui/fonctions3d.js` fonctions 3D · `ui/plans.js` dessins techniques · `ui/scene.js` textes, scène et film · `ui/claude.js` conversation · `ui/` interface · `limite.py` plafond de mémoire.
