# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Envoi du programme vers une carte branchée (arduino-cli) et de l'application vers un téléphone Android (adb).
Rien ne s'installe ni ne s'envoie sans un clic : les installations s'ouvrent dans un terminal visible."""
import base64, glob, json, mimetypes, os, re, shutil, subprocess, urllib.parse
import noyau as N, fichiers, limite, outils
OUT = os.path.expanduser("~/.local/share/atelier/outils"); SYS = os.environ.get("ATELIER_SYS", "/sys"); DEV = os.environ.get("ATELIER_DEV", "/dev")
URLS = {"esp32": "https://espressif.github.io/arduino-esp32/package_esp32_index.json", "esp8266": "https://arduino.esp8266.com/stable/package_esp8266com_index.json", "rp2040": "https://github.com/earlephilhower/arduino-pico/releases/download/global/package_rp2040_index.json"}
CARTES = {"c3": ("ESP32-C3 Super Mini", "esp32:esp32:esp32c3:CDCOnBoot=cdc"), "esp32": ("ESP32 DevKit", "esp32:esp32:esp32"), "s3": ("ESP32-S3", "esp32:esp32:esp32s3:CDCOnBoot=cdc"), "d1": ("Wemos D1 mini (ESP8266)", "esp8266:esp8266:d1_mini"), "nano": ("Arduino Nano", "arduino:avr:nano"), "nanov": ("Arduino Nano, ancien chargeur", "arduino:avr:nano:cpu=atmega328old"), "uno": ("Arduino Uno", "arduino:avr:uno"), "mega": ("Arduino Mega", "arduino:avr:mega"), "pico": ("Raspberry Pi Pico", "rp2040:rp2040:rpipico"), "rp2040zero": ("RP2040-Zero (Waveshare)", "rp2040:rp2040:waveshare_rp2040_zero")}
URLS.update({"STMicroelectronics": "https://github.com/stm32duino/BoardManagerFiles/raw/main/package_stmicroelectronics_index.json", "adafruit": "https://adafruit.github.io/arduino-board-index/package_adafruit_index.json", "Seeeduino": "https://files.seeedstudio.com/arduino/package_seeeduino_boards_index.json", "teensy": "https://www.pjrc.com/teensy/package_teensy_index.json", "SparkFun": "https://raw.githubusercontent.com/sparkfun/Arduino_Boards/main/IDE_Board_Manager/package_sparkfun_index.json"})
FIXES = set(CARTES); F_CARTES = os.path.expanduser(os.environ.get("ATELIER_CARTES", "~/.local/share/atelier/cartes.json"))
AIDE = """carte PROJET clé "Nom affiché" fabricant:architecture:modèle[:option=valeur]
Ajoute une carte à la liste « Envoyer vers un appareil », pour tous les projets. clé = le type du composant dans le montage s'il y est (elle est alors choisie toute seule), sinon un mot court en minuscules.
Le code est l'identifiant Arduino exact (FQBN), par exemple rp2040:rp2040:waveshare_rp2040_zero, esp32:esp32:XIAO_ESP32C3, arduino:samd:mkrwifi1010.
Familles connues : arduino (toutes), """+", ".join(URLS)+""".
carte PROJET chercher mot mot : cherche le code exact dans les cartes installées. carte PROJET : la liste. carte PROJET enlever clé."""
def cartes():
    """les cartes de départ, plus celles que Claude a ajoutées"""
    return {**CARTES, **{k: tuple(v) for k, v in (N.lire_json(F_CARTES) or {}).items()}}
def ajouter_carte(k, nom, code):
    k, nom, code = str(k).strip(), re.sub(r"\s+", " ", str(nom)).strip()[:60], str(code).strip()
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,29}", k): raise N.Erreur("La clé est un mot court en minuscules, sans espace.")
    if not nom or not re.fullmatch(r"[\w-]+:[\w-]+:[\w.-]+(:[\w-]+=[\w.-]+(,[\w-]+=[\w.-]+)*)?", code): raise N.Erreur("Code de carte non reconnu. "+AIDE)
    if k in FIXES: raise N.Erreur("Cette carte est déjà dans la liste.")
    fam = code.split(":")[0]
    if fam != "arduino" and fam not in URLS: raise N.Erreur(f"Famille « {fam} » inconnue. Connues : arduino, "+", ".join(URLS)+". Choisis une carte compatible de ces familles, ou dis à l'utilisateur que ce n'est pas possible.")
    sur = None
    if outil("arduino-cli"):
        c, t = ino("board", "details", "-b", code, "--json", t=60)
        if not c: sur = True
        elif any((x.get("id") or x.get("ID")) == ":".join(code.split(":")[:2]) for x in coeurs()): raise N.Erreur("L'outil Arduino ne connaît pas ce modèle : "+t.strip()[-200:]+"\nCherche-le : carte PROJET chercher mot")
    with N.verrou(os.path.dirname(_dossier(F_CARTES)), "cartes"): L = N.lire_json(F_CARTES) or {}; L[k] = [nom, code]; N.ecrire_json(F_CARTES, L)
    return "Ajoutée. "+("Code vérifié par l'outil Arduino." if sur else "Code pas encore vérifié : le support de cette carte n'est pas installé sur ce PC. Dis-le à l'utilisateur.")
def _dossier(f): os.makedirs(os.path.dirname(f), exist_ok=True); return f
def enlever_carte(k):
    L = N.lire_json(F_CARTES) or {}
    if k not in L: raise N.Erreur("Cette carte n'est pas une carte ajoutée.")
    del L[k]; N.ecrire_json(F_CARTES, L); return "Enlevée."
def chercher_carte(mots):
    if not outil("arduino-cli"): return "L'outil Arduino n'est pas installé : utilise le code que tu connais, il sera vérifié plus tard."
    x = _json("board", "listall", *mots); L = x.get("boards", []) if isinstance(x, dict) else x; return "\n".join(f"{b.get('name')} = {b.get('fqbn')}" for b in (L or [])[:25]) or "Rien parmi les cartes installées."
def coeurs(): c = _json("core", "list"); return (c.get("platforms", c) if isinstance(c, dict) else c) or []
# fichier inclus → bibliothèque Arduino
BIB = {"Adafruit_NeoPixel.h": "Adafruit NeoPixel", "FastLED.h": "FastLED", "ESP32Servo.h": "ESP32Servo", "DHT.h": "DHT sensor library", "Adafruit_SSD1306.h": "Adafruit SSD1306", "Adafruit_GFX.h": "Adafruit GFX Library", "U8g2lib.h": "U8g2", "LiquidCrystal_I2C.h": "LiquidCrystal I2C", "PubSubClient.h": "PubSubClient", "ArduinoJson.h": "ArduinoJson", "OneWire.h": "OneWire", "DallasTemperature.h": "DallasTemperature", "Adafruit_BME280.h": "Adafruit BME280 Library", "Adafruit_MPU6050.h": "Adafruit MPU6050", "WiFiManager.h": "WiFiManager", "Bounce2.h": "Bounce2", "AccelStepper.h": "AccelStepper", "NewPing.h": "NewPing", "IRremote.hpp": "IRremote", "MFRC522.h": "MFRC522"}
PUCES = {"303a": "ESP32 (USB intégré)", "1a86": "carte avec puce CH340", "10c4": "carte avec puce CP210x", "0403": "carte avec puce FTDI", "2341": "Arduino", "2a03": "Arduino", "2e8a": "Raspberry Pi Pico"}
def outil(n):
    q = OUT+"/"+n; return q if os.access(q, os.X_OK) else shutil.which(n)
def _l(f):
    try: return open(f, encoding="utf-8", errors="replace").read().strip()
    except OSError: return ""
def ports():
    R = []
    for t in sorted(glob.glob(SYS+"/class/tty/ttyUSB*")+glob.glob(SYS+"/class/tty/ttyACM*")):
        n = os.path.basename(t); d = os.path.realpath(t+"/device"); v = ""
        for _ in range(4):
            v = _l(d+"/idVendor")
            if v: break
            d = os.path.dirname(d)
        R.append(dict(port=DEV+"/"+n, nom=PUCES.get(v) or _l(d+"/product")[:40] or "Appareil série", droit=os.access(DEV+"/"+n, os.R_OK | os.W_OK)))
    return R
def telephones():
    """ce que l'on voit sans adb : un appareil USB d'une marque de téléphone ; avec adb : son état exact"""
    R, apple = [], False
    for d in glob.glob(SYS+"/bus/usb/devices/*"):
        if _l(d+"/idVendor") == "05ac" and re.search("iPhone|iPad", _l(d+"/product")): apple = True
    a = outil("adb")
    if a:
        try: s = subprocess.run([a, "devices", "-l"], capture_output=True, text=True, timeout=12).stdout
        except (OSError, subprocess.TimeoutExpired): s = ""
        for l in s.splitlines()[1:]:
            m = re.match(r"(\S+)\s+(device|unauthorized|offline|no permissions)\b(.*)", l)
            if m: R.append(dict(serie=m[1], etat=m[2], nom=(re.search(r"model:(\S+)", m[3]) or [0, "Téléphone Android"])[1].replace("_", " ")))
    return R, apple
def croquis(p):
    """programmes Arduino du projet : ceux qui ont setup() et loop()"""
    R = []
    for x in fichiers.liste(p):
        if re.search(r"\.(ino|cpp)$", x["f"]) and x["o"] < 1e6:
            t = _l(fichiers.sur(p, x["f"]))
            if re.search(r"\bvoid\s+setup\s*\(", t) and re.search(r"\bvoid\s+loop\s*\(", t): R.append(x["f"])
    return R
def etat(p):
    import elec
    C, cata = cartes(), elec.cata(p); T, apple = telephones(); m = [c["type"] for c in elec.montage(p)["composants"]]; F = [x["f"] for x in fichiers.liste(p)]
    return dict(arduino=bool(outil("arduino-cli")), adb=bool(outil("adb")), ports=ports(), tel=T, apple=apple, croquis=croquis(p), pages=[f for f in F if re.search(r"\.html?$", f)], apk=[f for f in F if f.endswith(".apk")], cartes={k: v[0] for k, v in C.items()}, ajoutees=[k for k in C if k not in FIXES], carte=next((t for t in m if t in C), None), inconnues=[dict(k=t, nom=cata[t]["nom"]) for t in dict.fromkeys(m) if t not in C and est_carte(t, cata.get(t))])
def est_carte(t, c):
    """un composant du montage qui se programme : beaucoup de broches et un nom de carte"""
    return bool(c) and re.search(r"esp|rp20|arduino|pico|nano|stm32|teensy|xiao|feather|samd|nrf5|attiny|atmega|wemos|lolin|micro ?contr|pro ?mini|pro ?micro|blue ?pill|t-?display|m5stack", t+" "+c.get("nom", ""), re.I) and len(c.get("pins", [])) >= 6
def ino(*a, t=600, go=8):
    x = outil("arduino-cli")
    if not x: raise N.Erreur("Il manque l'outil Arduino : clique « Installer ».")
    U = [z for k in URLS for z in ("--additional-urls", URLS[k])]; return limite.lancer(["timeout", str(t), x, *a, *U], go=go)
def _json(*a):
    c, s = ino(*a, "--json", t=60)
    try: return json.loads(s[min(i for i in (s.find("{"), s.find("[")) if i >= 0):])
    except ValueError: raise N.Erreur("L'outil Arduino n'a pas répondu : "+s.strip()[-200:])
def preparer(p, f):
    """copie le programme dans un dossier à son nom, comme l'exige Arduino"""
    q = fichiers.sur(p, f); n = re.sub(r"\W+", "_", os.path.splitext(os.path.basename(f))[0]).strip("_") or "programme"; d = f"{p}/travail/televersement/{n}"
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); src = os.path.dirname(q)
    for x in os.listdir(src):
        if re.search(r"\.(h|hpp|c|cpp|ino|S)$", x) and x != os.path.basename(q) and os.path.isfile(src+"/"+x) and not (x.endswith(".ino") or f.endswith(".cpp") and x == os.path.basename(f)): shutil.copy(src+"/"+x, d)
    shutil.copy(q, f"{d}/{n}.ino"); return d
def manque(p, f, carte):
    coeur = ":".join(cartes()[carte][1].split(":")[:2]); ok = any((x.get("id") or x.get("ID")) == coeur for x in coeurs())
    t = "\n".join(_l(x) for x in glob.glob(preparer(p, f)+"/*")); L = _json("lib", "list"); L = L.get("installed_libraries", []) if isinstance(L, dict) else L; deja = {x["library"]["name"] for x in L or []}
    return dict(coeur=None if ok else coeur, libs=sorted({BIB[i] for i in re.findall(r'#\s*include\s*[<"]([^>"]+)', t) if i in BIB and not os.path.exists(os.path.dirname(fichiers.sur(p, f))+"/"+i)}-deja))
def carte(p, d, av):
    f, k, port = d["f"], d["carte"], d.get("port"); C = cartes()
    if k not in C or f not in croquis(p): raise N.Erreur("Choisis un programme et une carte.")
    if port:
        q = next((x for x in ports() if x["port"] == port), None)
        if not q: raise N.Erreur("La carte n'est plus branchée.")
        if not q["droit"]: raise N.Erreur("Linux n'autorise pas encore l'accès aux cartes USB : clique « Autoriser ».")
    m = manque(p, f, k)
    if m["coeur"] or m["libs"]: return dict(manque=m)
    av("Compilation du programme"); s = preparer(p, f); b = p+"/travail/televersement/.compile"; c, t = ino("compile", "--fqbn", C[k][1], "--build-path", b, s)
    if c == -99: raise N.Erreur("Compilation arrêtée : il ne restait plus assez de mémoire.")
    if c:
        e = [l for l in t.splitlines() if re.search(r"error|erreur", l, re.I)][:4]; i = re.search(r"fatal error: (\S+): No such file", t); raise N.Erreur((f"Il manque la bibliothèque qui contient {i[1]}. " if i else "Le programme ne compile pas. ")+" ".join(re.sub(r"^.*/televersement/", "", l) for l in e)[:400])
    place = next((l for l in t.splitlines() if re.search(r"\(\d+%\)", l)), "")
    if not port: return dict(ok=True, place=place)
    av("Envoi vers la carte : ne la débranche pas"); c, t = ino("upload", "--fqbn", C[k][1], "--build-path", b, "-p", port, s, t=180)
    if c: raise N.Erreur("La carte n'a pas accepté l'envoi. "+("Maintiens le bouton BOOT, appuie sur RESET, relâche BOOT, puis réessaie. " if C[k][1].startswith("esp") else "Vérifie le modèle de carte choisi. ")+t.strip()[-160:])
    return dict(ok=True, place=place, envoye=True)
# ---------- téléphone
def adb(serie, *a, t=60):
    x = outil("adb")
    if not x: raise N.Erreur("Il manque l'outil Android : clique « Installer ».")
    if not any(q["serie"] == serie and q["etat"] == "device" for q in telephones()[0]): raise N.Erreur("Le téléphone n'est plus relié, ou il n'a pas autorisé cet ordinateur.")
    r = subprocess.run([x, "-s", serie, *a], capture_output=True, text=True, timeout=t); s = r.stdout+r.stderr
    if r.returncode or re.search(r"^(Error|Failure|adb: )", s, re.M): raise N.Erreur("Le téléphone a refusé : "+s.strip()[-200:])
    return s
def seule_page(p, f):
    """la page et tout ce qu'elle utilise dans un seul fichier, lisible sans l'ordinateur"""
    base = os.path.dirname(fichiers.sur(p, f)); R = []
    def loc(u, d):
        u = urllib.parse.unquote(re.split(r"[?#]", u)[0])
        if not u or re.match(r"[a-z]+:|//", u, re.I): return None
        q = fichiers.sur(p, os.path.relpath(os.path.join(fichiers.base(p) if u.startswith("/") else d, u.lstrip("/")), fichiers.base(p)))
        if not os.path.isfile(q): R.append(u); return None
        return q
    data = lambda q: f"data:{mimetypes.guess_type(q)[0] or 'application/octet-stream'};base64,"+base64.b64encode(open(q, "rb").read()).decode()
    def css(t, d): return re.sub(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)", lambda m: (lambda q: f"url({data(q)})" if q else m[0])(None if m[2].startswith("data:") else loc(m[2], d)), t)
    def lien(m):
        u = re.search(r"href=[\"']([^\"']+)", m[0]); q = u and "stylesheet" in m[0] and loc(u[1], base)
        if q: return "<style>"+css(_l(q), os.path.dirname(q)).replace("</style", "<\\/style")+"</style>"
        return "" if "manifest" in m[0] else m[0]
    def scr(m):
        q = loc(m[2], base)
        if q and re.search(r"^\s*(import|export)\s", _l(q), re.M): R.append(m[2]+" (module)")
        return f"<script{re.sub(r'(defer|async)', '', m[1]+m[3])}>"+_l(q).replace("</script", "<\\/script")+"</script>" if q else m[0]
    t = _l(fichiers.sur(p, f)); t = re.sub(r"<link\b[^>]*>", lien, t, flags=re.I); diff = []
    def sc2(m): s = scr(m); diff.append(s) if s != m[0] else None; return f"\0{len(diff)-1}\0" if s != m[0] else s
    t = re.sub(r"<script\b([^>]*?)\ssrc=[\"']([^\"']+)[\"']([^>]*)>\s*</script>", sc2, t, flags=re.I)
    t = re.sub(r"(<(?:img|source|audio|video)\b[^>]*?\ssrc=)([\"'])([^\"']+)\2", lambda m: (lambda q: f'{m[1]}"{data(q)}"' if q else m[0])(None if m[3].startswith("data:") else loc(m[3], base)), t, flags=re.I)
    # les programmes passent en fin de page, comme « defer » le faisait
    t = re.sub("\0\\d+\0", "", t); fin = "\n".join(diff); t = re.sub(r"</body>", lambda m: fin+"</body>", t, count=1, flags=re.I) if re.search("</body>", t, re.I) else t+fin
    return t, sorted(set(R))
def telephone(p, d, av):
    s, q = d["serie"], d["quoi"]
    if q == "ouvrir":
        u = urllib.parse.urlsplit(fichiers.apercu(p)); av("Ouverture sur le téléphone"); adb(s, "reverse", f"tcp:{u.port}", f"tcp:{u.port}"); adb(s, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "'"+fichiers.apercu(p)+urllib.parse.quote(d.get("f") or "index.html")+"'"); return dict(x="Ouverte sur le téléphone. Elle marche tant que le câble est branché et qu'Atelier est ouvert.")
    if q == "copier":
        t, R = seule_page(p, d["f"]); n = re.sub(r"[^\w-]+", "_", os.path.basename(p)).strip("_")+".html"; f = p+"/travail/"+n; os.makedirs(p+"/travail", exist_ok=True); open(f, "w", encoding="utf-8").write(t); av("Copie sur le téléphone"); adb(s, "push", f, "/sdcard/Download/"+n, t=180); return dict(x=f"Copiée dans Téléchargements : {n}. Ouvre-la avec l'app Fichiers du téléphone."+(" Non inclus : "+", ".join(R[:5]) if R else ""))
    if q == "apk": av("Installation sur le téléphone"); adb(s, "install", "-r", fichiers.sur(p, d["f"]), t=300); return dict(x="Application installée sur le téléphone.")
    raise N.Erreur("Action inconnue.")
# ---------- installations : dans un terminal, sous les yeux de l'utilisateur
def terminal(titre, lignes):
    s = "\n".join(["set -eo pipefail", f"echo {json.dumps(titre, ensure_ascii=False)}", "echo; echo 'Commandes qui vont être lancées :'"]+[f"echo {_q('  '+l)}" for l in lignes]+["echo; read -rp 'Entrée pour continuer, Ctrl+C pour annuler. '"]+lignes+["echo; echo 'Terminé.'"])
    outils.terminal(f"bash -c {_q(s)} || echo 'Cela n’a pas abouti.'; echo; read -rp 'Entrée pour fermer.'")
def _q(s): return "'"+s.replace("'", "'\\''")+"'"
def installer(p, d):
    q = d["quoi"]
    if q == "arduino": terminal("Outil Arduino officiel (arduino.cc), installé dans ton dossier personnel, sans mot de passe.", [f"mkdir -p {_q(OUT)}", f"curl -fL https://downloads.arduino.cc/arduino-cli/arduino-cli_latest_Linux_64bit.tar.gz | tar -xz -C {_q(OUT)} arduino-cli"])
    elif q == "adb": terminal("Outils Android de Fedora. Ton mot de passe est demandé par le système, Atelier ne le voit pas.", ["sudo dnf install -y android-tools"])
    elif q == "droits": terminal("Autorise ton compte à parler aux cartes branchées en USB. Ton mot de passe est demandé par le système.", ["echo 'SUBSYSTEM==\"tty\", ENV{ID_BUS}==\"usb\", TAG+=\"uaccess\"' | sudo tee /etc/udev/rules.d/70-atelier-cartes.rules", "sudo udevadm control --reload", "sudo udevadm trigger --subsystem-match=tty"])
    elif q == "manque":
        m = manque(p, d["f"], d["carte"]); a = _q(outil("arduino-cli")); u = (" --additional-urls "+URLS[m["coeur"].split(":")[0]]) if m["coeur"] and m["coeur"].split(":")[0] in URLS else ""
        L = ([f"{a} core update-index{u}", f"{a} core install {m['coeur']}{u}"] if m["coeur"] else [])+([f"{a} lib update-index"]+[f"{a} lib install {_q(x)}" for x in m["libs"]] if m["libs"] else [])
        if not L: raise N.Erreur("Il ne manque plus rien.")
        terminal("Ce qu'il faut pour ta carte. Le premier téléchargement est gros et peut être long.", L)
    else: raise N.Erreur("Action inconnue.")
