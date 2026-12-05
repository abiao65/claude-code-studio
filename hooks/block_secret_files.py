"""PreToolUse guard: refuse a tool call that names a secret-bearing file, so secret VALUES are never printed into a
chat. Started by block-secret-files.sh. A tripwire against naming such a file, by accident or because injected text
asked: it reads only the call's text. What reads files without naming them is out of its reach; that is the sandbox's job (security-reviewer, 22 Nov 2026).

History: 20 Aug 2026, after a broad grep of a secrets file printed the app's secrets; 5 Oct 2026, Worker and wrangler
login files (Owner's decision); 22 Nov 2026, security-reviewer's findings of 20 and 22 Nov: wildcards, split quotes,
braces, variables and joined strings that spell a secret name, more key files, file-sending tools, fail closed;
3 Dec 2026, bracket text the guard could not read as a file pattern crashed it: now a refusal that says so
(security-reviewer, 3 Dec 2026: the hook setting onFailure "block" is what fails closed, and it stays)."""
import fnmatch, json, os, re, sys

DENY = ("BLOCKED: this call names a secret-bearing file (Secrets.swift, .env, .envrc, .dev.vars, .p8/.p12/.pem/.key, "
        "wrangler or gcloud config, GitHub CLI login, .netrc, .npmrc, ~/.ssh, ~/.claude.json, shell history), or a "
        "wildcard, split quotes or a variable that could spell one. Reading one risks printing a secret VALUE into the "
        "chat, which has happened before. Answer the question another way: check the Worker/server side, grep only for "
        "the SYMBOL name with values stripped (e.g. pipe through `cut -d= -f1`), or ask Owner directly. To move a "
        "secret, pipe Keychain -> wrangler without displaying it.")
UNREAD = ("BLOCKED: the secret-file guard could not finish checking this command (it holds bracket text the guard "
          "cannot read as a file pattern). It is refused to stay safe; this says nothing about whether the command is "
          "safe. Stop and report this refusal; do not do the same steps another way.")
NAMED = re.compile(r"secrets\.swift|\.env($|[^a-z0-9])|\.envrc|\.(p8|p12|pem|key)($|[^a-z0-9])|\.dev\.vars|"
                   r"\.wrangler/config|preferences/\.wrangler|\.config/gh($|[^a-z0-9])|hosts\.yml|\.netrc|\.npmrc|"
                   r"\.ssh($|[^a-z0-9_-])|\.config/gcloud|\.claude\.json|\.zsh_history|\.zsh_sessions|"
                   r"\.bash_history|id_rsa|id_ed25519|id_ecdsa", re.I)
READS_MATCHES = re.compile(r"(^|\s)-exec(dir)?\s|xargs|--include|-name\s.*\|", re.I)   # a quoted pattern that picks files to read
FILES = [".env", ".env.local", ".envrc", "secrets.swift", "a.pem", "a.key", "a.p8", "a.p12", ".dev.vars", ".netrc",
         ".npmrc", "hosts.yml", ".claude.json", ".zsh_history", ".bash_history", "id_rsa", "id_ed25519"]
FOLDERS = [".ssh", ".wrangler", "gcloud", "gh"]


def deny(reason=DENY):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def plain(t):
    """The text with the shell's quoting taken out, so .e""nv, .e\\nv and Secre"t"s read as the names they spell."""
    t = re.sub(r"[\"']\s*\+\s*[\"']", "", t)          # ".e" + "nv" joined in inline code
    return re.sub(r"[\"'\\()]", "", t)


def risky_word(raw, reads_matches=False):
    """A word the shell would expand into a secret file's name. reads_matches: the command reads what a quoted
    pattern picks (find -exec, xargs, grep --include), so a quoted pattern counts too."""
    w = raw.strip(";|&<>")
    if len(w) >= 2 and w[0] == w[-1] and w[0] in "\"'" and w[0] not in w[1:-1]:
        if not reads_matches:
            return False                                 # wholly quoted: the shell expands nothing in it
        w = w[1:-1]
    if w.startswith("--include="):
        w = w[len("--include="):]
    w = re.sub(r"\$'([^']*)'", lambda m: m.group(1).encode("latin-1", "replace").decode("unicode_escape", "replace"),
               w)                                        # $'\x2e...' spells its letters out
    if NAMED.search(plain(w)):
        return True
    sub = re.sub(r"\$\([^)]*\)|\$\{[^}]*\}|\$\w+|\$\(.*", "\0", w)   # a variable or command: any text
    sub = re.sub(r"\{[^}]*\}", "\0", sub)                # a brace list: any text
    p = plain(sub)
    if not any(c in p for c in "*?[\0"):
        return False
    segs = [s for s in p.split("/") if s]
    for i, seg in enumerate(segs):
        if not any(c in seg for c in "*?[\0"):
            continue
        if "\0" in seg and len(re.sub(r"[*?\[\]\0]", "", seg)) < 2:
            continue                                     # $PATH alone: too little to spell a name
        pat = seg.replace("\0", "*").lower()
        last = i == len(segs) - 1 and not p.endswith("/")    # a trailing / means folders only
        if not last and not re.sub(r"[*?\[\]\0]", "", seg):
            continue                                     # a bare * folder (skills/*/SKILL.md): the file name decides
        names = FILES if last else FOLDERS + FILES
        if any(fnmatch.fnmatchcase(n, pat) for n in names):
            return True
    return False


try:
    call = json.load(sys.stdin)
    ti = call.get("tool_input") or {}
    texts = [ti.get(k) or "" for k in ("file_path", "command", "path", "glob")]
    files = ti.get("files") or []
    texts += [f for f in (files if isinstance(files, list) else [files]) if isinstance(f, str)]
    if not all(isinstance(t, str) for t in texts):
        deny()
except Exception:
    deny()                                               # a call that can't be read is refused, never let through

try:
    joined = " ".join(texts)
    if NAMED.search(joined) or NAMED.search(plain(joined)):
        deny()
    cmd = ti.get("command") or ""
    # A command's output can be any text: fold $( ... ) and `...` into one mark before splitting into words, so
    # .$(echo e)nv stays one word (security-reviewer, 22 Nov 2026).
    folded = re.sub(r"`[^`]*`", "$(x)", cmd)
    while re.search(r"\$\([^()]*\)", folded):
        folded = re.sub(r"\$\([^()]*\)", "\0", folded)
    folded = folded.replace("\0", "$(x)")
    rm = bool(READS_MATCHES.search(cmd))
    if any(risky_word(w, rm) for w in folded.replace(";", " ; ").split()):
        deny()
except Exception:
    deny(UNREAD)                                         # a command the guard cannot read is refused, with the reason
sys.exit(0)
