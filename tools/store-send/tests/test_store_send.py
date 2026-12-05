#!/usr/bin/python3 -I
"""store-send's tests: the test build against the local stand-in, on throwaway keychains, with made-up keys.
Nothing reaches an Apple host; no sudo, no real key, no install; never the login keychain or the search list.

    /usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/store-send/tests/test_store_send.py

Each case prints "ok" or "FAIL"; the last line is "store-send tests: PASS" or "FAIL (n)". The cases follow the
feature page's "How to try it" (claude-agents/features/store-sending.md)."""
import datetime, hashlib, json, os, pty, re, select, shutil, signal, subprocess, sys, tempfile, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(HERE)
TOOLS = os.path.dirname(TOOL_DIR)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)
import submission_check as sc  # noqa: E402
import standin  # noqa: E402

SWIFTC = "/Library/Developer/CommandLineTools/usr/bin/swiftc"
SDK = "/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk"
OPENSSL = "/usr/bin/openssl"
APP_ID, APP_NAME, VERSION, BUILD = "1234567890", "Sample Camera", "1.6", "12"
KEY_ID, ISSUER = "TESTKEY001", "00000000-1111-2222-3333-444444444444"   # made up; ISSUER only for team-key refusals
DONE_LINE = f"Then in App Store Connect: choose build {VERSION} ({BUILD}) and click Submit for Review."
FAILED = []
WORK = os.path.realpath(tempfile.mkdtemp(prefix="store-send-tests."))
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()


def expect(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok or not detail else f"\n         {detail}"))
    if not ok:
        FAILED.append(name)


# ---------------------------------------------------------------- builds and keys

def build(out, defines=(), sources=None):
    srcs = sources or sorted(os.path.join(TOOL_DIR, "Sources", f) for f in os.listdir(os.path.join(TOOL_DIR, "Sources"))
                             if f.endswith(".swift"))
    args = [SWIFTC, "-O", "-swift-version", "5", "-sdk", SDK, "-o", out] + [x for d in defines for x in ("-D", d)] + srcs
    r = subprocess.run(args, env={"PATH": "/usr/bin:/bin", "HOME": WORK, "TMPDIR": WORK}, capture_output=True)
    if r.returncode != 0:
        print(r.stderr.decode()[-3000:])
        raise SystemExit("build failed")
    subprocess.run(["/usr/bin/codesign", "-s", "-", "-o", "runtime", "-f", out], capture_output=True, check=True)


def make_key():
    pem = subprocess.run([OPENSSL, "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256"],
                         capture_output=True, check=True).stdout.decode()
    pub = subprocess.run([OPENSSL, "pkey", "-pubout"], input=pem.encode(), capture_output=True, check=True).stdout.decode()
    return pem, pub


# ---------------------------------------------------------------- a sample repository and record

def git(repo, *a):
    subprocess.run([sc.GIT, "-C", repo, *a], check=True, capture_output=True,
                   env=dict(sc.GIT_ENV, HOME=WORK, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                            GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid"))


def png(seed):
    """A small valid PNG, different per seed."""
    w = h = 4
    raw = b"".join(b"\x00" + bytes([(seed * 37 + x * 11 + y * 7) % 256 for x in range(w) for _ in range(3)]) for y in range(h))
    def chunk(t, d):
        return len(d).to_bytes(4, "big") + t + d + zlib.crc32(t + d).to_bytes(4, "big")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", w.to_bytes(4, "big") + h.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00") + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


FIELDS = [("Name (en-US)", "Sample Camera"), ("Subtitle (en-US)", "Front and Back"),
          ("Keywords (en-US)", "dual,video,record"), ("Promotional text (en-US)", "Record both cameras at once."),
          ("Description (en-US)", "Two cameras.\nOne video."), ("Screenshot captions (en-US)", "Both at once"),
          ("Review notes", "Tap record to film with both cameras.")]


def record_text(fields=FIELDS, shots=(("1.png", 1), ("2.png", 2)), extra="", overrides="", sending=True,
                shot_dir="Store/shots", group="IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE", repo=None, purchases=""):
    rows = []
    for t, x in fields:
        kind = sc.field_kind(t.split(" (")[0])
        if kind in ("keywords",):
            continue
        units = sc.units_of(kind, x) if kind else [x]
        for u in units:
            rows.append(f"| {t} | {u} | C1 | — |")
    body = "\n".join(f"### {t}\n```text\n{x}\n```\n" for t, x in fields)
    shot_rows = []
    for name, pos in shots:
        data = open(os.path.join(repo, shot_dir, name), "rb").read() if repo else png(pos)
        shot_rows.append(f"| `{shot_dir}/{name}` | `{hashlib.sha256(data).hexdigest()}` | made by the test | en-US | "
                         f"{group} | {pos} |")
    text = f"""# Sample Camera {VERSION} ({BUILD}), iPhone: submission record

## Header
- App: {APP_NAME}
- App ID: {APP_ID}
- Platform: ios
- Version: {VERSION}
- Build: {BUILD}
- Store country: us
- Languages: en-US
- First version: yes
- Status: draft

## App-level items
| Item | Value | Last proved | Source |
|---|---|---|---|
| App Privacy | Data Not Collected | {TODAY} | a picture |
| Age rating | 4+ | {TODAY} | a picture |
| Trader status | trader | {TODAY} | a picture |
| Regional declarations | none | {TODAY} | a picture |
| Accessibility | not set (voluntary) | {TODAY} | a picture |

## Purchases
| Product ID | Price (US$) | Words that name it |
|---|---|---|
{purchases}

## Web pages
| Page | URL |
|---|---|
| Marketing | https://example.com/cam/ |
| Support | https://example.com/cam/support |
| Privacy policy | https://example.com/cam/privacy |

## Fields

{body}
## Apple quotes
| ID | Quote | Source | Read |
|---|---|---|---|

## Claims
| ID | Claim | Source | Proof |
|---|---|---|---|
| C1 | records both cameras | code | a test |

## Sentence map
| Field | Sentence | Claim | Allowed by |
|---|---|---|---|
{chr(10).join(rows)}

## Screenshots
| File | SHA-256 | Captured by | Language | Display | Position |
|---|---|---|---|---|---|
{chr(10).join(shot_rows)}
{extra}
"""
    rec = sc.Record("x.md", text)
    fp = sc.fingerprint(sc.record_texts(rec))
    text += f"\n## App Review check\n| Verdict | Date | Fingerprint | Report |\n|---|---|---|---|\n| READY | {TODAY} | {fp} | a report |\n"
    text += overrides
    if sending:
        code = sc.send_code(sc.send_set_bytes(sc.Record("x.md", text)))[:sc.SEND_CODE_SHOWN]
        text += (f"\n## Sending\n| Command | Date | Owner's words | Send code |\n|---|---|---|---|\n"
                 f"| submit | {TODAY} | \"both yes please\" | {code} |\n")
    return text


class Env:
    """One sample repository, keychain, manifest, stand-in and set of files for a test case."""

    def __init__(self, name, key, test_bin, check_path=None, seed_version=None, app_ids=(APP_ID,), folder=None):
        self.dir = os.path.join(WORK, name)
        os.makedirs(self.dir)
        self.repo = os.path.join(self.dir, "repo")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        os.makedirs(os.path.join(self.repo, "Store", "shots"))
        os.makedirs(os.path.join(self.repo, "Store", "submissions", VERSION))
        for i in (1, 2, 3):
            open(os.path.join(self.repo, "Store", "shots", f"{i}.png"), "wb").write(png(i))
        self.record = os.path.join(self.repo, "Store", "submissions", VERSION, "ios.md")
        self.write_record()
        self.write_decided()
        self.pages = os.path.join(self.dir, "pages")
        os.makedirs(self.pages)
        for url in ("https://example.com/cam/", "https://example.com/cam/support", "https://example.com/cam/privacy"):
            n = re.sub(r"[^A-Za-z0-9]+", "_", url).strip("_") + ".html"
            open(os.path.join(self.pages, n), "w").write("<html><body><p>Record both cameras.</p></body></html>")
        self.lookup = os.path.join(self.dir, "lookup.json")
        json.dump({"price": 2.99, "formattedPrice": "$2.99", "version": "1.5"}, open(self.lookup, "w"))
        self.check = check_path or os.path.join(TOOLS, "submission_check.py")
        self.manifest = os.path.join(self.dir, "manifest.json")
        csha = hashlib.sha256(open(self.check, "rb").read()).hexdigest()
        json.dump({"commit": "test", "tool_sha256": "test", "check_sha256": csha,
                   "apps": {i: folder or self.repo for i in app_ids}},
                  open(self.manifest, "w"))
        self.keychain = os.path.join(self.dir, "test.keychain-db")
        self.pw = hashlib.sha256(os.urandom(16)).hexdigest()[:24]  # made up for this test
        kc(["create", self.keychain], self.pw)
        self.key_pem, self.key_pub = key
        self.bin = test_bin
        self.state = standin.State(APP_ID, APP_NAME, KEY_ID, self.key_pub, self.dir)
        self.state.add_info("READY_FOR_DISTRIBUTION", {"en-US": {"name": "Sample Camera", "subtitle": "Old subtitle",
                                                                 "privacyPolicyUrl": "https://example.com/cam/privacy"}})
        self.state.add_build(VERSION, BUILD)
        if seed_version:
            seed_version(self.state)
        self.srv, self.port = standin.serve(self.state)

    def write_record(self, **kw):
        open(self.record, "w").write(record_text(repo=self.repo, **kw))

    def write_decided(self, name="Sample Camera", subtitle="Front and Back", price="US$2.99", commit=True, extra=()):
        """What Owner decided, as the sample record and the store's price have it."""
        os.makedirs(os.path.join(self.repo, "features"), exist_ok=True)
        rows = [sc.decided_row("name", name, "all", date=TODAY), sc.decided_row("subtitle", subtitle, "en", date=TODAY),
                sc.decided_row("app price", price, date=TODAY), *extra]
        open(os.path.join(self.repo, "features", "DECIDED.md"), "w").write(sc.decided_list(rows))
        if commit:
            git(self.repo, "add", "features/DECIDED.md")
            git(self.repo, "commit", "-q", "-m", "What Owner decided")

    def store_key(self, trusted=None, name="A", extra=None):
        """An individual key's item (no issuer); extra adds fields, as an old team-key item had."""
        kc(["unlock", self.keychain], self.pw)
        payload = json.dumps(dict({"key_id": KEY_ID, "pem": self.key_pem}, **(extra or {}))).encode()
        r = kc(["add", self.keychain, name, trusted or self.bin], self.pw, data=payload)
        kc(["lock", self.keychain], self.pw)
        return r

    def env(self, extra=None):
        e = {"PATH": "/usr/bin:/bin", "HOME": os.path.expanduser("~"), "TERM": "xterm", "LANG": "en_US.UTF-8",
             "STORE_SEND_STANDIN_PORT": str(self.port), "STORE_SEND_TEST_KEYCHAIN": self.keychain,
             "STORE_SEND_TEST_MANIFEST": self.manifest, "STORE_SEND_TEST_CHECK": self.check,
             "STORE_SEND_TEST_REPO_CHECK": self.check,
             "STORE_SEND_TEST_CHECK_ARGS": f"--lookup-json {self.lookup} --pages-dir {self.pages}"}
        e.update(extra or {})
        return e

    def run(self, args, answers=(), extra_env=None, binary=None, tty=True, timeout=60, full_env=None):
        """Runs the tool under a pseudo-terminal, typing answers to prompts as Owner would."""
        binary = binary or self.bin
        env = full_env or self.env(extra_env)
        if not tty:
            r = subprocess.run([binary] + args, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout)
            return r.returncode, (r.stdout + r.stderr).decode(errors="replace")
        return pty_run([binary] + args, env, answers, timeout=timeout)

    def unlock_answer(self):
        return ("password to unlock", self.pw)

    def submit(self, extra_args=("--stop-before-review",), typed=VERSION, extra_env=None, binary=None):
        return self.run(["submit", "--record", self.record] + list(extra_args),
                        answers=[self.unlock_answer(), ("Type the version", typed)], extra_env=extra_env, binary=binary)

    def close(self):
        self.srv.shutdown()


def kc(args, pw, data=None):
    r = subprocess.run([KCTOOL] + args, input=data, env={"KC_PW": pw, "PATH": "/usr/bin:/bin"}, capture_output=True)
    return r.returncode, r.stdout.decode().strip()


def writes(e):
    return [w for w in e.state.writes]


def no_secret(text, e):
    body = "".join(e.key_pem.splitlines()[1:-1])
    bad = [s for s in (body[:24], body[-24:], KEY_ID, ISSUER, "Bearer", "/upload/", "eyJ") if s and s in text]
    return bad


# ---------------------------------------------------------------- the cases

def main():
    global KCTOOL
    print(f"store-send tests in {WORK}")
    test_bin, prod_bin, KCTOOL = (os.path.join(WORK, n) for n in ("store-send-test", "store-send-prod", "kctool"))
    build(test_bin, ["STANDIN"])
    build(prod_bin)
    build(KCTOOL, sources=[os.path.join(HERE, "kctool.swift")])
    key = make_key()
    prod_bytes = open(prod_bin, "rb").read()
    expect("the production build holds no test marker (127.0.0.1, STANDIN, http://, the test variables)",
           not any(m in prod_bytes for m in (b"127.0.0.1", b"STANDIN", b"http://", b"STORE_SEND_TEST")))
    expect("the test build does (so the scan can tell them apart)", b"STANDIN" in open(test_bin, "rb").read())

    # A good send, stopping before review: a new version made only after the typed version.
    e = Env("good-stop", key, test_bin)
    e.store_key()
    code, out = e.submit(["--stop-before-review"])
    vs = list(e.state.versions.values())
    loc = next((l for l in e.state.vlocs.values()), {})
    expect("a good send, stopping before review: exit 0", code == 0, out[-1500:])
    expect("… the confirm screen shows the new version and the code's 16 characters",
           "NEW: created, Manually release" in out and re.search(r"send code [0-9a-f]{16}\b", out) is not None, out[-1500:])
    expect("… the version was created only after the typed version",
           out.find("<<answered>>", out.find("Type the version")) < out.find("Done:") and len(vs) == 1
           and vs[0]["releaseType"] == "MANUAL")
    expect("… the stand-in holds the send set (texts, notes, screenshots in order) and no build is chosen",
           loc.get("promotionalText") == "Record both cameras at once." and loc.get("description") == "Two cameras.\nOne video."
           and any(r.get("notes") == "Tap record to film with both cameras." for r in e.state.review.values())
           and vs[0]["build"] is None
           and [e.state.images[p["image"]]["referenceName"][-64:] for p in sorted(
               e.state.placements.values(), key=lambda p: p["pos"])] ==
           [hashlib.sha256(png(1)).hexdigest(), hashlib.sha256(png(2)).hexdigest()])
    expect("… the app information written is the editable one, never the live one",
           not any(w[0] == "LIVE-INFO-WRITE" for w in e.state.writes))
    expect("… no review submission and no build request: nothing under /relationships/ or reviewSubmission",
           not e.state.submissions and not any("relationships" in w[1] or "reviewSubmission" in w[1] or "build" in w[1].lower()
                                               for w in e.state.writes), str(e.state.writes))
    last = [l.strip() for l in out.splitlines() if l.strip()][-1] if out.strip() else ""
    expect("… the confirm screen and the final line name the build Owner chooses and the Submit he clicks",
           last == DONE_LINE and out.find(DONE_LINE) < out.find("Type the version"), last)
    runs = [f for f in os.listdir(os.path.dirname(e.record)) if f.startswith("sent-")]
    expect("… a run file is written", len(runs) == 1)
    run_text = open(os.path.join(os.path.dirname(e.record), runs[0])).read() if runs else ""
    expect("… nothing printed or written holds the key, key ID, issuer ID, a sign-in or an upload address",
           not no_secret(out + run_text, e), str(no_secret(out + run_text, e)))
    expect("… every sign-in the stand-in saw verified (ES256, kid, sub user, no iss, aud, two-minute life)",
           not e.state.tokens_bad and len(e.state.requests) > 0,
           str(e.state.tokens_bad[:3]))

    # The re-run: placements reconciled, never added on top; then a new order.
    n_before = len(e.state.placements)
    code, out = e.submit(["--stop-before-review"])
    expect("a re-run of the same record changes nothing and adds no placement",
           code == 0 and len(e.state.placements) == n_before and "No changes" in out, out[-800:])
    e.write_record(shots=(("2.png", 1), ("1.png", 2), ("3.png", 3)))
    code, out = e.submit(["--stop-before-review"])
    order = [e.state.images[p["image"]]["referenceName"][-64:] for p in sorted(e.state.placements.values(), key=lambda p: p["pos"])]
    expect("a new order and a third screenshot: three placements, in the new order",
           code == 0 and order == [hashlib.sha256(png(i)).hexdigest() for i in (2, 1, 3)], out[-800:])
    e.write_record(shots=(("3.png", 1),))
    code, out = e.submit(["--stop-before-review"])
    expect("dropping two screenshots deletes their placements", code == 0 and len(e.state.placements) == 1, out[-500:])
    e.close()

    # submit without --stop-before-review: refused before the key is read; nothing asked, nothing sent.
    e = Env("no-submit", key, test_bin)
    e.store_key()
    code, out = e.submit(extra_args=())
    expect("submit without --stop-before-review: refused before the key is read, no request at all",
           code != 0 and "fills in and stops" in out and "password to unlock" not in out and not e.state.requests
           and not e.state.submissions, out[-600:])
    e.close()

    # A stored team key (an issuer of any kind): refused before anything is signed or sent.
    for label, extra in (("an issuer", {"issuer_id": ISSUER}), ("an empty issuer", {"issuer_id": ""}),
                         ("a null issuer", {"issuer_id": None})):
        e = Env("team-" + label.replace(" ", "-"), key, test_bin)
        e.store_key(extra=extra)
        code, out = e.submit()
        expect(f"a stored team-key item ({label}): refused at gate 5, no request at all",
               code != 0 and "team key" in out and not e.state.requests, out[-500:])
        e.close()

    # The stand-in's own sign-in check, on tokens made here: an individual key's token passes, a team key's doesn't.
    check_standin_tokens(key)

    # The write list: requests off the list, or with ids this run didn't read for the record's app, never leave the tool.
    check_write_list(key, test_bin)

    # Every gate refuses, and the stand-in logs no write.
    def refusal(name, prepare, expect_text, run=None, **envkw):
        e = Env("gate-" + re.sub(r"\W+", "-", name)[:40], key, test_bin, **envkw)
        e.store_key()
        extra = prepare(e) or {}
        code, out = run(e) if run else e.submit(extra_env=extra.get("env"), binary=extra.get("binary"),
                                                  typed=extra.get("typed", VERSION))
        expect(f"refused: {name}", code != 0 and re.search(expect_text, out) is not None and not writes(e),
               f"code {code}, writes {writes(e)[:3]}: " + out[-700:])
        e.close()

    refusal("no terminal", lambda e: None, r"gate 1",
            run=lambda e: e.run(["submit", "--record", e.record, "--stop-before-review"], tty=False))
    refusal("a stray variable in the environment", lambda e: {"env": {"SOME_TOOL_SETTING": "1"}}, r"gate 2 \(environment\)")
    refusal("CFNETWORK_DIAGNOSTICS set", lambda e: {"env": {"CFNETWORK_DIAGNOSTICS": "3"}}, r"gate 2")

    def unhardened(e):
        b = os.path.join(e.dir, "plain")
        shutil.copy(test_bin, b)
        subprocess.run(["/usr/bin/codesign", "-s", "-", "-f", b], capture_output=True, check=True)
        e.store_key(trusted=b)
        return {"binary": b}
    refusal("a copy not signed with hardened runtime", unhardened, r"gate 2 \(signature\)")

    def newer_check(e):
        other = os.path.join(e.dir, "repo-check.py")
        open(other, "w").write(open(e.check).read() + "\n# changed\n")
        return {"env": {"STORE_SEND_TEST_REPO_CHECK": other}}
    refusal("a newer check in the repository", newer_check, r"gate 3")

    def override(e):
        e.write_record(overrides="\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
                                 f"| `drift | description` | a reason | \"go ahead anyway\" | {TODAY} |\n")
    refusal("a record with an override", override, r"gate 4")
    refusal("no approval line", lambda e: e.write_record(sending=False), r"gate 4")
    refusal("a typed answer other than the version", lambda e: {"typed": "yes"}, r"gate 10")
    refusal("an App ID not on the list", lambda e: None, r"app list", app_ids=("999",))

    def key_cant_reach(e):
        e.state.app_id = "555"  # Apple answers 404 for the record's app
    refusal("a key whose first call gets 404 for the record's app", key_cant_reach, r"app check")
    refusal("Apple answering with another app's id", lambda e: setattr(e.state, "other_app", True), r"app check")

    # What Owner decided, and the app's own repository (24 Nov 2026).
    refusal("a name that isn't what Owner decided", lambda e: e.write_decided(name="Sample Pro Camera"),
            r"decided \| name \(en-US\)")
    refusal("a subtitle that isn't what Owner decided", lambda e: e.write_decided(subtitle="Both Sides"),
            r"decided \| subtitle \(en-US\)")
    refusal("a price that isn't what Owner decided", lambda e: e.write_decided(price="Free"), r"decided \| app price")
    refusal("a list changed to match but not committed", lambda e: e.write_decided(commit=False, name="Sample Camera",
            price="US$2.99", extra=["| subtitle | de | Kamera | \"yes\" | %s |" % TODAY]), r"isn't the committed one")
    refusal("no list of what Owner decided", lambda e: (git(e.repo, "rm", "-q", "features/DECIDED.md"),
            git(e.repo, "commit", "-q", "-m", "gone"))[0], r"no list")

    def escape(e):
        e.write_decided(name="Sample\x1b[2JCamera")
    e = Env("gate-escape", key, test_bin)
    e.store_key()
    escape(e)
    code, out = e.submit()
    expect("refused: a terminal escape in the list, never shown raw", code != 0 and "gate 4" in out
           and "Sample\x1b" not in out and not writes(e), out[-400:])
    e.close()
    other = os.path.join(WORK, "another-project")
    os.makedirs(other)
    refusal("a record outside its app's own repository", lambda e: None, r"app list.*must be in", folder=other)
    refusal("an app whose repository is gone", lambda e: None, r"app list.*must be in", folder=os.path.join(WORK, "nowhere"))

    def worktree(e):
        git(e.repo, "add", "-A")
        git(e.repo, "commit", "-q", "-m", "all")
        wt = os.path.join(e.repo, "wt")
        git(e.repo, "worktree", "add", "-q", wt)
        e.record = e.record.replace(e.repo, wt)
    refusal("a record in a worktree of the app's repository", worktree, r"isn't a repository's own folder")

    def linked(e):
        link = os.path.join(e.dir, "link")
        os.symlink(e.repo, link)
        e.record = e.record.replace(e.repo, link)
    refusal("a record reached by a link", linked, r"real path")

    def dotted(e):
        inner = os.path.join(e.repo, "X")
        os.makedirs(inner)
        git(inner, "init", "-q", "-b", "main")
        os.symlink(os.path.join(e.dir), os.path.join(e.repo, "out"))
        e.record = e.record.replace(e.repo, os.path.join(e.repo, "out", "..", os.path.basename(e.dir), "repo"))
    refusal("a record reached through '..' and a link", dotted, r"real path")

    def pointer(e):
        git(e.repo, "add", "-A")
        git(e.repo, "commit", "-q", "-m", "all")
        os.rename(os.path.join(e.repo, ".git"), os.path.join(e.dir, "elsewhere.git"))
        open(os.path.join(e.repo, ".git"), "w").write("gitdir: " + os.path.join(e.dir, "elsewhere.git") + "\n")
    refusal("a repository folder that points to another", pointer, r"isn't a repository's own folder")

    def on_sale(s):
        s.add_version(VERSION, "READY_FOR_SALE", "MANUAL", {"en-US": {"description": "x"}})
    refusal("a version already READY_FOR_SALE", lambda e: None, r"gate 7", seed_version=on_sale)

    def purchase(e):
        fields = FIELDS + [("Purchase display name: com.example.pro (en-US)", "Pro Pack"),
                           ("Purchase description: com.example.pro (en-US)", "Adds extra filters.")]
        e.write_record(fields=fields, purchases="| com.example.pro | 4.99 | Pro Pack |")
        e.write_decided(extra=[sc.decided_row("purchase price com.example.pro", "US$4.99", date=TODAY)])
        e.state.purchases["com.example.pro"] = "WAITING_FOR_REVIEW"
        # The record is complete, so gate 4 passes; App Store Connect's state stops it.
        pre = subprocess.run(["/usr/bin/python3", "-I", e.check, "--strict", "--record", e.record, "--repo-root", e.repo,
                              "--lookup-json", e.lookup, "--pages-dir", e.pages], capture_output=True, text=True)
        assert pre.returncode == 0, pre.stdout[-800:]
    refusal("a purchase that isn't approved (gate 4 passes; App Store Connect's state stops it)", purchase, r"gate 6")

    def state_changed(e):
        e.state.groups = ["MAC_PROFILE"]  # the display group isn't Apple's any more
    refusal("Apple's state no longer matching the record (display group)", state_changed, r"gate 6")

    # A check that passes whatever the pictures are, so the swap happens after it: the tool hashes them again itself.
    blind = os.path.join(WORK, "blind_check.py")
    src = open(os.path.join(TOOLS, "submission_check.py"), encoding="utf-8").read()
    assert src.count("def check_screenshots(rec, res, root):\n") == 1
    open(blind, "w", encoding="utf-8").write(src.replace("def check_screenshots(rec, res, root):\n",
                                                         "def check_screenshots(rec, res, root):\n    return\n"))

    def swapped(e):
        open(os.path.join(e.repo, "Store", "shots", "1.png"), "wb").write(png(9))
    refusal("a screenshot swapped after the check", swapped, r"changed after the check", check_path=blind)

    # The leak sweep: every app the key reaches, never an email address, a run file.
    e = Env("sweep", key, test_bin)
    e.store_key()
    code, out = e.run(["look", "--all-apps", "--record", e.record], answers=[e.unlock_answer()])
    runs = [f for f in os.listdir(os.path.dirname(e.record)) if f.endswith("look-all-apps.md")]
    expect("look --all-apps: every app the key reaches (on the list or not), counts only, a run file, no write",
           code == 0 and "Apps the key reaches: 2" in out and "1111111111" in out and "(not on the list)" in out
           and "@" not in out and len(runs) == 1 and not writes(e), out[-800:])
    expect("… every read it makes is on the tool's list (nothing shows \"can't see\" against the stand-in)",
           code == 0 and "can't see" not in out and "can't list" not in out, out[-800:])
    code, out = e.run(["look", "--record", e.record], answers=[e.unlock_answer()])
    expect("look: sends nothing and names the build for Owner to choose (never a difference the tool would make)",
           code == 0 and "Build: not chosen yet. " + DONE_LINE in out and "  build:" not in out and not writes(e), out[-800:])
    e.close()

    # The confirm screen never cuts a line: a change after character 300 of a long line is shown.
    long_old = "Film what is in front of you and your face at the same time, " * 6 + "and keep the old ending."
    long_new = "Film what is in front of you and your face at the same time, " * 6 + "and keep a quietly changed ending."
    e = Env("long-line", key, test_bin, seed_version=lambda s: (
        s.add_version(VERSION, "PREPARE_FOR_SUBMISSION", "MANUAL", {"en-US": {"description": long_old}}),
        s.add_info("PREPARE_FOR_SUBMISSION", {"en-US": {"name": "Sample Camera"}})))
    e.store_key()
    fields = [(t, long_new if t.startswith("Description") else x) for t, x in FIELDS]
    e.write_record(fields=fields)
    code, out = e.run(["submit", "--record", e.record, "--stop-before-review"],
                      answers=[e.unlock_answer(), ("Type the version", "no")])
    expect("the confirm screen shows a change after character 300 of a long line, in full",
           "a quietly changed ending." in out and "the old ending." in out and not writes(e), out[-600:])
    e.close()

    # The keychain's lock settings changed while it was open: refused.
    e = Env("lock-settings", key, test_bin)
    kc(["destroy", e.keychain], e.pw)
    kc(["create", e.keychain, "0", "300"], e.pw)  # lock on sleep turned off
    e.store_key()
    code, out = e.submit()
    expect("lock on sleep turned off: refused at gate 5, nothing written",
           code != 0 and "lock settings" in out and not writes(e), out[-400:])
    e.close()

    # The keychain already unlocked: the run still locks it and asks for the passphrase.
    e = Env("already-unlocked", key, test_bin)
    e.store_key()
    kc(["unlock", e.keychain], e.pw)
    code, out = e.submit(["--stop-before-review"])
    expect("the keychain already open: the run still asks for the passphrase", code == 0 and "<<answered>>" in out
           and out.find("password to unlock") >= 0, out[-600:])
    kc_state = subprocess.run([KCTOOL, "read", e.keychain, "A"], env={"PATH": "/usr/bin:/bin"}, capture_output=True).stdout.decode().strip()
    expect("… and leaves it locked (another program's read refused)", kc_state != "0", kc_state)
    e.close()

    # Failure paths.
    def failing(name, prepare, expect_text, check):
        e = Env("fail-" + re.sub(r"\W+", "-", name)[:40], key, test_bin)
        e.store_key()
        prepare(e)
        code, out = e.submit()
        runs = [f for f in os.listdir(os.path.dirname(e.record)) if f.startswith("sent-")]
        expect(f"failure path: {name}", code != 0 and re.search(expect_text, out) is not None and check(e) and runs,
               f"code {code}, runs {runs}: " + out[-800:])
        e.close()

    for status, apple_code in ((409, "STATE_ERROR"), (422, "ENTITY_ERROR"), (403, "FORBIDDEN_ERROR"),
                               (401, "NOT_AUTHORIZED"), (400, "PARAMETER_ERROR"), (429, "RATE_LIMIT_EXCEEDED")):
        failing(f"Apple refuses a change mid-way ({status})",
                lambda e, s=status, c=apple_code: e.state.fail.__setitem__(("POST", "/v1/appStoreReviewDetails"), (s, c)),
                r"Apple|refused", lambda e: not e.state.submissions)
    failing("a screenshot ends FAILED", lambda e: setattr(e.state, "image_fail", True), r"FAILED",
            lambda e: not e.state.placements and not any(i["state"] == "FAILED" for i in e.state.images.values())
            and not e.state.submissions)
    refusal("an app with a submission already waiting for review",
            lambda e: e.state.submissions.__setitem__("sub-1", {"state": "WAITING_FOR_REVIEW", "items": []}), r"gate 7")

    # (a read-back difference: the stand-in answers 200 to the PATCH but stores nothing)
    def seeded(s):
        s.add_version(VERSION, "PREPARE_FOR_SUBMISSION", "MANUAL", {"en-US": {"description": "Old."}})
        s.add_info("PREPARE_FOR_SUBMISSION", {"en-US": {"name": "Sample Camera"}})
    e = Env("fail-readback", key, test_bin, seed_version=seeded)
    e.store_key()
    e.state.fail[("PATCH", r"/v1/appStoreVersionLocalizations/[^/]+")] = (200, "ignored")
    code, out = e.submit()
    expect("failure path: the read-back differs: no submit, and the run file lists the difference",
           code != 0 and "Read-back differs" in out and not e.state.submissions, out[-800:])
    e.close()

    check_setup(key, test_bin)

    # The keychain: no window for the tool; others refused; a planted item refused; others can't delete.
    e = Env("keychain", key, test_bin)
    e.store_key()
    kc(["unlock", e.keychain], e.pw)
    other = subprocess.run([KCTOOL, "read", e.keychain, "A"], env={"PATH": "/usr/bin:/bin"}, capture_output=True).stdout.decode().strip()
    expect("another program reading the tool's item while the keychain is open: refused, no window", other == "-25293", other)
    deleted = subprocess.run([KCTOOL, "delete", e.keychain, "A"], env={"PATH": "/usr/bin:/bin"}, capture_output=True).stdout.decode().strip()
    expect("another program deleting the tool's item: refused", deleted != "0", deleted)
    kc(["lock", e.keychain], e.pw)
    e.store_key(name="B")  # a planted second item that names the tool
    code, out = e.submit()
    expect("a planted second item that trusts the tool: refused", code != 0 and "more than one item" in out and not writes(e),
           out[-500:])
    e.close()

    # The re-bind, as install.sh runs it, through two reinstalls in a row (three builds, each its own code).
    e = Env("rebind", key, test_bin)
    final = os.path.join(e.dir, "libexec", "store-send")
    staged = os.path.join(e.dir, "libexec", ".staging", "store-send")
    os.makedirs(os.path.dirname(staged))
    shutil.copy(test_bin, final)
    e.store_key(trusted=final, name="A")
    names_seen = []
    for i, opt in enumerate(("-Onone", "-Osize")):
        b = os.path.join(e.dir, f"build{i}")
        r = subprocess.run([SWIFTC, opt, "-swift-version", "5", "-sdk", SDK, "-D", "STANDIN", "-o", b] +
                           sorted(os.path.join(TOOL_DIR, "Sources", f) for f in os.listdir(os.path.join(TOOL_DIR, "Sources"))),
                           env={"PATH": "/usr/bin:/bin", "HOME": WORK, "TMPDIR": WORK}, capture_output=True)
        subprocess.run(["/usr/bin/codesign", "-s", "-", "-o", "runtime", "-f", b], capture_output=True, check=True)
        shutil.copy(b, staged)
        code, out = e.run(["rebind", "--to", staged], answers=[e.unlock_answer()], binary=final)
        names = kc(["names", e.keychain], e.pw)[1]
        names_seen.append(names)
        os.replace(staged, final)
        expect(f"re-bind {i + 1}: one passphrase, the staged copy reads its new item, the old item is deleted",
               code == 0 and "deleted" in out and names in ("A", "B"), f"names {names}: " + out[-600:])
    code, out = e.submit(["--stop-before-review"], binary=final)
    expect("after two reinstalls the installed copy still reads its key and sends", code == 0 and names_seen[0] != names_seen[1],
           out[-500:])
    e.close()

    # Hardening: an injected library doesn't run in the production build.
    dylib_src = os.path.join(WORK, "inject.c")
    open(dylib_src, "w").write('#include <stdio.h>\n#include <stdlib.h>\n__attribute__((constructor)) static void f(void)'
                               '{ FILE *x = fopen(getenv("MARK"), "w"); if (x) { fputs("ran", x); fclose(x); } }\n')
    dylib = os.path.join(WORK, "inject.dylib")
    subprocess.run(["/usr/bin/clang", "-dynamiclib", "-o", dylib, dylib_src], capture_output=True, check=True)
    mark = os.path.join(WORK, "inject-ran")
    subprocess.run([prod_bin, "look", "--all-apps"], env={"DYLD_INSERT_LIBRARIES": dylib, "MARK": mark,
                                                          "PATH": "/usr/bin:/bin"}, capture_output=True, timeout=30)
    expect("an injected library is ignored by the hardened production build", not os.path.exists(mark))
    e = Env("dyld-test-build", key, test_bin)
    e.store_key()
    mark2 = os.path.join(WORK, "inject-ran-2")
    code, out = e.submit(["--stop-before-review"], extra_env={"DYLD_INSERT_LIBRARIES": dylib, "MARK": mark2})
    expect("with DYLD_INSERT_LIBRARIES set, the library never runs inside the tool (dyld drops it for hardened code)",
           not os.path.exists(mark2), out[-400:])
    e.close()
    code, out = pty_run([prod_bin, "look", "--all-apps"], {"PATH": "/usr/bin:/bin", "HOME": os.path.expanduser("~"),
                                                            "TERM": "xterm", "LANG": "en_US.UTF-8"}, [], timeout=30)
    expect("the production build run from a folder Owner owns refuses at start (not the installed copy)",
           code != 0 and "installed copy" in out, out[-300:])

    shutil.rmtree(WORK, ignore_errors=True)
    print("store-send tests: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)})"))
    return 0 if not FAILED else 1


# ---------------------------------------------------------------- the individual key, the write list, setup

def sign_es256(pem, data):
    """A raw r||s ES256 signature over data, made with /usr/bin/openssl (the made-up test key)."""
    d = tempfile.mkdtemp(dir=WORK)
    kp = os.path.join(d, "k")
    open(kp, "w").write(pem)
    der = subprocess.run([OPENSSL, "dgst", "-sha256", "-sign", kp], input=data, capture_output=True, check=True).stdout
    shutil.rmtree(d)
    # DER SEQUENCE { INTEGER r, INTEGER s } to 64 raw bytes
    i = 2 if der[1] < 0x80 else 3
    out = b""
    for _ in range(2):
        n = der[i + 1]
        out += der[i + 2:i + 2 + n].lstrip(b"\x00").rjust(32, b"\x00")
        i += 2 + n
    return out


def token(pem, payload, header=None):
    def b64(b):
        return standin.base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    h = b64(json.dumps(header or {"alg": "ES256", "kid": KEY_ID, "typ": "JWT"}).encode())
    p = b64(json.dumps(payload).encode())
    return f"{h}.{p}." + b64(sign_es256(pem, f"{h}.{p}".encode()))


def check_standin_tokens(key):
    pem, pub = key
    st = standin.State(APP_ID, APP_NAME, KEY_ID, pub, WORK)
    now = int(time.time())
    good = {"sub": "user", "iat": now, "exp": now + 120, "aud": "appstoreconnect-v1"}
    cases = [("sub user, no iss (an individual key)", good, None),
             ("iss instead of sub (a team key)", {"iss": ISSUER, "iat": now, "exp": now + 120, "aud": "appstoreconnect-v1"},
              "bad payload"),
             ("both sub and iss", dict(good, iss=ISSUER), "bad payload"),
             ("sub other than user", dict(good, sub="someone"), "bad payload"),
             ("a life over two minutes", dict(good, exp=now + 1200), "bad life")]
    for label, payload, want in cases:
        why = st.check_token("Bearer " + token(pem, payload))
        ok = why is None if want is None else (why or "").startswith(want)
        expect(f"the stand-in's sign-in check: {label}: " + ("accepted" if want is None else "refused"), ok, str(why))


def check_write_list(key, test_bin):
    def seeded(s):
        s.add_version(VERSION, "PREPARE_FOR_SUBMISSION", "AFTER_APPROVAL", {"en-US": {"description": "Old."}})
        s.add_info("PREPARE_FOR_SUBMISSION", {"en-US": {"name": "Sample Camera"}})
        # Another version's language and the version itself: ids this run never reads for the record's app.
        s.other_vid = s.add_version("9.9", "PREPARE_FOR_SUBMISSION", "MANUAL", {"en-US": {"description": "Other."}})
    e = Env("write-list", key, test_bin, seed_version=seeded)
    e.store_key()
    other_vid = e.state.other_vid
    other_loc = next(k for k, l in e.state.vlocs.items() if l["version"] == other_vid)
    live_info = next(k for k, i in e.state.infos.items() if i["state"] == "READY_FOR_DISTRIBUTION")
    live_loc = next(k for k, l in e.state.ilocs.items() if l["info"] == live_info)
    manual = {"data": {"type": "appStoreVersions", "id": "{vid}", "attributes": {"releaseType": "MANUAL"}}}
    probes = [
        ("a build relationship on an allowed PATCH", "PATCH", "/v1/appStoreVersions/{vid}",
         {"data": {"type": "appStoreVersions", "id": "{vid}", "attributes": {"releaseType": "MANUAL"},
                   "relationships": {"build": {"data": {"type": "builds", "id": "{build}"}}}}}),
        ("choosing the build", "PATCH", "/v1/appStoreVersions/{vid}/relationships/build",
         {"data": {"type": "builds", "id": "{build}"}}),
        ("a new version with a build", "POST", "/v1/appStoreVersions",
         {"data": {"type": "appStoreVersions", "attributes": {"platform": "IOS", "versionString": "1.7", "releaseType": "MANUAL"},
                   "relationships": {"app": {"data": {"type": "apps", "id": "{app}"}},
                                     "build": {"data": {"type": "builds", "id": "{build}"}}}}}),
        ("a review submission", "POST", "/v1/reviewSubmissions",
         {"data": {"type": "reviewSubmissions", "attributes": {"platform": "IOS"},
                   "relationships": {"app": {"data": {"type": "apps", "id": "{app}"}}}}}),
        ("a review submission item", "POST", "/v1/reviewSubmissionItems",
         {"data": {"type": "reviewSubmissionItems",
                   "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": "{vid}"}}}}}),
        ("a language id of another version (another app's)", "PATCH", f"/v1/appStoreVersionLocalizations/{other_loc}",
         {"data": {"type": "appStoreVersionLocalizations", "id": other_loc, "attributes": {"description": "x"}}}),
        ("a new language on another version (another app's)", "POST", "/v1/appStoreVersionLocalizations",
         {"data": {"type": "appStoreVersionLocalizations", "attributes": {"locale": "de-DE"},
                   "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": other_vid}}}}}),
        ("the live app information", "PATCH", f"/v1/appInfoLocalizations/{live_loc}",
         {"data": {"type": "appInfoLocalizations", "id": live_loc, "attributes": {"subtitle": "x"}}}),
        ("a release type other than Manually", "PATCH", "/v1/appStoreVersions/{vid}",
         {"data": {"type": "appStoreVersions", "id": "{vid}", "attributes": {"releaseType": "AFTER_APPROVAL"}}}),
        ("a query on a write", "PATCH", "/v1/appStoreVersions/{vid}?include=build", manual),
        ("a lower-case method", "patch", "/v1/appStoreVersions/{vid}", manual),
        ("a path with ..", "PATCH", "/v1/appStoreVersions/../reviewSubmissions/{vid}", manual),
        ("an attribute outside the list", "PATCH", "/v1/appStoreVersionLocalizations/{loc}",
         {"data": {"type": "appStoreVersionLocalizations", "id": "{loc}", "attributes": {"copyright": "x"}}}),
        ("an image this run didn't create", "PATCH", "/v1/appAssetLibraryImages/{vid}",
         {"data": {"type": "appAssetLibraryImages", "id": "{vid}", "attributes": {"uploaded": True}}}),
        ("a placement this run didn't read", "DELETE", f"/v1/appAssetLibraryPlacements/{other_loc}", None),
        ("a /v2/ write", "PATCH", "/v2/appAvailabilities/{app}", {"data": {"type": "appAvailabilities", "id": "{app}"}}),
        ("an in-app purchase", "POST", "/v1/inAppPurchases", {"data": {"type": "inAppPurchases", "attributes": {}}}),
        ("a price schedule", "POST", "/v1/appPriceSchedules", {"data": {"type": "appPriceSchedules"}}),
        ("a read not on the list", "GET", "/v1/financeReports", None),
        ("a write path ending in a line break", "PATCH", "/v1/appStoreVersions/{vid}\n", manual),
        ("a write path ending in CR LF", "PATCH", "/v1/appStoreVersions/{vid}\r\n", manual),
        ("a read path ending in a line break", "GET", "/v1/certificates\n", None),
        ("a non-ASCII character in a path", "PATCH", "/v1/appStoreVersions/{vid}\u00e9", manual),
        ("a look-alike letter in a path", "PATCH", "/v1/appStoreVersion\u0455/{vid}", manual),
        ("allowed: the release option, Manually", "PATCH", "/v1/appStoreVersions/{vid}", manual),
        ("allowed: a text of the record's version", "PATCH", "/v1/appStoreVersionLocalizations/{loc}",
         {"data": {"type": "appStoreVersionLocalizations", "id": "{loc}", "attributes": {"description": "New."}}}),
    ]
    pf = os.path.join(e.dir, "probes.json")
    json.dump([{"method": m, "path": p, "body": b} for _, m, p, b in probes], open(pf, "w"))
    code, out = e.run(["standin-write-probe", "--record", e.record], answers=[e.unlock_answer()],
                      extra_env={"STORE_SEND_TEST_PROBES": pf})
    vid = next(k for k, v in e.state.versions.items() if v["versionString"] == VERSION)
    for i, (label, *_rest) in enumerate(probes):
        allowed = label.startswith("allowed:")
        line = next((l for l in out.splitlines() if l.startswith(f"probe {i}:")), "")
        ok = line == f"probe {i}: sent" if allowed else (
            line.startswith(f"probe {i}: refused:") and "isn't on store-send's list" in line and "nothing was sent" in line)
        expect(("the write list lets through " if allowed else "the write list refuses before sending: ") +
               label.replace("allowed: ", ""), code == 0 and ok, line or out[-600:])
    loc = next(k for k, l in e.state.vlocs.items() if l["version"] == vid)
    expect("… the stand-in saw only the two allowed writes",
           e.state.writes == [("PATCH", f"/v1/appStoreVersions/{vid}"), ("PATCH", f"/v1/appStoreVersionLocalizations/{loc}")],
           str(e.state.writes))
    e.close()


def check_setup(key, test_bin):
    def setup_case(name, prepare=None, key_name=None, kill_at=None, key_id=KEY_ID, pre_store=False, sig=signal.SIGTERM,
                   subfolder=False, ready=None, answer_all=False):
        e = Env("setup-" + name, key, test_bin)
        if pre_store:
            e.store_key()
        if prepare:
            prepare(e)
        holder = {}

        def save_key_file(text):
            m = re.search(r"save the file into:\s*\r?\n\s*(/private/tmp/store-send-setup\.\S+)", text)
            if m and "folder" not in holder:
                holder["folder"] = m.group(1)
                n = key_name or ("AuthKey_" + KEY_ID + "." + "p" + "8")
                open(os.path.join(m.group(1), n), "w").write(e.key_pem)
                if subfolder:  # as a browser's .download bundle would leave
                    os.makedirs(os.path.join(m.group(1), "AuthKey.download", "inner"))
                    open(os.path.join(m.group(1), "AuthKey.download", "inner", "part"), "w").write(e.key_pem)
            return m is not None
        answers = [e.unlock_answer(), ("The key's Key ID", key_id), ("Press Return", "")]
        if kill_at and not answer_all:
            answers = answers[:2]
        code, out = pty_run([e.bin, "setup", "--record", e.record], e.env(), answers, on_output=save_key_file,
                            signal_on=(kill_at, sig, ready or (lambda: True)) if kill_at else None)
        folder = holder.get("folder", "")
        names = kc(["names", e.keychain], e.pw)[1]
        e.close()
        return code, out, folder, names

    code, out, folder, names = setup_case("good")
    body = "".join(key[0].splitlines()[1:-1])
    leaked = [x for x in (body[:24], body[-24:], "Bearer", "eyJ", "/upload/") if x in out]
    expect("setup (each signing call 403): exit 0, key stored, the file and folder gone",
           code == 0 and folder and not os.path.exists(folder) and names == "A", out[-1000:])
    expect("… it asks for an individual key and never for an Issuer ID",
           "Individual API" in out and "Issuer" not in out and "Team Keys" not in out, out[-1000:])
    expect("… only status codes printed: certificates, bundle IDs and profiles each HTTP 403",
           "Certificates call: HTTP 403. Bundle IDs call: HTTP 403. Profiles call: HTTP 403." in out and not leaked,
           str(leaked) + out[-600:])
    expect("… the Key ID appears only where Owner typed it (the file name is never printed)", out.count(KEY_ID) == 1, out[-600:])

    for path, status in (("/v1/certificates", 200), ("/v1/bundleIds", 200), ("/v1/profiles", 200), ("/v1/certificates", 401)):
        code, out, folder, names = setup_case(f"{path.split('/')[-1]}-{status}",
                                              prepare=lambda e, p=path, s=status: e.state.probe_status.__setitem__(p, s))
        expect(f"setup with {path} answering {status}: exit non-zero, nothing ever stored, the file gone, revoke told",
               code != 0 and names == "" and folder and not os.path.exists(folder) and "Revoke the key now" in out
               and "nothing is stored" in out and "Stored in" not in out, f"code {code}, names {names!r}: " + out[-600:])

    code, out, folder, names = setup_case("app-404", prepare=lambda e: setattr(e.state, "app_id", "555"))
    expect("setup when the app check fails: exit non-zero, no item left, the file gone",
           code != 0 and names == "" and folder and not os.path.exists(folder) and "Revoke the key now" in out, out[-600:])

    code, out, folder, names = setup_case("wrong-name", key_name="AuthKey_OTHERKEY01." + "p" + "8")
    expect("setup with a file not named for the typed Key ID: refused, no item, the file and folder gone",
           code != 0 and names == "" and folder and not os.path.exists(folder) and "exactly one file" in out, out[-600:])

    code, out, folder, names = setup_case("twelve", key_id="TESTKEY00012", key_name="AuthKey_TESTKEY00012" + "." + "p" + "8",
                                              prepare=lambda e: setattr(e.state, "key_id", "TESTKEY00012"))
    expect("setup with a 12-character Key ID, as Apple gives an individual key (5 Dec 2026): key stored",
           code == 0 and names == "A" and folder and not os.path.exists(folder), out[-600:])

    code, out, folder, names = setup_case("other-name", key_name="ApiKey_" + KEY_ID + "." + "p" + "8")
    expect("setup with one .p8 file that names the Key ID under another prefix: key stored, the file and folder gone",
           code == 0 and names == "A" and folder and not os.path.exists(folder), out[-600:])

    code, out, folder, names = setup_case("not-p8", key_name="AuthKey_" + KEY_ID + ".txt")
    expect("setup with a file that names the Key ID but isn't .p8: refused, no item, the file and folder gone",
           code != 0 and names == "" and folder and not os.path.exists(folder) and "exactly one file" in out, out[-600:])

    code, out, folder, names = setup_case("eleven", key_id="TESTKEY0011")
    expect("setup with an 11-character Key ID: refused, no item, the file and folder gone",
           code != 0 and names == "" and folder and not os.path.exists(folder), out[-600:])

    code, out, folder, names = setup_case("bad-id", key_id="not-an-id")
    expect("setup with a Key ID of the wrong form: refused, no item, the file and folder gone",
           code != 0 and names == "" and folder and not os.path.exists(folder), out[-600:])

    code, out, folder, names = setup_case("killed", kill_at=r"Press Return", subfolder=True)
    expect("setup stopped (TERM) after the download, at the last prompt: no key file, no subfolder, no folder, no item",
           code == 128 + signal.SIGTERM and folder and not os.path.exists(folder) and names == ""
           and "revoke it now" in out, f"code {code}: " + out[-600:])

    code, out, folder, names = setup_case("ctrl-c", kill_at=r"Press Return", sig=signal.SIGINT)
    expect("setup stopped by Control-C (INT) at the last prompt: no key file left, no folder, no item",
           code == 128 + signal.SIGINT and folder and not os.path.exists(folder) and names == "", f"code {code}: " + out[-600:])

    held = {}
    def hold_certificates(e):
        e.state.hold.add("/v1/certificates")
        held["state"] = e.state
    code, out, folder, names = setup_case("held-probe", prepare=hold_certificates, kill_at=r"Checking the key",
                                          answer_all=True, ready=lambda: held["state"].holding.is_set())
    expect("setup stopped (TERM) while a signing call is held open: exit non-zero, no item, no file, revoke told",
           code == 128 + signal.SIGTERM and held["state"].holding.is_set() and names == "" and folder
           and not os.path.exists(folder) and "revoke it now" in out, f"code {code}, names {names!r}: " + out[-600:])

    code, out, folder, names = setup_case("held", pre_store=True)
    expect("setup when the keychain already holds a key: refused before any download step is shown",
           code != 0 and "already holds a key" in out and "save the file into" not in out and not folder, out[-600:])


def pty_run(argv, env, answers, on_output=None, timeout=60, signal_on=None):
    """Runs argv under a pseudo-terminal; answers are (prompt regex, text) typed in order, each matched only in the
    output since the last answer; on_output sees all output (and returns True once it has acted); signal_on is
    (prompt regex, signal[, ready]), sent once that prompt appears after the last answer and ready() is true."""
    pid, fd = pty.fork()
    if pid == 0:
        try:
            os.execve(argv[0], argv, env)
        finally:
            os._exit(127)
    out, pending, deadline, acted, code = b"", list(answers), time.time() + timeout, False, None
    while time.time() < deadline:
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                chunk = b""
            if not chunk:
                break
            out += chunk
            text = out.decode(errors="replace")
            if on_output and not acted:
                acted = on_output(text)
            if pending and re.search(pending[0][0], text.split("<<answered>>")[-1]):
                os.write(fd, (pending[0][1] + "\n").encode())
                out += b"\n<<answered>>\n"
                pending.pop(0)
        if signal_on and not pending and re.search(signal_on[0], out.decode(errors="replace").split("<<answered>>")[-1]) \
                and (len(signal_on) < 3 or signal_on[2]()):
            os.kill(pid, signal_on[1])
            signal_on = None
        if not r:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                code = os.waitstatus_to_exitcode(status)
                break
    if code is None:
        try:
            done, status = os.waitpid(pid, os.WNOHANG)
            if not done:
                os.kill(pid, signal.SIGKILL)
                _, status = os.waitpid(pid, 0)
            code = os.waitstatus_to_exitcode(status)
        except ChildProcessError:
            code = -1
    os.close(fd)
    return code, out.decode(errors="replace")


def run_setup(e, answers, on_output):
    return pty_run([e.bin, "setup", "--record", e.record], e.env(), answers, on_output=on_output)


if __name__ == "__main__":
    sys.exit(main())
