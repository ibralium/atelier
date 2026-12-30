#!/bin/sh
# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
# Enlève Atelier. Les projets, les réglages et les sauvegardes restent.
VERS=$(cd "$(dirname "$0")" && pwd); PARTAGE=${XDG_DATA_HOME:-$HOME/.local/share}
[ -f "$VERS/.installe" ] && [ -f "$VERS/fenetre.py" ] || { echo "Ce dossier n'a pas été posé par l'installateur : je n'y touche pas."; exit 1; }
echo "Enlever Atelier de ce PC ?"; echo "Tes projets, tes réglages et tes sauvegardes restent où ils sont."
if [ "$1" != "--sans-question" ]; then printf '[o/N] '; read -r r; case "$r" in [oOyY]*) ;; *) echo "Rien n'a changé."; exit 0;; esac; fi
rm -f "$PARTAGE/applications/atelier.desktop" "$PARTAGE/mime/packages/atelier.xml"
[ -f "$PARTAGE/atelier/python/pyvenv.cfg" ] && rm -rf "$PARTAGE/atelier/python"
[ -f "$VERS.ancienne/fenetre.py" ] && rm -rf "$VERS.ancienne"
cd / && rm -rf "$VERS"
command -v update-mime-database >/dev/null 2>&1 && update-mime-database "$PARTAGE/mime" >/dev/null 2>&1
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$PARTAGE/applications" >/dev/null 2>&1
echo "C'est fait."
