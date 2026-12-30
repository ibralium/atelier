# Atelier. Copyright (c) 2026 Ibralium. Tous droits réservés, voir LICENCE.txt.
"""Petit agent pour un modèle local (Ollama). Parle avec l'app dans le même format que Claude, et ne touche qu'au projet ouvert.
Usage interne : ollama_agent.py MODELE OUTIL REGLES.json ; la consigne puis la demande arrivent par l'entrée standard, en JSON."""
import fnmatch, json, os, re, shlex, subprocess, sys, urllib.request
URL = os.environ.get("OLLAMA_HOST") or "127.0.0.1:11434"; URL = URL if URL.startswith("http") else "http://"+URL
P = os.path.realpath(os.getcwd()); MOD, OUTIL = sys.argv[1:3]; ECRIT = json.loads(sys.argv[3]); D = json.load(sys.stdin); CTX = int(os.environ.get("ATELIER_CTX", "16384"))
def e(**k): print(json.dumps(k, ensure_ascii=False), flush=True)
def ev(**k): e(type="stream_event", event=k)
def chemin(f, ecrire=False):
    q = os.path.realpath(os.path.join(P, str(f))); r = os.path.relpath(q, P)
    if not q.startswith(P+os.sep) or r.startswith(".") and not r.startswith("./"): raise ValueError("en dehors du projet")
    if ecrire and not any(fnmatch.fnmatch(r, m) for m in ECRIT): raise ValueError("écriture permise seulement dans : "+", ".join(ECRIT))
    return q
def lire(fichier, debut=1): L = open(chemin(fichier), encoding="utf-8", errors="replace").read().split("\n")[max(0, int(debut)-1):]; return "\n".join(L)[:12000]
def ecrire(fichier, contenu): q = chemin(fichier, True); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "w", encoding="utf-8").write(contenu); return "écrit"
def modifier(fichier, ancien, nouveau):
    q = chemin(fichier, True); s = open(q, encoding="utf-8").read()
    if s.count(ancien) != 1: raise ValueError(f"l'ancien texte est présent {s.count(ancien)} fois, il en faut une seule")
    open(q, "w", encoding="utf-8").write(s.replace(ancien, nouveau)); return "modifié"
def atelier(arguments):
    a = shlex.split(arguments) if isinstance(arguments, str) else [str(x) for x in arguments]
    while a and (a[0] in ("A", "python3") or a[0].endswith("atelier.py")): a = a[1:]
    r = subprocess.run([sys.executable, OUTIL, *a], capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL); return (r.stdout+r.stderr)[-6000:] or "ok"
F = {"lire_fichier": (lire, "Lit un fichier du projet", dict(fichier="chemin relatif", debut="première ligne, facultatif"), ["fichier"]), "ecrire_fichier": (ecrire, "Écrit un fichier entier", dict(fichier="chemin relatif", contenu="tout le contenu"), ["fichier", "contenu"]),
 "modifier_fichier": (modifier, "Remplace un passage exact d'un fichier", dict(fichier="chemin relatif", ancien="texte exact, unique", nouveau="texte de remplacement"), ["fichier", "ancien", "nouveau"]), "atelier": (atelier, "Lance une commande A de l'app", dict(arguments='ce qui suit A, par exemple : construire "Dossier/Projet" travail/piece.py "texte"'), ["arguments"])}
T = [dict(type="function", function=dict(name=n, description=d, parameters=dict(type="object", properties={k: dict(type="string", description=x) for k, x in a.items()}, required=r))) for n, (_, d, a, r) in F.items()]
M = [dict(role="system", content=D["consigne"]), *D.get("avant", []), dict(role="user", content=D["demande"])]; ent = sor = 0; fin = ""
try:
    for tour in range(24):
        while len(M) > 4 and sum(len(str(m)) for m in M) > CTX*2.6: M.pop(1)  # le plus ancien s'oublie d'abord
        q = urllib.request.Request(URL+"/api/chat", json.dumps(dict(model=MOD, messages=M, tools=T, stream=True, options=dict(num_ctx=CTX))).encode(), {"Content-Type": "application/json"}); x, ap, deb = "", [], False; ev(type="message_start")
        with urllib.request.urlopen(q, timeout=900) as r:
            for l in r:
                j = json.loads(l)
                if j.get("error"): raise RuntimeError(j["error"])
                m = j.get("message") or {}; ap += m.get("tool_calls") or []
                if m.get("content"):
                    if not deb: ev(type="content_block_start", content_block={"type": "text"}); deb = True
                    x += m["content"]; ev(type="content_block_delta", delta=dict(type="text_delta", text=m["content"]))
                if j.get("done"): ent += j.get("prompt_eval_count") or 0; sor += j.get("eval_count") or 0
        M.append(dict(role="assistant", content=x, **({"tool_calls": ap} if ap else {}))); fin = re.sub(r"<think>.*?</think>", "", x, flags=re.S).strip() or fin
        if not ap: break
        for c in ap:
            f = c.get("function") or {}; n = f.get("name"); a = f.get("arguments") or {}
            e(type="assistant", message=dict(content=[dict(type="tool_use", name={"lire_fichier": "Read", "ecrire_fichier": "Write", "modifier_fichier": "Edit", "atelier": "Bash"}.get(n, n), input=dict(file_path=a.get("fichier", ""), command=f"python3 atelier.py {a.get('arguments', '')} "))]))
            try: s = F[n][0](**{k: v for k, v in a.items() if k in F[n][2]}) if n in F else "Outil inconnu. Outils : "+", ".join(F)
            except Exception as z: s = f"REFUSÉ : {z}"
            M.append(dict(role="tool", tool_name=n, content=str(s)))
    e(type="result", is_error=False, result=fin or "J'ai fini.", usage=dict(input_tokens=ent, output_tokens=sor), session_id="local")
except Exception as z: e(type="result", is_error=True, result=f"Le modèle local n'a pas répondu : {z}")
