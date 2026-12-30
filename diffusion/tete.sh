#!/bin/sh
# Atelier
# Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
# Installateur en un seul fichier, pour Linux. Rien n'est installé hors du dossier personnel.
VERSION=@VERSION@
SOMME=@SOMME@
DEBUT=@DEBUT@
MOI=$0; QUESTION=1; VERS=""; IN=1
while [ $# -gt 0 ]; do case "$1" in
  --sans-question) QUESTION=0;; --vers) VERS=$2; shift;; --dans-terminal) IN=0;;
  *) echo "Usage : sh $MOI [--sans-question] [--vers DOSSIER]"; exit 2;; esac; shift; done
case "$MOI" in /*) ;; *) MOI=$(pwd)/$MOI;; esac
# double-clic : pas de fenêtre pour lire, on en ouvre une
if [ $QUESTION = 1 ] && [ $IN = 1 ] && ! [ -t 0 ]; then
  for t in konsole gnome-terminal ptyxis kgx xfce4-terminal mate-terminal xterm; do command -v $t >/dev/null 2>&1 || continue
    case $t in gnome-terminal|ptyxis|kgx) exec $t -- sh "$MOI" --dans-terminal;; xfce4-terminal|mate-terminal) exec $t -x sh "$MOI" --dans-terminal;; *) exec $t -e sh "$MOI" --dans-terminal;; esac; done
fi
fin() { if [ $IN = 0 ]; then printf '\nEntrée pour fermer. '; read -r _; fi; exit "$1"; }
non() { echo; echo "Installation arrêtée : $1"; [ -n "$NEUF" ] && [ -f "$NEUF/fenetre.py" ] && rm -rf "$NEUF"; fin 1; }
demande() { [ $QUESTION = 0 ] && return 1; printf '%s [O/n] ' "$1"; read -r r; case "$r" in [nN]*) return 1;; esac; return 0; }
[ "$(uname -s)" = Linux ] || non "Atelier marche seulement sous Linux pour le moment."
[ "$(id -u)" = 0 ] && non "lance ce fichier avec ton compte normal, sans sudo."
for x in tail tar gzip sha256sum python3; do command -v $x >/dev/null 2>&1 || non "il manque « $x ». Installe-le avec ton gestionnaire de logiciels."; done
[ "$(tail -c +$((DEBUT+1)) "$MOI" | sha256sum | cut -d' ' -f1)" = "$SOMME" ] || non "le fichier est abîmé ou incomplet. Redemande-le."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || non "il faut Python 3.12 ou plus récent. Ce Linux est trop ancien."
PARTAGE=${XDG_DATA_HOME:-$HOME/.local/share}; MENU=$PARTAGE/applications/atelier.desktop; VENV=$PARTAGE/atelier/python
if [ -z "$VERS" ]; then  # déjà installé : au même endroit
  VERS=$(sed -n 's/^Path=//p' "$MENU" 2>/dev/null | head -1); [ -n "$VERS" ] && [ -f "$VERS/fenetre.py" ] || VERS=$HOME/Applications/Atelier
fi
case "$VERS" in /*) ;; *) non "le dossier doit être un chemin complet.";; esac
case "$VERS" in *[\"\'\\\`\$%]*) non "le nom du dossier contient un caractère que le menu n'accepte pas.";; esac
if [ -e "$VERS" ] && [ ! -f "$VERS/fenetre.py" ] && [ -n "$(ls -A "$VERS" 2>/dev/null)" ]; then non "le dossier $VERS contient autre chose qu'Atelier."; fi
echo "Atelier $VERSION"; echo "Dossier : $VERS"
[ $QUESTION = 1 ] && { demande "Installer ?" || non "à ta demande. Rien n'a changé."; }
NEUF=$VERS.neuf; [ -f "$NEUF/fenetre.py" ] && rm -rf "$NEUF"
mkdir -p "$NEUF" || non "impossible d'écrire dans $VERS."
tail -c +$((DEBUT+1)) "$MOI" | tar -xzf - -C "$NEUF" || non "le contenu n'a pas pu être ouvert."
# ce qu'il faut pour afficher la fenêtre
va() { "$1" -c 'import PySide6.QtWebEngineWidgets, PIL' >/dev/null 2>&1; }
PY=""
for p in "$(command -v python3)" "$VENV/bin/python"; do [ -x "$p" ] && va "$p" && { PY=$p; break; }; done
if [ -z "$PY" ]; then
  echo; echo "Il manque la bibliothèque d'affichage (PySide6, officielle, environ 250 Mo à télécharger depuis pypi.org)."; echo "Elle sera rangée dans $VENV, sans toucher au système."
  demande "La télécharger ?" || non "il manque la bibliothèque d'affichage. Ouvre ce fichier directement pour l'installer."
  python3 -m venv "$VENV" || non "Python n'a pas pu préparer son dossier. Sur Debian ou Ubuntu : installe « python3-venv »."
  "$VENV/bin/python" -m pip install --upgrade "PySide6>=6.7" Pillow || non "le téléchargement n'a pas abouti."
  va "$VENV/bin/python" || non "la bibliothèque ne démarre pas. Sur Debian ou Ubuntu, installe « libnss3 libxcb-cursor0 libasound2 »."
  PY=$VENV/bin/python
fi
echo "$VERSION" > "$NEUF/.installe"
# l'ancienne version reste à côté, pour pouvoir y revenir
if [ -f "$VERS/fenetre.py" ]; then
  [ -f "$VERS.ancienne/fenetre.py" ] && rm -rf "$VERS.ancienne"; [ -e "$VERS.ancienne" ] && non "$VERS.ancienne contient autre chose qu'Atelier."
  mv "$VERS" "$VERS.ancienne" || non "l'ancienne version n'a pas pu être mise de côté."
elif [ -d "$VERS" ]; then rmdir "$VERS"; fi
mv "$NEUF" "$VERS" || { [ -d "$VERS.ancienne" ] && mv "$VERS.ancienne" "$VERS"; non "la nouvelle version n'a pas pu être posée. L'ancienne est toujours là."; }
mkdir -p "$PARTAGE/applications" "$PARTAGE/mime/packages"
cat > "$MENU" <<F
[Desktop Entry]
Type=Application
Name=Atelier
GenericName=Croquis, 3D et montage
Comment=Dessiner, construire, filmer et monter avec un agent
Exec="$PY" "$VERS/fenetre.py" %f
Path=$VERS
Icon=$VERS/ui/icone.svg
Terminal=false
Categories=Graphics;Engineering;
MimeType=application/x-atelier;
StartupWMClass=atelier
Actions=desinstaller;

[Desktop Action desinstaller]
Name=Désinstaller
Exec="$PY" "$VERS/miseajour.py" desinstaller
F
cat > "$PARTAGE/mime/packages/atelier.xml" <<F
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info"><mime-type type="application/x-atelier"><comment>Projet Atelier</comment><glob pattern="*.atelier"/></mime-type></mime-info>
F
command -v update-mime-database >/dev/null 2>&1 && update-mime-database "$PARTAGE/mime" >/dev/null 2>&1
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$PARTAGE/applications" >/dev/null 2>&1
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 >/dev/null 2>&1
echo; echo "C'est installé. Ouvre « Atelier » depuis le menu des applications."
if [ $QUESTION = 1 ] && [ -n "$DISPLAY$WAYLAND_DISPLAY" ] && demande "L'ouvrir maintenant ?"; then (cd "$VERS" && setsid "$PY" "$VERS/fenetre.py" >/dev/null 2>&1 &); fi
fin 0
