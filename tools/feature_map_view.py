# Draws a project's feature list as pictures: a wide board (the user's journey across, the versions down) and an
# upright one for a phone.
# Usage: /usr/bin/python3 -I feature_map_view.py <path to features/README.md>            (draws the pictures)
#        /usr/bin/python3 -I feature_map_view.py <path to features/README.md> --check    (writes nothing: says
#        whether the pictures on disk still match the list; exit code 1 when they do not)
# The list must be consistent, or the script stops and names the row: it never guesses.
# Reads the first table that has a "Feature" column, and an optional line "Competitors: A = Name, B = Name".
# In "Who has it", "?" means competitors aren't checked yet: the card says so, never "only us".
# Writes "<Product> Map.svg" and "<Product> Map (phone).svg" beside it, the product named by the list's "# " heading
# (Owner, 22 Nov 2026: "it is good to include the app's name, such as Easy Keyboard Map", "else when opening multiple
# files will be confusing which is which"), and on a Mac PNG copies and "<Product> Map.pdf", the copy sent to Owner: vector,
# so sharp at any zoom, at PDF_SCALE of the drawing's size (svg2pdf.swift, beside this file, compiled with the Mac's own
# swiftc). Reads and writes only in that folder and a temporary folder, apart from the compiler's and WebKit's
# own caches in the Mac's cache folders. No network. Standard library only.
import os, re, subprocess, sys, html, datetime, tempfile, shutil

CHECK = "--check" in sys.argv[2:]
src = os.path.abspath(sys.argv[1])
folder = os.path.dirname(src)
lines = open(src, encoding="utf-8").read().split("\n")
title = next((l[2:].strip() for l in lines if l.startswith("# ")), "Feature map").split(" — ")[0]
base = re.sub(r"[/:\\]", "-", title).strip(" .") or "Feature"   # a file name: no folder marks
WIDE, PHONE = base + " Map", base + " Map (phone)"
LEGACY = ("map", "map-phone")   # the names before 22 Nov 2026, taken away when the map is next drawn
key = {}
for l in lines:
    if l.lower().startswith("competitors:"):
        for part in l.split(":", 1)[1].split(","):
            if "=" in part:
                k, v = part.split("=", 1); key[k.strip()] = v.strip()
rows, head = [], None
for l in lines:
    if not l.strip().startswith("|"):
        if head and rows: break
        continue
    cells = [c.strip() for c in l.strip().strip("|").split("|")]
    if head is None:
        if "feature" in [c.lower() for c in cells]: head = [c.lower() for c in cells]
        continue
    if all(re.fullmatch(r":?-+:?", c) for c in cells): continue
    rows.append(dict(zip(head, cells + [""] * (len(head) - len(cells)))))
if not rows: sys.exit("No feature table found in " + src)
if len(rows) > 500: sys.exit("The feature table has %d rows; this script draws at most 500." % len(rows))
miss = [n for n in ["feature", "area", "who has it", "decision", "version", "state", "last proved"] if n not in head]
if miss: sys.exit("The table is missing these columns: " + ", ".join(miss))

STATES = {  # state -> (fill, border, ink, label)
    "live":     ("#E3F4E8", "#2E9B57", "#14532D", "Live"),
    "building": ("#E1ECFB", "#2F6FDB", "#173F85", "Being built"),
    "planned":  ("#FFF1D6", "#D48A00", "#6B4500", "Planned"),
    "idea":     ("#F0F0F2", "#9A9AA3", "#3F3F46", "Idea, no version yet"),
    "skipped":  ("#FFFFFF", "#C4C4CC", "#8A8A93", "Skipped"),
}
def vkey(v):
    m = re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?", v.lower())
    if m: return (0, int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
    return (1, 0, 0, 0) if v.lower() == "later" else (2, 0, 0, 0)
areas, problems = [], []
for n, r in enumerate(rows, 1):
    if r["area"] not in areas: areas.append(r["area"])
    numbered = vkey(r["version"])[0] == 0
    st, ver, dec, who = r["state"].lower(), r["version"].lower(), r["decision"].lower(), 'row %d ("%s")' % (n, re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", r["feature"]))
    if not r["feature"] or not r["area"]: problems.append(who + ": the feature and its area must both be filled in")
    if st not in STATES: problems.append(who + ': state "%s" is not one of live, building, planned, idea, skipped' % r["state"])
    if not numbered and ver not in ("later", "none", ""): problems.append(who + ': version "%s" is not a number like 1.1, "later" or "none"' % r["version"])
    if dec not in ("keep", "copy", "do better", "skip"): problems.append(who + ': decision "%s" is not one of keep, copy, do better, skip' % r["decision"])
    if (dec == "skip") != (st == "skipped"): problems.append(who + ": a skipped feature needs both decision skip and state skipped")
    if st in ("live", "building", "planned") and not numbered: problems.append(who + ": a %s feature needs a version number" % st)
    if st == "idea" and numbered: problems.append(who + ": a feature with a version number is planned, not an idea")
    r["lane"] = "Skipped" if st == "skipped" else (r["version"] if numbered else "later")
    r["state"] = st if st in STATES else "idea"
if len(areas) > 30: problems.append("the table has %d areas; a picture holds at most 30" % len(areas))
# Each row's meaning is written under "## What each feature is", one "### " heading per row named as in the table
# (Owner, 22 Nov 2026: "meaning might be different when interpret at a different time"). Named, never refused:
# a list made before that day gains the section at its next map job.
plain_name = lambda t: re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t).strip()
defined, in_defs = [], False
for l in lines:
    if l.startswith("## "): in_defs = l[3:].strip().lower() == "what each feature is"
    elif in_defs and l.startswith("### "): defined.append(plain_name(l[4:]))
undefined = [plain_name(r["feature"]) for r in rows if plain_name(r["feature"]) not in defined]
orphans = [d for d in defined if d not in [plain_name(r["feature"]) for r in rows]]
def slug(t):    # GitHub's heading anchor: lower case, punctuation dropped, spaces as hyphens
    return re.sub(r"[^\w\- ]", "", t.strip().lower()).replace(" ", "-")
unlinked = []
if defined:     # once the write-ups exist, each row's name links to its own (one click from the table)
    for r in rows:
        m = re.fullmatch(r"\s*\[([^\]]+)\]\(([^)]*)\)\s*", r["feature"])
        if plain_name(r["feature"]) in defined and (not m or m.group(2) != "#" + slug(m.group(1))):
            unlinked.append(plain_name(r["feature"]))
if problems:
    sys.exit("The feature list has %d problem(s); nothing was drawn:\n  " % len(problems) + "\n  ".join(problems))
for r in rows:
    r["unchecked"] = "?" in [c.strip() for c in r["who has it"].split(",")]   # "?": competitors not checked yet
    r["comp"] = [c.strip() for c in r["who has it"].split(",") if c.strip() and c.strip().lower() not in ("us", "?")]
    r["proved"] = r["last proved"].strip()
lanes = sorted({r["lane"] for r in rows}, key=lambda v: (3, 0, 0, 0) if v == "Skipped" else vkey(v))
not_live = [v for v in lanes if vkey(v)[0] == 0 and {r["state"] for r in rows if r["lane"] == v} != {"live"}]
next_version = not_live[0] if not_live else None
def lane_label(v):
    if v == "Skipped": return ("Skipped", "we decided not to")
    if v == "later": return ("Later", "no version yet")
    states = {r["state"] for r in rows if r["lane"] == v}
    return ("Version " + v, "live" if states == {"live"} else ("next" if v == next_version else ""))
n_live = sum(1 for r in rows if r["state"] == "live")
n_gap = sum(1 for r in rows if r["state"] not in ("live", "skipped") and r["comp"])
n_own = sum(1 for r in rows if r["state"] not in ("live", "skipped") and not r["comp"] and not r["unchecked"])
n_unchecked = sum(1 for r in rows if r["state"] not in ("live", "skipped") and not r["comp"] and r["unchecked"])
n_skip = sum(1 for r in rows if r["state"] == "skipped")
n_unproved = sum(1 for r in rows if r["state"] == "live" and not r["proved"])
summary = "%d features: %d live" % (len(rows), n_live)
if n_unproved: summary += " (%d not proved)" % n_unproved
if n_gap: summary += ", %d to come that competitors already have" % n_gap
if n_own: summary += ", %d to come that are our own" % n_own
if n_unchecked: summary += ", %d to come with competitors not checked yet" % n_unchecked
if n_skip: summary += ", %d skipped" % n_skip
summary += "."
summary_base = summary
e = html.escape

def drawn_on(name):
    """The date in a picture on disk. --check redraws with that date, because a date that wraps onto a second line
    cannot be taken out of the comparison afterwards."""
    p = os.path.join(folder, name + ".svg")
    if not os.path.exists(p): return None
    m = re.search(r"Drawn\s+(\d{1,2}\s+[A-Z][a-z]{2}\s+\d{4})\.", re.sub(r"<[^>]+>", " ", open(p, encoding="utf-8").read()))
    return " ".join(m.group(1).split()) if m else None

def stamp(name):
    global summary
    day = (drawn_on(name) if CHECK else None) or datetime.date.today().strftime("%-d %b %Y")
    summary = summary_base + " Drawn %s." % day

def wrap(text, width):
    out, line = [], ""
    for w in text.split():
        if line and len(line) + len(w) + 1 > width: out.append(line); line = w
        else: line = (line + " " + w).strip()
    return out + [line] if line else out

def card(svg, r, x, y, w, name_size, wrap_at, show_area):
    """Draws one feature card at x, y and returns its height."""
    fill, border, ink, _ = STATES[r["state"]]
    pad, lh = 13, name_size + 5
    name = wrap(re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", r["feature"]), wrap_at)   # a link to the page: draw its text only
    own_line = r["state"] == "live" and r["unchecked"] and not r["comp"]   # beside a proof mark it would not fit
    unproved = r["state"] == "live" and not r["proved"]
    # Lay out the competitor marks and the proof mark before drawing, so the card's height is known: marks wrap onto
    # more lines when they do not fit, and the proof mark gets a line of its own when it does not fit beside them.
    inner, marks, mline, mx = w - 2 * pad, [], 0, 0
    for c in r["comp"]:
        bw = 16 + 8 * len(c)
        if mx and mx + bw > inner: mline, mx = mline + 1, 0
        marks.append((c, bw, mline, mx)); mx += bw + 5
    proof_w = (104 if unproved else 7.4 * len("✓ proved " + r["proved"])) if r["state"] == "live" else 0
    proof_own = bool(marks) and r["state"] == "live" and mx + proof_w > inner
    extra = 26 * mline + (26 if proof_own else 0)
    h = pad + (17 if show_area else 0) + lh * len(name) + 30 + pad - 6 + (20 if own_line else 0) + extra
    dash = ' stroke-dasharray="6 4"' if r["state"] == "skipped" else ""
    svg.append('<rect x="%d" y="%d" width="%d" height="%d" rx="11" fill="%s" stroke="%s" stroke-width="%s"%s/>' % (
        x, y, w, h, fill, "#D92D20" if unproved else border, "3" if unproved else "2", dash))
    ty = y + pad + name_size - 2
    if show_area:
        svg.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#6B7280" letter-spacing="0.8">%s</text>' % (x + pad, y + pad + 9, e(r["area"].upper())))
        ty += 17
    for ln in name:
        deco = ' text-decoration="line-through"' if r["state"] == "skipped" else ""
        svg.append('<text x="%d" y="%d" font-size="%d" font-weight="600" fill="%s"%s>%s</text>' % (x + pad, ty, name_size, ink, deco, e(ln)))
        ty += lh
    by, bx = ty - 8, x + pad
    if own_line:
        svg.append('<text x="%d" y="%d" font-size="13" fill="#6B7280">competitors not checked yet</text>' % (bx, by + 16))
        by += 20
    lack = r["state"] != "live"                   # a filled mark: they have it and we do not (yet)
    for c, bw, ml, mx in marks:
        my = by + 26 * ml
        svg.append('<rect x="%d" y="%d" width="%d" height="22" rx="11" fill="%s" stroke="%s" stroke-width="1.5"/>' % (
            bx + mx, my, bw, "#3F3F46" if lack else "#FFFFFF", "#3F3F46" if lack else "#A1A1AA"))
        svg.append('<text x="%d" y="%d" font-size="13" font-weight="700" fill="%s" text-anchor="middle">%s</text>' % (
            bx + mx + bw / 2.0, my + 16, "#FFFFFF" if lack else "#71717A", e(c)))
    by += extra                                   # the proof mark sits on the last line of marks, or below them
    if not r["comp"] and not own_line:
        svg.append('<text x="%d" y="%d" font-size="13" fill="#6B7280">%s</text>' % (
            bx, by + 16, "competitors not checked yet" if r["unchecked"] else "only us"))
    if r["state"] == "live":
        if unproved:
            svg.append('<rect x="%d" y="%d" width="104" height="22" rx="11" fill="#D92D20"/>' % (x + w - pad - 104, by))
            svg.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#FFFFFF" text-anchor="middle">NOT PROVED</text>' % (x + w - pad - 52, by + 16))
        else:
            svg.append('<text x="%d" y="%d" font-size="13" font-weight="600" fill="#15803D" text-anchor="end">%s</text>' % (x + w - pad, by + 16, e("✓ proved " + r["proved"])))
    return h

def legend(svg, x, y, width):
    """Draws the legend, wrapping to the width, and returns the y below it."""
    items = [(k, STATES[k][3]) for k in ("live", "building", "planned", "idea", "skipped")]
    cx, cy = x, y
    for k, label in items:
        need = 30 + 7.6 * len(label) + 22
        if cx + need > x + width: cx, cy = x, cy + 30
        fill, border = STATES[k][0], STATES[k][1]
        svg.append('<rect x="%d" y="%d" width="22" height="18" rx="5" fill="%s" stroke="%s" stroke-width="2"%s/>' % (cx, cy, fill, border, ' stroke-dasharray="4 3"' if k == "skipped" else ""))
        svg.append('<text x="%d" y="%d" font-size="14" fill="#3F3F46">%s</text>' % (cx + 29, cy + 14, e(label)))
        cx += need
    cy += 32; cx = x
    for filled, label in ((True, "a competitor has it, we do not yet"), (False, "a competitor has it too")):
        need = 34 + 7.6 * len(label) + 22
        if cx + need > x + width: cx, cy = x, cy + 30
        svg.append('<rect x="%d" y="%d" width="24" height="22" rx="11" fill="%s" stroke="%s" stroke-width="1.5"/>' % (cx, cy - 2, "#3F3F46" if filled else "#FFFFFF", "#3F3F46" if filled else "#A1A1AA"))
        svg.append('<text x="%d" y="%d" font-size="13" font-weight="700" fill="%s" text-anchor="middle">A</text>' % (cx + 12, cy + 14, "#FFFFFF" if filled else "#71717A"))
        svg.append('<text x="%d" y="%d" font-size="14" fill="#3F3F46">%s</text>' % (cx + 32, cy + 14, e(label)))
        cx += need
    need = 112 + 7.6 * 26
    if cx + need > x + width: cx, cy = x, cy + 30
    svg.append('<rect x="%d" y="%d" width="104" height="22" rx="11" fill="#D92D20"/>' % (cx, cy - 2))
    svg.append('<text x="%d" y="%d" font-size="12" font-weight="700" fill="#FFFFFF" text-anchor="middle">NOT PROVED</text>' % (cx + 52, cy + 14))
    svg.append('<text x="%d" y="%d" font-size="14" fill="#3F3F46">live, but no proof it works</text>' % (cx + 112, cy + 14))
    cy += 32
    if key:
        names = "Competitors:  " + "  ·  ".join("%s = %s" % kv for kv in key.items())
        for ln in wrap(names, int(width / 7.4)):
            svg.append('<text x="%d" y="%d" font-size="14" font-weight="600" fill="#18181B">%s</text>' % (x, cy + 14, e(ln))); cy += 22
    return cy + 8

def header(svg, x, width, size):
    svg.append('<text x="%d" y="%d" font-size="%d" font-weight="700" fill="#18181B">%s</text>' % (x, 20 + size, size, e(title + " — feature map")))
    y = 20 + size + 24
    for ln in wrap(summary, int(width / 7.0)):
        svg.append('<text x="%d" y="%d" font-size="14" fill="#52525B">%s</text>' % (x, y, e(ln))); y += 20
    return y

def wide():
    CW, LEFT = 236, 136
    W = LEFT + CW * len(areas) + 24
    svg = []
    y = header(svg, 26, W - 52, 23) + 22
    for i, a in enumerate(areas):
        svg.append('<text x="%d" y="%d" font-size="17" font-weight="700" fill="#18181B">%s</text>' % (LEFT + i * CW + 4, y, e(a)))
    y += 14
    for li, v in enumerate(lanes):
        start, bottoms, drawn = y, [], []
        for i, a in enumerate(areas):
            cy = y + 12
            for r in [r for r in rows if r["lane"] == v and r["area"] == a]:
                cy += card(drawn, r, LEFT + i * CW, cy, CW - 20, 15, 22, False) + 10
            bottoms.append(cy)
        lane_h = max(bottoms + [y + 74]) - y + 6
        svg.append('<rect x="12" y="%d" width="%d" height="%d" rx="12" fill="%s"/>' % (start, W - 24, lane_h, "#FAFAFB" if li % 2 == 0 else "#F3F4F6"))
        big, small = lane_label(v)
        svg.append('<text x="26" y="%d" font-size="16" font-weight="700" fill="#18181B">%s</text>' % (start + 32, e(big)))
        if small: svg.append('<text x="26" y="%d" font-size="13" fill="#6B7280">%s</text>' % (start + 51, e(small)))
        svg += drawn
        y += lane_h + 10
    H = legend(svg, 26, y + 10, W - 52)
    return W, H, svg

def tall():
    W, M, G = 780, 24, 12
    cw = (W - 2 * M - G) // 2
    svg = []
    y = legend(svg, M, header(svg, M, W - 2 * M, 26) + 8, W - 2 * M) + 10     # the key first: no scrolling to find it
    for v in lanes:
        big, small = lane_label(v)
        svg.append('<rect x="%d" y="%d" width="%d" height="40" rx="10" fill="#18181B"/>' % (M, y, W - 2 * M))
        svg.append('<text x="%d" y="%d" font-size="19" font-weight="700" fill="#FFFFFF">%s</text>' % (M + 16, y + 27, e(big)))
        if small: svg.append('<text x="%d" y="%d" font-size="15" fill="#D4D4D8" text-anchor="end">%s</text>' % (W - M - 16, y + 26, e(small)))
        y += 52
        col = [y, y]
        for r in sorted([r for r in rows if r["lane"] == v], key=lambda r: areas.index(r["area"])):
            k = 0 if col[0] <= col[1] else 1
            col[k] += card(svg, r, M + k * (cw + G), col[k], cw, 18, 30, True) + G
        y = max(col) + 10
    return W, y + 8, svg

stale = []
def undated(s):
    return re.sub(r"Drawn [^.<]*\.", "", s)

def write(name, W, H, body, px, pdf=False):
    """px: PNG pixels per point of the picture. pdf: also write the vector PDF copy."""
    doc = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="-apple-system, Helvetica, Arial, sans-serif">' % (W, H, W, H),
           '<rect width="%d" height="%d" fill="#FFFFFF"/>' % (W, H)] + body + ["</svg>"]
    out = os.path.join(folder, name + ".svg")
    if CHECK:       # compare with the picture on disk, leaving the drawing date aside; write nothing
        old = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
        if undated(old) != undated("\n".join(doc) + "\n") or not os.path.exists(os.path.join(folder, name + ".png")):
            stale.append(name)
        return
    for n in (name,) + LEGACY:      # never leave an old picture beside a new list
        for ext in (".svg", ".png", ".pdf"):
            old = os.path.join(folder, n + ext)
            if os.path.exists(old): os.remove(old)
    open(out, "w", encoding="utf-8").write("\n".join(doc) + "\n")
    print("wrote", out, "(%d x %d)" % (W, H))
    if pdf: write_pdf(name, W, H, list(doc))
    # A PNG copy for sending. macOS draws thumbnails square, so draw on a square canvas in a temporary folder,
    # then crop back to the picture's own shape.
    if sys.platform == "darwin" and os.path.exists("/usr/bin/qlmanage") and os.path.exists("/usr/bin/sips"):
        S = max(W, H)
        doc[0] = doc[0].replace('width="%d" height="%d" viewBox="0 0 %d %d"' % (W, H, W, H),
                                'width="%d" height="%d" viewBox="%d %d %d %d"' % (S, S, -((S - W) // 2), -((S - H) // 2), S, S))
        doc[1] = '<rect x="%d" y="%d" width="%d" height="%d" fill="#FFFFFF"/>' % (-S, -S, 3 * S, 3 * S)
        tmp = tempfile.mkdtemp()
        try:
            sq = os.path.join(tmp, name + ".svg")
            open(sq, "w", encoding="utf-8").write("\n".join(doc) + "\n")
            subprocess.run(["/usr/bin/qlmanage", "-t", "-s", str(S * px), "-o", tmp, sq], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            png = os.path.join(folder, name + ".png")
            if os.path.exists(sq + ".png"):
                subprocess.run(["/usr/bin/sips", "-c", str(H * px), str(W * px), sq + ".png", "--out", png], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
                if os.path.exists(png): print("wrote", png)
        except subprocess.TimeoutExpired:
            print("The PNG copy of", name, "was not made: drawing it took too long.")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

def write_pdf(name, W, H, doc):
    """The vector PDF copy, at PDF_SCALE of the drawing's size: the size viewers show it at, while every line and
    letter stays sharp however far it is zoomed (Owner, 19 Nov 2026: "keep the resolution but reduce the display
    size"). Tested 19 Nov in the Claude app's own browser engine (Chrome 156): it ignores a PNG's density marks,
    both pHYs and a correctly formed EXIF block, so a sharper PNG always shows bigger; a JPEG with the same EXIF
    block shows at half its pixels but is sharp only up to twice the zoom. On Owner's iPad, 19 Nov: "it is
    perfect"."""
    helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "svg2pdf.swift")
    if sys.platform != "darwin" or not os.path.exists(helper):
        print("The PDF copy of", name, "was not made: it needs a Mac and svg2pdf.swift beside this tool.")
        return
    w, h = round(W * PDF_SCALE, 1), round(H * PDF_SCALE, 1)
    doc[0] = doc[0].replace('width="%d" height="%d" viewBox' % (W, H), 'width="%s" height="%s" viewBox' % (w, h))
    tmp = tempfile.mkdtemp()
    try:
        exe, svg, out = os.path.join(tmp, "svg2pdf"), os.path.join(tmp, name + ".svg"), os.path.join(folder, name + ".pdf")
        open(svg, "w", encoding="utf-8").write("\n".join(doc) + "\n")
        subprocess.run(["/usr/bin/swiftc", "-O", helper, "-o", exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        if os.path.exists(exe):
            subprocess.run([exe, svg, out, str(w), str(h)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        print("wrote", out) if os.path.exists(out) else print("The PDF copy of", name, "was not made.")
    except subprocess.TimeoutExpired:
        print("The PDF copy of", name, "was not made: drawing it took too long.")
    except OSError as e:
        print("The PDF copy of", name, "was not made:", e.strerror or e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

# The PDF's page size is the size the Claude app's preview opens it at. That viewer (Chrome's own PDF viewer)
# opens a page at 100% when it fits the pane's width, and fits it to the width when it doesn't. At 0.5, Owner
# zoomed each map to 175% to read it (his screenshot of the Mouse Aide map, 21 Nov 2026: "i have to click a few
# times to view it properly"), so the page is drawn at 0.5 x 1.75 and opens at that size with no clicks.
PDF_SCALE = 0.875

# The wide PNG has one pixel per point. Zoomed in, the Claude app's picture viewer shows one PNG pixel as one
# screen point, so a double-size PNG spread over twice the screen (Owner, 14 Nov 2026: "resolution is too big").
# The phone PNG keeps two pixels per point: a phone fits a picture to its width, so the extra pixels keep it sharp.
# Owner is sent "<Product> Map.pdf", a vector copy at PDF_SCALE (write_pdf).
stamp(WIDE); write(WIDE, *wide(), px=1, pdf=True)
stamp(PHONE); write(PHONE, *tall(), px=2)
if undefined:
    print("%d of %d features have no definition under \"## What each feature is\": %s" % (len(undefined), len(rows),
          "; ".join(undefined[:12]) + ("; …" if len(undefined) > 12 else "")))
if unlinked:
    print("%d rows don't link to their write-up (as in [%s](#%s)): %s" % (len(unlinked),
          unlinked[0], slug(unlinked[0]), "; ".join(unlinked[:12]) + ("; …" if len(unlinked) > 12 else "")))
if orphans:
    print("Definitions with no row of that name: " + "; ".join(orphans))
if CHECK:
    if stale: sys.exit("OUT OF DATE: %s no longer match the list. Draw them again." % " and ".join(stale))
    print("The pictures match the list.")
