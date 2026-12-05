# Tests for verify_check.py. Run: /usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/verify_check_test.py
import json, subprocess, sys, os, tempfile

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_check.py")


def run(payload):
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    r = subprocess.run(["/usr/bin/python3", "-I", TOOL], input=raw, capture_output=True, text=True, timeout=10)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


EASY_NOTES = ("**Two questions:**\n\n1. **Ask free users too?**\n   - Yes (my recommendation): ask after 3 days and "
              "their 3rd note, but not on a visit where they saw the unlock window.\n   - No: only people with no "
              "limit are asked, as 1.1 does now.")
CASES = [
    ("the Easy Notes reply of 19 Nov, a guess as a recommendation", {"last_assistant_message": EASY_NOTES}, True),
    ("the same, labelled as a guess, is still sent back", {"last_assistant_message": EASY_NOTES.replace(
        "their 3rd note,", "their 3rd note (my guess, not researched),")}, True),
    ("a guess in a status line, with no recommendation", {"last_assistant_message":
        "The build takes about 4 minutes (my guess, not researched)."}, False),
    ("no research settles it, so options without a pick", {"last_assistant_message":
        "No published data compares 3 and 5 notes; searched Apple's docs and two studies. Option A: 3 notes. Option B: 5 notes."}, False),
    ("a recommendation with its check", {"last_assistant_message":
        "I recommend Apple's prompt: checked Apple's guidelines today, 5.6.1 says to use the provided API."}, False),
    ("a recommendation with a link", {"last_assistant_message":
        "My pick is 72 hours (https://www.edpb.europa.eu/)."}, False),
    ("already sent back once", {"last_assistant_message": EASY_NOTES, "stop_hook_active": True}, False),
    ("no recommendation at all", {"last_assistant_message": "Done. 452 tests pass."}, False),
    ("Owner's words in quotes", {"last_assistant_message": 'You said "I recommend we wait", so nothing changed.'}, False),
    ("a quoted line", {"last_assistant_message": "> I recommend 5 notes.\n\nThat was the old text."}, False),
    ("inside a code block", {"last_assistant_message": "```\nrecommend = 3\n```\nDone."}, False),
    ("a second, unsourced bullet is still caught", {"last_assistant_message":
        "- Checked Apple's page today: three prompts a year.\n- I recommend asking after 2 days."}, True),
    ("an option marked (recommended)", {"last_assistant_message": "- **Yes (recommended):** ship it now."}, True),
    ("describing a process, not recommending", {"last_assistant_message": "Then a recommendation follows the research. You decide."}, False),
    ("a file and line as the basis", {"last_assistant_message": "I recommend removing the claim (`terms.html:160`)."}, False),
    ("Owner's own words as the basis", {"last_assistant_message": "I recommend next day only, because it matches what you wrote."}, False),
    ("a heading before the options", {"last_assistant_message": "**Three decisions** (my recommendation first):"}, False),
    ("broken input lets the reply stand", "not json", False),
    ("empty input lets the reply stand", "", False),
]

PAGES = ("**Not proved yet:** real devices, real iCloud, and speed with a huge collection.\n\n**Do you approve pages 5 to 18 of the "
         "drawings?** Reply \"approve\", or tell me the page and what to change. Until then, the \"Updating your notes…\" screen isn't built.")
LINES = ("**Item 4, with its source in place:** the test [new_list_test.py](studio-v6/decided/new_list_test.py) says \"none (no prompt)\".\n\n"
         "Your four items stand. Easy Keyboard's lines: \"Lines OK\" or \"Let me correct\"?")


def with_turn(tool, text=PAGES, before=True):
    """A transcript whose last turn holds one call of a tool (before: after Owner's message, else in the turn before it)."""
    call = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": tool, "input": {}}]}}
    said = {"type": "user", "message": {"content": "go on"}}
    result = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    f.write("\n".join(json.dumps(x) for x in ([said, call, result] if before else [call, result, said])) + "\n{broken\n")
    f.close()
    return {"last_assistant_message": text, "transcript_path": f.name}


msg = lambda t: {"last_assistant_message": t}
CASES += [  # an ask shows its item (Owner, 25 Nov 2026)
    ("the Easy Notes ask of 25 Nov, with nothing to open", msg(PAGES), True),
    ("this chat's own ask of 25 Nov, a link to something else above it", msg(LINES), True),
    ("the same with a link in the question", msg(PAGES.replace("of the drawings?", "of [the drawings](features/screens/all.pdf)?")), False),
    ("the same with a link just above it", msg(PAGES.replace("**Do you", "The drawings: [all.pdf](features/screens/all.pdf)\n\n**Do you")), False),
    ("the lines themselves in a box below", msg(LINES.replace("Easy Keyboard's lines:", "Easy Keyboard's lines: OK?\n\n> Name: Easy Keyboard: AI "
                                                              "Voice Typing\n> Price: Free\n\n") ), False),
    ("the lines in a table", msg("Do you approve these lines?\n\n| Item | Value |\n|---|---|\n| Price | Free |"), False),
    ("old → new in the question", msg("Do you approve this line: \"Free\" → \"US$1\"?"), False),
    ("the list just above", msg("The four lines:\n\n- Name: Easy Notes\n- Price: Free\n\nDo you approve all four?"), False),
    ("a picture sent in the turn", with_turn("SendUserFile"), False),
    ("a page shown in the turn", with_turn("Artifact"), False),
    ("a file sent in the turn before only", with_turn("SendUserFile", before=False), True),
    ("another tool in the turn", with_turn("Bash"), True),
    ("a transcript that isn't there", {"last_assistant_message": PAGES, "transcript_path": "/nonexistent/x.jsonl"}, True),
    ("already sent back once, an ask", {"last_assistant_message": PAGES, "stop_hook_active": True}, False),
    ("drawings: approve or change?", msg("**Still to come:** chat E's 11 drawings: approve or change?"), True),
    ("your verdict on screenshots", msg("I'm waiting for your verdict on the English screenshots I sent."), True),
    ("waiting for his OK on a text", msg("I need your OK on the final text of the privacy page."), True),
    ("a status list", msg("Still to come:\n\n- **Your OK on the final text** of the privacy page\n\nShall I send the page next?"), False),
    ("the caption OK?", msg("Is the German caption OK?"), True),
    ("an approval of the past", msg("The plan follows your approval of 22 Nov 2026, and the draft is done."), False),
    ("an approval of the past, dated after", msg("It follows your approval of the cold-start plan (13 Nov 2026), as built."), False),
    ("a cost accepted", msg("Do you accept this cost for 1.0, or shall we discuss more?"), False),
    ("a go-ahead that names its own action", msg("May I push claude-agents now? Yes or no."), False),
    ("a deploy", msg("Do you approve the deploy of example-directory.com? It costs nothing."), False),
    ("a hypothetical", msg("When do you approve a plan? At the map."), False),
    ("his own words quoted", msg("You wrote: \"do you approve the drawings?\" and I answered."), False),
    ("an ask in a quoted line", msg("> Do you approve the drawings?\n\nThat was the other chat's question."), False),
    ("a command box elsewhere doesn't show the drawings", msg("```bash\nls\n```\n\nThat is done.\n\nAll tests pass.\n\nNothing is pushed.\n\n"
                                                             "Do you approve the drawings?"), True),
    # qa-verifier, 25 Nov 2026
    ("an action and a page's name", msg("Do you approve publishing the website pages?"), False),
    ("both actions", msg("Do you approve both, the merge and publishing the website pages?"), False),
    ("a push", msg("Do you approve pushing both repos?"), False),
    ("a submission", msg("Do you approve submitting version 2.0?"), False),
    ("is this OK", msg("Is this OK?"), False),
    ("a test", msg("Quit the app first. Is the Dropbox screenshot test OK?"), False),
    ("Simulator access", msg("Will you approve Simulator access on the Mac so I can test text replacement, or should the pages stay Mac only?"), False),
    ("a text and an action", msg("Do you approve the English description, and the push?"), True),
    ("boxes far above", msg("```text\nDictation & Speech to Text\n```\n\nThat is the subtitle.\n\nIt has 26 letters.\n\nDo you approve the subtitle?"), False),
    ("a table far above", msg("| de | Diktat |\n|---|---|\n\nAll 14 fit.\n\nNothing else changes.\n\nDo you approve the 14 subtitles?"), False),
    ("a quoted block far above", msg("> The new line\n\nIt is short.\n\n- one\n- two\n\nDo you approve the wording?"), False),
    ("a command box right below doesn't show it", msg("Do you approve the drawings?\n\n```bash\nls\n```"), True),
    ("a list right below", msg("I need your OK on the plan: yes or no?\n\n- Step one\n- Step two"), False),
    ("the line in the question", msg("Do you approve this line: \"Notes that keep up\"?"), False),
    ("old and new on two lines", msg("Do you approve the line?\n\nOld: Free\nNew: US$1"), False),
    ("a link with a blank in it", msg("Do you approve [the drawings](</Users/x/Easy Notes/all.pdf>)?"), False),
    ("a file's path", msg("The drawings are in `features/screens/all.pdf`. Do you approve the drawings?"), False),
    ("a menu path's arrow isn't old → new", msg("Open Organizer → Easy Keyboard. Do you approve the drawings?"), True),
    ("thanks for an OK", msg("Thanks for your OK on the plan; the build has started."), False),
    ("with his approval", msg("With your approval of the drawings, I started the build."), False),
    ("recorded", msg("Your OK on this plan is recorded in the list."), False),
    ("the wordings: use them", msg("The three company wordings above: use them, or change them?"), True),
    ("please approve", msg("Please approve the drawings."), True),
    ("sentences right", msg("Are the four changed sentences right?"), True),
    ("a question box shows no drawings", with_turn("AskUserQuestion"), True),
    ("a local test page started, nothing shown of it", with_turn("mcp__Claude_Browser__preview_start"), True),
    ("a page opened in the pane", with_turn("mcp__ccd_view__show_pane"), False),
    ("the drawings line in a list, another list below", msg("**Waiting on you**\n- Chat E's 11 drawings: approve or change?\n\n**Still to come**\n\n"
                                                           "- One thing\n- Another"), True),
    ("the wordings above, quoted in a list", msg("- \"Made in Singapore\"\n- \"A small company\"\n\nBoth fit.\n\nThe wordings above: use them, or change them?"), False),
    ("a commit", msg("Do you approve committing it?"), False),
    ("a rename", msg("Do you approve renaming the two lists?"), False),
    ("a download", msg("Do you approve the download of the word lists?"), False),
    ("a purchase", msg("Would you approve the purchase of the plan?"), False),
    ("a prompt", msg("Can you approve the prompt on screen?"), False),
    ("it in Xcode", msg("Can you approve it in Xcode?"), False),
    ("waiting for an OK on a push", msg("I'm waiting for your OK on the push of the two pages."), False),
    ("a test plan is a thing", msg("Do you approve the test plan?"), True),
    ("release notes are a thing", msg("Do you approve the release notes text?"), True),
    ("the payment texts are things", msg("Do you approve the paywall screens and the payment texts?"), True),
    ("line breaks by the thousand", msg("\n" * 59000 + "Do you approve the drawings?"), True),
    ("dashes by the thousand", msg("-" * 59000 + " Do you approve the drawings?"), True),
    ("a very long reply", msg("do you approve it " * 20000), False),
    ("many brackets", msg("](" * 25000 + " Do you approve the drawings?"), True),
    ("blanks", msg("- " + " " * 50000 + " Do you approve the drawings?"), True),
    ("both faults in one reply", msg(PAGES + "\n\nI recommend 3 days."), True),
]

# A "no" needs a search for the opposite (Owner, 2 Dec 2026). The first five are the real replies, word for word from the chat records.
TAP = "**Three-finger tap: we cannot do it.** Not \"hard\" — structurally closed to us."
TAP_API = ("There is no public macOS API that reports trackpad contact counts system-wide. `NSEvent`/`NSGestureRecognizer` only deliver "
           "touches to *your own* windows, which is useless for a menu-bar utility.")
RATINGS = ("- **No public winner.** Apple doesn't publish star counts for Mac apps. I confirmed this on Magnet's page, which shows "
           "\"not enough ratings\" even though a user review there says it has about 134,000.")
CHARTING = ("- **Nobody in our niche is charting.** I read today's Top Paid charts for Utilities and Productivity in 20 stores (the top 25 "
            "paid apps in each). Neither Mouse Aide nor Mouse Glide, iScroll, ReverseWheel, MiddleTouch or ScrollAnywhere is on any of "
            "them. On 10 Nov we were 9th in Korea's Top Paid Utilities; today we're off that list. The field is open.")
CLICKER = ("- **Auto-clicker:** keep it out of Mouse Aide, because Apple rejected an auto-clicker for using Accessibility outside its "
           "\"intended use\" (checked the [Apple developer forum thread](https://developer.apple.com/forums/thread/687339) today). Do you agree?")
NO_CASES = [
    ("the three-finger tap, 29 Sep: we cannot do it", msg(TAP), True),
    ("the same day: no public macOS API", msg(TAP_API), True),
    ("Mac ratings, 30 Nov: Apple doesn't publish", msg(RATINGS), True),
    ("nobody in our niche is charting, 30 Nov", msg(CHARTING), True),
    ("the auto-clicker, 2 Dec: keep it out, one rejection as the source", msg(CLICKER), True),
    ("the auto-clicker with its search for the opposite", msg(CLICKER.replace(" Do you agree?", " Looked for the opposite: auto-clickers "
        "on sale in the Mac App Store today, and found three updated since September. So the rejection doesn't settle it.")), False),
    ("nobody charting, with the search named", msg(CHARTING + " Evidence against: none in those 20 stores; Singapore's Top Paid "
                                                    "Utilities not read yet."), False),
    ("it can't be settled", msg("Apple doesn't publish star counts for Mac apps, as far as its API shows. I don't know whether the "
                                "App Store app shows them; I haven't opened it."), False),
    ("a miscount is not a no: this check can't catch it", msg("The 7 days, 3 days, 10 minutes and 90 days are gone."), False),
    ("an ordinary can't", msg("A deploy to Production can't be undone, so I'd like to check it first."), False),
    ("nobody has watched it", msg("The automated tests cover it, but nobody has watched it on a device yet."), False),
    ("nothing pushed", msg("Committed on this Mac, not pushed. No tests failed and none of them is slow."), False),
    ("I can't", msg("I can't open that page from here, so that step is yours."), False),
    ("a how-to step", msg("3. Choose **Save**. If either section isn't there, skip it."), False),
    ("a conditional", msg("If Apple rejects the build, send me the message."), False),
    ("his own words quoted", msg("You wrote \"Apple doesn't allow it\", and I checked that today."), False),
    ("in a quoted line", msg("> Nobody does this.\n\nThat was the other chat's line."), False),
    ("in a code block", msg("```\n# an app can't read this\n```\nDone."), False),
    ("a question", msg("Is it true that Apple doesn't allow ads in keyboards?"), False),
    ("a heading before the list", msg("**What Apple doesn't allow:**"), False),
    ("a sourced recommendation, no no", msg("I recommend Apple's prompt: checked Apple's guidelines today, 5.6.1 says to use the provided API."), False),
    ("a platform ban with its source only", msg("Apple doesn't allow ads in keyboards (guideline 4.4.1, checked today)."), True),
    ("advice against, sourced only", msg("I'd advise against the slideshow: guideline 2.3.4 says previews may only use screen captures."), True),
    ("no app can", msg("iOS shows the orange dot whenever the mic is open, and no app can hide it."), True),
    ("already sent back once", {"last_assistant_message": TAP, "stop_hook_active": True}, False),
    ("a very long reply is let through", msg("Apple doesn't allow it. " * 4000), False),
    ("a no and an unsourced pick in one reply", msg(TAP + "\n\nI recommend 3 days."), True),
    # qa-verifier, 2 Dec 2026
    ("the auto-clicker, shortened, with its question", msg("- **Auto-clicker:** keep it out of Mouse Aide, because Apple rejected an "
                                                           "auto-clicker. Do you agree?"), True),
    ("the mouse jiggler of the same reply", msg("- **Mouse jiggler:** skip it, because it does a different job."), True),
    ("Apple would reject", msg("Apple would reject an auto-clicker."), True),
    ("I wouldn't add", msg("I wouldn't add the auto-clicker."), True),
    ("the label without a search", msg("Apple doesn't allow ads in keyboards; no counter-example needed."), True),
    ("I don't know why", msg("Apple doesn't allow it. I don't know why."), True),
    ("the label inside his quoted words", msg("Apple doesn't allow it, and you wrote \"evidence against: none\"."), True),
    ("a correction", msg("I was wrong to say it can't be done: MiddleClick does it."), False),
    ("a positive can", msg("A sandboxed App Store app can read the scroll wheel."), False),
    ("no account and no app are needed", msg("No account and no app are needed."), False),
    ("a conditional nobody", msg("If nobody does it by Friday, I'll ask again."), False),
    ("a planned check against the rules", msg("Next I check the listing against Apple's guidelines."), False),
    ("a slow input stays fast", msg("a " + "Mac App Store " * 60 + "x"), False),
    ("59,000 characters with no stop and no question", msg("word " * 11800), False),
    ("question marks by the thousand", msg("is it? " * 8000), False),
    ("advice with its condition", msg("I'd leave it out if the test fails."), False),
]
CASES += NO_CASES

failed = 0
for name, payload, want in CASES:
    out = run(payload)
    got = bool(out)
    if name == "both faults in one reply" and got:
        got = "shows its item" in out and "unverified" in out
    if name == "a no and an unsourced pick in one reply" and got:
        got = "search for the opposite" in out and "unverified" in out
    if got and json.loads(out)["hookSpecificOutput"]["hookEventName"] != "Stop":
        got = "bad output"
    ok = got == want
    failed += not ok
    print(("pass" if ok else "FAIL"), "-", name)
print(f"{len(CASES) - failed} of {len(CASES)} passed")
sys.exit(1 if failed else 0)
