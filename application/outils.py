# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Tout ce qui dépend du PC : où sont les programmes, quel terminal ouvrir, et l'enfermement des scripts."""
import functools, os, re, shutil, subprocess, sys
import noyau as N
VERSION = "6.0"; DEPOT = "https://github.com/ibralium/atelier"  # la page officielle
CHEMINS = os.environ.get("PATH", "")+":"+":".join(os.path.expanduser(x) for x in ("~/.local/bin", "~/bin", "~/.npm-global/bin", "/usr/local/bin"))
def ou(*noms):
    for n in noms:
        f = shutil.which(n, path=CHEMINS)
        if f: return f
def muet(cmd, **k): return subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **k)
def ouvrir(f):
    x = ou("xdg-open")
    if not x: raise N.Erreur("Ce PC ne sait pas ouvrir ce fichier : "+f)
    muet([x, f])
TERMINAUX = (("konsole", ["-e"], "--workdir"), ("ptyxis", ["--"], "-d"), ("kgx", ["--"], "--working-directory"), ("gnome-terminal", ["--"], "--working-directory"), ("xfce4-terminal", ["-x"], "--working-directory"), ("mate-terminal", ["-x"], "--working-directory"), ("tilix", ["-e"], "--working-directory"), ("alacritty", ["-e"], "--working-directory"), ("kitty", ["--"], "--directory"), ("foot", [], "-D"), ("xterm", ["-e"], None))
def terminal(script, cwd=None, env=None):
    """une vraie fenêtre de terminal, quel que soit le bureau"""
    for nom, av, dos in TERMINAUX:
        t = ou(nom)
        if t: return muet([t, *([dos, cwd] if cwd and dos else []), *av, "bash", "-c", script], cwd=cwd, env=env)
    raise N.Erreur("Aucun terminal n'a été trouvé sur ce PC. Installe par exemple « konsole » ou « gnome-terminal ».")
# ---------- programmes installés, en flatpak ou directement
@functools.lru_cache
def flatpak(app):
    f = ou("flatpak"); return bool(f) and not subprocess.run([f, "info", app], capture_output=True).returncode
PROG = {"freecad": ("org.freecad.FreeCAD", "FreeCAD", ("FreeCAD", "freecad")), "blender": ("org.blender.Blender", "blender", ("blender",)), "bambu": ("com.bambulab.BambuStudio", "bambu-studio", ("bambu-studio", "BambuStudio"))}
FERME = ["--unshare=network", "--nofilesystem=host", "--nofilesystem=host:reset", "--nofilesystem=xdg-run/gvfs", "--nosocket=x11", "--nosocket=wayland", "--nosocket=fallback-x11", "--nosocket=pulseaudio", "--no-talk-name=org.freedesktop.Flatpak"]
SYSTEME = [x for d in ("/usr", "/bin", "/lib", "/lib64", "/sbin", "/etc", "/opt", "/sys") for x in ("--ro-bind-try", d, d)]
def programme(nom, args, env=None, droits=None):
    """la commande à lancer. droits=[dossiers] : enfermée, sans réseau, elle ne voit que ces dossiers et l'app (en lecture)"""
    app, cmd, noms = PROG[nom]; env = env or {}
    if flatpak(app):
        d = [] if droits is None else FERME+["--filesystem="+x for x in droits]+[f"--filesystem={N.ICI}:ro"]
        return ["flatpak", "run", *d, *[f"--env={k}={v}" for k, v in env.items()], "--command="+cmd, app, *args]
    f = ou(*noms)
    if not f: raise N.Erreur(f"{LOGICIELS[nom][0]} n'est pas installé. Regarde dans Réglages › Logiciels.")
    e = [x for k, v in env.items() for x in ("--setenv", k, v)]; b = ou("bwrap")
    if droits is None: return ["env", *[f"{k}={v}" for k, v in env.items()], f, *args]
    if not b: raise N.Erreur("Il manque « bubblewrap », qui enferme les scripts pour protéger tes fichiers. Regarde dans Réglages › Logiciels.")
    gpu = [x for g in os.listdir("/dev") if g.startswith(("nvidia", "dri", "kfd")) for x in ("--dev-bind-try", "/dev/"+g, "/dev/"+g)]
    return [b, "--die-with-parent", "--unshare-net", "--unshare-pid", "--unshare-ipc", *SYSTEME, "--proc", "/proc", "--dev", "/dev", *gpu, "--tmpfs", "/tmp", "--tmpfs", os.path.expanduser("~"), "--ro-bind", os.path.dirname(os.path.realpath(f)), os.path.dirname(os.path.realpath(f)), "--ro-bind", N.ICI, N.ICI, *[x for d in droits for x in ("--bind", d, d)], *e, f, *args]
def ouvre_prog(nom, f): muet(programme(nom, [f]))
def melt(): return ou("melt-7", "melt")
# ---------- ce qu'il faut, pour quoi, et comment l'installer
LOGICIELS = {
 "freecad": ("FreeCAD", "Pièces 3D, meubles en 3D, dessins techniques", "flatpak install -y flathub org.freecad.FreeCAD"),
 "bambu": ("Bambu Studio", "Préparer une impression 3D", "flatpak install -y flathub com.bambulab.BambuStudio"),
 "blender": ("Blender", "Scènes et films 3D", "flatpak install -y flathub org.blender.Blender"),
 "kdenlive": ("Kdenlive", "Montage vidéo", {"dnf": "kdenlive", "apt": "kdenlive melt", "pacman": "kdenlive", "zypper": "kdenlive"}),
 "ffmpeg": ("FFmpeg", "Vidéos et aperçus", {"dnf": "ffmpeg-free", "apt": "ffmpeg", "pacman": "ffmpeg", "zypper": "ffmpeg"}),
 "kicad": ("KiCad", "Cartes électroniques", {"dnf": "kicad", "apt": "kicad", "pacman": "kicad", "zypper": "kicad"}),
 "bwrap": ("Bubblewrap", "Protection : enferme les scripts quand un logiciel n'est pas en flatpak", {"dnf": "bubblewrap", "apt": "bubblewrap", "pacman": "bubblewrap", "zypper": "bubblewrap"}),
 "flatpak": ("Flatpak", "Installer FreeCAD, Blender et Bambu Studio", {"dnf": "flatpak", "apt": "flatpak", "pacman": "flatpak", "zypper": "flatpak"})}
def paquets():
    for g, c in (("dnf", "sudo dnf install"), ("apt", "sudo apt install"), ("pacman", "sudo pacman -S"), ("zypper", "sudo zypper install")):
        if ou(g): return g, c
    return None, ""
def present(k):
    if k in PROG: return flatpak(PROG[k][0]) or bool(ou(*PROG[k][2]))
    if k == "kdenlive": return bool(ou("kdenlive") and melt())
    if k == "kicad": return bool(ou("kicad-cli"))
    return bool(ou(k))
def installation(k):
    c = LOGICIELS[k][2]
    if isinstance(c, str): return "flatpak remote-add --if-not-exists --user flathub https://dl.flathub.org/repo/flathub.flatpakrepo && "+c.replace("install -y", "install --user -y") if ou("flatpak") else ""
    g, d = paquets(); return f"{d} {c[g]}" if g else ""
def logiciels(): return [dict(k=k, nom=n, sert=s, ok=present(k), cmd="" if present(k) else installation(k)) for k, (n, s, _) in LOGICIELS.items()]
def installer(k):
    if k not in LOGICIELS: raise N.Erreur("Logiciel inconnu.")
    c = installation(k); flatpak.cache_clear()
    if not c: raise N.Erreur("Je ne connais pas la commande pour ce Linux. Installe « "+LOGICIELS[k][0]+" » avec ton gestionnaire de logiciels.")
    terminal(f"echo 'Commande lancée :'; echo; echo {_q(c)}; echo; {c}; echo; read -rp 'Terminé. Entrée pour fermer.'")
def _q(s): return "'"+s.replace("'", "'\\''")+"'"
# ---------- vidéo : le premier encodeur qui marche vraiment sur cette machine
@functools.lru_cache
def encodeur():
    for c in (["h264_nvenc", "-rc", "vbr", "-cq", "19", "-b:v", "0"], ["libx264", "-crf", "18", "-preset", "medium"], ["libopenh264", "-b:v", "12M"], ["mpeg4", "-q:v", "3"]):
        if not subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=320x240:d=0.2", "-c:v", *c, "-pix_fmt", "yuv420p", "-f", "null", "-"], capture_output=True, stdin=subprocess.DEVNULL).returncode: return c
    raise N.Erreur("FFmpeg ne sait pas fabriquer de vidéo sur ce PC.")
NOTIFIER = []  # la fenêtre y met sa fonction
def notifier(titre, x):
    for f in NOTIFIER: f(titre, x)
