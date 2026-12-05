"""PreToolUse guard from the studio review (Owner, 20 Nov 2026: "Yes, build"). Plan and details:
/Users/you/Summercloude/Exploration/studio-v6/studio-review/PLAN.md and DETAILS.md, step 1, items 1, 5, 7, 8.

Runs on every Bash and Monitor call (user settings: matcher "Bash|Monitor", onFailure "block"). Reads the hook input
on stdin and answers, a deny winning over an ask:
  - deny, for a checker agent: any command outside that checker's own list (item 7);
  - deny, for a git commit whose changes hold a secret file or a key-shaped value; it names the file and line, never
    the value (item 5);
  - ask, for a git push however worded, a deploy, an App Store upload, a publish, a secret put, a call to a paid API
    host, and (once STUDIO_FILES is on) a shell write to a studio file (items 1 and 8);
  - ask, for a git commit that changes, removes or adds a line of features/DECIDED.md, what Owner decided (24 Nov 2026,
    "Yes, build now"), or brings a new list (25 Nov, "Yes, ask me"); deny, where a repository holds that list, for a command
    that may change files the commit takes and commits in one go, so the change can't be shown to him (where it holds none,
    only if the command names the list or copies one), and for a commit pointed at another repository by --git-dir, --work-tree or
    GIT_DIR. Not seen: merges, pulls, reverts, cherry-picks, resets, rebases, am and the plumbing under commit; a program
    that stages files itself; a first list that one command writes without naming it, and commits;
  - ask, when a line it must read cannot be read and names one of those actions;
  - nothing otherwise, and the call goes on as normal.
A command is read the way folder_guard.py reads it (same folder), plus what runs inside it: `bash -c`, `eval`,
`xargs`, `find -exec`, `$( )`, backticks, `npx`, `env`, `sudo` and similar wrappers, and a heredoc fed to a shell.
It cannot see inside scripts, make files or aliases it is not shown; auto mode's hard_deny rule covers those.
On an error it answers ask and logs only the kind of error, never the command. Tests: test_studio_guard.py."""
import fnmatch, glob, json, math, os, re, subprocess, sys, time

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import folder_guard as fg  # noqa: E402  (same folder; the shell reader is shared)

HOME, SC = fg.HOME, fg.SC
LOG = os.environ.get("STUDIO_GUARD_LOG") or os.path.join(TOOLS, "studio_guard.log")  # tests point it elsewhere

# Item 8, switched on last so the build itself does not prompt Owner at every edit.
STUDIO_FILES = False
STUDIO_EXACT = {f"{HOME}/.claude/settings.json", f"{HOME}/.claude/settings.local.json", f"{HOME}/.claude/CLAUDE.md"}
STUDIO_DIRS = [f"{HOME}/.claude/rules", f"{HOME}/.claude/hooks", f"{HOME}/.claude/scheduled-tasks",
               f"{HOME}/.claude/agents", f"{HOME}/.claude/skills", f"{SC}/claude-agents/agents",
               f"{SC}/claude-agents/tools", f"{SC}/claude-agents/rules", f"{SC}/claude-agents/reference"]
STUDIO_REPO = f"{SC}/claude-agents"

# Paid or production API hosts: a shell call naming one waits for Owner. Reviewed by cost-guard before it went in.
PAID_HOSTS = [
    "api.anthropic.com", "api.openai.com", "api.stripe.com", "files.stripe.com", "generativelanguage.googleapis.com",
    "aiplatform.googleapis.com", "api.mistral.ai", "api.cohere.com", "api.cohere.ai", "api.groq.com",
    "api.together.xyz", "api.together.ai", "api.replicate.com", "api.elevenlabs.io", "api.deepseek.com",
    "openrouter.ai", "api.perplexity.ai", "api.x.ai", "api.fireworks.ai", "api.dataforseo.com", "serpapi.com",
    "api.twilio.com", "api.sendgrid.com", "api.resend.com", "api.postmarkapp.com", "api.mailgun.net",
    "api.cloudflare.com", "api.appstoreconnect.apple.com",
    # found in Owner's projects by cost-guard, 20 Nov 2026 (each billed per use)
    "api.bfl.ai", "api.us.bfl.ai", "api.eu.bfl.ai", "queue.fal.run", "api.seeapi.com", "api.minimax.io", "places.googleapis.com",
]

SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
CODE_RUNNERS = re.compile(r"^(python[\d.]*|node|nodejs|ruby|perl|php|osascript|deno|bun|swift|lua)$")
KNOWN_GIT = set("""add am annotate apply archive bisect blame branch bugreport bundle cat-file check-attr check-ignore
check-mailmap check-ref-format checkout checkout-index cherry cherry-pick citool clean clone column commit commit-graph
commit-tree config count-objects credential describe diagnose diff diff-files diff-index diff-tree difftool fetch
fetch-pack filter-branch fmt-merge-msg for-each-ref for-each-repo format-patch fsck gc get-tar-commit-id grep help
hash-object hook index-pack init instaweb interpret-trailers log ls-files ls-remote ls-tree mailinfo mailsplit
maintenance merge merge-base merge-file merge-index merge-tree mergetool mktag mktree multi-pack-index mv name-rev
notes pack-objects pack-redundant pack-refs patch-id prune prune-packed pull range-diff read-tree rebase reflog remote
repack replace request-pull rerere reset restore rev-list rev-parse revert rm shortlog show show-branch show-index
show-ref sparse-checkout stash status stripspace submodule switch symbolic-ref tag unpack-file unpack-objects
update-index update-ref update-server-info var verify-commit verify-pack verify-tag version whatchanged worktree
write-tree lfs subtree""".split())
GIT_PUSHERS = {"push", "send-pack", "http-push"}
GIT_VALUE_GLOBALS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--super-prefix",
                     "--config-env", "--list-cmds", "--attr-source"}
WRANGLER_RISKY = {"deploy", "publish", "delete", "rollback", "--remote", "put", "upload", "create", "bulk", "login",
                  "migrations"}
DEPLOY_TOOLS = {"vercel", "netlify", "firebase", "flyctl", "fly", "railway", "heroku", "gcloud", "aws", "az",
                "supabase", "doctl", "terraform", "pulumi", "serverless", "sls", "cdk", "amplify", "surge"}
DEPLOY_WORDS = {"deploy", "publish", "up", "apply", "release", "push", "submit", "upload", "--prod", "promote",
                "destroy"}
ALWAYS_ASK = {"gh": "a GitHub CLI call", "fastlane": "a fastlane run (it can upload to the App Store)",
              "eas": "an EAS command (builds and submits cost money)", "altool": "an App Store upload",
              "store-send": "an App Store send",
              "notarytool": "an upload to Apple's notary service", "itmstransporter": "an App Store upload",
              "transporter": "an App Store upload", "git-push": "a git push", "git-send-pack": "a git push",
              "git-http-push": "a git push"}
TOOL_BINS = {"wrangler", "wrangler2", "opennextjs-cloudflare"} | DEPLOY_TOOLS | set(ALWAYS_ASK)
XARGS_RISKY = {"git", "env", "sudo", "doas", "npm", "pnpm", "yarn", "bun", "npx", "bunx", "pnpx", "curl", "wget",
               "scp", "rsync", "make", "gmake", "just", "nc", "ncat", "socat", "ssh", "claude", "eval",
               "xargs"} | TOOL_BINS | SHELLS
# A git setting given inline (-c key=value) that can run a program or change where a push goes.
RISKY_GIT_KEY = re.compile(r"^(alias|remote|url|pushurl|credential|protocol|gpg|uploadpack|receivepack|filter|diff|"
                           r"merge|sequence|include|includeif|ssh|http|transfer|fetch|push|submodule)\.|"
                           r"^core\.(fsmonitor|hookspath|sshcommand|pager|editor|askpass|gitproxy|"
                           r"alternaterefscommand|attributesfile|worktree)$|"
                           r"\.(helper|command|cmd|pager|textconv|process|clean|smudge|program|tool|path)$", re.I)
GIT_PROGRAM_OPTS = ("--upload-pack", "--receive-pack")
MAKERS = {"make", "gmake", "just", "task", "rake", "mage", "invoke"}
DEPLOY_NAME = re.compile(r"deploy|upload|release|publish|ship|push|submit", re.I)
RISK_WORDS = re.compile(r"\b(push|deploy|publish|upload|altool|notarytool|iTMSTransporter|secret|release|submit)\b",
                        re.I)
# For code we cannot parse as shell (a python -c string, a heredoc fed to node): the risky shapes as text.
NET = [
    (re.compile(r"\bgit\b[\s'\",\[\]]+(?:-[\w-]+(?:[=\s'\",]+[^\s'\",\]]+)?[\s'\",\]]+)*push\b"), "a git push"),
    (re.compile(r"\bwrangler(?:@[\w.^~-]+)?[\s'\",\[\]]+(?:pages[\s'\",]+)?"
                r"(?:deploy|publish|delete|rollback|secret|versions|triggers)\b"), "a Cloudflare deploy or change"),
    (re.compile(r"\b(?:altool|notarytool|iTMSTransporter)\b"), "an App Store upload"),
    (re.compile(r"\bnpm[\s'\",\[\]]+publish\b"), "an npm publish"),
]

# Inline code (python -c, a heredoc fed to node, ...) is only read for these when it can start a process or reach
# the network; code that only edits text that mentions "git push" is left alone.
RUNS_PROCESS = re.compile(r"subprocess|os\.system|os\.popen|os\.exec|os\.spawn|pty\.spawn|child_process|execSync|"
                          r"spawnSync|\bspawn\(|\bexec\(|\bsystem\(|Open3|%x|\bqx|do shell script|Process\(|"
                          r"NSTask|Deno\.run|Deno\.Command|Bun\.spawn")
REACHES_NET = re.compile(r"urllib|requests\.|http\.client|httpx|aiohttp|\bfetch\(|axios|https?\.request|socket|"
                         r"URLSession|Net::HTTP|open-uri|LWP")

# Item 5: what a commit must not hold.
SECRET_FILE = re.compile(r"(^|/)(secrets\.swift$|\.env(\.[^/]*)?$|\.dev\.vars(\.[^/]*)?$|[^/]*\.(p8|pem|key|p12)$|"
                         r"\.netrc$|\.npmrc$|hosts\.yml$)", re.I)
SECRET_FILE_OK = re.compile(r"\.(example|sample|template)$", re.I)
KEY_SHAPES = [
    ("an Anthropic key", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("an OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}")),
    ("a Stripe key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{16,}")),
    ("a Stripe webhook secret", re.compile(r"\bwhsec_[A-Za-z0-9]{20,}")),
    ("an AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("a GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("a Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("a Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("a signed token (JWT)", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("a password inside a web address", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@'\"]+:[^/\s:@'\"]{6,}@")),
]
LONG_RANDOM = re.compile(r"[A-Za-z0-9+_=-]{32,}")
ENTROPY_MIN = 4.3
SEQUENCE = re.compile(r"abcdefgh|ABCDEFGH|01234567|qwertyui")  # an alphabet written out is not a key
NO_RANDOM_CHECK = re.compile(r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|"
                             r"Package\.resolved|[^/]*\.lock|[^/]*\.svg|[^/]*\.pbxproj|[^/]*\.min\.js|[^/]*\.map)$")
DIFF_MAX = 8_000_000
COMMIT_VALUE_OPTS = {"-m", "--message", "-F", "--file", "-c", "-C", "--reuse-message", "--reedit-message", "--fixup",
                     "--squash", "--author", "--date", "-t", "--template", "--cleanup", "--trailer",
                     "--pathspec-from-file"}

# Item 7: the checker agents, fenced by checker_verdict below.
CHECKERS = {"qa-verifier", "cost-guard", "security-reviewer", "plan-critic", "copy-reviewer", "fact-checker",
            "app-review-specialist"}


def log(kind):
    try:
        with open(LOG, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {kind}\n")
    except Exception:
        pass


def base(word):
    """A command's name as the Mac finds it: its disk ignores letter case (GIT is git), and zsh reads =git as git's path."""
    return fg.program(word)


# ---------- reading a command ----------

def lines_of(cmd):
    """folder_guard.logical_lines, but a line it cannot read gives None instead of being skipped."""
    text = fg.plain_quotes(fg.without_comments(fg.strip_heredocs(cmd)))
    text = re.sub(r"\\\n", " ", text)
    text = re.sub(r"(?<![<>])\(\([^()]*\)\)", " true ", text)
    inside = quoted_backticks(text)
    text = text.replace("`", " ; ")  # backticks run a command: read what is inside as a command too
    lines = text.split("\n") + [b for body in inside for b in body.split("\n")]
    i = 0
    while i < len(lines):
        buf, j, toks = lines[i], i, None
        while True:
            try:
                toks = fg.tokens_of(buf)
                break
            except ValueError:
                j += 1
                if j >= len(lines):
                    break
                buf += "\n" + lines[j]
        if toks is None:
            yield None
            i += 1
            continue
        yield toks
        i = j + 1


RUNS_A_SHELL = re.compile(r"(?:^|[\s;&|({/])(?:ba|z|da|k|fi)?sh\b|\b(?:eval|source)\b|(?:^|[\s;&|({])\.\s", re.I)


def piped_to(head, tail):
    """The programs a heredoc's line names after its word: the command itself when nothing stands before <<, and what it is
    piped to."""
    tail = re.sub(r"^<<-?[ \t]*\\?['\"]?\w+['\"]?", "", tail)
    parts = re.split(r"(?<!\|)\|(?!\|)&?", re.split(r";|&&|\|\||(?<!\|)&(?![>&])", tail)[0])
    firsts = [p.split()[:1] for p in (parts if not head.strip() else parts[1:])]
    return {base(w) for f in firsts for w in f}


def feeds_shell(head, outside):
    """True when a heredoc feeds a source, or a group, loop, condition or function of a command that runs a shell somewhere."""
    words = head.replace(";", " ; ").split()
    if not words:
        return False
    last = re.split(r"[;&|({]\s*", head.strip())[-1].split()
    if last and last[0] in ("source", "."):
        return True
    functions = set(re.findall(r"(?:^|[\s;&|({])([\w-]+)\s*\(\)", outside)) | set(re.findall(r"\bfunction\s+([\w-]+)", outside))
    group = re.search(r"(?:[})]|\b(?:fi|done|esac))(?:\s+\d*[<>]\S*)*\s*$", head)
    return bool((group or last and last[0] in functions) and RUNS_A_SHELL.search(outside))


def heredoc_code(cmd):
    """Bodies of heredocs that a shell or a code runner reads: [(kind, body)], kind 'shell' or 'code'."""
    out, (outside, held) = [], fg.heredocs(cmd)
    for (head, tail), quote, body in held:
        first = re.findall(r"(?:^|[|;&(]\s*)(?:\S*/)?([\w.+-]+)", head)
        names = {base(f) for f in first} | {base(w) for w in head.split()} | piped_to(head, tail)
        if names & SHELLS or feeds_shell(head, outside):
            out.append(("shell", body))
        elif any(CODE_RUNNERS.match(n) for n in names):
            out.append(("code", body))
        if not quote:  # the shell runs each $( ) of a body whose tag is not quoted, whoever reads it
            text = live(body)
            out += [("shell", inner) for inner in subst_bodies(text) + re.findall(r"`([^`]*)`", text)]
    return out


MKTEMP_PATH = "/private/tmp/zz-mktemp"
VAR_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)|\$\{[^}]*\}|\$\(|`|\$[@*#?$!0-9]")


def expand_soft(tok, env, cwd):
    """folder_guard.expand, but when a later part can't be read (a loop name, say) and the part before it is a
    scratch folder, the word counts as a path in that scratch folder."""
    if tok is None:
        return None
    tok = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*):?[-=]([^}]*)\}",
                 lambda m: env.get(m.group(1), m.group(2)) if m.group(1) != "HOME" else HOME, tok)
    v = fg.expand(tok, env, cwd)
    if v is not None:
        return v
    t = HOME + tok[1:] if tok.startswith("~/") else tok
    out, pos, stop = "", 0, None
    for m in VAR_REF.finditer(t):
        out += t[pos:m.start()]
        name = m.group(1) or m.group(2)
        if name and (name in env or name in ("HOME", "PWD")):
            out += env.get(name) or (HOME if name == "HOME" else cwd or "")
            pos = m.end()
            continue
        stop = m.start()
        break
    if stop is None or "/" not in out or ".." in t[stop:]:
        return None
    d = fg.absolute(out[:out.rfind("/")] or "/", cwd)
    return d + "/zz-unknown" if d and is_scratch(d) else None


def mktemp_joined(toks):
    """The reader splits NAME=start$( cmd ) at the brackets. Join it back: NAME=$(mktemp ...) is a scratch path,
    NAME=start$(cmd) keeps its readable start, and the inner command stays in place to be judged."""
    out, i = [], 0
    while i < len(toks):
        m = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)=(.*)\$", toks[i], re.S)
        if m and i + 1 < len(toks) and toks[i + 1] == "(":
            depth, k = 0, i + 1
            while k < len(toks):
                depth += toks[k].count("(") - toks[k].count(")") if set(toks[k]) <= set("();&|") else 0
                k += 1
                if depth <= 0:
                    break
            inner = toks[i + 2:k - 1] if depth <= 0 else toks[i + 2:]  # it may end on a later line
            if inner and base(inner[0]) == "mktemp" and not m.group(2):
                out.append(f"{m.group(1)}={MKTEMP_PATH}")
            else:
                out.append(f"{m.group(1)}={m.group(2)}$__from_command")
            out += [";", "("] + inner + ([")", ";"] if depth <= 0 else [])
            i = k
            continue
        out.append(toks[i])
        i += 1
    return out


def split_segments(toks):
    return [seg for seg, _ in segments_with_seps(toks) if seg]


def segments_with_seps(toks):
    """[(segment, the separators just before it)], so a segment fed by a pipe can be told apart."""
    out, cur, seps = [], [], []
    for t in toks:
        if t in fg.SEPARATORS or (t and set(t) <= set(";&|(){}")):
            if cur:
                out.append((cur, seps))
                seps = []
            cur = []
            seps.append(t)
        else:
            cur.append(t)
    if cur or seps:
        out.append((cur, seps))  # closing brackets at the end come back with an empty segment
    return out


FED = "/dev/fd/zz-fed-" + os.urandom(8).hex()  # stands where <( ) or >( ) stood; random, so it can't be typed
FED_DEPTH = 6


def segments_fed(toks, depth=0):
    """segments_with_seps, with each <( ) or >( ) read as commands of its own, between a "(" and a ")" of its own,
    straight after the command that holds it (security-reviewer, 23 Nov 2026: they were read as plain words). Nested
    deeper than FED_DEPTH, or with no end, it is (None, seps): a part that can't be read."""
    toks, main, inners, i = list(toks), [], [], 0
    while i < len(toks):
        t = toks[i]
        m = re.fullmatch(r"([;&|()<>]*)([<>])(\(+)", t or "")
        if not m:
            main.append(t)
            i += 1
            continue
        if m.group(1):
            main.append(m.group(1))
        level, inner, rest, i = len(m.group(3)), ["("] * (len(m.group(3)) - 1), None, i + 1
        while i < len(toks) and rest is None:
            u = toks[i]
            if u and set(u) <= set(";&|()<>"):
                keep = ""
                for k, c in enumerate(u):
                    level += (c == "(") - (c == ")")
                    if level == 0:
                        rest = u[k + 1:]
                        break
                    keep += c
                if keep:
                    inner.append(keep)
            else:
                inner.append(u)
            i += 1
        inners.append((m.group(2), inner))
        main.append(f"{FED}-{len(inners) - 1}")
        if rest:  # such as the ">(" of ")>(": read again from here
            i -= 1
            toks[i] = rest
    for seg, seps in segments_with_seps(main):
        yield seg, seps
        for w in seg:
            m = re.fullmatch(re.escape(FED) + r"-(\d+)", w or "")
            if not m or int(m.group(1)) >= len(inners):
                continue
            if depth + 1 > FED_DEPTH:
                yield None, []
                continue
            mark, inner = inners[int(m.group(1))]
            yield [], ["("]
            first = True
            for s, sp in segments_fed(inner, depth + 1):
                yield s, (["|"] + sp if first and mark == ">" else sp)  # what is inside >( ) reads from a pipe
                first = first and not s
            yield [], [")"]


OPAQUE = "a shell, eval or code runner whose script can't be read (it could be a push or anything else)"
STDIN_OPAQUE = ("a shell or code runner reading its script from a pipe or a file, which can't be read here (it could "
                "be a push or anything else)")


def stdin_program(exp):
    """'shell' or 'code' when this command reads its program from standard input, else None."""
    n, args = base(exp[0]), exp[1:]
    if n in SHELLS:
        if any(a and re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", a) for a in args):
            return None
        if any(a and re.fullmatch(r"-[a-zA-Z]*s[a-zA-Z]*", a) for a in args):
            return "shell"
        pos = positional(args, {"-o", "-O", "--rcfile", "--init-file"})
        return "shell" if not pos or is_stdin_path(pos[0]) else None
    if CODE_RUNNERS.match(n):
        if any(a in ("-c", "-e", "--eval", "-p", "--print", "-E", "-m") or (n == "php" and a == "-r") for a in args):
            return None
        pos = positional(args, {"-W", "-X", "-r", "--require", "-I"} if n.startswith("node") else {"-W", "-X"})
        return "code" if not pos or is_stdin_path(pos[0]) else None
    return None


def is_stdin_path(p):
    return p in ("-", "/dev/stdin") or bool(p and p.startswith("/dev/fd/"))


def skip_opts(words, value_opts, stop_at_first_positional=True):
    """Drop leading options (and the values of value_opts) from words."""
    i = 0
    while i < len(words):
        w = words[i]
        if w is None or not w.startswith("-") or w == "-":
            break
        if w == "--":
            i += 1
            break
        i += 2 if w in value_opts else 1
    return words[i:]


def unwrap(exp):
    """The command itself, its wrappers stripped; git-commit and the like as git commit."""
    exp = stripped(exp)
    if exp and exp[0] and base(exp[0]).startswith("git-") and base(exp[0])[4:] in KNOWN_GIT:
        return ["git", base(exp[0])[4:]] + exp[1:]
    return exp


CDS = ("cd", "pushd", "popd", "chdir")


def changes_folder(words):
    """'yes', 'maybe' or 'no': only the shell's own cd, pushd and popd do. /usr/bin/cd, CD, =cd and sudo cd change nothing;
    command cd does in bash and not in zsh; time cd does where time is the shell's word; chdir is zsh's alone."""
    at = 1 if len(words) > 1 and words[0] == "builtin" else 0
    if words and words[at] in CDS:
        return "maybe" if words[at] == "chdir" else "yes"
    while len(words) > 1 and words[0] in ("command", "time", "builtin"):
        words = skip_opts(words[1:], set())
        if words and words[0] in CDS:
            return "maybe"
    return "no"


def stripped(exp):
    """Strip wrappers that run another command: sudo, env, nohup, time, timeout, nice, xcrun, npx and the like."""
    for _ in range(12):
        exp = fg.past_shell_words(exp)[0]
        if not exp or exp[0] is None:
            return exp
        n = base(exp[0])
        if n == "coproc" and len(exp) > 2 and exp[2] in fg.BEFORE_A_COMMAND:
            exp = exp[:1] + exp[2:]  # coproc NAME while ...
        if n in ("sudo", "doas"):
            exp = skip_opts(exp[1:], {"-u", "-g", "-C", "-h", "-p", "-U", "-r", "-t", "-D"})
        elif n == "env":
            rest = exp[1:]
            while rest and rest[0] is not None and (rest[0].startswith("-") or re.fullmatch(r"\w+=.*", rest[0])):
                a = rest[0]
                split = None  # env -S 'git push' splits one string into a command: read that string as the command
                if a in ("-S", "--split-string"):
                    split = (rest[1] if len(rest) > 1 else None, rest[2:])
                elif a.startswith("--split-string="):
                    split = (a.split("=", 1)[1], rest[1:])
                elif a.startswith("-S"):
                    split = (a[2:], rest[1:])
                elif re.fullmatch(r"-[a-zA-Z]*S.*", a):
                    split = (None, [])  # -S after other one-letter flags: not read, so the name can't be seen
                if split:
                    val, after = split
                    if val is None:
                        return [None]
                    try:
                        rest = fg.tokens_of(val) + after
                    except ValueError:
                        return [None]
                    continue
                rest = rest[2:] if a in ("-u", "-C", "-P") else rest[1:]
            exp = rest
        elif n == "command" and len(exp) > 1 and exp[1] in ("-v", "-V"):
            return ["command-v"]
        elif n in ("nohup", "time", "gtime", "command", "builtin", "exec", "nice", "caffeinate", "stdbuf", "arch", "chronic",
                   "unbuffer", "coproc"):
            exp = skip_opts(exp[1:], {"-n", "-a", "-t", "-w", "-o", "-e", "-i"})
        elif n in ("timeout", "gtimeout"):
            rest = skip_opts(exp[1:], {"-s", "-k", "--signal", "--kill-after"})
            exp = rest[1:]  # the duration
        elif n == "lockf":
            rest = skip_opts(exp[1:], {"-t"})
            exp = rest[1:]  # the lock file
        elif n == "screen":
            exp = skip_opts(exp[1:], {"-S", "-c", "-p", "-T", "-e", "-h", "-X"})
        elif n == "xcrun":
            exp = skip_opts(exp[1:], {"--sdk", "-sdk", "--toolchain", "-toolchain"})
        elif n in ("npx", "bunx", "pnpx"):
            exp = skip_opts(exp[1:], {"-p", "--package", "--cache", "--userconfig"})
        elif n in ("pnpm", "yarn", "npm", "bun") and len(exp) > 1 and exp[1] in ("dlx", "exec", "x"):
            exp = skip_opts(exp[2:], {"-p", "--package", "-c"})
        else:
            return exp
        if exp and exp[0]:
            m = re.fullmatch(r"(@?[^@]+)@[^/]*", exp[0])  # a package name with its version, e.g. wrangler@3
            if m:
                exp = [m.group(1)] + exp[1:]
    return exp


def arithmetic(word, j):
    """True when $(( at j is arithmetic: it closes with )) and never holds two words side by side, as a command does."""
    if word[j:j + 3] != "$((":
        return False
    depth, k, one = 2, j + 3, None
    while k < len(word) and depth:
        depth += {"(": 1, ")": -1}.get(word[k], 0)
        one = k if depth == 1 and one is None else one
        k += 1
    if depth or one != k - 2 or word[k - 2:k] != "))":
        return False
    body = word[j + 3:k - 2]
    while True:  # what runs inside it is read by itself
        inner = re.sub(r"\$\([^()]*\)|`[^`]*`", "0", body)
        if inner == body:
            break
        body = inner
    return not re.search(r"[A-Za-z_]\w*\s+(?:[A-Za-z_./~$\"']|--?[A-Za-z])|[;`]", body)


def subst_bodies(word):
    """The text inside each $( ) of a word, matching brackets."""
    out, i = [], 0
    while True:
        j = word.find("$(", i)
        if j < 0:
            return out
        if arithmetic(word, j):  # only a $( ) inside it runs anything
            i = j + 3
            continue
        depth, k = 1, j + 2
        while k < len(word) and depth:
            depth += {"(": 1, ")": -1}.get(word[k], 0)
            k += 1
        out.append(word[j + 2:k - 1] if depth == 0 else word[j + 2:])
        i = k


def quoted_backticks(text):
    """The text inside each pair of backticks that stands within double quotes, which runs; not within single quotes."""
    out, quote, start, i = [], "", None, 0
    while i < len(text):
        c = text[i]
        if c == "#" and not quote and start is None and (i == 0 or text[i - 1] in " \t\n;&|("):  # a comment
            i = text.find("\n", i)
            if i < 0:
                break
            continue
        if c == "\\" and quote != "'":
            i += 2
            continue
        if c == "`" and quote == '"':
            if start is None:
                start = i + 1
            else:
                out.append(text[start:i].replace("\\`", "`"))
                start = None
        elif start is None and c in "'\"" and (not quote or quote == c):
            quote = "" if quote else c
        i += 1
    return out


def live(text):
    """An unquoted heredoc body without its escaped \\$ and \\`, which are only text."""
    return re.sub(r"\\\\|\\[$`]", "", text)


def nested(exp, raw_words, substitutions=True):
    """Scripts that this simple command runs: [('shell', text) | ('code', text) | ('unreadable', None)]."""
    out = []
    n = base(exp[0])
    args = exp[1:]
    if n in SHELLS:
        for i, a in enumerate(args):
            if a is not None and re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", a):
                out.append(("shell", args[i + 1]) if i + 1 < len(args) and args[i + 1] is not None
                           else ("opaque", None))
                break
    elif CODE_RUNNERS.match(n):
        for i, a in enumerate(args):
            if a in ("-c", "-e", "--eval", "-p", "--print", "-E"):
                out.append(("code", args[i + 1]) if i + 1 < len(args) and args[i + 1] is not None
                           else ("opaque", None))
                break
    elif n == "eval":
        out.append(("shell", " ".join(a for a in args if a)) if None not in args else ("opaque", None))
    elif n == "xargs":
        rest = skip_opts(args, {"-I", "-i", "-n", "-P", "-L", "-l", "-d", "-E", "-e", "-s", "-a", "--delimiter",
                                "--max-args", "--max-procs", "--arg-file"})
        if rest:
            # xargs adds words from its input, which can't be seen: for a command whose words decide whether it
            # pushes or deploys, mark them unknown (echo push | xargs git)
            if rest[0] is None or base(rest[0]) in XARGS_RISKY or CODE_RUNNERS.match(base(rest[0])):
                rest = rest + [None]
            out.append(("words", rest))
    elif n in ("find", "fd"):
        for i, a in enumerate(args):
            if a in ("-exec", "-execdir", "-ok", "-okdir", "-x", "-X", "--exec", "--exec-batch"):
                sub = []
                for b in args[i + 1:]:
                    if b in (";", "+", "\\;"):
                        break
                    sub.append(b)
                if sub:
                    out.append(("words", sub))
    elif n == "trap":
        # its text as written: what "kill $PID" names is known, even when $PID is not
        words = [w for w in raw_words[[base(w) for w in raw_words].index("trap") + 1:] if w and not w.startswith("-")] \
            if "trap" in [base(w) for w in raw_words] else [a for a in args if a]
        out += [("shell", words[0])] if words else []
    elif n == "alias":
        for a in raw_words:
            if a and "=" in a and not a.startswith("-"):
                text = a.split("=", 1)[1]
                out.append(("shell", text))
                if re.fullmatch(r"[\w./-]+", text) and (base(text) in XARGS_RISKY or base(text) in TOOL_BINS):
                    out.append(("words", [text, None]))  # alias g=git: what is put after it can't be seen
    elif n == "script":
        rest = skip_opts(args, {"-t", "-T", "-c"})
        if len(rest) > 1:
            out.append(("words", rest[1:]))
    elif n in ("setsid", "flock", "chroot", "sandbox-exec", "taskpolicy"):
        rest = skip_opts(args, {"flock": {"-w", "-E"}, "chroot": {"-u", "-g", "-G"}, "sandbox-exec": {"-p", "-f", "-D", "-n"},
                                "taskpolicy": {"-c", "-d", "-t", "-l"}}.get(n, set()))
        rest = rest[1:] if n in ("flock", "chroot") else rest
        if n == "flock" and rest[:1] in (["-c"], ["--command"]):
            out.append(("shell", rest[1]) if len(rest) > 1 and rest[1] is not None else ("opaque", None))
        elif rest:
            out.append(("words", rest))
    elif n in ("op", "direnv") and any(a in ("run", "exec") for a in args):
        rest = args[[i for i, a in enumerate(args) if a in ("run", "exec")][0] + 1:]
        rest = rest[rest.index("--") + 1:] if "--" in rest else rest[1:] if n == "direnv" else rest
        if rest:
            out.append(("words", rest))
    elif n in ("parallel", "zargs"):
        head = args[:next((i for i, a in enumerate(args) if a in (":::", "::::", ":::+", "--")), len(args))]
        out += [("shell", a) for a in args if a and " " in a]
        rest = skip_opts(head, {"-j", "-P", "-n", "-N", "-I", "-L", "-a", "--jobs"})
        rest = (rest[0].split() + rest[1:]) if rest and rest[0] else rest
        if rest and (rest[0] is None or base(rest[0]) in XARGS_RISKY or CODE_RUNNERS.match(base(rest[0]))):
            out.append(("words", rest + [None]))
    elif n in ("su", "ssh", "busybox", "expect", "tmux", "hyperfine", "emulate", "screen"):
        text = [a for a in (skip_opts(args, {"-p", "-i", "-l", "-o", "-F", "-J", "-L", "-R", "-D", "-b", "-e", "-E", "-I", "-m",
                                             "-O", "-Q", "-S", "-W", "-w", "-B"}) if n == "ssh" else args) if a]
        text = text[1:] if n == "ssh" else text
        out += [("shell", a) for a in text if " " in a] + ([("shell", " ".join(text))] if text else [])
        words = [w for a in text for w in a.split()]  # whatever stands before it: tmux new -d git ...
        out += [("words", words[i:]) for i, w in enumerate(words) if base(w) == "git" or base(w) in TOOL_BINS][:4]
    elif n == "watch":
        rest = skip_opts(args, {"-n", "--interval", "-d"})
        if rest:
            out.append(("shell", " ".join(rest)) if None not in rest else ("opaque", None))
    elif n == "git":
        for i, a in enumerate(args):
            if a in ("foreach", "-x", "--exec", "run") and i + 1 < len(args):
                tail = args[i + 1:]
                out.append(("shell", " ".join(tail)) if None not in tail else ("opaque", None))
                break
    # $( ) inside words, also inside double quotes, which the reader keeps whole
    for w in raw_words if substitutions else []:
        if w and "$(" in w:
            for inner in subst_bodies(w):
                out.append(("shell", inner))
    return out


OTHER_REPO = re.compile(r"GIT_(?:DIR|WORK_TREE|INDEX_FILE|COMMON_DIR|OBJECT_DIRECTORY|NAMESPACE)=")
MAYBE = {"seen": False, "follow": True}  # a folder change inside if, elif, while or until, which may not happen


def readings(cmd, cwd):
    """The events of a command. One that changes folder inside if, elif, while or until is read both ways, and whatever
    either reading holds counts (security-reviewer, 24 Nov 2026)."""
    MAYBE.update(seen=False, follow=True)
    events = fg.both_readings(cmd, lambda: [("again", None, cwd, None)] + list(walk(cmd, cwd)))
    if MAYBE["seen"]:
        MAYBE["follow"] = False
        try:
            events += fg.both_readings(cmd, lambda: [("again", None, cwd, None)] + list(walk(cmd, cwd)))
        finally:
            MAYBE["follow"] = True
    return events


def walk(cmd, cwd, depth=0):
    """Yield ('cmd', exp, cwd, writes) for each simple command, and ('unreadable', None, cwd, None) for a part that
    cannot be read. Follows cd, variables set earlier, and the nested scripts above."""
    if depth > 5:
        yield ("unreadable", None, cwd, None)
        return
    env = {"TMPDIR": os.environ.get("TMPDIR") or "/private/tmp"}
    subshells, stack = [], []  # folders to go back to: at the end of ( ), and at popd
    for kind, body in heredoc_code(cmd):
        if kind == "shell":
            yield from walk(body, cwd, depth + 1)
        else:
            yield ("code", body, cwd, None)
    for toks in lines_of(cmd):
        if toks is None:
            yield ("unreadable", None, cwd, None)
            continue
        for seg, seps in segments_fed(mktemp_joined(toks)):
            for c in "".join(s for s in seps if s):  # a folder or variable set inside ( ) ends with it
                if c == "(":
                    subshells.append((cwd, dict(env), list(stack)))
                elif c == ")" and subshells:
                    cwd, env, stack = subshells.pop()
            if seg is None:
                yield ("unreadable", None, cwd, None)
                continue
            writes, words, k = [], [], 0
            stdin = "pipe" if any(s in ("|", "|&") for s in seps) else None
            herestring = None
            while k < len(seg):
                t = seg[k]
                if t in fg.REDIRECTS_TO_FILE and k + 1 < len(seg):
                    target = seg[k + 1]
                    for inner in subst_bodies(target):
                        yield from walk(inner, cwd, depth + 1)
                    if not target.startswith("&"):
                        p = fg.absolute(expand_soft(target, env, cwd), cwd)
                        if p is None or not p.startswith("/dev/"):
                            writes.append(p)
                    k += 2
                    continue
                if t in fg.REDIRECTS_TO_STREAM or t in fg.REDIRECTS_IN:
                    for inner in subst_bodies(seg[k + 1]) if k + 1 < len(seg) else []:
                        yield from walk(inner, cwd, depth + 1)
                    if t == "<<<":
                        stdin, herestring = "herestring", seg[k + 1] if k + 1 < len(seg) else None
                    elif t in ("<", "<>", "<&"):
                        stdin = "file"
                    elif t in ("<<", "<<-"):
                        stdin = "heredoc"  # its body is read by heredoc_code above
                    k += 2
                    continue
                if re.fullmatch(r"\d+", t) and k + 1 < len(seg) and (
                        seg[k + 1] in fg.REDIRECTS_TO_FILE or seg[k + 1] in fg.REDIRECTS_TO_STREAM
                        or seg[k + 1] in fg.REDIRECTS_IN):
                    k += 1
                    continue
                words.append(t)
                k += 1
            # 24 Nov 2026: "if git push" and OUT="$(git push)" got no answer. Every $( ) of the command is read once, here,
            # before a word is read past or a cd ends the turn; a setting before a command lasts for that command only.
            for w in words:
                for inner in subst_bodies(w):
                    yield from walk(inner, cwd, depth + 1)
            words, settings, read = fg.past_shell_words(words)
            if any(OTHER_REPO.match(s) for s in settings):
                yield ("setting", None, cwd, None)
            for s in settings:
                name, _, val = s.partition("=")
                v = MKTEMP_PATH if re.fullmatch(r"\$\(\s*mktemp\b[^)]*\)", val) else expand_soft(val, env, cwd)
                if v is None or val.endswith("$") or name.endswith("+") or (words and base(words[0]) in fg.LASTING):
                    env.pop(name.rstrip("+"), None)  # what it holds now can't be read
                elif not words or "export" in read:
                    if read & fg.CONDITIONAL and v != MKTEMP_PATH or "elif" in read:
                        env.pop(name, None)  # it may not have happened
                    else:
                        env[name] = v
            if not words:
                if writes:
                    yield ("cmd", [":"], cwd, writes)
                continue
            if len(words) >= 3 and words[0] == "for" and words[2] == "in":
                vals = [expand_soft(w, env, cwd) for w in words[3:]]
                dirs = {os.path.dirname(v) for v in vals if v is not None}
                if vals and None not in vals and len(dirs) == 1 and not any(".." in v for v in vals):
                    env[words[1]] = vals[0]
                else:
                    env.pop(words[1], None)
                continue
            before = next((k for k, w in enumerate(words) if base(w) == "git"), 0)
            if any(OTHER_REPO.match(w or "") for w in words[:before]):  # env GIT_DIR=x git commit
                yield ("setting", None, cwd, None)
            if "repeat" in read and len(words) > 1:
                sub = unwrap([expand_soft(w, env, cwd) for w in words[1:]])
                if sub:
                    yield ("cmd", sub, cwd, [])
            if re.fullmatch(r"\{[^{}]*,[^{}]*\}.*", words[0]):
                yield ("cmd", [None], cwd, writes)
                continue
            exp = unwrap([expand_soft(w, env, cwd) for w in words])
            if not exp:
                continue
            if exp[0] is None:
                yield ("cmd", exp, cwd, writes)  # a command name we cannot see
                continue
            turn = changes_folder([expand_soft(w, env, cwd) for w in words]) if exp[0] in CDS else "no"
            if turn == "maybe" or turn == "yes" and read & fg.CONDITIONAL:
                MAYBE["seen"] = True
                if not MAYBE["follow"]:
                    continue
            if turn != "no":
                yield ("folder", None, cwd, None)  # where it was, in case the change fails or does not last
            if turn != "no" and exp[0] == "popd":  # with nothing saved it fails and stays; popd +2 and the like can't be read
                cwd = (stack.pop() if stack else cwd) if len(exp) == 1 else None
                continue
            if turn != "no":
                if exp[0] == "pushd":
                    stack.append(cwd)
                dest = exp[1] if len(exp) > 1 else HOME if exp[0] in ("cd", "chdir") else None
                cwd = fg.absolute(dest, cwd) if dest and dest[:1] not in "-+" else None
                yield ("folder", None, cwd, None)
                continue
            if base(exp[0]) == "git" and "commit" in exp and words[-1].endswith("$"):
                yield ("cmd", ["a-command-inside-the-commit"], cwd, [])  # its own unquoted $( ), split off and read after it
            yield ("cmd", exp, cwd, writes)
            fed = [k for k, a in enumerate(exp) if k and a and a.startswith(FED)]
            if fed and (base(exp[0]) in SHELLS or base(exp[0]) in ("source", ".") or (
                    CODE_RUNNERS.match(base(exp[0])) and all(a is None or a.startswith("-") for a in exp[1:fed[0]]))):
                yield ("opaque", STDIN_OPAQUE, cwd, None)  # it runs what the inner command prints
            prog = stdin_program(exp) if stdin else None
            if prog and stdin == "herestring":
                if herestring is None:
                    yield ("opaque", None, cwd, None)
                elif prog == "shell":
                    yield from walk(herestring, cwd, depth + 1)
                else:
                    yield ("code", herestring, cwd, None)
            elif prog and stdin in ("pipe", "file"):
                yield ("opaque", STDIN_OPAQUE, cwd, None)
            for kind, body in nested(exp, words, False):
                if kind == "shell":
                    yield from walk(body, cwd, depth + 1)
                elif kind == "words":
                    sub = unwrap(list(body))
                    if sub:
                        yield ("cmd", sub, cwd, [])
                        for k2, b2 in nested(sub, [w for w in sub if w]):
                            if k2 == "shell":
                                yield from walk(b2, cwd, depth + 1)
                            else:
                                yield (k2, b2, cwd, None)
                else:
                    yield (kind, body, cwd, None)


# ---------- judging ----------

def git_parts(args, cwd):
    """(repo folder, subcommand or None, the words after it, note)."""
    i, folder, note = 0, cwd, None
    while i < len(args):
        a = args[i]
        if a is None:
            return folder, None, [], "unreadable"
        if not a.startswith("-"):
            break
        if a in GIT_VALUE_GLOBALS:
            val = args[i + 1] if i + 1 < len(args) else None
            if a == "-C":
                folder = fg.absolute(val, folder) if val else None
            if a in ("-c", "--config-env") and (val is None or risky_git_setting(val)):
                note = "a git setting given inline that can run a program or change where or what it pushes"
            if a == "--exec-path" and val is not None and not val.startswith("-"):
                note = "git told to run its commands from another folder"
            i += 2
            continue
        if a.startswith(("-c", "--config-env=")) and a not in ("-c", "--config-env"):
            val = a[2:] if a.startswith("-c") else a.split("=", 1)[1]
            if risky_git_setting(val):
                note = "a git setting given inline that can run a program or change where or what it pushes"
            i += 1
            continue
        if a.startswith("--exec-path="):
            note = "git told to run its commands from another folder"
            i += 1
            continue
        if a.startswith("--git-dir=") or a.startswith("--work-tree="):
            i += 1
            continue
        i += 1
    if i >= len(args):
        return folder, "", [], note
    return folder, args[i], args[i + 1:], note


def risky_git_setting(kv):
    """key=value given to git -c: True when it can run a program or redirect a push. An editor or pager set to true,
    ':' or cat, the usual way to skip an editor, is not."""
    key, _, val = kv.partition("=")
    if key.lower() in ("core.editor", "sequence.editor", "core.pager") and val.strip("'\"") in ("true", ":", "cat", ""):
        return False
    return bool(RISKY_GIT_KEY.search(key))


GIT_ENV_RISKY = re.compile(r"\bGIT_(SSH|SSH_COMMAND|EXEC_PATH|ASKPASS|PROXY_COMMAND|EXTERNAL_DIFF|CONFIG_\w+|"
                           r"TEMPLATE_DIR)=|\bGIT_(EDITOR|SEQUENCE_EDITOR|PAGER)=(?!['\"]?(true|:|cat)\b)")
GIT_CONFIG_READS = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "-l", "--list", "--show-origin",
                    "--show-scope", "--name-only", "--unset", "--unset-all", "--remove-section", "--rename-section",
                    "get", "list", "unset", "remove-section", "rename-section", "-e", "--edit", "edit"}


def push_reason(exp, cwd):
    """Why this simple command must wait for Owner, or None."""
    n = base(exp[0])
    args = exp[1:]
    if n in ALWAYS_ASK:
        return ALWAYS_ASK[n]
    if n == "git":
        folder, sub, rest, note = git_parts(args, cwd)
        if sub is None:
            return "a git command whose action can't be read"
        if sub in GIT_PUSHERS or (sub in ("lfs", "subtree") and "push" in rest):
            return "a git push"
        if any(a and (a.startswith(GIT_PROGRAM_OPTS) or (a == "-u" and sub in ("clone", "fetch", "ls-remote", "pull"))
                      or (a.startswith("--exec") and sub in ("archive", "fetch", "ls-remote", "clone", "pull")))
               for a in rest):
            return "a git option that runs another program"
        if sub == "config" and not any(a in GIT_CONFIG_READS for a in rest if a):
            pos = positional(rest, {"-f", "--file", "--blob", "--type", "--default", "--comment", "--value",
                                    "--fixed-value"})
            if pos and pos[0] == "set":
                pos = pos[1:]
            if pos and (pos[0] is None or (len(pos) > 1 and risky_git_setting(f"{pos[0]}={pos[1] or ''}"))):
                return "a git setting saved that can run a program or change where it pushes"
        if note and sub != "":
            return note
        if sub and sub not in KNOWN_GIT and not sub.startswith("-"):
            return f"git '{sub}', which is not a built-in git command (an alias can push)"
        return None
    if re.fullmatch(r"wrangler2?", n):
        words = [a for a in args if a]
        if any(a in ("--help", "-h", "--version", "-v") for a in words) or "--dry-run" in words:
            return None
        if any(a in WRANGLER_RISKY for a in words):
            return "a Cloudflare deploy, remote change or secret"
        if any(a in ("secret", "secrets", "versions", "triggers", "queues") for a in words) and not any(
                a in ("list", "view", "get", "info", "status") for a in words):
            return "a Cloudflare deploy, remote change or secret"
        return None
    if n.startswith("opennextjs-cloudflare"):
        if any(a in ("deploy", "upload", "populateCache") for a in args if a):
            return "a Cloudflare deploy"
        return None
    if n in ("npm", "pnpm", "yarn", "bun"):
        rest = skip_opts(args, {"--prefix", "-C", "--cwd", "-w", "--workspace", "--filter", "-F"})
        if not rest:
            return None
        sub = rest[0]
        if sub is None:
            return f"a {n} command whose action can't be read"
        if base(sub) in TOOL_BINS:  # pnpm wrangler deploy, yarn vercel --prod: the tool runs directly
            return push_reason(rest, cwd)
        if sub == "publish":
            return "a package publish"
        script = rest[1] if sub in ("run", "run-script") and len(rest) > 1 else (sub if n != "npm" else None)
        if script and DEPLOY_NAME.search(script):
            return f"the '{script}' script, which by its name deploys or uploads"
        return None
    if n in DEPLOY_TOOLS:
        if any(a in DEPLOY_WORDS for a in args if a):
            return f"a {n} deploy or change"
        return None
    if n == "security" and (positional(args)[:1] or [""])[0] in ("find-generic-password", "find-internet-password") \
            and any(a in ("-w", "-g") for a in args):
        return "a stored password read from the Keychain"
    if n == "xcodebuild" and "-exportArchive" in args:
        return "an App Store export, which can upload"
    if n in MAKERS:
        targets = positional(args, {"-f", "-C", "-j", "-l", "-o", "-W", "-I", "--file", "--directory", "--justfile",
                                    "-d", "--working-directory"})
        for t in targets:
            if t is None:
                return f"a {n} target that can't be read"
            if "=" not in t and DEPLOY_NAME.search(t):
                return f"the '{t}' target, which by its name deploys or uploads"
        return None
    if n == "claude":
        if all(a in ("--version", "-v", "--help", "-h", "doctor") for a in args) and args:
            return None
        return "a nested Claude Code run (it can load other settings and switch the guards off)"
    host = web_write_host(n, args)
    if host:
        return f"data sent to {host} (an upload, or a write to a live site)"
    if n in ("scp", "rsync", "sftp"):
        pos = positional(args, {"-e", "--rsh", "-i", "-P", "-p", "-o", "-F", "-J", "-c", "-l", "-S", "--port",
                                "--exclude", "--include", "--filter", "-f", "--files-from", "--exclude-from",
                                "--include-from", "--password-file", "--log-file", "-T", "--temp-dir",
                                "--partial-dir", "--backup-dir", "--compare-dest", "--copy-dest", "--link-dest",
                                "--chmod", "--chown", "--usermap", "--groupmap", "--timeout", "--bwlimit"})
        dest = pos[-1] if pos else None
        if n == "sftp" or dest is None or re.match(r"^(rsync://|[\w.@%+-]+:)", dest):
            return "a copy to another machine"
        return None
    if n in ("nc", "ncat", "netcat", "socat", "telnet"):
        hosts = [a for a in positional(args) if a is None or not re.fullmatch(r"\d+", a)]
        if not hosts or any(h is None or h.lower() not in LOCAL_HOSTS for h in hosts[:1]):
            return "a raw network connection to another machine"
        return None
    return None


def web_write_host(n, args):
    """For curl, wget and the like: the host a write or upload goes to, when it isn't this Mac; else None."""
    if n not in ("curl", "wget", "http", "https", "xh", "httpie"):
        return None
    write = False
    has_x, m = opt_value(args, {"-X", "--request", "--method"})
    if has_x and (m or "").upper() not in ("GET", "HEAD", "OPTIONS"):
        write = True
    data_flags = ("-d", "-F", "-T", "--json", "--form", "--form-string", "--upload-file", "--post-data",
                  "--post-file", "--body-data", "--body-file", "--data-urlencode", "--url-query")
    as_get = any(a and (a == "--get" or re.fullmatch(r"-[a-zA-Z]*G[a-zA-Z]*", a)) for a in args)
    for i, a in enumerate(args):
        if a is None:
            continue
        if a in data_flags or a.startswith(("--data", "--form", "--post-", "--body-", "--json", "--upload-file=",
                                            "--url-query")):
            val = a.split("=", 1)[1] if "=" in a and a.startswith("--") else (args[i + 1] if i + 1 < len(args)
                                                                              else None)
            if not as_get or val is None or "@" in (val or ""):  # a file's content goes out even in a read
                write = True
    if n in ("http", "https", "xh", "httpie"):
        pos = positional(args)
        if pos and (pos[0] or "").upper() in ("POST", "PUT", "PATCH", "DELETE"):
            write = True
        if any(a is not None and re.fullmatch(r"[\w.-]+(:=|=|@)\S*", a) and not a.startswith("http") for a in pos[1:]):
            write = True
    if not write:
        return None
    urls = [a for a in args if a and re.match(r"^[a-z]+://", a)]
    if None in args or not urls:
        return "an address that can't be read"
    for u in urls:
        host = re.match(r"^[a-z]+://(?:[^@/]*@)?(\[[^\]]+\]|[^/:?#]+)", u).group(1).lower()
        if host not in LOCAL_HOSTS:
            return host
    return None


NET_TOOLS = {"curl", "wget", "http", "https", "xh", "httpie", "nc", "ncat", "openssl", "aria2c"}


def paid_host_in(text, events):
    """A paid host named as a web address, or named at all when the command can reach the network."""
    low = text.lower()
    networked = any((k == "code" and e and (REACHES_NET.search(e) or RUNS_PROCESS.search(e))) or
                    (k == "cmd" and e and e[0] and base(e[0]) in NET_TOOLS)
                    for k, e, _, _ in events)
    for h in PAID_HOSTS:
        # a regional or numbered prefix counts too: eu.api.openai.com, us-central1-aiplatform.googleapis.com
        if re.search(r"://(?:[^/\s@]*@)?(?:[\w.-]*[.-])?" + re.escape(h) + r"(?![\w-])", low):
            return h
        if networked and re.search(r"(?:^|[^\w.-])(?:[\w.-]*[.-])?" + re.escape(h) + r"(?![\w-])", low):
            return h
    return None


def under(path, folder):
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def is_studio_path(p):
    for q in {os.path.normpath(p), os.path.realpath(p)}:
        if q in STUDIO_EXACT or any(under(q, d) for d in STUDIO_DIRS):
            return True
    return False


def write_targets(exp, cwd, writes):
    """Paths a simple command writes or removes, as far as can be seen."""
    out = list(writes or [])
    n = base(exp[0])
    args = exp[1:]
    try:
        out += [p for p, _ in fg.command_targets(n, args, cwd)]
    except Exception:
        pass
    if n in ("cp", "mv", "ln", "install", "rsync"):
        pos = [a for a in args if a and not a.startswith("-")]
        if pos:
            p = fg.absolute(pos[-1], cwd)
            if p:
                out.append(p)
    if n in ("rm", "unlink", "rmdir", "truncate", "chmod", "chown", "chflags", "xattr", "trash", "srm", "touch",
             "tee", "patch"):
        out += [fg.absolute(a, cwd) for a in args if a and not a.startswith("-")]
    if n in ("sed", "gsed", "perl") and any(a and (a.startswith("-i") or a == "--in-place" or
                                                   (n == "perl" and re.fullmatch(r"-\w*i\w*", a))) for a in args):
        out += [fg.absolute(a, cwd) for a in args if a and not a.startswith("-")]
    if n == "dd":
        out += [fg.absolute(a[3:], cwd) for a in args if a and a.startswith("of=")]
    if n == "git":
        folder, sub, rest, _ = git_parts(args, cwd)
        if sub in ("checkout", "restore", "reset", "stash", "apply", "am", "pull", "merge", "rebase", "cherry-pick",
                   "revert", "clean", "switch", "mv", "rm") and folder:
            # in the studio repo these can change agents, tools and notes at once
            in_studio = under(os.path.realpath(folder), STUDIO_REPO)
            out.append(os.path.join(STUDIO_REPO, "agents") if in_studio else os.path.join(folder, "."))
    return out


def entropy(s):
    counts = {}
    for c in s:
        counts[c] = counts.get(c, 0) + 1
    return -sum(v / len(s) * math.log2(v / len(s)) for v in counts.values())


def scan_diff(diff_text, skip_random=None):
    """[(file, line number, kind)] for added lines that look like secrets. Follows each hunk's line count, so an
    added line that looks like a file header is still read."""
    found, path, line_no, left = [], None, 0, 0
    for line in diff_text.split("\n"):
        if left > 0:
            if line.startswith("+") or line.startswith(" "):
                if line.startswith("+"):
                    text = line[1:]
                    for kind, rx in KEY_SHAPES:
                        if rx.search(text):
                            found.append((path, line_no, kind))
                            break
                    else:
                        if path and not NO_RANDOM_CHECK.search(path) and not (skip_random and skip_random.search(
                                path)) and "base64," not in text:
                            for tok in LONG_RANDOM.findall(text):
                                if (re.search(r"[a-z]", tok) and re.search(r"[A-Z]", tok) and re.search(r"\d", tok)
                                        and not SEQUENCE.search(tok) and entropy(tok) >= ENTROPY_MIN):
                                    found.append((path, line_no, "a long random string, which may be a key"))
                                    break
                line_no += 1
                left -= 1
            continue
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        m = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
        if m:
            line_no, left = int(m.group(1)), int(m.group(2)) if m.group(2) is not None else 1
    return found


STAGERS = {"add", "rm", "mv", "stage", "update-index", "apply"}
SCAN_BUDGET = 15.0   # seconds for the whole commit scan, inside the hook's 20 (unsourced)
UNTRACKED_MAX = 2000  # files read when a command stages and commits at once (unsourced)


def git_out(folder, *args, timeout=4):
    r = subprocess.run(["/usr/bin/git", "--no-replace-objects", "-c", "core.quotePath=false", "-C", folder, *args],
                       capture_output=True, timeout=timeout)
    if r.returncode != 0:
        return None
    if len(r.stdout) > DIFF_MAX:
        raise OverflowError
    return r.stdout.decode("utf-8", "replace")


def as_added(folder, paths):
    """Files about to be staged, written as an all-new diff so scan_diff reads them; binary files are skipped."""
    out, total = [], 0
    for rel in paths:
        p = rel if rel.startswith("/") else os.path.join(folder, rel)
        name = os.path.relpath(p, folder)
        try:
            if not os.path.isfile(p):
                continue
            with open(p, "rb") as f:
                data = f.read(1_000_000)
                if b"\0" in data:
                    continue
                data += f.read(DIFF_MAX)
        except OSError:
            continue
        total += len(data)
        if total > DIFF_MAX:
            raise OverflowError
        body = data.decode("utf-8", "replace").split("\n")
        out.append(f"+++ b/{name}\n@@ -0,0 +1,{len(body)} @@\n" + "\n".join("+" + l for l in body))
    return "\n".join(out)


COMMIT_LONG_VALUES = ("--message", "--file", "--reuse-message", "--reedit-message", "--fixup", "--squash", "--author",
                      "--date", "--template", "--cleanup", "--trailer")


def commit_takes(rest):
    """(takes every changed file, the paths named, whether something can't be read) of a git commit's words. A message is
    never a path, however it is written: -m "$(cat <<'EOF' ...)", -qm x, --message=x."""
    whole, named, unread, i, only_paths = False, [], False, 0, False
    while i < len(rest):
        a = rest[i]
        i += 1
        if a is None:
            unread = True
        elif only_paths or not a.startswith("-") or a == "-":
            named.append(a)
        elif a == "--":
            only_paths = True
        elif a.startswith("--"):
            name = a.split("=", 1)[0]
            if len(name) > 4 and "--pathspec-from-file".startswith(name) or name in ("--al", "--all", "--patch", "--interactive"):
                whole = True
            elif "=" not in a and len(name) > 2 and any(o.startswith(name) for o in COMMIT_LONG_VALUES):
                i += 1
        else:
            for k, c in enumerate(a[1:], 1):
                if c in "mFcCt":
                    if k == len(a) - 1:
                        i += 1  # its value is the next word
                    break
                if c in "Su":
                    break
                whole = whole or c in "ap"
    return whole, named, unread


def commit_takes_worktree(rest):
    """A git commit that may take changed files as they are on disk, not only what is staged. Wider than commit_takes: the
    secret scan then reads the disk too."""
    whole = any(a in ("-a", "--all", "-i", "--include", "-o", "--only") or
                (a and re.fullmatch(r"-[a-zA-Z]*a[a-zA-Z]*", a) and not a.startswith("--")) for a in rest)
    w, named, unread = commit_takes(rest)
    return (whole or "--" in rest or bool([a for a in fg.positionals(rest, COMMIT_VALUE_OPTS) if a is not None])
            or w or bool(named) or unread)


IGNORE_NAME = re.compile(r"\.gitignore|info/exclude|excludes_?file", re.I)


def changes_ignores(exp, writes):
    """True when one part of a command may change what git ignores: it writes or names an ignore file, and only reads of it
    and staging it are left out."""
    if any(p and IGNORE_NAME.search(p) for p in writes or []):
        return True
    if not any(a and IGNORE_NAME.search(a) for a in exp[1:]):
        return False
    n = base(exp[0])
    if n == "git":
        return git_parts(exp[1:], None)[1] not in ("add", "stage", "commit", "status", "diff", "log", "show", "check-ignore", "ls-files", "grep",
                                                   "blame", "cat-file")
    if n == "find":
        return any(a is None or re.match(r"-(exec|ok|delete|fprint|fls)", a) for a in exp[1:])
    return n not in READERS and not (n == "sort" and all(a and not re.match(r"-[a-zA-Z]*o|--o", a) for a in exp[1:]))


def only_ignores_more(cmd):
    """True when a command only adds plain lines to what git ignores: each time it names an ignore file it is after >>, read, or
    staged, and nothing in it could write a line that starts with !."""
    rest = re.sub(r">>\s*[\"']?[^\s;&|\"']*(gitignore|info/exclude)", " ", cmd)
    rest = re.sub(r"\b(git\s+add|cat|grep|head|tail|wc)\b[^;&|\n>]*", " ", rest)
    return "!" not in cmd and "\\" not in cmd and not IGNORE_NAME.search(rest)


COMMIT_FOLDERS_MAX = 12  # unsourced: folders scanned for one commit, before it is put to Owner


def commit_verdict(exp, cwd, staged_here=False, forced=()):
    """('deny', reason) | ('ask', reason) | None for a git commit. staged_here: an earlier part of the same command
    stages files (git add ...), which the index does not hold yet when the guard runs; forced: paths given to
    git add -f."""
    folder, sub, rest, _ = git_parts(exp[1:], cwd)
    if sub != "commit":
        return None
    if not folder:
        return ("ask", "a commit in a folder that can't be read, so the secret scan can't run")
    t0 = time.time()
    try:
        top = (git_out(folder, "rev-parse", "--show-toplevel") or "").rstrip("\n")
        names = git_out(folder, "diff", "--cached", "--name-only", "--no-relative", "-z", "--no-ext-diff")
        if names is None:
            return None  # not a repository: git itself will refuse
        listed = lambda *a: [u for u in (git_out(top, "ls-files", "-z", *a) or "").split("\0") if u]
        diffs = [git_out(folder, "diff", "--cached", "--no-color", "--no-ext-diff", "-U0")]
        if not top and not any(scan_diff(d) for d in diffs if d) and not any(
                SECRET_FILE.search(f) and not SECRET_FILE_OK.search(f) for f in names.split("\0")):
            return ("ask", "a commit in a repository whose top folder can't be found, so the secret scan can't run")
        if top and (commit_takes_worktree(rest) or staged_here):
            names += git_out(folder, "diff", "--name-only", "--no-relative", "-z", "--no-ext-diff") or ""
            diffs.append(git_out(folder, "diff", "--no-color", "--no-ext-diff", "-U0"))
            # files git is told not to look at (assume-unchanged, skip-worktree) are in no diff; a named path takes them
            unseen = [u[2:] for u in listed("-v") if u[0].islower() or u[0] == "S"]
            diffs.append(as_added(top, unseen))
        if top and staged_here:
            untracked = listed("--others", "--exclude-standard")
            extra = untracked + [f for f in forced if f and not os.path.isdir(f)]
            for f in forced:  # a folder forced in brings what git ignores there; None: any
                if f is None or os.path.isdir(f):
                    extra += listed("--others", *(("--", f) if f else ()))
            extra = list(dict.fromkeys(extra))
            if len(extra) > UNTRACKED_MAX:
                return ("ask", "This command stages and commits more new files than the secret scan reads; Owner checks it.")
            names += "\0" + "\0".join(extra)
            diffs.append(as_added(top, extra))
        if time.time() - t0 > SCAN_BUDGET:
            return ("ask", "The secret scan of this commit took too long; Owner checks it.")
    except OverflowError:
        return ("ask", "The commit is too large for the secret scan to read; Owner checks it.")
    except subprocess.TimeoutExpired:
        return ("ask", "The secret scan of this commit took too long; Owner checks it.")
    bad_files = sorted({f for f in names.split("\0") if f and SECRET_FILE.search(f) and not SECRET_FILE_OK.search(f)})
    if bad_files:
        return ("deny", f"Commit refused: it would add a secret file ({', '.join(bad_files)}). Unstage it and make "
                        "sure .gitignore covers it. Secrets stay in ignored files or the Keychain.")
    hits = []
    for d in diffs:
        if d:
            hits += scan_diff(d)
    if hits:
        where = "; ".join(f"{p} line {n}: {k}" for p, n, k in hits[:5])
        return ("deny", f"Commit refused: {where}. The value is not shown. Move a real secret to an ignored file or "
                        "the Keychain and rotate it if it was ever committed. If it is not a secret, tell Owner the "
                        "file and line; he decides.")
    return None


# ---------- what Owner decided ----------

DECIDED_SPEC = ":(top,icase,glob)**/features/decided.md"
DECIDED_NAME = re.compile(r"(?:(?<![A-Za-z0-9_-])|(?<=\\[nrt])|(?<=\\x[0-9a-f]{2})|(?<=x[0-9a-f]{2})|(?<=%2f))decided\.md", re.I)
# Characters that control a screen or show as nothing. The check refuses a list holding one (submission_check.py).
DECIDED_HIDDEN = re.compile("[\x00-\x1f\x7f-\x9f\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180e\u200b-\u200f\u2028-\u202e"
                            "\u2060-\u206f\u2800\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffc\U0001d173-\U0001d17a"
                            "\U000e0000-\U000e0fff]")
DECIDED_HEADERS = {("item", "language", "exact value", "owner's words", "date"), ("item", "decision", "owner's words", "date")}
DECIDED_HEADINGS = {"what owner decided", "app store (the submission check reads this table)", "app store", "other decisions"}
DECIDED_HEADING = re.compile(r" {0,3}#{1,6} (.*)$")  # as the check reads one
DECIDED_CHARS, DECIDED_TEXT = 300, 6000  # unsourced: characters shown of one cell, and of all of them
DECIDED_QUOTES = re.compile('["\u201c\u201d\u201e\u201f\u2033\u2036\u301d\u301e\uff02\u00ab\u00bb]')
DECIDED_MASK = "[not shown: looks like a secret]"
DECIDED_BUDGET = 17.0  # unsourced: seconds since the guard began after which the list is not compared but asked about
STARTED = time.time()
# Programs that change no file (a redirect is judged by itself); and the shell's own words.
READERS = set("""cat head tail grep egrep fgrep rg less more wc ls stat diff cmp shasum md5 file test [ [[ echo printf cd pushd popd
pwd sleep true false : date which whoami basename dirname cut tr jq column nl rev comm paste fold expr seq uname mkdir
command-v type then else fi for do done case esac in { } ! ( ) set export unset local return wait
shift break continue read readonly declare typeset let env printenv id sw_vers hostname du df ps""".split())


def decided_lines(text):
    """Every line of the list that says something: (kind, section, what): a 'row' with its cells, a 'head' or a 'line' with its
    text. Blank lines, a table's header (the two standard ones) and its |---| line are left out."""
    out, section = [], ""
    for line in text.split("\n"):
        m = DECIDED_HEADING.match(line)
        if m:
            section = m.group(1).strip().lower()
            section = "app store" if section.startswith("app store") else section
            out.append(("head", "", m.group(1).strip()))
            continue
        s = line.strip()
        if not s:
            continue
        if not s.startswith("|"):
            out.append(("line", section, s))
            continue
        cells = [c.strip().replace("\0", "|") for c in s[1:].replace("\\|", "\0").split("|")]
        cells = cells[:-1] if cells and not cells[-1] else cells
        if not any(cells) or all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c) or tuple(
                c.lower().replace("’", "'") for c in cells) in DECIDED_HEADERS:
            continue
        out.append(("row", section, tuple(cells)))
    return out


def decided_row(x):
    """(item, language, value, his words, the rest) of a row. Only the App Store table's five cells hold a language."""
    c = x[2]
    five = x[1] == "app store" and len(c) == 5
    v = c[2 if five else 1:]
    return c[0], c[1] if five else "", v[0] if v else "", v[1] if len(v) > 1 else "", v[2:]


def decided_key(x):
    item, language = decided_row(x)[:2]
    return item.strip("` ").lower(), language.lower()


def decided_same(a, b):
    """Two rows about the same thing: the same item, in languages of which one covers the other (all, or en for en-US)."""
    (ia, la), (ib, lb) = decided_key(a), decided_key(b)
    return ia == ib and (la == lb or (bool(la and lb) and ("all" in (la, lb) or la.startswith(lb + "-")
                                                           or lb.startswith(la + "-"))))


def looks_random(s):
    return bool(re.search(r"[a-z]", s) and re.search(r"[A-Z]", s) and re.search(r"\d", s)) and entropy(s) >= ENTROPY_MIN


def looks_secret(s):
    return any(rx.search(s) for _, rx in KEY_SHAPES) or any(looks_random(k) for k in LONG_RANDOM.findall(s))


def decided_masked(s):
    """s with each word that holds something shaped like a secret taken out; all of it when one is left."""
    if not looks_secret(s):
        return s
    hits = [m.span() for _, rx in KEY_SHAPES for m in rx.finditer(s)] + [
        m.span() for m in LONG_RANDOM.finditer(s) if looks_random(m.group(0))]
    s = "".join(DECIDED_MASK if any(a < m.end() and b > m.start() for a, b in hits) else m.group(0)
                for m in re.finditer(r"\s+|\S+", s)) if hits else s
    s = re.sub(r"(?:" + re.escape(DECIDED_MASK) + r"\s*)+", DECIDED_MASK + " ", s).strip()
    return DECIDED_MASK if looks_secret(s) else s


def decided_show(s, at=0):
    """A value made safe to show: nothing shaped like a secret, no hidden character, every kind of quote marked, and cut from
    `at`, saying how much is cut."""
    s = DECIDED_HIDDEN.sub("·", decided_masked(s)).replace("\\", "\\\\")
    s = DECIDED_QUOTES.sub(lambda m: "\\" + m.group(0), s)
    start = max(0, at - 40) if len(s) > DECIDED_CHARS else 0
    cut = len(s) - len(s[start:start + DECIDED_CHARS])
    return ("…" if start else "") + s[start:start + DECIDED_CHARS] + (f"… (+{cut} characters not shown)" if cut else "")


def decided_quote(s, at=0):
    """A value in quotes, with a word said when it mixes alphabets (a Cyrillic letter in an English name)."""
    mixed = re.search(r"[A-Za-z]", s) and re.search("[\u0370-\u03ff\u0400-\u052f]", s)
    return f'"{decided_show(s, at)}"' + (" (letters of two alphabets)" if mixed else "")


def decided_pair(a, b):
    at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    x, y = decided_quote(a, at), decided_quote(b, at)
    return f"{x} → {y}" + (" (they look the same, but their characters differ)" if x == y or a.split() == b.split() else "")


def decided_differences(old, new):
    """[(rank, the line to show)]: 0 and 1 what changed about something the list already held (a line changed, moved or gone, a
    second line for the same thing, a hidden character, a comment or code box), 2 and 3 what is added; 0 and 2 are the App Store
    table's. old None: the list is new."""
    def title(x):
        item, language = decided_row(x)[:2]
        plain = re.fullmatch(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", language)
        return decided_quote(item) + ("" if language in ("", "—", "-") else f" ({language if plain else decided_quote(language)})")

    def unquoted(s):
        return s[1:-1] if len(s) > 1 and s[0] in '"“' and s[-1] in '"”' and not DECIDED_QUOTES.search(s[1:-1]) else s

    def told(x):
        words, rest = decided_row(x)[3:]
        return f", his words: {decided_quote(unquoted(words))}" + "".join(f", {decided_quote(r)}" for r in rest)

    olds, news = decided_lines(old or ""), decided_lines(new)
    # a section by the name it was written with: in small letters, one shaped like a secret would not be masked
    called = {("app store" if x[2].lower().startswith("app store") else x[2].lower()): x[2] for x in olds + news if x[0] == "head"}
    left, added = list(news), []
    gone = []
    for x in olds:
        if x in left:
            left.remove(x)
        else:
            gone.append(x)
    added = left
    kept_old, spare = [], list(news)
    for x in olds:
        if x in spare:
            spare.remove(x)
            kept_old.append(x)
    kept_new, spare = [], list(kept_old)
    for x in news:
        if x in spare:
            spare.remove(x)
            kept_new.append(x)
    out = [(2, "a new list")] if old is None else []
    if kept_old != kept_new:
        out.append((1, "the order of its lines changed"))
    for x in gone:
        rank = 0 if x[1] == "app store" else 1
        if x[0] != "row":
            out.append((rank, f'{"the heading " if x[0] == "head" else ""}{decided_quote(x[2])} → changed or removed'))
            continue
        same = [a for a in added if a[0] == "row" and decided_key(a) == decided_key(x)]
        to = next((a for a in same if a[1] == x[1]), same[0] if same else None)
        v, words, rest = decided_row(x)[2:]
        if to is None:
            out.append((rank, f"{title(x)}: {decided_quote(v)} → removed"))
            continue
        added.remove(to)
        v2, words2, rest2 = decided_row(to)[2:]
        bits = [f"{title(x)}" + (f" → {title(to)}" if title(x) != title(to) else "") + ": " + (
            decided_pair(v, v2) if v != v2 else decided_quote(v))]
        bits.append("his words: " + decided_pair(words, words2) if words != words2 else told(to)[2:])
        if rest != rest2:
            bits.append(decided_pair(" | ".join(rest), " | ".join(rest2)))
        if to[1] != x[1]:
            bits.append(f"moved to the section {decided_quote(called.get(to[1], ''))}")
        out.append((0 if "app store" in (x[1], to[1]) else 1, ", ".join(bits)))
    for x in added:
        text = " | ".join(x[2]) if x[0] == "row" else x[2]
        before = next((o for o in olds if o[0] == "row" and decided_same(o, x)), None) if x[0] == "row" else None
        store = x[1] == "app store"
        if before:
            out.append((0, f"{title(before)}: {decided_quote(decided_row(before)[2])}, and a second line for {title(x)}: "
                           f"{decided_quote(decided_row(x)[2])}{told(x)}"))
        elif DECIDED_HIDDEN.search(text):
            out.append((0, f"a new line with hidden characters: {decided_quote(text)}"))
        elif re.search(r"<!--|-->|```|~~~", text):
            out.append((1, f"a comment or code box added: {decided_quote(text)}"))
        elif x[0] == "row":
            out.append((2 if store else 3, f"a new line, {title(x)}: {decided_quote(decided_row(x)[2])}{told(x)}"))
        elif x[0] == "line" or x[2].lower() not in DECIDED_HEADINGS:
            under = f" under {decided_quote(called.get(x[1], ''))}" if x[0] == "line" and x[1] and x[1] not in DECIDED_HEADINGS else ""
            out.append((2 if store else 3, f'a new {"heading" if x[0] == "head" else "line"}{under}: {decided_quote(x[2])}'))
    return out


def named_paths(words, folder):
    """The paths in these words, or None when they could be any: one that can't be read, or a pattern."""
    out = []
    for w in words:
        p = fg.absolute(w, folder) if w and not re.search(r"[*?\[]|^:", w) else None
        if p is None:
            return None
        out.append(p)
    return out


def stages(sub, rest, folder):
    """The paths a git command stages, or None when they could be any."""
    if sub in ("rm", "mv"):
        return []  # judged by may_write
    if sub not in ("add", "stage") or any(a is None for a in rest):
        return None
    return named_paths([a for a in positional(rest) if a != "--"], folder) or None


def taken_from_disk(rest, folder, staged):
    """The paths whose copy on disk goes into this commit, None for any, [] for none. staged: the same for what an
    earlier part of the command stages."""
    whole, named, unread = commit_takes(rest)
    named = None if whole or unread else named_paths(named, folder)
    return None if named is None or staged is None else named + staged


def decided_git(folder, *args):
    left = DECIDED_BUDGET - (time.time() - STARTED)
    if left <= 0.1:
        raise subprocess.TimeoutExpired("git", 0)
    return git_out(folder, *args, timeout=min(4, left))


DECIDED_DIFF = ("diff", "--no-renames", "--no-relative", "--no-ext-diff", "--name-only", "-z")


def decided_top(folder):
    return (decided_git(folder, "rev-parse", "--show-toplevel") or "").rstrip("\n")


def decided_listed(folder, added=(), forced=()):
    """(the lists this repository's index or last commit holds, the ones only on disk that this command stages), as paths from
    the top. added: the paths whose new files it stages (None: any); one git ignores counts only where it is forced in."""
    top = decided_top(folder)
    if not top:
        return [], []
    names = lambda *a: [n for n in (decided_git(top, *a, "--", DECIDED_SPEC) or "").split("\0") if n]
    held = names("ls-files", "-z") + names(*DECIDED_DIFF, "--cached")
    disk = []
    if added is None or added:
        disk = names("ls-files", "--others", "--exclude-standard", "-z") + (names("ls-files", "--others", "-z") if forced else [])
        here = "features/DECIDED.md"  # in a repository inside this one, or not listed for another reason
        if os.path.lexists(os.path.join(top, here)) and not os.path.islink(os.path.join(top, "features")) and decided_git(top, "check-ignore", "-q", "--", here) is None:
            disk.append(here)
        low = {n.lower() for n in held}
        disk = [n for n in disk if n.lower() not in low and takes(added, os.path.join(top, n))]
    return sorted(set(held)), sorted({n.lower(): n for n in disk}.values())


COPY_PROGRAMS = {"cp", "mv", "ditto", "ln", "link", "install", "rsync", "tar", "bsdtar", "gtar"}
TO_LAST = COPY_PROGRAMS - {"tar", "bsdtar", "gtar"}


def in_braces(word):
    """The words a shell makes of one with {a,b} in it; at most 200."""
    out, done = [word], []
    while out and len(out) + len(done) < 200:
        w = out.pop()
        m = re.search(r"\{([^{}]*,[^{}]*)\}", w)
        if m:
            out += [w[:m.start()] + part + w[m.end():] for part in m.group(1).split(",")]
        else:
            done.append(w)
    return done + out


def brings_list(exp, cwd):
    """(the word for it, where to, None if not known) when one part of a command copies or moves a list of what Owner decided
    into a features folder, as far as its words and the disk show; else None."""
    n, args, cwd = base(exp[0]), exp[1:], cwd
    if n == "git":
        folder, sub, rest, _ = git_parts(args, cwd)
        if sub != "mv":
            return None
        n, args, cwd = "git mv", rest, folder
        if None in rest:
            return n, "?"  # its words can't be read
    elif n not in COPY_PROGRAMS:
        return None
    paths = []
    for a in args:
        group = []
        for b in in_braces(a) if a and not a.startswith("-") else []:
            p = fg.absolute(b, cwd)
            slash = "/" if b.endswith(("/", "/.")) else ""
            group += [q + slash for q in (glob.glob(p)[:200] if re.search(r"[*?\[]", p) else [p])] if p else []
        if group:
            paths.append(group)
    dest = None
    if n in TO_LAST or n == "git mv":
        if len(paths) < 2:
            return None
        dest = paths.pop()
        dest = dest[0].rstrip("/") if dest else None
    to = os.path.basename(dest or "").lower()
    for p in (q for group in paths for q in group):
        name, has = os.path.basename(p.rstrip("/")).lower(), lambda *s: os.path.lexists(os.path.join(p, *s))
        if name == "decided.md" and (dest is None or to in ("features", "decided.md") or "." not in to):
            if dest is None or to == "features" or "/features/" in (dest.lower() + "/"):
                return n, dest
        if to == "decided.md" and os.path.basename(os.path.dirname(dest)).lower() == "features":
            return n, dest
        if has("DECIDED.md") and (dest is None or name == "features" or to == "features"):
            return n, dest
        if has("features", "DECIDED.md") or glob.glob(os.path.join(glob.escape(p), "*", "features", "DECIDED.md")):
            return n, dest
    return None


def may_hold_list(p):
    """True when a path that is staged could bring a list in: a folder, one that isn't there yet, or a list."""
    return not os.path.isfile(p) or os.path.basename(p).lower() == "decided.md"


def first_list_by(top, wrote, moved, brings, added, named):
    """The word for an earlier part of the command that may write a list this repository doesn't hold yet into the commit."""
    by = next((m for m in moved if m != "git mv" and named), None)
    if by:
        return by
    for word, dest in brings:
        if dest == "?":
            if named:
                return word
            continue
        inside = dest is None or (os.path.realpath(dest) + "/").lower().startswith(os.path.realpath(top).lower() + "/")
        if inside and (word == "git mv" or added is None or any(may_hold_list(p) for p in added)):
            return word
    if added is None or added:
        for word, paths in wrote:
            if paths is None:
                if named and (added is None or any(may_hold_list(p) for p in added)):
                    return word
            elif any(p.lower().endswith("/features/decided.md") and takes(added, p) for p in paths):
                return word
    return None


def commit_message_out(cmd):
    """The command without the messages of its commits that hold no $ and no backtick (those write nothing): so a message may
    name the list."""
    start = r"((?:^|[;&|]|\n)[ \t]*git\b[^;&|\n\"']*\bcommit\b[^;&|\n\"']*?\s"
    body = r"<<-?[ \t]*(['\"])(\w+)\2\n(?:(?![ \t]*\3[ \t]*(?:\n|$))[^\n]*\n)*[ \t]*\3[ \t]*"
    cmd = re.sub(start + r"-[a-zA-Z]*m[ \t]*)\"\$\(cat " + body + r"\n?[ \t]*\)\"", r"\1x", cmd)
    cmd = re.sub(start + r"-F[ \t]*-[ \t]*)" + body + r"(?=\n|$)", r"\1", cmd)
    for _ in range(8):
        new = re.sub(start + r"(?:-[a-zA-Z]*m|--message)[ =]?)('[^']*'|\"[^\"$`\\]*\")", r"\1x", cmd)
        if new == cmd:
            break
        cmd = new
    return cmd


def covers(p, path):
    """True when p is path or a folder above it (the Mac's disk ignores letter case)."""
    a, b = (os.path.join(os.path.realpath(os.path.dirname(x)), os.path.basename(x)).lower().rstrip("/") for x in (p, path))
    return b == a or (b + "/").startswith(a + "/") or os.path.realpath(p).lower() == os.path.realpath(path).lower()


def takes(taken, path):
    return taken is None or any(covers(p, path) for p in taken)


def decided_text(path):
    """(the text a file on disk would be committed with, whether it is a link), or (None, False) when nothing is there."""
    if not os.path.lexists(path):
        return None, False
    if os.path.islink(path):
        return os.readlink(path), True
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        text = f.read(DIFF_MAX)
    if len(text) >= DIFF_MAX:
        raise OverflowError
    return text, False


def decided_changes(folder, taken, added=(), forced=(), index=True):
    """[(rank, line)]: what this commit would change, remove or add in every features/DECIDED.md, changes first. taken: the paths
    whose copy on disk goes in (None: any). added, forced: as in decided_listed. index: what is staged goes in too."""
    found, top = [], decided_top(folder)
    if not top:
        if decided_git(folder, "rev-parse", "--git-dir") is not None:
            raise OSError("a repository whose top folder can't be found")
        return []
    held, new_ones = decided_listed(folder, added, forced)
    since = ("HEAD",) if decided_git(folder, "rev-parse", "--verify", "-q", "HEAD") else ()  # none before the first commit
    differ = lambda *a: {n for n in (decided_git(top, *DECIDED_DIFF, *a, *since, "--", DECIDED_SPEC) or "").split("\0") if n}
    staged_names = differ("--cached") if index else set()
    disk_names = differ() if taken is None or taken else set()
    todo = [(rel, True) for rel in sorted(staged_names)]
    if taken is None or taken:
        todo += [(rel, False) for rel in held if takes(taken, os.path.join(top, rel))]
    todo += [(rel, False) for rel in new_ones]
    for rel, staged in todo:
        old = None  # a new list
        if since and decided_git(top, "rev-parse", "--verify", "-q", "HEAD:" + rel) is not None:
            old = decided_git(top, "cat-file", "blob", "HEAD:" + rel)
            if old is None:
                raise OSError("the committed list can't be read")
        if staged:
            entry = decided_git(top, "ls-files", "-s", "-z", "--", ":(top,literal)" + rel) or ""
            new = decided_git(top, "cat-file", "blob", ":0:" + rel) if entry else None
            link = entry.startswith("120000")
            if entry and new is None:
                raise OSError("the staged list can't be read")
        else:
            new, link = decided_text(os.path.join(top, rel))
            if new is None and taken is None and (decided_git(top, "ls-files", "-v", "--", ":(top,literal)" + rel) or "").startswith("S"):
                continue  # left out of the disk by a sparse checkout, so -a and add -A leave it alone
        if old is None and new is None:
            continue  # neither there before nor now
        lines = decided_differences(old, new or "")
        if link and old != new:
            lines.append((0, "the list becomes a link to another file"))
        changed = staged or rel in disk_names or rel in new_ones
        if changed and not lines and old == new:
            lines.append((1, "git sees a change to the list that can't be shown (its kind or mode, or a filter)"))
        if changed and not staged:
            attrs = (decided_git(top, "check-attr", "-z", "filter", "ident", "working-tree-encoding", "--", rel) or "").split("\0")
            if any(v not in ("unspecified", "unset") for v in attrs[2::3]):
                lines.append((0, "git puts the list through a filter, so what it would hold can't be shown"))
        where = "" if rel.lower() == "features/decided.md" else f"in {decided_quote(rel)}: "
        for rank, text in lines:
            if (rank, where + text) not in found:
                found.append((rank, where + text))
    return sorted(found, key=lambda f: f[0])


def in_repo(folder):
    while folder and folder != "/":
        if os.path.exists(os.path.join(folder, ".git")):
            return True
        folder = os.path.dirname(folder)
    return False


def decided_verdict(exp, cwd, staged, wrote, moved, named=False, added=(), forced=(), brings=()):
    """('ask' or 'deny', the reason) for a commit that changes or adds to what Owner decided, or None. wrote: an earlier part of
    the command may have changed files (the word for it, and the paths if they can be read); moved: one may have changed what
    is staged; brings: one copies a list; named: the command names the list; added, forced: the paths whose new files it stages
    (None: any), and those git ignores. Never raises: what can't be compared is put to Owner."""
    folder, sub, rest, _ = git_parts(exp[1:], cwd)
    if sub != "commit" or not folder or not os.path.isdir(folder):
        return None
    try:
        taken = taken_from_disk(rest, folder, staged)
        whole, paths, unread = commit_takes(rest)
        paths = None if whole or unread else named_paths(paths, folder)
        # git commit <paths> takes those files and nothing else that is staged
        top = decided_top(folder)
        known = lambda p: os.path.lexists(p) or decided_git(folder, "ls-files", "--error-unmatch", "--", p) is not None
        index = not paths or any(a and re.fullmatch(r"--in\w*|-[a-zA-Z]*i[a-zA-Z]*", a) for a in rest) or not all(map(known, paths))
        if wrote or moved or brings:
            held, new_ones = decided_listed(folder, added, forced)
            lists = [os.path.join(top, n) for n in held if takes(taken, os.path.join(top, n))] + [
                os.path.join(top, n) for n in new_ones]
            by = moved[0] if moved and (held or new_ones) else next(
                (w for w, at in wrote for l in lists if at is None or any(covers(p, l) or covers(l, p) for p in at)), None)
            if by:
                return ("deny", f"Commit refused: an earlier part of this command (\"{decided_show(by)}\") may change what the "
                                "commit takes, and this project has a list of what Owner decided (features/DECIDED.md), so a "
                                "change to it couldn't be shown to him. Run that part first, and the commit on its own (git add "
                                "may stay with it).")
            by = first_list_by(top, wrote, moved, brings, added, named) if top else None
            if by:
                return ("deny", f"Commit refused: an earlier part of this command (\"{decided_show(by)}\") may write a new list "
                                "of what Owner decided (the command names features/DECIDED.md, or copies one), so it couldn't "
                                "be shown to him. Run that part first, and the commit on its own (git add may stay with it).")
        lines = [s for _, s in decided_changes(folder, taken, added, forced, index)]
    except Exception:
        return ("ask", "the list couldn't be compared, so whether this commit changes it isn't known")
    if not lines:
        return None
    lines = [s if len(s) <= DECIDED_TEXT else s[:DECIDED_TEXT] + f"… (+{len(s) - DECIDED_TEXT} characters not shown)" for s in lines]
    shown = []
    while lines and (not shown or sum(map(len, shown)) + len(lines[0]) <= DECIDED_TEXT):
        shown.append(lines.pop(0))
    short = [f"{len(lines)} more line(s) aren't in this prompt"] if lines else []
    if any("characters not shown)" in s or DECIDED_MASK in s for s in shown):
        short.append("a line is cut")
    return ("ask", (f"NOT SHOWN WHOLE ({', and '.join(short)}; read the file before allowing): " if short else "") + "; ".join(shown))


FILE_PROGRAMS = {"cp", "mv", "rm", "touch", "rmdir", "ln", "chmod", "ditto"}


def may_write(exp, cwd, writes):
    """(wrote, moved) for one part of a command: wrote is (its name, the paths, None if any) when it may change files on
    disk; moved is its name when it may change what is staged."""
    n = base(exp[0])
    out = [p for p in writes or [] if p is None or not p.startswith("/dev/")]
    wrote = (n + " >", None if None in out else out) if out else None
    if n == "git":
        folder, sub, rest, _ = git_parts(exp[1:], cwd)
        fresh = sub in ("checkout", "switch") and len(rest) == 2 and rest[0] in ("-b", "-B", "-c", "-C")
        writes_file = any(a is None or a.startswith("--output") or a == "-o" for a in rest) and sub not in (
            "commit", "add", "stage", "grep", "ls-files")
        # git reset with no commit named only puts what is staged back to the last commit
        named = rest[:rest.index("--")] if "--" in rest else rest
        unstage = sub == "reset" and None not in rest and all(a in ("-q", "--quiet", "HEAD") for a in named)
        if sub == "symbolic-ref" and len(positional(rest)) > 1:
            return wrote or ("git symbolic-ref", None), "git symbolic-ref"
        if (sub in GIT_HARMLESS and not writes_file) or fresh or unstage or sub in ("init", "clone") or (
                sub == "stash" and rest[:1] in (["list"], ["show"])):
            return wrote, None
        if sub in ("rm", "mv"):
            paths = named_paths([a for a in positional(rest) if a != "--"] if None not in rest else [None], folder)
            lone = paths is not None and not any(os.path.basename(p).lower() == "decided.md" for p in paths) and not any(
                os.path.isdir(p) for p in (paths if sub == "rm" else paths[:-1]))
            return wrote, None if lone else f"git {sub}"
        return wrote or ("git " + (sub or "?"), None), f"git {sub or '?'}"
    if n in READERS:
        return wrote, None
    if n == "sort" and all(a and not re.match(r"-[a-zA-Z]*o|--o", a) for a in exp[1:]):
        return wrote, None
    if n == "uniq" and None not in exp and len(positional(exp[1:], {"-f", "-s"})) < 2:
        return wrote, None
    if n == "sed" and all(a and not re.match(r"-[a-zA-Z]*i|--in-place|-[a-zA-Z]*I", a) and not re.search(r"(^|[;}\d$/])\s*w\s", a)
                          for a in exp[1:]):
        return wrote, None
    if n == "awk" and all(a and not a.startswith("-i") and not re.search(r">|\||system", a) for a in exp[1:]):
        return wrote, None
    if n == "find" and all(a and not re.match(r"-(exec|ok|delete|fprint|fls)", a) for a in exp[1:]):
        return wrote, None
    if n in FILE_PROGRAMS:
        return (n, named_paths(positional(exp[1:]), cwd)), None
    return (n, None), None


SCRATCH = ("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "[::1]", "0.0.0.0"}
FILE_WRITERS = {"mkdir", "touch", "tee", "rm", "rmdir", "unlink", "truncate", "trash", "srm", "patch", "chflags",
                "shred"}
COPIERS = {"cp", "mv", "ln", "link", "install", "rsync", "ditto", "scp"}
MODE_FIRST = {"chmod", "chown", "chgrp"}
NEVER = {"security": "the Keychain", "osascript": "controlling apps", "open": "opening apps or pages",
         "launchctl": "system services", "crontab": "scheduled jobs", "sudo": "admin rights", "ssh": "other machines",
         "sftp": "other machines", "gh": "GitHub", "brew": "installing software", "pip": "installing software",
         "pip3": "installing software", "gem": "installing software", "cargo": "installing software",
         "git-credential-osxkeychain": "stored logins", "shortcuts": "running Shortcuts", "say": "speaking aloud"}
BACKUP_DIR = "/library/summercloude"  # compared in lower case: the Mac's disk ignores letter case
BACKUP_READERS = {"cat", "head", "tail", "sed", "grep", "ls", "stat", "shasum", "md5", "cmp", "diff", "wc", "file",
                  "xattr", "echo", "printf", "cd", "test", "[", "nl", "od", "strings", "cut", "readlink", "true", ":"}
FEEDS_A_RUN = {"sh", "bash", "zsh", "dash", "ksh", "xargs", "parallel", "eval", "source", ".", "at", "batch",
               "crontab"}  # run what they are fed
BACKUP_NAME = re.compile(r"summercloude/+backup_push")  # its name under any folder, such as a link to /Library
INSTALL_WORDS = {"install", "i", "ci", "add", "uninstall", "remove", "rm", "update", "upgrade", "link", "publish",
                 "unpublish", "deprecate", "login", "adduser", "token"}
GIT_READ = {"status", "log", "diff", "show", "blame", "annotate", "grep", "ls-files", "ls-tree", "ls-remote",
            "rev-parse", "rev-list", "describe", "shortlog", "cat-file", "check-ignore", "check-attr", "merge-base",
            "for-each-ref", "show-ref", "name-rev", "count-objects", "verify-commit", "verify-tag", "fetch",
            "archive", "reflog", "whatchanged", "diff-tree", "diff-index", "diff-files", "hash-object", "var",
            "version", "help", "fsck", "range-diff", "cherry", "show-branch", "symbolic-ref", "check-ref-format", ""}
GIT_HARMLESS = GIT_READ | {"commit", "add", "stage", "branch", "tag", "config", "remote", "worktree", "notes"}
WRANGLER_READ = {"whoami", "--version", "-v", "--help", "-h", "help", "tail", "dev", "types", "info", "list",
                 "insights", "deployments", "status", "get", "versions"}
SQL_WRITE = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|vacuum|reindex|truncate)\b",
                       re.I)


def is_scratch(p):
    if not p:
        return False
    # realpath, so a link in a temporary folder that points into a real repo is judged as that repo (security-reviewer,
    # 20 Nov 2026); and only the temporary folders count: a folder merely named "scratchpad" elsewhere does not.
    r = os.path.realpath(os.path.expanduser(p))
    try:    # a hard link shares its file with a real repo, and realpath can't see it
        if os.path.isfile(r) and os.stat(r).st_nlink > 1:
            return False
    except OSError:
        pass
    return (r + "/").startswith(SCRATCH)


def positional(args, value_opts=frozenset()):
    """Positional words (None for one that can't be read), skipping options and their values."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if a is not None and a.startswith("-") and a != "-":
            skip = a in value_opts
            continue
        out.append(a)
    return out


def opt_value(args, names):
    for i, a in enumerate(args):
        if a in names:
            return (True, args[i + 1] if i + 1 < len(args) else None)
        for nm in names:
            if nm.startswith("--") and a and a.startswith(nm + "="):
                return (True, a.split("=", 1)[1])
    return (False, None)


def checker_writes(n, args, cwd):
    """Paths a checker's command writes: absolute paths, or None for one that can't be read."""
    ab = lambda x: fg.absolute(x, cwd) if x not in (None, "") else None
    pos = positional(args, {"-m", "--mode", "-t", "-S", "--suffix", "-o", "-g", "-e", "-f", "--rsh"})
    if n in FILE_WRITERS:
        return [ab(a) for a in pos if a != ""]
    if n == "xattr":
        return [ab(a) for a in positional(args)[1:]] if any(a in ("-w", "-d", "-c") for a in args) else []
    if n in MODE_FIRST:
        return [ab(a) for a in pos[1:]]
    if n in COPIERS:
        has_t, t = opt_value(args, {"-t", "--target-directory"})
        # A move deletes its sources, and a link makes its source writable through the link, so for these every
        # path counts as written (security-reviewer, 22 Nov 2026).
        if n == "ln" and any(a and a.startswith("-") and "s" in a.lstrip("-") for a in args) and any(
                x and not x.startswith(("/", "~")) and ".." in x.split("/") for x in pos[:-1]):
            return [None]    # a relative link that climbs: its real target depends on where the link lands
        if n in ("mv", "ln", "link") or (n == "rsync" and "--remove-source-files" in args):
            return [ab(a) for a in pos if a != ""] + ([ab(t)] if has_t else [])
        if has_t:
            return [ab(t)]
        return [ab(pos[-1])] if len(pos) >= 2 else []
    if n == "zip" and any(a == "-m" or (a and re.fullmatch(r"-[a-zA-Z]*m[a-zA-Z]*", a)) for a in args):
        return [ab(a) for a in pos if a != ""]   # zip -m deletes what it packs
    if n in ("sed", "gsed", "perl"):
        inplace = any(a and (a.startswith("-i") or a == "--in-place" or (n == "perl" and re.fullmatch(r"-\w*i\w*", a)))
                      for a in args)
        if not inplace:
            return []
        ps = [a for a in positional(args, {"-e", "-f", "--expression", "--file", "-E" if n == "perl" else "-z"})
              if a != ""]
        scripted = any(a in ("-e", "-f", "--expression", "--file") for a in args)
        return [ab(a) for a in (ps if scripted or n == "perl" else ps[1:])]
    if n == "dd":
        return [ab(a[3:]) for a in args if a and a.startswith("of=")]
    if n == "curl":
        out = []
        has_o, o = opt_value(args, {"-o", "--output"})
        if has_o and o not in ("-", "/dev/null"):
            out.append(ab(o))
        if any(a in ("-O", "--remote-name", "--remote-name-all") or (a and re.fullmatch(r"-[a-zA-Z]*O[a-zA-Z]*", a))
               for a in args):
            has_d, d = opt_value(args, {"--output-dir"})
            out.append(ab(d) if has_d else cwd)
        return out
    if n == "wget":
        if "--spider" in args:
            return []
        has_o, o = opt_value(args, {"-O", "--output-document"})
        if has_o:
            return [] if o in ("-", "/dev/null") else [ab(o)]
        has_p, d = opt_value(args, {"-P", "--directory-prefix"})
        return [ab(d) if has_p else cwd]
    if n in ("unzip", "gunzip", "bunzip2", "xz", "unxz"):
        if n == "unzip":
            if any(a in ("-l", "-Z", "-t", "-p") for a in args):
                return []
            has_d, d = opt_value(args, {"-d"})
            return [ab(d) if has_d else cwd]
        return [] if any(a in ("-c", "--stdout", "-l", "-t") for a in args) else [ab(a) for a in pos]
    if n in ("tar", "bsdtar"):
        flags = "".join(a for a in args[:1] if a and not a.startswith("-")) + "".join(
            a for a in args if a and a.startswith("-") and not a.startswith("--"))
        if "x" in flags or "--extract" in args:
            has_c, c = opt_value(args, {"-C", "--directory"})
            return [ab(c) if has_c else cwd]
        if "c" in flags or "--create" in args:
            has_f, f = opt_value(args, {"-f", "--file"})
            return [] if f in ("-", None) and has_f else [ab(f) if has_f else None]
        return []
    if n == "plutil" and any(a in ("-convert", "-replace", "-insert", "-remove", "-extract", "-create") for a in args):
        has_o, o = opt_value(args, {"-o"})
        if has_o:
            return [] if o in ("-", "/dev/stdout") else [ab(o)]
        if "-extract" in args:
            return []
        return [ab(pos[-1])] if pos else []
    if n == "sips" and any(a and a in ("-s", "--setProperty", "-r", "--rotate", "-f", "--flip", "-c", "--cropToHeightWidth",
                                       "-z", "--resampleHeightWidth", "-Z", "--resampleHeightWidthMax",
                                       "--resampleWidth", "--resampleHeight", "-p", "--padToHeightWidth",
                                       "-d", "--deleteProperty", "-e", "--embedProfile", "-m", "--matchTo")
                                for a in args):
        has_o, o = opt_value(args, {"--out", "-o"})
        return [ab(o)] if has_o else [ab(pos[-1])] if pos else []
    if n in ("ffmpeg",):
        last = args[-1] if args else None
        return [] if last in ("-", "/dev/null", "pipe:1", "pipe:") else [ab(last)]
    if n in ("swiftc", "clang", "clang++", "cc", "gcc"):
        has_o, o = opt_value(args, {"-o"})
        if "-parse" in args or "-typecheck" in args or "-fsyntax-only" in args:
            return []
        return [ab(o)] if has_o else [cwd]
    return []


def checker_verdict(agent, events):
    """The checker fence: a checker only looks and reports. It may write only in scratch folders, and never changes a
    real repository, the web, the Keychain, installed software or anything live. Unreadable paths count as outside."""
    if agent not in CHECKERS:
        return None
    say = (f"{agent} only looks and reports (studio fence): ")
    tail = (" Work on a copy in /private/tmp or your scratchpad, name paths there literally, or say in the report "
            "what you could not check.")
    for kind, exp, cwd, writes in events:
        if kind != "cmd" or not exp:
            continue
        if exp[0] is None:
            continue  # like inline code, a command whose name can't be read is not judged here
        n = base(exp[0])
        args = exp[1:]
        verb = (positional(args)[:1] or [""])[0] or ""
        if n in NEVER:
            if n == "security" and verb in ("list-keychains", "default-keychain", "show-keychain-info", "cms",
                                            "find-identity", "verify-cert", "find-certificate", "error", "help", ""):
                pass
            elif n == "open" and not any(a is None or re.match(r"^[a-z][a-z0-9+.-]*:", a or "") for a in args):
                pass  # opening an app or a file to test it; never a web address
            elif n == "brew" and verb not in ("install", "uninstall", "reinstall", "upgrade", "update", "tap", "untap",
                                               "link", "unlink", "services", "cleanup", "pin", "unpin", "remove", "rm",
                                               "autoremove", "bundle", "postinstall", "migrate"):
                pass
            elif n in ("pip", "pip3", "gem", "cargo") and verb not in ("install", "uninstall", "download", "update",
                                                                        "upgrade", "publish", "yank", "login"):
                pass
            elif n == "launchctl" and verb in ("print", "list", "print-disabled", "blame", "help", "version",
                                               "getenv", "print-cache", "dumpstate", "examine"):
                pass
            else:
                return ("deny", say + f"no {NEVER[n]} ('{n}')." + tail)
        if n in ("npm", "pnpm", "yarn", "bun") and any(a in INSTALL_WORDS for a in positional(args)[:1]):
            return ("deny", say + "no installing or publishing packages." + tail)
        if n == "defaults" and args[:1] not in (["read"], ["read-type"], ["domains"], ["find"], ["export"]):
            return ("deny", say + "no changing system or app settings." + tail)
        if n == "pmset" and not (args[:1] and args[0] and args[0].startswith("-g")):
            return ("deny", say + "no changing power settings." + tail)
        if n == "tmutil" and verb not in ("listbackups", "status", "version", "destinationinfo", "isexcluded",
                                          "latestbackup", "machinedirectory", "listlocalsnapshots",
                                          "listlocalsnapshotdates", "compare", "uniquesize", "calculatedrift"):
            return ("deny", say + "no changing backups." + tail)
        if n == "git":
            folder, sub, rest, _ = git_parts(args, cwd)
            if sub == "credential":
                return ("deny", say + "no reading stored git logins." + tail)
            if sub is None and not is_scratch(folder):
                return ("deny", say + "a git action that can't be read, in a real repository." + tail)
            in_scratch = is_scratch(folder)
            if sub == "clone":
                pos = positional(rest, {"-b", "--branch", "-o", "--origin", "--depth", "-c", "--config", "-j",
                                        "--filter", "--reference", "--template"})
                target = pos[1] if len(pos) > 1 else None
                if not (target and is_scratch(fg.absolute(target, folder))) and not (len(pos) == 1 and in_scratch):
                    return ("deny", say + "a clone goes only into a scratch folder." + tail)
            elif sub == "config":
                if not in_scratch and not any(a in ("--get", "--get-all", "--get-regexp", "-l", "--list",
                                                    "--show-origin", "--show-scope", "--name-only") for a in rest):
                    return ("deny", say + "no changing a real repository's settings." + tail)
            elif sub == "stash":
                if (positional(rest)[:1] or [""])[0] not in ("list", "show") and not in_scratch:
                    return ("deny", say + "no 'git stash' in a real repository: it removes uncommitted work." + tail)
            elif sub in ("branch", "tag", "remote", "worktree", "notes", "submodule"):
                listing = (not positional(rest)) or any(
                    a in ("--list", "-l", "--show-current", "--contains", "--merged", "--no-merged", "--points-at",
                          "-r", "-a", "-v", "-vv", "show", "get-url", "list") for a in rest)
                destructive = any(a in ("-d", "-D", "-m", "-M", "-c", "-C", "--delete", "--move", "--copy", "-f",
                                        "--force", "-u", "--set-upstream-to", "add", "remove", "rm", "set-url",
                                        "rename", "prune", "drop", "pop", "push", "clear", "apply", "update", "init",
                                        "deinit", "sync")
                                  for a in rest)
                if (destructive or not listing) and not in_scratch:
                    return ("deny", say + f"no 'git {sub}' changes in a real repository." + tail)
            elif sub is not None and sub not in GIT_READ and not in_scratch:
                return ("deny", say + f"no 'git {sub}' in a real repository; use a copy in a scratch folder." + tail)
        if re.fullmatch(r"wrangler2?", n):
            words = [a for a in args if a]
            verbs = [a for a in words if not a.startswith("-")]
            if ("--dry-run" in words and verbs[:1] == ["deploy"]) or any(
                    a in ("--help", "-h", "--version", "-v") for a in words):
                pass
            elif any(a in ("deploy", "publish", "delete", "rollback", "secret", "secrets", "put", "upload", "create",
                           "bulk", "triggers", "login", "logout", "migrations") for a in verbs):
                return ("deny", say + "Cloudflare: read-only commands only." + tail)
            elif "execute" in verbs and "--remote" in words:
                has_c, sql = opt_value(args, {"--command"})
                if not has_c or sql is None or SQL_WRITE.search(sql) or any(a and a.startswith("--file") for a in args):
                    return ("deny", say + "a remote database query must be a plain read (SELECT), given inline." + tail)
            elif not any(a in WRANGLER_READ for a in words) and "execute" not in verbs:
                return ("deny", say + "Cloudflare: read-only commands only." + tail)
        if n in ("curl", "wget", "http", "https", "xh"):
            method_ok = True
            has_x, m = opt_value(args, {"-X", "--request", "--method"})
            if has_x and (m or "").upper() not in ("GET", "HEAD", "OPTIONS"):
                method_ok = False
            as_get = any(a and (a == "--get" or re.fullmatch(r"-[a-zA-Z]*G[a-zA-Z]*", a)) for a in args)  # data goes into the address of a plain read
            if not as_get and any(a and (a in ("-d", "-F", "-T", "--json", "--form", "--form-string", "--upload-file",
                                "--post-data", "--post-file", "--body-data", "--body-file")
                          or a.startswith(("--data", "--form", "--post-", "--body-")))
                   for a in args):
                method_ok = False
            if n in ("http", "https", "xh") and args and (args[0] or "").upper() in ("POST", "PUT", "PATCH", "DELETE"):
                method_ok = False
            if not method_ok:
                urls = [a for a in args if a and re.match(r"^[a-z]+://", a)]
                if None in args or not urls or any(
                        (re.match(r"^[a-z]+://(?:[^@/]*@)?(\[[^\]]+\]|[^/:?#]+)", u).group(1).lower()) not in LOCAL_HOSTS
                        for u in urls):
                    return ("deny", say + "it may send data only to this Mac (localhost), never to the web." + tail)
        for p in list(writes or []) + checker_writes(n, args, cwd):
            if p and p.startswith("/dev/"):
                continue
            if not is_scratch(p):
                where = "a path that can't be read" if p is None else p
                return ("deny", say + f"it writes only in scratch folders, and this writes to {where}." + tail)
    return None


def backup_verdict(agent, cmd, events):
    """Only the main chat runs the studio backup (Owner, 23 Nov 2026: "ok, fix"); an agent of any kind may read the
    script with the plain readers above, and nothing else in a command may touch its folder. A started chat looks like a
    main chat here, so for those it stays a written rule (security-reviewer, 23 Nov 2026)."""
    if not agent:
        return None
    no = ("deny", f"{agent}: only the main chat runs the studio backup; an agent may read the script (cat, sed, grep, "
                  "shasum and the like), each in a simple command of its own (studio fence).")

    def touches(word, cwd):
        if not word:
            return False
        if BACKUP_DIR in word.lower() or BACKUP_NAME.search(word.lower()):
            return True
        path = os.path.join(cwd or "/", os.path.expanduser(word))
        try:
            if any(c in word for c in "*?["):  # a wildcard that could spell the folder; the disk is not searched
                segs = [s for s in os.path.normpath(path).lower().split("/") if s]
                return len(segs) >= 2 and all(fnmatch.fnmatchcase(w, s)
                                              for w, s in zip(BACKUP_DIR.strip("/").split("/"), segs))
            return (os.path.realpath(path).lower() + "/").startswith(BACKUP_DIR + "/")
        except re.error:
            return False  # a range such as [b-a], which no shell matches either
        except (OSError, ValueError):
            return True

    touched, here = False, False
    for kind, exp, cwd, writes in events:
        if kind == "code":
            if BACKUP_DIR in (exp or "").lower() or BACKUP_NAME.search((exp or "").lower()) or (
                    here and "backup_push" in (exp or "")):
                return no
            continue
        if kind != "cmd" or not exp:
            continue
        inside = (os.path.realpath(cwd or "/").lower() + "/").startswith(BACKUP_DIR + "/")
        here = here or inside
        n = base(exp[0]) if exp[0] else None
        hit = any(touches(a, cwd) for a in exp)
        touched = touched or hit or inside
        if n == "cd" and hit:
            here = True
        if (hit or inside or here) and (n not in BACKUP_READERS or not re.fullmatch(r"(/usr/bin/|/bin/)?" + re.escape(n),
                                                                                  exp[0])):
            return no  # a reader only by its own name, or from /bin or /usr/bin
        if n == "find" and any(a and "backup_push" in a for a in exp):
            return no
        if n == "find" and any(a in ("-exec", "-execdir", "-ok", "-okdir") for a in exp) and any(
                a and os.path.realpath(os.path.join(cwd or "/", a)).lower() in ("/", "/library") for a in exp[1:3]):
            return no
        if any(a == "backup_push" and b == "-m" for b, a in zip(exp, exp[1:])):
            return no
    plain = re.sub(r"[\"'\\]", "", cmd).lower()
    named = BACKUP_DIR in plain
    if (touched or named) and any(
            k == "unreadable" or (k == "cmd" and e and (e[0] is None or base(e[0]) in FEEDS_A_RUN))
            for k, e, _, _ in events):
        return no
    if touched and re.search(r"\balias\b|\bfunction\b|\(\)|(?:^|\s)path=", plain):
        return no  # a reader's name could be pointed at another program
    words = plain.split()
    if any(BACKUP_DIR in w and w.startswith("pythonpath=") for w in words) or any(
            BACKUP_DIR in b and (a in ("-c", "--chdir") or b.startswith(("-c/", "--chdir="))) and "env" in plain
            for a, b in zip([""] + words, words)):
        return no
    return None


def decide(data):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cmd = ti.get("command")
    if not isinstance(cmd, str):
        cmd = " ".join(v for v in ti.values() if isinstance(v, str)) if tool == "Monitor" else ""
    if not cmd:
        return None
    cwd = data.get("cwd") or os.getcwd()
    events = readings(cmd, cwd)
    agent = data.get("agent_type") or ""
    v = backup_verdict(agent, cmd, events) or checker_verdict(agent, events)
    if v:
        return v
    asks, denies = [], []
    decided, staged = [], []  # what Owner decided; paths staged in this command (None: any)
    elsewhere = False         # a setting names another repository
    wrote, moved = [], []     # parts of this command that may have changed files, or what is staged
    plain = re.sub(r"[\"'\\]", "", cmd)  # pu''sh and p\ush are still push to the shell
    risky_text = bool(RISK_WORDS.search(cmd) or RISK_WORDS.search(plain))
    staged_here, forced, folders, made, ignores = False, [], [cwd], [], False  # ignores: what git ignores may have changed
    quiet = commit_message_out(cmd) if DECIDED_NAME.search(cmd) or DECIDED_NAME.search(plain) else ""
    named = bool(DECIDED_NAME.search(quiet) or DECIDED_NAME.search(re.sub(r"[\"'\\]", "", quiet)))
    added, brings = [], []  # paths whose new files this command stages (None: any); parts of it that copy a list
    for kind, exp, ecwd, writes in events:
        if ecwd and ecwd not in folders:
            folders.append(ecwd)
        if kind == "folder":
            continue
        if kind == "setting":
            elsewhere = True
            continue
        if kind == "again":  # the second reading: what the first wrote or staged came after this commit, not before it
            staged, wrote, moved, made, added, brings = [], [], [], [], [], []
            elsewhere, staged_here, ignores, forced, folders = False, False, False, [], [cwd]
            continue
        if kind in ("unreadable", "opaque"):
            wrote.append(("a part that can't be read", None))
        if kind == "unreadable":
            if risky_text:
                asks.append("a part of this command can't be read and it names a push, deploy, upload or secret")
            elif re.search(r"\bgit\b.*\bcommit\b", plain, re.I | re.S):
                asks.append("a part of this command can't be read and it names a commit, so secrets and the list of what Owner "
                            "decided may not have been checked")
            continue
        if kind == "opaque":
            asks.append(exp or OPAQUE)
            continue
        if kind == "code":
            wrote.append(("inline code", None))
            ignores = ignores or bool(exp and IGNORE_NAME.search(exp))
            if exp and RUNS_PROCESS.search(exp):
                for rx, what in NET:
                    if rx.search(exp):
                        asks.append(what + " inside code")
            continue
        if exp[0] is None:
            asks.append("a command whose name can't be read (it could be git push or anything else)")
            wrote.append(("a command whose name can't be read", None))
            continue
        if changes_ignores(exp, writes) and not only_ignores_more(cmd):
            ignores = True
        for f in dict.fromkeys([ecwd] + folders):  # a cd may fail
            b = brings_list(exp, f)
            brings += [b] if b else []
        w, m = may_write(exp, ecwd, writes)
        wrote += [w] if w else []
        moved += [m] if m else []
        r = push_reason(exp, ecwd)
        if r:
            asks.append(r)
        if base(exp[0]) == "git":
            gfolder, gsub, grest, _ = git_parts(exp[1:], ecwd)
            if gsub in STAGERS:
                staged_here = True
                paths = stages(gsub, grest, gfolder)
                staged = None if staged is None or paths is None else staged + paths
                new_too = gsub not in ("rm", "mv") and not (gsub in ("add", "stage") and None not in grest and any(
                    re.fullmatch(r"-[a-zA-Z]*u[a-zA-Z]*|--up\w*", a) for a in grest))
                added = None if added is None or new_too and paths is None else added + (paths if new_too else [])
                if gsub == "update-index" and any(a is None or a in ("--add", "--stdin", "--cacheinfo") for a in grest):
                    forced.append(None)
                if gsub in ("add", "stage") and any(a and (re.fullmatch(r"--f\w*", a) or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", a))
                                                    for a in grest):
                    forced += (named_paths([a for a in positional(grest) if a != "--"], gfolder) or [None]) if not any(
                        a is None or a.startswith("--pathspec-from") for a in grest) else [None]
            if gsub == "clone" or gsub == "worktree" and grest[:1] == ["add"]:
                made.append("")
            if gsub == "init" and "--bare" not in grest:
                to = positional(grest, {"-b", "--initial-branch", "--template", "--object-format", "--ref-format", "--separate-git-dir"})
                made.append(fg.absolute(to[0], gfolder) if to and to[0] else None if to else gfolder)
        if base(exp[0]) == "git" and git_parts(exp[1:], ecwd)[1] == "commit":
            place = git_parts(exp[1:], ecwd)[0]
            if place and not is_scratch(place) and (
                    (made or wrote) and not os.path.isdir(place) or made and not in_repo(place) or any(
                        m is None or m and not os.path.exists(os.path.join(m, ".git")) and covers(m, place) for m in made)):
                denies.append("Commit refused: this command makes the folder or repository it commits in, so it can't be scanned "
                              "for secrets. Make it first, and run the commit on its own (git add may stay with it).")
            takes_new = None if added is not None and ignores and staged is None else added
            takes_in = forced + ((staged or []) if staged is not None else [None]) if ignores else forced
            cv = commit_verdict(exp, ecwd, staged_here, takes_in)
            if cv:
                (denies if cv[0] == "deny" else asks).append(cv[1])
            if elsewhere or any(a and a.startswith(("--git-dir", "--work-tree")) for a in exp[1:]):
                denies.append("Commit refused: it names its repository by --git-dir, --work-tree or a GIT_ variable, so the scan "
                              "would read another one. Use git -C <folder> commit.")
            dv = decided_verdict(exp, ecwd, staged, wrote, moved, named, takes_new, takes_in, brings)
            if dv:
                (denies if dv[0] == "deny" else decided).append(dv[1])
            # every other folder the command has been in: a cd may fail, not last, or be misread. What it would stage
            # itself is read there only if a folder it goes to isn't there (security-reviewer, 23 Nov 2026).
            done, missing = {git_parts(exp[1:], ecwd)[0]}, any(not os.path.isdir(f) for f in folders)
            if len(folders) > COMMIT_FOLDERS_MAX:
                asks.append("a commit after so many folder changes that the secret scan can't read them all")
            for f in folders[:COMMIT_FOLDERS_MAX]:
                place = git_parts(exp[1:], f)[0]
                if place in done or not place or not os.path.isdir(place):
                    continue
                done.add(place)
                cv = commit_verdict(exp, f, staged_here and missing, takes_in)
                if cv and cv[0] == "deny":
                    denies.append(cv[1])
                # where the commit seems to run in a folder that isn't there or isn't a repository, it runs elsewhere
                if missing or not in_repo(ecwd):
                    dv = decided_verdict(exp, f, staged, wrote, moved, named, takes_new, takes_in, brings)
                    if dv:
                        (denies if dv[0] == "deny" else decided).append(dv[1])
        if any(p and "/.git/hooks/" in p + "/" for p in write_targets(exp, ecwd, writes)):
            asks.append("a git hook written (it runs at the next commit or push)")
        if STUDIO_FILES:
            for p in write_targets(exp, ecwd, writes):
                if p and is_studio_path(p):
                    asks.append(f"a change to a studio file ({p})")
                    break
    # the paid-host check reads the command as written, without quotes (api.anthro''pic.com), and with the words
    # it could expand (H=anthropic; curl https://api.$H.com)
    expanded = " ".join(a for k, e, _, _ in events if k == "cmd" and e for a in e if a)
    if GIT_ENV_RISKY.search(plain):
        asks.append("a git setting given in the environment that can run a program")
    host = paid_host_in(cmd + "\n" + plain + "\n" + expanded, events)
    if host:
        asks.append(f"a call to {host}, a paid or production API")
    if denies:
        return ("deny", denies[0])
    unreadable = [a for a in asks if "can't be read" in a]
    if agent in CHECKERS and unreadable:
        # a checker never pushes or deploys, so a part it can't read is refused rather than put to Owner
        return ("deny", f"{agent}: part of this command can't be read (quotes inside quotes, or a name built at run "
                        "time) and it names a push, deploy, upload or secret. Rewrite it in simpler steps.")
    uniq = list(dict.fromkeys(asks))
    tail = ("; ".join(uniq[:4]) + ". This waits for Owner's OK (nothing is pushed, deployed, uploaded or paid for "
            "without it).") if uniq else ""
    if decided:
        return ("ask", "Studio guard: this commit changes or adds to what Owner decided (features/DECIDED.md): " +
                "; ".join(sorted(dict.fromkeys(decided), key=lambda d: not d.startswith("NOT SHOWN"))) + ". Allow it only if Owner decided this in his own words." +
                (" Also: " + tail if tail else ""))
    if tail:
        return ("ask", "Studio guard: " + tail)
    return None


def main():
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        log("input was not readable JSON")
        verdict = ("ask", "Studio guard could not read this call, so Owner decides.")
    else:
        try:
            verdict = decide(data)
        except Exception as e:
            log(f"error {type(e).__name__}")
            verdict = ("ask", "Studio guard hit an error reading this command, so Owner decides.")
    if verdict:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": verdict[0],
                                                 "permissionDecisionReason": verdict[1]}}))


if __name__ == "__main__":
    main()
