# Stop hook for the hard rule "nothing reaches Owner unverified" (studio v6, Owner, 19 Nov 2026).
# At the end of each reply it looks for a recommendation that names no research in the same paragraph or bullet
# (no source, link, file or "checked …"), or that calls itself a guess: Owner, 19 Nov 2026, "When a proposal come
# to me, it needs to be supported with research and evidence. Not plug from the air or memory". If it finds one,
# Claude is sent back once to research it, or to drop the pick. It checks only that a basis is stated, never that it is true: plans still go to
# plan-critic and proof to the second agent. It never blocks twice in a row, and on any error it lets the reply stand.
#
# It also looks for an ask that doesn't show its item (Owner, 25 Nov 2026, "Add to v6", after "Do you approve pages 5 to 18 of the
# drawings?" with nothing to open: "When you ask me to approve something, at least you should direct me or show me what I'm
# supposed to approve"): a question to approve drawings, texts, lines and the like with no link, file path, list or old → new beside
# it, no quoted block, table or box in the reply, and nothing sent or shown in the turn. An action the question names (a push, a
# merge) is not an item. It can't tell whether what is there is the right thing.
#
# And it looks for a "no" with no search for the opposite (Owner, 2 Dec 2026, after four such mistakes; the comment above NO
# below has his words): see bare_no. On 10,894 real replies (25 Sep to 2 Dec 2026) it fires on about 2 in 100 (the count is in the test file).
#
# Hook input (Claude Code docs, "Stop input"): JSON on stdin with last_assistant_message and stop_hook_active.
# Output: nothing (fine), or a Stop hookSpecificOutput.additionalContext asking for the basis.
# transcript_path is read for what the turn sent; unreadable, it counts as nothing.
# Try it: echo '{"last_assistant_message": "I recommend 3 days."}' | /usr/bin/python3 -I verify_check.py
import json, re, sys

REC = re.compile(r"\b(?:i(?:'d| would)? recommend|we recommend|my recommendation|my pick|i suggest|"
                 r"i'd (?:go with|pick|choose)|i advise|my advice is)\b|\(recommended\)", re.I)
GUESS = re.compile(r"my guess|not researched|not verified|unsourced|from memory|off the top of my head", re.I)
BASIS = re.compile(r"checked\b|\bsources?\b|https?://|"
                   r"\.(?:md|swift|py|js|ts|json|toml|yml|html|css|txt|csv)\b|\.\w+:\d+\b|\bmeasured\b|according to|\bsays\b|"
                   r"\bsaid\b|\byou (?:said|wrote|asked|chose|approved)\b|\bwhat you wrote\b", re.I)
QUOTED = re.compile(r"\"[^\"\n]*\"|“[^”\n]*”")
CODE = re.compile(r"```.*?```", re.S)
INLINE = re.compile(r"`[^`\n]*`")
ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


def units(text):
    """Paragraphs, with each list item its own unit; quotes, code and quoted lines removed."""
    text = CODE.sub(" ", text)
    out = []
    for para in re.split(r"\n\s*\n", text):
        cur = []
        for line in para.splitlines():
            if line.lstrip().startswith(">"):
                continue
            if ITEM.match(line) and cur:
                out.append(" ".join(cur))
                cur = []
            cur.append(line.strip())
        if cur:
            out.append(" ".join(cur))
    return out


def unsourced(text):
    found = []
    for u in units(text):
        bare = QUOTED.sub(" ", INLINE.sub(lambda m: m.group(0) if BASIS.search(m.group(0)) else " ", u))
        if re.search(r":\**\s*$", u) or u.lstrip().startswith("#"):
            continue   # a heading such as "Three decisions (my recommendation first):": what follows carries the basis
        if REC.search(bare) and (GUESS.search(u) or not BASIS.search(u)):
            found.append(u)
    return found


# A "no" needs a search for the opposite (Owner, 2 Dec 2026: "you have evidence that the app was rejected because it violate some
# rule, but you did not search for evidence that a similar app was approved too"; "it have been happening multiple times, we need to
# have a robust way to stop this"). A paragraph or bullet that says something can't be done, nobody does it, a platform doesn't allow
# it, or advises against it, must also say what was searched that would prove it wrong and what turned up, under one of the labels
# in COUNTER. Like the rest of this file it checks only that the search is stated, never that it was a good one.
NO = re.compile(
    # nobody in the market does it
    r"(?<!\bif )(?<!\bwhen )(?<!\bunless )(?<!\balmost )\b(?:nobody|no one|no-one|none of (?:them|these|those|the (?:others?|rivals?|competitors?|apps?|leaders?)))\b"
    r"(?: else| in (?:our|this|the) (?:niche|market|category|field|space))?,? (?:does|do|did|offers?|sells?|ships?|supports?|charges?|"
    r"charts?|(?:is|are) (?:charting|doing|offering|selling|shipping)|(?:has|have) (?:it|this|that|one|built|shipped|solved))\b|"
    r"\bno (?:other )?(?:apps?|competitors?|rivals?|products?) (?:do|does|did|has|have|offers?|can|charts?|supports?|sells?)\b|"
    r"\bno public (?:winner|leader|way|api|apis|method)\b|"
    # it can't be done
    r"\b(?:an?|any) (?:(?:sandboxed|App Store|Mac|iOS|iPhone|third-party) ){0,3}(?:apps?|app extensions?|"
    r"extensions?|keyboards?|widgets?|web ?pages?|websites?|shortcuts?|browsers?) (?:can't|can’t|cannot|can not|is not able to|"
    r"isn['’]t able to)\b|"
    r"\bno (?:(?:other|sandboxed|App Store|Mac|iOS|iPhone|third-party) ){0,3}(?:apps?|extensions?|keyboards?|web ?pages?|websites?) can\b|"
    r"\b(?:can't|can’t|cannot) be done\b|\bwe (?:can't|can’t|cannot|can not) (?:do|build|offer|ship|add|support|make) (?:it|this|that|them)\b|"
    r"\b(?:is|it['’]s|its|was|be|are|seems?|looks?) (?:structurally |simply |technically |just )?(?:impossible|not possible)\b|"
    r"\bisn['’]t (?:technically )?possible\b|\bstructurally closed\b|"
    # the platform doesn't allow it or doesn't have it
    r"\b(?:Apple|Google|macOS|iOS|iPadOS|the App Store|the Mac App Store|App Review|App Store Connect|Stripe|Cloudflare) (?:(?:doesn['’]t|"
    r"does not|won['’]t|will not|never) (?:allow|let(?! me\b)|permit|publish|offer|provide|support|accept|approve|show|expose|give)s?|"
    r"(?<!if Apple )(?<!when Apple )(?<!unless Apple )(?<!in case Apple )rejects?|rejected an?|bans?|banned|forbids?|prohibits?|"
    r"disallows?|(?:provides?|offers?|gives?) no (?:public |documented |official )?(?:way|api|apis|method|option))\b|"
    r"\bthere(?: is|['’]s| are) no (?:public |documented |official |supported )(?:[\w-]+ )?(?:way|api|apis|method|option|support)\b|"
    r"\b(?:would|will) be rejected\b|\b(?:Apple|Google|App Review|Stripe) (?:will|would|might|could|may) (?:reject|ban|refuse)\b|"
    r"\b(?:is|it['’]s|are|be|goes|go|runs?) against (?:Apple['’]s |Google['’]s |the App Store['’]s |App Review['’]s |the )(?:rules?|guidelines?|terms)\b|"
    # advice against
    r"\bkeep (?:it|them|this|that|the [\w-]+(?: [\w-]+)?) out of\b(?! (?:iCloud|backups?|git|the (?:repo|bundle|logs?|way|build|backups?))\b)|"
    r"(?<!rather )\bleave (?:it|them|this|that) out\b(?! (?:until|for now)\b)(?![^.,;\n]{0,60}\b(?:if|unless)\b)|"
    r"\bI(?:['’]d| would) (?:skip|drop|leave out)\b(?![^.,;\n]{0,60}\b(?:if|unless)\b)|\bI (?:wouldn['’]t|would not) (?:add|build|ship|offer|include)\b|"
    r"\bskip (?:it|this|that|them|the [\w-]+(?: [\w-]+)?)[,;:] (?:because|since|as)\b|"
    r"\b(?:advise|recommend|suggest) against\b|\bnot worth (?:doing|building|adding|making)\b|"
    r"\b(?:we|you) (?:shouldn['’]t|should not) (?:add|build|ship|offer|do|make|include|sell|charge|launch)\b", re.I)
COUNTER = re.compile(r"\b(?:evidence against|counter-?examples?|looked for the opposite|searched for the opposite)\**\s*:|"
                     r"\bi don['’]t know\b(?! (?:why|how|when)\b)", re.I)
CORRECTION = re.compile(r"\bI was wrong\b|\bwrong to say\b|\bI wrongly\b|\bmy earlier claim\b", re.I)  # taking a "no" back is not a "no"


def bare_no(text):
    """The paragraphs or bullets that say no, can't or nobody, or advise against something, with no search for the opposite."""
    if len(text) > LONGEST:
        return []
    found = []
    for u in units(text):
        if re.search(r":\**\s*$", u) or u.lstrip().startswith("#") or CORRECTION.search(u):
            continue
        bare = QUOTED.sub(" ", INLINE.sub(" ", u))
        bare = re.sub(r"[^.!?]{0,400}\?", " ", bare)  # questions out; a statement before one stays
        if NO.search(bare) and not COUNTER.search(QUOTED.sub(" ", u)):
            found.append(u)
    return found


THING = (r"(?:pages?|drawings?|screens?|screenshots?|pictures?|mock-?ups?|texts?|wordings?|captions?|subtitles?|titles?|descriptions?|"
         r"sentences?|lines?|sections?|plans?|maps?|lists?|drafts?|designs?|icons?|logos?|rows?|versions?|write-?ups?|card order)")
THEY = r"(?:them|it|these|those|this|both|all (?:of them|two|three|four|five|six|\d+))"
ACTION = re.compile(r"\b(?:push\w*|publish\w*|deploy\w*|submit\w*|submission|upload\w*|delet\w+|merg\w+|install\w*|access|spend\w*|costs?|runn?\w*|"
                    r"send\w*|releas\w+|remov\w+|tests?|testing|buy\w*|pay\w*)\b", re.I)
# what is asked about is an action: it starts with one (pushing both repos, the push, Simulator access), or it and a place (it in Xcode)
DOING = re.compile(r"\W*(?:(?:the|a|an|my|our|this|that|these|both|all|two|three|four|\d+)\s+)*(?:"
                   r"(?:push|publish|deploy|submitt|upload|delet|merg|install|spend|runn|send|releas|remov|test|buy|pay|committ|renam|mov|start|build|"
                   r"download|creat|chang|purchas|check|enter|click|allow|open|clos|quit|add|turn|switch|us)ing\b|"
                   r"(?:push|deploy|deployment|submission|upload|merge|install|access|spend|run|release|test|payment|cost|download|purchase|prompt|commit|"
                   r"change|move|\w+ access)\b(?=\W*(?:$|of\b|to\b|for\b|now\b|on\b|in\b|with\b|at\b))|"
                   r"(?:it|them|this) (?:in|on) )", re.I)
ASKED = re.compile(r"\b(?:do|can|will|would|could) you (?:please )?(?:approve|ok)\b(?! an?\b)([^?\n]{0,120})\?|"  # 1: what is asked about
                   r"\bplease approve\b([^.?\n]{0,80})", re.I)
OFFERED = re.compile(r"\b" + THING + r"\b[^?.\n]{0,40}[:,—-]\s*(?:approve|okay|ok|accept)\b[^?\n]{0,40}\?|"
                     r"\b" + THING + r"\b[^?.\n]{0,40}[:,—-]\s*use them,? or change them\?|"
                     r"\b" + THING + r"(?:\W+\w+){0,5}?\W+(?:ok|okay|approved|right)\?|"
                     r"\b" + THING + r"\b[^?.\n]{0,20}[\"“](?:lines|texts|pages|screens|drawings) ok[\"”]", re.I)
WAITS = re.compile(r"\b(?:wait(?:s|ing)? (?:for|on)|i need|needs?|awaiting)\b[^.?\n]{0,40}\byour (?:ok|approval|verdict) (?:on|of|for)\b"
                   r"[^?.\n]{0,60}\b" + THING + r"\b", re.I)
NEAR = re.compile(r"\]\((?:<[^>\n]{1,400}>|[^)\n]{1,400})\)|https?://|[\"”`']\s?→|→\s?[\"“`']|\bold:[^\n]*\n+\W*new:|"
                  r"(?<![\w~.-])[\w~.-]{0,60}/[\w./-]{1,300}\.\w{2,5}\b|(?<![\w-])[\w-]{1,80}\.(?:md|pdf|png|jpe?g|heic|html|svg|txt|csv|swift|docx)\b", re.I)
BLOCK = re.compile(r"^[ \t]*>|^[ \t]*\|.*\|[ \t]*$", re.M)  # a quoted block or a table, anywhere in the reply
COMMANDS = re.compile(r"^[ \t]*```[ \t]*(?:bash|sh|zsh|shell|console)\b.*?^[ \t]*```", re.M | re.S)
ELSE = re.compile(r"\bsource\b|\bchecked\b|\btest\b", re.I)  # a block above whose link is a source or a test, not the item
LIST = re.compile(r"^\s{0,3}(?:[-*•]|\d+[.)])\s+\S", re.M)
REFERS = re.compile(r"\b(?:these|those|this|both|above|all (?:of them|two|three|four|five|six|\d+))\b", re.I)
SHOWS = {"SendUserFile", "Artifact", "mcp__visualize__show_widget", "mcp__ccd_view__show_pane"}
LONGEST = 60_000  # unsourced: characters of a reply; the longest of 7,566 real ones had 32,360 (qa-verifier, 25 Nov 2026)


def asks_for_item(text):
    """The words that ask Owner to approve a thing (not an action, which the question itself names), or None."""
    for m in ASKED.finditer(text):
        if re.match(r"\W{0,4}\d{1,2} [A-Z][a-z]{2}", text[m.end():]):
            continue
        parts = re.split(r",| and |;|:", re.split(r",? or ", m.group(1) or m.group(2) or "")[0])
        things = [p for p in parts if not DOING.match(p) and re.search(r"\b" + THING + r"\b", p, re.I)]
        they = [p for p in parts if re.search(r"\b" + THEY + r"\b", p, re.I)]
        if things or they and not any(DOING.match(p) for p in parts):
            return m.group(0)
    m = next((m for m in OFFERED.finditer(text) if not ACTION.search(m.group(0))), None)
    return m.group(0) if m else None


def bare_ask(text):
    """The question that asks Owner to approve something this reply doesn't show or open, or None."""
    if len(text) > LONGEST:
        return None
    text = COMMANDS.sub(" ", text)
    if BLOCK.search(text) or "```" in text:
        return None
    blocks = [b for b in re.split(r"\n\s*\n", text) if b.strip()]
    for i, block in enumerate(blocks):
        bare = re.sub(r"\*\*|__", "", block)
        # a quoted question is someone's words; quoted words inside a question show the thing; the answer he is offered stays
        bare = QUOTED.sub(lambda m: m.group(0) if re.search(r"\bok\W?$", m.group(0)[:-1], re.I) else " \x02 ", bare)
        ask = asks_for_item(bare)
        if not ask:
            m = WAITS.search(bare)
            last = blocks[-1]
            ask = m.group(0) if m and not (last is not block and "?" in last) and not DOING.match(
                re.split(r"\b(?:on|of|for)\b", m.group(0)[m.group(0).lower().index("your "):], maxsplit=1)[1]) else None
        if not ask or "\x02" in ask:
            continue
        above = blocks[i - 1] if i else ""
        below = blocks[i + 1] if i + 1 < len(blocks) else ""
        if NEAR.search(block) or NEAR.search(below) or above and NEAR.search(above) and not ELSE.search(above):
            continue
        at = block.find(ask[:20].replace("\x02", "").strip())
        line = block[block.rfind("\n", 0, max(at, 0)) + 1:]
        if len(LIST.findall(below)) > 1 and not LIST.match(line):
            continue
        if REFERS.search(ask) and any(len(LIST.findall(b)) > 1 for b in blocks[max(0, i - 3):i + 1]):
            continue
        return re.sub(r"\s+", " ", ask).strip()
    return None


def shown_in_turn(path):
    """True when this turn (since the last words that reached this chat, a system note's too) sent a file or opened a page.
    Unreadable: False."""
    try:
        shown = False
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    e = json.loads(line)
                    c = (e.get("message") or {}).get("content")
                except Exception:
                    continue
                if e.get("isSidechain") or e.get("isMeta") or e.get("isCompactSummary"):
                    continue
                if e.get("type") == "user" and (isinstance(c, str) or isinstance(c, list) and any(
                        isinstance(x, dict) and x.get("type") == "text" for x in c)):
                    shown = False
                elif e.get("type") == "assistant" and isinstance(c, list):
                    shown = shown or any(isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") in SHOWS for x in c)
        return shown
    except Exception:
        return False


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
        if data.get("stop_hook_active"):
            return
        text = data.get("last_assistant_message") or ""
        found, ask = unsourced(text), None
        try:
            ask = bare_ask(text)
            if ask and shown_in_turn(data.get("transcript_path") or ""):
                ask = None
        except Exception:
            ask = None  # the other check still runs
        try:
            nos = bare_no(text)
        except Exception:
            nos = []  # the other checks still run
        if not found and not ask and not nos:
            return
        notes = []
        if nos:
            one = re.sub(r"\s+", " ", nos[0])[:160]
            notes.append("A \"no\" needs a search for the opposite (Owner, 2 Dec 2026: \"you did not search for evidence that a similar "
                f"app was approved too\"): this reply says something can't be done, that nobody does it or that a platform doesn't allow "
                f"it, or advises against it ({len(nos)} place{'s' if len(nos) > 1 else ''}; the first: \"{one}\"), and doesn't say what "
                "was searched that would prove it wrong. Search for a live counter-example now: for a rejection or a ban, similar apps "
                "approved and on sale today; for \"can't\", a shipping product that does it; for \"nobody\", the charts and stores, "
                "his own store too. Then write in the same paragraph \"Looked for the opposite: <what was searched>, <what turned "
                "up>\". If one turns up, the \"no\" is wrong: say so. If the claim is about our own code or something tested here, "
                "name that test under the same label. If it can't be settled, write \"I don't know\". Keep the fix short.")
        if ask:
            notes.append(f"An ask shows its item (Owner, 25 Nov 2026): this reply asks \"{ask[:160]}\" and shows nothing of it beside the "
                         "question. Put the thing itself there (the lines, the picture, old → new), or a link that opens it, also "
                         "when it was sent before, and ask again. If the item is an action the question already names in full, say "
                         "so in the question. Keep the fix short.")
        first = re.sub(r"\s+", " ", found[0])[:160] if found else ""
        if found:
            notes.append("Hard rule, nothing reaches Owner unverified: this reply recommends something that names no research "
                f"next to it, or calls itself a guess ({len(found)} place{'s' if len(found) > 1 else ''}; the first: "
                f"\"{first}\"). Research it now (the researcher for the web, the code or data for our own facts) and "
                "name the source in the same sentence (\"checked <source> today: <what it says>\"). If no research "
                "can settle it, write \"I don't know\", say what was searched, and ask Owner what he thinks; never a "
                "guessed number. Keep the fix short.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": "\n\n".join(notes)}}))
    except Exception:
        return


if __name__ == "__main__":
    main()
