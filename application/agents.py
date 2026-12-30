# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Les agents possibles : Claude, Codex, Gemini, ou un modèle local. Chacun garde son propre compte ; l'app ne voit ni mot de passe ni clé."""
import json, os, re, shlex, subprocess, sys, time, urllib.request
import noyau as N, outils
OUTIL = N.ICI+"/atelier.py"; ETAT = {}
NOMS = {"claude": "Claude", "codex": "Codex", "gemini": "Gemini", "ollama": "Modèle local"}
AIDES = {"claude": "Compte Claude ou clé d'Anthropic, propre à chaque personne.", "codex": "Compte ChatGPT ou clé d'OpenAI.", "gemini": "Clé d'API Google conseillée : l'accès gratuit par compte Google a été arrêté par Google en juin 2026.", "ollama": "Gratuit et hors ligne, mais moins précis et plus lent. Bien pour du texte et du code simple."}
MODELES = {"claude": [("", "Automatique"), ("haiku", "Haiku, le plus économe"), ("sonnet", "Sonnet, équilibré"), ("opus", "Opus, le plus fort")], "codex": [("", "Automatique")], "gemini": [("", "Automatique"), ("flash", "Flash, rapide"), ("pro", "Pro, le plus fort")]}
INSTALLER = {"claude": "curl -fsSL https://claude.ai/install.sh | bash", "codex": "npm install -g @openai/codex", "gemini": "npm install -g @google/gemini-cli", "ollama": "curl -fsSL https://ollama.com/install.sh | sh"}
def env(): return {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDECODE", "CLAUDE_CODE", "ATELIER_CLE"))}
def commande(a): return outils.ou(a)
def _ollama():
    h = os.environ.get("OLLAMA_HOST") or "127.0.0.1:11434"; h = h if h.startswith("http") else "http://"+h
    try:
        with urllib.request.urlopen(h+"/api/tags", timeout=1.5) as r: return [m["name"] for m in json.load(r)["models"]]
    except (OSError, ValueError, KeyError): return None
def _sonde(a):
    c = commande(a)
    if a == "ollama": L = _ollama(); return dict(installe=bool(c) or L is not None, ok=bool(L), modeles=[(m, m) for m in L or []])
    if not c: return dict(installe=False, ok=False)
    if a == "gemini": return dict(installe=True, ok=bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or os.path.exists(os.path.expanduser("~/.gemini/oauth_creds.json")) or os.path.exists(os.path.expanduser("~/.gemini/.env"))))
    try: r = subprocess.run([c, "auth", "status"] if a == "claude" else [c, "login", "status"], capture_output=True, text=True, timeout=20, env=env(), stdin=subprocess.DEVNULL); ok = bool(json.loads(r.stdout).get("loggedIn")) if a == "claude" else r.returncode == 0
    except (ValueError, OSError, AttributeError, subprocess.TimeoutExpired): ok = False
    return dict(installe=True, ok=ok)
def connecte(a="claude", force=False):
    """l'état de connexion, vu par la commande elle-même ; rien n'est lu du compte"""
    e = ETAT.get(a)
    if not e or force or time.time()-e["t"] > (300 if e["ok"] else 4): e = ETAT[a] = dict(_sonde(a), t=time.time())
    return dict(installe=e["installe"], ok=e["ok"], modeles=e.get("modeles"))
def oublier(a): ETAT.pop(a, None)
def liste(): return [dict(k=k, nom=n, aide=AIDES[k], **{**connecte(k), "modeles": connecte(k).get("modeles") or MODELES.get(k, [])}) for k, n in NOMS.items()]
def connecter(a):
    if a not in NOMS: raise N.Erreur("Agent inconnu.")
    c = commande(a); q = shlex.quote
    if not c:
        x = INSTALLER[a]
        if x.startswith("npm") and not outils.ou("npm"): raise N.Erreur(f"{NOMS[a]} a besoin de « Node.js ». Installe d'abord « nodejs » et « npm » avec ton gestionnaire de logiciels.")
        return outils.terminal(f"echo 'Installation de {NOMS[a]}. Commande officielle :'; echo; echo {q(x)}; echo; read -rp 'Entrée pour installer, ou ferme cette fenêtre. '; {x}; echo; read -rp 'Terminé. Entrée pour fermer.'")
    s = {"claude": f"{q(c)} auth login", "codex": f"{q(c)} login", "gemini": f"{q(c)}", "ollama": f"echo 'Choix conseillé pour 8 Go de mémoire graphique : qwen3:8b (environ 5 Go à télécharger).'; read -rp 'Nom du modèle [qwen3:8b] : ' m; {q(c)} pull \"${{m:-qwen3:8b}}\""}[a]
    outils.terminal(f"echo 'Connexion de {NOMS[a]}. Atelier ne voit pas ton mot de passe.'; echo; {s}; echo; read -rp 'Tu peux revenir dans Atelier. Entrée pour fermer.'", env=env())
# ---------- lancement : (commande, texte d'entrée)
def preparer(a, consigne, msg, modele, effort, session, ecrit, avant):
    c = commande(a)
    if a == "claude":
        r = [f"Bash(python3 {OUTIL} *)"]+[f"Edit(./{x})" for x in ecrit]
        k = [c, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages", "--system-prompt", consigne, "--tools", "Bash,Read,Write,Edit,Glob,Grep", "--allowedTools", *r, "--permission-mode", "dontAsk", "--strict-mcp-config", "--setting-sources", "user", "--disable-slash-commands", "--effort", effort]
        return k+(["--model", modele] if modele else [])+(["--resume", session] if session else []), msg
    if a == "codex":
        k = [c, "exec", "--json", "--skip-git-repo-check", "--sandbox", "workspace-write", "-c", 'approval_policy="never"', "-c", f'model_reasoning_effort="{effort}"', "-c", "developer_instructions="+json.dumps(consigne, ensure_ascii=False)]
        return k+(["-c", "model="+json.dumps(modele)] if modele else [])+(["resume", session] if session else [])+["-"], msg
    if a == "gemini":  # jamais « yolo » : écrire dans le projet, et la seule commande de l'app
        k = [c, "--output-format", "stream-json", "--approval-mode", "auto_edit", "--skip-trust", "--allowed-tools", f"run_shell_command(python3 {OUTIL})"]
        return k+(["--model", modele] if modele else [])+(["--resume", session] if session else [])+["--prompt", "Suis la consigne et traite la demande ci-dessus."], consigne+"\n\n"+msg
    return [sys.executable, N.ICI+"/ollama_agent.py", modele or (connecte("ollama")["modeles"] or [("",)])[0][0], OUTIL, json.dumps([x.replace("/**", "/*") for x in ecrit])], json.dumps(dict(consigne=consigne, demande=msg, avant=avant), ensure_ascii=False)
def adapter(a, consigne):
    if a == "claude": return consigne
    x = consigne.replace("Tu es Claude,", f"Tu es {NOMS[a]},").replace("Un autre Claude", "Un autre agent")
    if a == "ollama": x = x.replace("- Bash ne sert qu'à « A commande », une par appel, sans &&, ni pipe, ni redirection : tout le reste est refusé. Pour lire ou chercher, Read, Grep et Glob, seulement dans le dossier du projet.", "- Tes outils : lire_fichier (= Read), ecrire_fichier (= Write), modifier_fichier (= Edit), atelier (= A). Pas d'image.")
    else: x = x.replace("Bash ne sert qu'à", "Ton outil de commande ne sert qu'à").replace("Read, Grep et Glob", "tes outils de lecture")
    return x
def traduire(a, j, m):
    """les messages de chaque agent, ramenés à la forme de ceux de Claude ; m : mémoire du passage"""
    if a in ("claude", "ollama"): return [j]
    k = j.get("type"); dit = lambda t, neuf=True: ([dict(type="stream_event", event=dict(type="message_start")), dict(type="stream_event", event=dict(type="content_block_start", content_block=dict(type="text")))] if neuf else [])+[dict(type="stream_event", event=dict(type="content_block_delta", delta=dict(type="text_delta", text=t)))]
    outil = lambda n, **i: [dict(type="assistant", message=dict(content=[dict(type="tool_use", name=n, input=i)]))]
    if a == "codex":
        i = j.get("item") or {}; t = i.get("type")
        if k == "thread.started": m["s"] = j.get("thread_id"); return []
        if k == "item.started" and t == "command_execution": return outil("Bash", command=str(i.get("command", ""))+" ")
        if k == "item.completed" and t == "file_change": return [y for c in i.get("changes") or [] for y in outil("Edit", file_path=str(c.get("path", "")))]
        if k == "item.completed" and t == "agent_message": m["x"] = str(i.get("text") or ""); return dit(m["x"])
        if k == "turn.completed": u = j.get("usage") or {}; return [dict(type="result", is_error=False, result=m.get("x", ""), session_id=m.get("s"), usage=dict(input_tokens=(u.get("input_tokens") or 0)-(u.get("cached_input_tokens") or 0), cache_read_input_tokens=u.get("cached_input_tokens") or 0, output_tokens=u.get("output_tokens") or 0))]
        if k in ("turn.failed", "error"): z = j.get("error") or j.get("message"); m["e"] = z.get("message") if isinstance(z, dict) else str(z); return [dict(type="result", is_error=True, result=m["e"])] if k == "turn.failed" else []
        return []
    if k == "init": m["s"] = j.get("session_id"); return []
    if k == "message" and j.get("role") in ("assistant", "model"):
        neuf = not m.get("suite"); m["suite"] = True; t = str(j.get("content") or ""); m["x"] = t if neuf else m.get("x", "")+t; return dit(t, neuf)
    if k == "tool_use":
        m["suite"] = False; i = j.get("parameters") or {}; n = j.get("tool_name")
        return outil({"run_shell_command": "Bash", "write_file": "Write", "replace": "Edit", "read_file": "Read"}.get(n, "Grep"), command=str(i.get("command", ""))+" ", file_path=str(i.get("file_path") or i.get("absolute_path") or ""))
    if k == "result":
        s = j.get("stats") or {}; z = j.get("error"); mal = j.get("status") == "error" or bool(z)
        return [dict(type="result", is_error=mal, result=(z.get("message") if isinstance(z, dict) else str(z)) if mal else m.get("x", ""), session_id=m.get("s"), usage=dict(input_tokens=s.get("input_tokens") or 0, output_tokens=s.get("output_tokens") or 0))]
    return []
# ---------- ce que ça consomme
F_USAGE = os.environ["ATELIER_REGLAGES"]+".usage" if os.environ.get("ATELIER_REGLAGES") else os.path.expanduser("~/.local/share/atelier/usage.json")
def compter(p, a, u):
    e = (u.get("input_tokens") or 0)+(u.get("cache_creation_input_tokens") or 0); c = u.get("cache_read_input_tokens") or 0; s = u.get("output_tokens") or 0; j = time.strftime("%Y-%m-%d"); os.makedirs(os.path.dirname(F_USAGE), exist_ok=True)
    for f in (p+"/.usage.json", F_USAGE):
        try: x = N.lire_json(f, {})
        except ValueError: x = {}
        y = x.setdefault(j, {}).setdefault(a, dict(e=0, c=0, s=0, n=0)); y["e"] += e; y["c"] += c; y["s"] += s; y["n"] += 1; N.ecrire_json(f, dict(sorted(x.items())[-400:]))
def total(f, jour=None):
    try: x = N.lire_json(f, {})
    except ValueError: x = {}
    R = {}
    for j, A in x.items():
        if jour and j != jour: continue
        for a, y in A.items(): r = R.setdefault(a, dict(e=0, c=0, s=0, n=0)); [r.__setitem__(k, r[k]+y.get(k, 0)) for k in r]
    return R
def aujourdhui(): return sum(y["e"]+y["s"] for y in total(F_USAGE, time.strftime("%Y-%m-%d")).values())
