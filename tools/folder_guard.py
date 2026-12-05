"""PreToolUse guard for Owner's folder rule (20 Nov 2026: "all project work must seat within the project folder,
make this a global rule"; the guard approved on the review page (a private review page),
card "folder-guard"). Plan and details: /Users/you/Summercloude/Exploration/studio-v6/folder-guard/.

Reads the hook input on stdin. For each path a Write, Edit, NotebookEdit or Bash call would create, it finds the
first part of that path that does not exist yet and answers:
  - a new folder directly in /Users/you/Summercloude: ask (a new project needs one);
  - anything else new directly in /Users/you/Summercloude, or anything new directly in /Users/you:
    deny, with the reason;
  - otherwise nothing, and the call goes on as normal.
A deny wins over an ask. Shell paths are seen when the command names them, or sets them in a variable earlier in
the same command; paths built from command output, loops or scripts are not seen (the written rule covers those).
If anything goes wrong, it prints nothing and the call goes on; it logs only the kind of error, never the command.
Tests: test_folder_guard.py beside this file."""
import json, os, re, shlex, sys, time, unicodedata

SC = "/Users/you/Summercloude"
HOME = "/Users/you"
STUDIO = f"{SC}/Exploration/studio-v6/"
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "folder_guard.log")

SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "{", "}", "!", "then", "do", "else"}
# The shell's own words that a command may follow directly ("if git push; then" runs git push), and zsh's word for running
# one another way. Read past only at the start of a command, where they can't be an argument. How many words each takes.
BEFORE_A_COMMAND = {"if": 1, "elif": 1, "while": 1, "until": 1, "always": 1, "noglob": 1, "nocorrect": 1, "-": 1, "repeat": 1,
                    "function": 2}
CONDITIONAL = {"if", "elif", "while", "until"}
LASTING = {":", ".", "source", "eval", "exec", "set", "unset", "readonly", "export", "return", "shift", "trap", "times"}
SETTING = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=.*")


def program(word):
    """A command's name as the Mac finds it: its disk ignores letter case (GIT is git), and zsh reads =git as git's path."""
    return unicodedata.normalize("NFKC", os.path.basename(re.sub(r"^=(?=[A-Za-z_])", "", word))).casefold() if word else ""


def past_shell_words(words):
    """(the words of the command itself, the settings before it, the shell's words read past). words may hold None, for one
    that can't be read. "if X=1 git push" gives (["git", "push"], ["X=1"], {"if"})."""
    words, settings, read = list(words), [], set()
    while words and words[0] is not None:
        w = words[0]
        if len(w) > 1 and w[0] == "{" and not re.search(r",|\.\.", w):  # zsh: {git push}
            words[0] = w[1:]
            if words[-1] and words[-1].endswith("}"):
                words[-1] = words[-1][:-1]
        elif w in BEFORE_A_COMMAND:
            read.add(w)
            words = words[BEFORE_A_COMMAND[w]:]
            if w == "repeat" and len(words) > 1 and words[0] and not re.fullmatch(r"[A-Za-z_./-]+", words[0]):
                words = words[1:]  # its count; a count that is only a name is judged both ways by studio_guard
        elif w == "[[" and "]]" in words[1:-1]:  # zsh: if [[ a = a ]] git push
            words = words[len(words) - words[::-1].index("]]"):] if words[-1] != "]]" else []
        elif w == "true" and len(words) > 1 and read & CONDITIONAL:  # zsh: if (( 1 )) git push
            words = words[1:]
        elif w == "for" and len(words) > 2 and words[1] == "true" and words[2] != "in":  # zsh: for ((...)) git push
            words = words[2:]
        elif w == "export":
            words = words[1:]
            read.add(w)
        elif SETTING.fullmatch(w):
            settings.append(w)
            words = words[1:]
        else:
            break
    return words, settings, read
VALUE_OPTS = {
    "git clone": {"-b", "--branch", "-o", "--origin", "--depth", "-c", "--config", "--template", "--reference",
                  "--separate-git-dir", "-j", "--jobs", "--filter", "-u", "--upload-pack", "--shallow-since",
                  "--shallow-exclude", "--server-option", "--bundle-uri"},
    "git worktree add": {"-b", "-B", "--reason"},
    "cp": {"-t", "--target-directory", "-S", "--suffix"},
    "mv": {"-t", "--target-directory", "-S", "--suffix"},
    "install": {"-m", "--mode", "-o", "--owner", "-g", "--group", "-t", "--target-directory", "-S", "--suffix"},
    "rsync": {"-e", "--rsh", "--exclude", "--include", "--filter", "-f", "--files-from", "--log-file", "--port"},
    "ln": {"-t", "--target-directory", "-S", "--suffix"},
    "tee": set(),
    "mkdir": {"-m", "--mode"},
    "touch": {"-t", "-d", "-r", "--reference", "--date"},
}


def log(kind):
    try:
        with open(LOG, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {kind}\n")
    except Exception:
        pass


def first_missing(path):
    """The shortest prefix of path that does not exist, or None if the whole path exists."""
    path = os.path.normpath(path)
    parts = path.split(os.sep)
    cur = os.sep
    for part in parts[1:]:
        cur = os.path.join(cur, part)
        if not os.path.lexists(cur):
            return cur
    return None


def judge(path, kind):
    """kind is 'file' or 'folder' for the final path. Returns ('deny'|'ask', reason) or None."""
    if not path or not path.startswith("/"):
        return None
    path = os.path.normpath(path)
    new = first_missing(path)
    if new is None:
        return None
    parent = os.path.dirname(new)
    is_folder = (new != path) or kind == "folder"
    if parent == SC:
        if is_folder:
            name = os.path.basename(new)
            return ("ask", f"New top-level folder '{name}' in {SC}: is it a new project? (Owner's folder rule: "
                           "all project work sits inside its project's folder.)")
        return ("deny", f"Owner's folder rule: nothing new goes loose in {SC} ({new}). Put it inside the "
                        f"project's folder; the studio's own work goes in {STUDIO}")
    if parent == HOME:
        return ("deny", f"Owner's folder rule: nothing new goes loose in the home folder ({new}). Put it inside "
                        f"the project's folder; the studio's own work goes in {STUDIO}")
    return None


TAG = re.compile(r"<<-?[ \t]*(?:(['\"])([A-Za-z_][A-Za-z0-9_]*)\1|(\\?)([A-Za-z_][A-Za-z0-9_]*))(?=[\s;&|<>()`]|$)")


def scan_heredocs(cmd):
    """(the command without the bodies of its heredocs, [(its command before and after <<, quoted, body)]), as a shell reads them:
    << inside quotes, a comment or arithmetic starts none, nor does one whose word isn't a plain name; inside $( ) within double
    quotes it does; a body starts after the $( ) or backticks that follow its word, and ends at that word alone on a line (after
    tabs for <<-). A heredoc with no closing line keeps its lines, so that nothing is hidden by a misreading."""
    out, found, pending, stack, i, word = [], [], [], ["cmd"], 0, False
    while i < len(cmd):
        c, now = cmd[i], stack[-1]
        if now == "sq":
            if c == "'":
                stack.pop()
        elif now == "ansi":
            if c == "\\" and i + 1 < len(cmd):
                out.append(cmd[i:i + 2])
                i += 2
                continue
            if c == "'":
                stack.pop()
        elif c == "\\" and i + 1 < len(cmd):
            out.append(cmd[i:i + 2])
            word = word if cmd[i + 1] == "\n" else True
            i += 2
            continue
        elif cmd.startswith("$((", i):
            stack.append("sum")
            out.append("$((")
            i += 3
            continue
        elif cmd.startswith("$(", i):
            stack.append("subst")
            out.append("$(")
            i += 2
            word = False
            continue
        elif c == "`":
            if now == "tick":
                stack.pop()
            else:
                stack.append("tick")
            out.append(c)
            i += 1
            word = False
            continue
        elif now == "dq":
            if c == '"':
                stack.pop()
        elif now == "sum":
            if cmd.startswith("))", i):
                stack.pop()
                out.append("))")
                i += 2
                continue
        elif c == "#" and not word:
            end = cmd.find("\n", i)
            end = len(cmd) if end < 0 else end
            out.append(cmd[i:end])
            i = end
            continue
        elif cmd.startswith("$'", i):
            stack.append("ansi")
            out.append("$'")
            i += 2
            word = True
            continue
        elif c in "'\"":
            stack.append("sq" if c == "'" else "dq")
        elif cmd.startswith("((", i) and not word:
            stack.append("sum")
            out.append("((")
            i += 2
            continue
        elif c == "(":
            stack.append("cmd")
        elif c == ")" and len(stack) > 1:
            stack.pop()
        elif cmd.startswith("<<<", i):
            out.append("<<<")
            i += 3
            word = False
            continue
        elif cmd.startswith("<<", i):
            m = TAG.match(cmd, i)
            if m:
                inner = sum(s in ("subst", "tick") for s in stack)
                pending.append((i, bool(m.group(1) or m.group(3)), m.group(2) or m.group(4), m.group(0)[2:3] == "-", inner))
            out.append(m.group(0) if m else "<<")
            i += len(out[-1])
            word = bool(m)
            continue
        elif c == "\n" and pending and sum(s in ("subst", "tick") for s in stack) <= pending[0][4]:
            out.append(c)
            end = i
            i += 1
            for start, quoted, tag, tabs, _ in pending:
                lines = cmd[i:].split("\n")
                at = next((k for k, l in enumerate(lines) if (l.lstrip("\t") if tabs else l) == tag), None)
                if at is None:
                    break
                i += sum(len(l) + 1 for l in lines[:at + 1])
                found.append((command_at(cmd, start, end, min(i, len(cmd))), quoted, "\n".join(lines[:at])))
            pending, word = [], False
            i = min(i, len(cmd))
            if i == len(cmd):
                break
            continue
        word = c not in " \t\n;&|(<>)"
        out.append(c)
        i += 1
    return "".join(out).rstrip("\n") if cmd and not cmd.endswith("\n") else "".join(out), found


def command_at(cmd, start, end, after):
    """(the words before the << at start, the words after it) of the command a heredoc belongs to: with the lines continued into
    its line, and the line a pipe at its end (end) goes on with after the body (after)."""
    a = cmd.rfind("\n", 0, start) + 1
    while a > 1 and cmd[a - 2] == "\\":
        a = cmd.rfind("\n", 0, a - 1) + 1
    tail = cmd[start:end]
    if tail.rstrip().endswith("|"):
        tail += " " + cmd[after:].split("\n")[0]
    return cmd[a:start].replace("\\\n", " "), tail


def plain_heredocs(cmd):
    """(the command without the bodies of its heredocs, [(its command before and after <<, quoted, body)]), by the line alone."""
    out, found, lines, i = [], [], cmd.split("\n"), 0
    at = [0]  # where each line starts
    for line in lines:
        at.append(at[-1] + len(line) + 1)
    while i < len(lines):
        line, here = lines[i], i
        out.append(line)
        tags = list(re.finditer(r"(?<!<)<<-?(?!<)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1", line))
        i += 1
        for m in tags:
            quote, tag, first = m.group(1), m.group(2), i
            while i < len(lines) and lines[i].strip() != tag:
                i += 1
            body = lines[first:i]
            i += 1  # skip the terminator
            start = at[here] + m.start()
            found.append((command_at(cmd, start, at[here] + len(line), at[min(i, len(lines))]), bool(quote), "\n".join(body)))
    return "\n".join(out), found


def heredocs(cmd):
    return scan_heredocs(cmd) if READ["heredocs"] == "scan" else plain_heredocs(cmd)


def strip_heredocs(cmd):
    """Drop the bodies of heredocs, so text inside them is never read as commands. Read in two ways and both count: by the line
    alone, and as a shell does (qa-verifier, 25 Nov 2026: << inside quotes hid the lines after it)."""
    return heredocs(cmd)[0]


def heredocs_differ(cmd, depth=0):
    """True when the two ways could read a command differently, in the bodies of its heredocs too."""
    if "<<" not in cmd:
        return False
    a, b = plain_heredocs(cmd), scan_heredocs(cmd)
    return a != b or depth > 4 or any(heredocs_differ(body, depth + 1) for _, _, body in a[1] + b[1])


# How a # is read: "shell", only at the start of a word (strip_comments), or "any", the reader's own way, where a # inside a word
# ends the line. A command holding a # is read both ways and both count (security-reviewer, 24 Nov 2026), so an apostrophe in a
# comment, which can make the first reading lose its place, hides nothing the second one sees.
READ = {"comments": "shell", "heredocs": "plain"}


def both_readings(cmd, read):
    """What read() yields for the command, each way of reading its comments and its heredocs."""
    out = []
    try:
        # the second way only where it can read something else, not for the usual heredoc, such as a commit message
        for way in ("plain", "scan") if "$'" in cmd or heredocs_differ(cmd) else ("plain",):
            for comments in ("shell", "any") if "#" in cmd else ("shell",):
                READ.update(comments=comments, heredocs=way)
                out += list(read())
    finally:
        READ.update(comments="shell", heredocs="plain")
    return out


def without_comments(text):
    return strip_comments(text) if READ["comments"] == "shell" else text


ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)", re.S)
ESCAPES = {"n": "\n", "t": "\t", "'": "'", '"': '"', "\\": "\\"}


def ansi_value(held):
    """What $'held' holds, or None unless every backslash in it is one all shells read alike: \\' \\" \\\\ \\n \\t, and \\xHH or octal
    below 80 hex that is a line break, a tab or a printed character. bash keeps the backslash of one it doesn't know; \\c, \\C,
    \\M, \\u and an octal over 377 differ (security-reviewer, 25 Nov 2026). A backslash before a line break isn't read either."""
    out, at = [], 0
    for m in ESCAPE.finditer(held):
        s = m.group(1)
        if len(s) > 1 or s in "01234567":
            n = int(s[1:], 16) if s[0] == "x" and len(s) > 1 else int(s, 8) if s[0] != "x" else 0
            v = chr(n) if 32 <= n < 127 or n in (9, 10) else None
        else:
            v = ESCAPES.get(s)
        if v is None:
            return None
        out += [held[at:m.start()], v]
        at = m.end()
    text = "".join(out) + held[at:]
    return None if re.search(r"[\x00-\x08\x0b-\x1f\x7f]|\\\n", text) else text


def plain_quotes(text):
    """Each $'...' outside other quotes written as a plain quote of what it holds, so that one with an apostrophe of its own is
    read. One that ansi_value can't give is left as it is, and so is all of it when the quotes don't come out even."""
    out, quote, i = [], "", 0
    while i < len(text):
        c = text[i]
        if c == "\\" and quote != "'" and i + 1 < len(text):
            out.append(text[i:i + 2])
            i += 2
            continue
        if not quote and text.startswith("$'", i) and (not out or out[-1] != "$"):
            m = re.compile(r"\$'((?:[^'\\]|\\.)*)'", re.S).match(text, i)
            if not m:
                return text
            held = ansi_value(m.group(1))
            out.append(m.group(0) if held is None else "'" + held.replace("'", "'\"'\"'") + "'")
            i = m.end()
            continue
        if c in "'\"" and (not quote or c == quote):
            quote = "" if quote else c
        out.append(c)
        i += 1
    return text if quote else "".join(out)


def strip_comments(text):
    """Drop each comment, as a shell reads one: a # outside quotes at the start of a word, to the end of its line. A # inside a
    word (a#b, $#, ${#x}, a web address) is text. When the quotes don't come out even, the text is left as it is: a comment read
    as a command can only ask too much."""
    out, quote, i, word = [], "", 0, False
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\" and quote in ('"', "$'") and i + 1 < len(text):
                out.append(text[i:i + 2])
                i += 2
                continue
            if c == quote[-1]:
                quote = ""
            out.append(c)
            i += 1
            continue
        if c == "\\" and i + 1 < len(text):
            out.append(text[i:i + 2])
            word = text[i + 1] != "\n" or word
            i += 2
            continue
        if c == "#" and not word:
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
            continue
        if c in "'\"":
            quote = "$'" if c == "'" and out[-1:] == ["$"] and out[-2:-1] != ["$"] else c
        word = c not in " \t\n;&|(<>"
        out.append(c)
        i += 1
    return text if quote else "".join(out)


def expand(tok, env, cwd):
    """Expand ~, $HOME and known variables; return None if the token still holds anything we cannot see."""
    if tok.startswith("~/") or tok == "~":
        tok = HOME + tok[1:]
    def sub(m):
        name = m.group(1) or m.group(2)
        if name == "HOME":
            return HOME
        if name == "PWD":
            return cwd
        if name in env:
            return env[name]
        raise KeyError(name)
    try:
        tok = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)", sub, tok)
    except KeyError:
        return None
    if "$" in tok or "`" in tok:
        return None
    return tok


def absolute(path, cwd):
    """An absolute path, or None if it is not a path we can place (a web address, an option, or a relative path
    after a cd we could not follow)."""
    if path is None or re.match(r"^[a-z][a-z0-9+.-]*://", path) or path.startswith("-"):
        return None
    if path.startswith("/"):
        return os.path.normpath(path)
    if cwd is None:
        return None
    return os.path.normpath(os.path.join(cwd, path))


REDIRECTS_TO_FILE = {">", ">>", ">|", "&>", "&>>"}
REDIRECTS_TO_STREAM = {">&", "<&", ">>&"}
REDIRECTS_IN = {"<", "<<", "<<<", "<<-", "<>"}


def logical_lines(cmd):
    """The command's lines, with backslash line breaks joined and a line whose quotes are still open joined to the
    next, so that quoted text over several lines stays whole. Yields token lists."""
    text = plain_quotes(without_comments(strip_heredocs(cmd)))    # heredoc bodies first, so a "\" in one can't join lines
    text = re.sub(r"\\\n", " ", text)
    text = re.sub(r"\(\([^()]*\)\)", " true ", text)  # arithmetic (( a > b )) is not a redirect
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        buf, j, toks = lines[i], i, None
        while True:
            try:
                toks = tokens_of(buf)
                break
            except ValueError:  # quotes still open: read on
                j += 1
                if j >= len(lines):
                    break
                buf += "\n" + lines[j]
        if toks is None:
            i += 1  # a quote that never closes (e.g. $'it\'s'): skip only this line, read the rest one by one
            continue
        yield toks
        i = j + 1


def tokens_of(segment_text):
    lex = shlex.shlex(segment_text, posix=True, punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    lex.commenters = "" if READ["comments"] == "shell" else "#"
    return list(lex)


def bash_targets(cmd, cwd):
    """Yield (absolute path, kind) for every path the command would create that we can see."""
    env = {}
    others = []  # folders the command may be in instead: a cd inside if, elif, while or until may not happen
    for toks in logical_lines(cmd):
        # split into simple commands at separators, keeping redirects inside
        segs, cur = [], []
        for t in toks:
            if t in SEPARATORS or (t and set(t) <= set(";&|(){}")):  # grouped marks such as ");" or "&&("
                if cur:
                    segs.append(cur)
                cur = []
            else:
                cur.append(t)
        if cur:
            segs.append(cur)
        for seg in segs:
            # redirects: > or >> followed by a path
            words, k = [], 0
            while k < len(seg):
                t = seg[k]
                if t in REDIRECTS_TO_FILE and k + 1 < len(seg):
                    target = seg[k + 1]
                    if not target.startswith("&") and target != "/dev/null":
                        for c in [cwd] + others:
                            p = absolute(expand(target, env, c), c)
                            if p and not p.startswith("/dev/"):
                                yield p, "file"
                    k += 2
                    continue
                if t in REDIRECTS_TO_STREAM or t in REDIRECTS_IN:
                    k += 2  # a stream number or an input, never a new path
                    continue
                if re.fullmatch(r"\d+", t) and k + 1 < len(seg) and (
                        seg[k + 1] in REDIRECTS_TO_FILE or seg[k + 1] in REDIRECTS_TO_STREAM or seg[k + 1] in REDIRECTS_IN):
                    k += 1
                    continue
                words.append(t)
                k += 1
            # leading shell words, assignments and export; a setting before a command lasts for that command only
            words, settings, read = past_shell_words(words)
            for s in settings:
                name, _, val = s.partition("=")
                v = expand(val, env, cwd)
                if v is None or val.endswith("$") or name.endswith("+") or (
                        words and os.path.basename(words[0] or "") in LASTING):
                    env.pop(name.rstrip("+"), None)  # what it holds now can't be read
                elif not words or "export" in read:
                    if "elif" in read:
                        env.pop(name, None)
                    else:
                        env[name] = v
            if not words:
                continue
            exp = [expand(w, env, cwd) for w in words]
            cmdname, via = program(exp[0]), exp[0]
            if cmdname in ("sudo", "command", "nohup", "time", "builtin"):
                exp = past_shell_words(exp[1:])[0]
                if not exp:
                    continue
                cmdname = program(exp[0])
            # the shell's own cd, and nothing else that has its name: /usr/bin/cd, CD and sudo cd change no folder, command cd
            # does in bash and not in zsh
            if cmdname == "cd" and (exp[0] != "cd" or via not in ("cd", "builtin", "command", "time")):
                continue
            if cmdname == "cd":
                dest = exp[1] if len(exp) > 1 else HOME
                # a cd we cannot follow (a path from command output, or "-") leaves the folder unknown
                new = absolute(dest, cwd) if dest and dest != "-" else None
                others = others + [cwd] if read & CONDITIONAL or via in ("command", "time") else []
                cwd = new
                continue
            yield from command_targets(cmdname, exp[1:], cwd)
            for other in others:
                yield from command_targets(cmdname, exp[1:], other)


def positionals(args, value_opts):
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if a is None:
            out.append(None)
            continue
        if a.startswith("-") and a != "-":
            if a in value_opts:
                skip = True
            continue
        out.append(a)
    return out


def command_targets(cmd, args, cwd):
    if cmd == "git":
        # git's own options before the subcommand: -C dir and -c key=value
        while len(args) >= 2 and args[0] in ("-C", "-c"):
            if args[0] == "-C":
                cwd = absolute(args[1], cwd)
            args = args[2:]
        if args and args[0] == "clone":
            pos = positionals(args[1:], VALUE_OPTS["git clone"])
            if not pos or pos[0] is None:
                return
            if len(pos) >= 2:
                p = absolute(pos[1], cwd)
            else:
                name = re.sub(r"\.git$", "", pos[0].rstrip("/").split("/")[-1].split(":")[-1])
                p = absolute(name, cwd) if name else None
            if p:
                yield p, "folder"
        elif args[:2] == ["worktree", "add"]:
            pos = positionals(args[2:], VALUE_OPTS["git worktree add"])
            if pos and pos[0]:
                p = absolute(pos[0], cwd)
                if p:
                    yield p, "folder"
        return
    if cmd == "mkdir":
        for a in positionals(args, VALUE_OPTS["mkdir"]):
            p = absolute(a, cwd)
            if p:
                yield p, "folder"
    elif cmd == "touch":
        for a in positionals(args, VALUE_OPTS["touch"]):
            p = absolute(a, cwd)
            if p:
                yield p, "file"
    elif cmd == "tee":
        for a in positionals(args, VALUE_OPTS["tee"]):
            p = absolute(a, cwd)
            if p:
                yield p, "file"
    elif cmd == "install" and ("-d" in args or "--directory" in args):
        for a in positionals(args, VALUE_OPTS["install"]):
            p = absolute(a, cwd)
            if p:
                yield p, "folder"
    elif cmd in ("cp", "mv", "ln", "install", "rsync"):
        opts = VALUE_OPTS[cmd]
        target_dir = None
        for i, a in enumerate(args):
            if a in ("-t", "--target-directory") and i + 1 < len(args):
                target_dir = args[i + 1]
        pos = positionals(args, opts)
        if target_dir is not None:
            dest, srcs = target_dir, pos
            dest_is_dir = True
        else:
            if len(pos) < 2:
                return
            dest, srcs = pos[-1], pos[:-1]
            dest_is_dir = None
        d = absolute(dest, cwd)
        if not d:
            return
        if dest_is_dir or os.path.isdir(d) or (dest and dest.endswith("/")):
            for s in srcs:
                if not s:
                    continue
                name = os.path.basename(s.rstrip("/"))
                sp = absolute(s, cwd)
                kind = "folder" if sp and os.path.isdir(sp) else "file"
                yield os.path.join(d, name), kind
            if not os.path.isdir(d):
                yield d, "folder"
        else:
            sp = absolute(srcs[0], cwd) if srcs and srcs[0] else None
            yield d, "folder" if sp and os.path.isdir(sp) else "file"
    elif cmd == "curl":
        for i, a in enumerate(args):
            if a in ("-o", "--output") and i + 1 < len(args):
                p = absolute(args[i + 1], cwd)
                if p:
                    yield p, "file"
            if a in ("-O", "--remote-name"):
                urls = [x for x in args if x and re.match(r"^[a-z]+://", x)]
                for u in urls:
                    name = u.split("?")[0].rstrip("/").split("/")[-1]
                    if name and cwd:
                        yield os.path.join(cwd, name), "file"
    elif cmd == "unzip":
        for i, a in enumerate(args):
            if a == "-d" and i + 1 < len(args):
                p = absolute(args[i + 1], cwd)
                if p:
                    yield p, "folder"


def targets(data):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    if tool in ("Write", "Edit", "NotebookEdit"):
        p = ti.get("file_path") or ti.get("notebook_path")
        if p:
            yield (p if p.startswith("/") else os.path.join(cwd, p)), "file"
    elif tool == "Bash":
        command = ti.get("command") or ""
        yield from both_readings(command, lambda: bash_targets(command, cwd))


def main():
    try:
        data = json.loads(sys.stdin.read())
    except Exception:
        log("input was not readable JSON")
        return
    try:
        verdicts = [v for p, kind in targets(data) for v in [judge(p, kind)] if v]
    except Exception as e:
        log(f"error {type(e).__name__}")
        return
    if not verdicts:
        return
    denies = [v for v in verdicts if v[0] == "deny"]
    decision, reason = (denies or verdicts)[0]
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    main()
