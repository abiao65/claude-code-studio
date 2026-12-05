#!/usr/bin/python3 -I
"""Check an App Store submission record against the store's live state, before anything is pasted or submitted.

Why: Easy Notes 1.1 was submitted with a "free to download" listing while the store still charged
US$8.99, on my advice to change the price only at release. App Review rejected it twice (2.3, then
1.1.6 with an Extended Review warning on the developer account). Owner, 18 Nov 2026: "this is a
serious mistake and must never repeat again across all my projects", and "not just pricing, all app
store submission items. we need to instill a verification process". The process this check serves:
claude-agents/reference/submission-process.md. The record it reads: claude-agents/reference/
submission-record.md (one per platform and version, Store/submissions/<version>/<platform>.md).

What it checks (each failure has a key, which is what an override names):
  price-contradiction  the store's live price against every field, every language, the review notes,
                       each purchase's texts and the web pages (visible text, meta tags, structured
                       data): "free" or "no charge" while the price is above 0; "paid download" at 0;
                       an amount that is neither the app's price nor a purchase's named beside it.
                       Apple 2.3.1(a): "promoting a false price, whether within or outside of the App
                       Store, is grounds for removal of your app". A review-notes promise never makes
                       it true.
  price-word           price words ("free", amounts, "pay", "purchase"…, in each language) in a store
                       field. Never allowed in the name, subtitle, keywords or screenshot captions
                       (2.3.7); elsewhere only with a dated Apple quote attached to that sentence.
                       Never overridden.
  language             a field in a language the check has no price words for.
  limit                each field's length (characters or bytes, as Apple counts it).
  repeat-word          a word repeated across name, subtitle and keywords (Owner's copy rule).
  unmapped             a sentence of any field, any language, with no line in the sentence map.
  claim                a sentence mapped to a claim that doesn't exist, or a claim with no proof.
  quote                an Apple quote with no apple.com source or read more than 183 days ago.
  secret               anything in the record shaped like a password, key, token, phone number or
                       email address. Reported by line only, never by value. Never overridden.
  app-level            an app-level item missing, or last proved more than 365 days ago.
  screenshot           a screenshot missing, changed since recorded, or with no capture command.
  shared-field         the name, subtitle or privacy page differs from another platform's record of
                       the same version (Apple keeps one for the whole app).
  web-price            a web page's structured price that is neither the app's price nor a purchase's
                       it names.
  drift                once the version is live, the store's description or release notes differ
                       from the record.
  asks-apple           a sentence of the review notes (the app's or a purchase's) or of a reply that
                       asks Apple what it will accept, asks approval on our terms, or promises a later
                       change. Owner, 19 Nov 2026: "we have to follow their rules and not asking them
                       to adapt to our requests". It stops known wordings; new ones are the App Review
                       checker's job.
  no-app-review-check  the bottom row of the file's App Review check table is missing, its verdict
                       isn't READY (or READY WITH RISKS), it has no date or one later than today, it
                       doesn't say where the report is, or its fingerprint isn't that of the texts
                       now: the App Review checker hasn't read this exact text. The key names the
                       fingerprint, so an override covers only that text.
  decided              the name, the English subtitle, the app's price or a purchase's price differs from what
                       Owner decided (features/DECIDED.md of the record's own repository, as last committed), a
                       line of it is missing, doubled or not in its form, or the list on disk isn't the committed
                       one. Owner, 23 Nov 2026: "claude must not change any decided item without my explicit
                       acknowledgement"; 24 Nov 2026: "Yes, build now". Never overridden: a changed decision goes in
                       the list, with his words, and that commit waits for him (tools/studio_guard.py).
  dropped-rank         a word the previous version's name, subtitle or keywords had, in a language, that this
                       version drops, while the app ranks in the top 200 today for a search containing it (Apple's
                       public search, in that language's stores). Owner, 5 Dec 2026, after 2.0 of Mouse Aide lost
                       ranks of 1st-14th that way and two 2.1 drafts nearly repeated it: "Yes, add it". Overridden
                       only with Owner's words for that word, after he has seen the rank.
  override             an override row that isn't in the one allowed form.
Couldn't check (exit 2): no lookup or no price in it, a page that can't be read, a live-state row
missing, stale, in the future or "not recorded", or a field or page the record must hold but doesn't.

Modes:
  --gate --record R --version V --build B   archive gate: the record exists and names this version
                                            and build (a stub is enough for a TestFlight build).
  --record R                                the full check (needs the network; exit 2 without it).
  --draft --record R                        prints the sentence-map rows still missing, ready to paste
                                            into the record and fill in.
  --reply F                                 checks a reply to App Review drafted in F (Store/submissions/
                                            <version>/reply-<date>.md): secrets, asks-apple and the App
                                            Review check row; prints the reply to paste only on a pass.
  --fingerprint --record R | --reply F      prints the fingerprint of the texts to paste, and the row
                                            to put under '## App Review check' once the checker has
                                            read them.
  --self-test                               runs the test cases (submission_check_fixtures/ and the
                                            records built in self_test()).

Exit: 0 pass (and only then the paste-ready texts are printed), 1 fail, 2 couldn't check (nothing
is proved: treat as a fail).

Network: only Apple's public lookup (itunes.apple.com/lookup, the public app ID and a country
code), Apple's public search (itunes.apple.com/search, a search word and a country code, only for
words this version drops; at most RANK_MAX_SEARCHES, RANK_PAUSE seconds apart) and the web pages the
record names, by exact address; a redirect to another host is refused. No credentials, nothing personal.
"""

import argparse
import base64
import contextlib
import datetime
import hashlib
import html
import io
import json
import math
import os
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
import zlib
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "submission_check_fixtures")
USER_AGENT = "submission-check/1.0"

LIVE_STATE_MAX_DAYS = 3
APP_LEVEL_MAX_DAYS = 365
QUOTE_MAX_DAYS = 183

# Field kinds. limit: (max, "chars" | "bytes"), min where Apple sets one. price: "never" (2.3.7
# names the field), "allowance" (only with a dated Apple quote), None (not shown to customers).
# Limits, read on Apple's pages 18 Nov 2026 (the sealed researcher, then confirmed by fetching each page):
#   name 2–30, subtitle 30: developer.apple.com/help/app-store-connect/reference/app-information/app-information/
#   keywords 100 bytes, promotional text 170, description and What's New 4000 characters, review notes
#   4000 bytes: …/reference/app-information/platform-version-information/
#   purchase display name 2–30, description 45, review notes 4000 characters:
#   …/reference/in-app-purchases-and-subscriptions/in-app-purchase-information
#   ("Creating Your Product Page" says 35 and 55 for a purchase's name and description; the Help page
#   and "Promoting your In-App Purchases" say 30 and 45, so the stricter is used.)
KINDS = {
    "name": dict(limit=(30, "chars"), min=2, price="never", units="whole"),
    "subtitle": dict(limit=(30, "chars"), price="never", units="whole"),
    "keywords": dict(limit=(100, "bytes"), price="never", units=None),
    "promotional text": dict(limit=(170, "chars"), price="allowance", units="sentences"),
    "description": dict(limit=(4000, "chars"), price="allowance", units="sentences"),
    "what's new": dict(limit=(4000, "chars"), price="allowance", units="sentences"),
    "screenshot captions": dict(limit=None, price="never", units="lines"),
    "review notes": dict(limit=(4000, "bytes"), price=None, units="sentences"),
    "purchase display name": dict(limit=(30, "chars"), min=2, price="allowance", units="whole"),
    "purchase description": dict(limit=(45, "chars"), price="allowance", units="whole"),
    "purchase review notes": dict(limit=(4000, "chars"), price=None, units="sentences"),
}
PER_LANGUAGE = ["name", "subtitle", "keywords", "promotional text", "description", "screenshot captions"]

REQUIRED_APP_LEVEL = ["App Privacy", "Age rating", "Trader status", "Regional declarations",
                      "Accessibility"]
REQUIRED_PAGES = ["Support", "Privacy policy"]

# ---------------------------------------------------------------- words

STOP = {"a", "an", "the", "and", "or", "for", "of", "to", "with", "in", "on", "&", "by", "at", "is"}
# Each language's own joining words ("and", "of", "with"), which a name and a subtitle may both need. Without
# them "Frontal y Trasera" and "Belleza, filtros y croma" fail on "y" (Dual Camera 2.0, 29 Nov 2026).
STOP_BY_LANGUAGE = {
    "es": {"y", "e", "o", "de", "con", "en"}, "ca": {"i", "o", "de", "amb"}, "pt": {"e", "ou", "de", "com"},
    "fr": {"et", "ou", "de", "avec"}, "it": {"e", "o", "di", "con"}, "de": {"und", "oder", "mit"},
    "nl": {"en", "of", "met"}, "da": {"og", "eller", "med"}, "no": {"og", "eller", "med"}, "nb": {"og", "eller", "med"},
    "sv": {"och", "eller", "med"}, "fi": {"ja", "tai"}, "pl": {"i", "z", "oraz"}, "cs": {"i", "a", "s"},
    "sk": {"i", "a", "s"}, "hu": {"és", "a", "az"}, "ro": {"și", "cu"}, "hr": {"i", "s"}, "sl": {"in", "z"},
    "ru": {"и", "с"}, "uk": {"і", "й", "з"}, "tr": {"ve", "ile"}, "id": {"dan"}, "ms": {"dan"}, "vi": {"và"},
    "el": {"και"},
}

# The languages the check has "free" words for. A field in any other language fails ("language")
# until its words are added here.
LANGUAGES = {"en", "zh", "ja", "ko", "fr", "de", "es", "it", "pt", "nl", "sv", "da", "no", "nb", "ru",
             "uk", "pl", "cs", "tr", "vi", "th", "id", "ms", "ar", "he", "hi", "el", "fi", "hu", "ro",
             # Added 29 Nov 2026 for Dual Camera 2.0 (Owner: "1", teach the check these languages). Their words
             # come from Apple's own pages in each language (App Store labels, Apple TV, Apple Support, the App
             # Review Guidelines' translations), Wiktionary where Apple shows none; researcher report, 29 Nov 2026.
             "ca", "sk", "hr", "sl", "ur", "bn", "gu", "kn", "ml", "mr", "or", "pa", "ta", "te"}
FREE_WORDS = [
    r"\bfree\b", r"\bgratis\b",                                   # en; de, es, it, nl, sv, da, no, id
    r"免费", r"免費", r"無料", r"무료",                              # zh-Hans, zh-Hant, ja, ko
    r"\bgratuit\w*", r"\bkostenlos\w*", r"\bkostenfrei\w*", r"\bumsonst\b",   # fr, es, it, pt, ro; de
    r"\bgrátis\b", r"\bбесплатн\w*", r"\bбезкоштовн\w*",           # pt; ru; uk
    r"\bdarmow\w*", r"\bbezpłatn\w*", r"\bzdarma\b", r"\bbezplatn\w*",  # pl; cs
    r"\bücretsiz\b", r"miễn phí", r"ฟรี", r"\bpercuma\b",          # tr; vi; th; ms
    r"مجان\w*", r"חינם", r"मुफ़्त|मुफ्त", r"\bδωρεάν\b",              # ar; he; hi; el
    r"\bilmai\w*", r"\bingyen\w*", r"\bkostnadsfri\w*",            # fi; hu; sv
    r"\bfreeware\b", r"\bfreemium\b",
    # Added 29 Nov 2026. Indian scripts and Urdu write vowels as marks, which \b treats as word edges, so
    # these match as plain text.
    r"\bgratuït\w*", r"\bde franc\b",                                  # ca (Gratis is above)
    r"\bzadarmo\b", r"\bbezplatn\w*",                                  # sk (Zdarma is above)
    r"\bbesplatn\w*", r"\bbez naknade\b",                               # hr
    r"\bbrezplačn\w*",                                                   # sl
    r"مفت",                                                               # ur
    r"বিনামূল্য", r"ফ্রি",                                                 # bn
    r"ફ્રી", r"મફત", r"નિઃશુલ્ક",                                           # gu
    r"ಉಚಿತ",                                                              # kn
    r"സൗജന്യ",                                                            # ml
    r"विनामूल्य", r"मोफत", r"फुकट", r"फ्री",                                # mr
    r"ମାଗଣା", r"ମୁଫତ",                                                    # or
    r"ਮੁਫ਼ਤ", "ਮੁਫ\u0a3cਤ", r"ਮੁਫਤ",                                       # pa (with and without the nukta)
    r"இலவச",                                                              # ta
    r"ఉచిత",                                                              # te
]
FREE_RE = [re.compile(p, re.IGNORECASE) for p in FREE_WORDS]
# Words that make "<word> free" mean "without <word>", never "costs nothing".
BENIGN_BEFORE_FREE = {"ad", "ads", "advert", "distraction", "clutter", "hassle", "worry", "stress", "hands",
                      "error", "bug", "spam", "tracking", "tracker", "account", "login", "signup", "sign-up",
                      "sugar", "gluten", "noise", "lag", "crash", "cloud", "network", "internet", "format",
                      "formatting", "friction"}
BENIGN_FREE_COMPOUNDS = re.compile(r"\bfree-(?:form|flowing|standing|text|hand|range)\b", re.IGNORECASE)
NO_COST_RE = re.compile(
    r"\bno[- ](?:charge|cost|fees?|payment)\b|\bat no (?:charge|cost|extra cost)\b|\bfor no (?:charge|cost|money)\b"
    r"|\bcosts? nothing\b|\bzero[- ]cost\b|\b(?:0|zero) (?:dollars?|cents?|USD)\b"
    r"|\bwithout (?:paying|payment|charge|cost)\b|\bnothing to pay\b|\bcomplimentary\b|\bfree of (?:charge|cost|payment|fees?)\b"
    r"|\bno (?:purchase|payment) (?:is )?(?:needed|required)\b",
    re.IGNORECASE)

PRICE_WORDS_RE = re.compile(
    r"\b(?:price[sd]?|pricing|costs?|paid|pay|pays|paying|discount(?:s|ed)?|sale|cheap(?:er|est)?|"
    r"trial|subscriptions?|purchase[sd]?|buy|buys|bought|one-time|fees?|charge[sd]?)\b"
    r"|\d+\s?%\s?off\b"
    r"|价格|價格|付费|付費|购买|購買|料金|購入|가격|구매|\bprix\b|\bpreis\w*|\bprecio\w*|\bprezzo\b|\bpreço\b"
    # Added 29 Nov 2026 (price, pay, buy, subscription, trial), the 14 languages above. Slovak and Slovenian
    # "cena" is left out: it is "scene" in Portuguese, and these patterns apply to every language.
    r"|\bpreus?\b|\bpagar\b|\bpagament\w*|\bcompr(?:ar|a|es)\b|\bsubscripci\w*|\bprova gratuïta\b"          # ca
    r"|\bcen(?:ách|ami)\b|\bplat(?:ba|by|ieb|iť)\b|\bzaplati\w*|\bkúpiť\b|\bzakúpi\w*|\bnákup\w*|\bpredplat\w*|\bskúšobn\w*"  # sk
    r"|\bcijen\w*|\bplaćanj\w*|\bplatiti\b|\bnaplat\w*|\bkupnj\w*|\bkupiti\b|\bpretplat\w*|\bprobno razdoblje\b"  # hr
    r"|\bplačil\w*|\bplačati\b|\bnakup\w*|\bkupiti\b|\bnaročnin\w*|\bpre[sz]kus\w*"   # sl
    r"|قیمت|ادائیگی|خریدار|خریدیں|سبسکرپشن|ٹرائل"                                                         # ur
    r"|দাম|মূল্য|পেমেন্ট|কেনাকাটা|কিনুন|সাবস্ক্রিপশন|ট্রায়াল"                                                 # bn
    r"|કિંમત|ચુકવણી|પેમેન્ટ|ખરીદી|ખરીદો|સબ્સ્ક્રિપ્શન|ટ્રાયલ"                                                # gu
    r"|ಬೆಲೆ|ಪಾವತಿ|ಖರೀದಿ|ಸಬ್\u200cಸ್ಕ್ರಿಪ್ಷನ್|ಸಬ್ಸ್ಕ್ರಿಪ್ಷನ್|ಟ್ರಯಲ್"                                       # kn
    r"|വില|പേയ്മെന്റ്|പണമടയ്ക്ക|വാങ്ങൽ|വാങ്ങുക|സബ്സ്ക്രിപ്ഷൻ|ട്രയൽ"                                    # ml
    r"|किंमत|पेमेंट|पैसे भर|खरेदी|विकत घ्या|सदस्यता|सबस्क्रिप्शन|ट्रायल"                                       # mr
    r"|ମୂଲ୍ୟ|ଦାମ|ପେମେଣ୍ଟ|କ୍ରୟ|କିଣନ୍ତୁ|ସବ୍\u200cସ୍କ୍ରିପ୍ସନ|ସବ୍ସ୍କ୍ରିପ୍ସନ|ଟ୍ରାଏଲ"                              # or
    r"|ਕੀਮਤ|ਭੁਗਤਾਨ|ਖ਼ਰੀਦ|ਖਰੀਦ|ਸਬਸਕ੍ਰਿਪਸ਼ਨ|ਟ੍ਰਾਇਲ"                                                    # pa
    r"|விலை|பேமெண்ட்|கட்டணம்|செலுத்து|வாங்குதல்|சந்தா|சப்ஸ்கிரிப்ஷன்|ட்ரையல்"                              # ta
    r"|ధర|చెల్లింపు|చెల్లించండి|కొనుగోలు|కొనుగోళ్లు|కొనండి|సబ్\u200cస్క్రిప్షన్|సబ్స్క్రిప్షన్|ట్రయల్",           # te
    re.IGNORECASE)

MONEY_RE = re.compile(
    r"(?:US\$|S\$|A\$|C\$|NZ\$|HK\$|R\$|\$|€|£|¥|₩|₹|₺|₫|฿|\bUSD\s?|\bSGD\s?|\bEUR\s?|\bCHF\s?|\bRs\.?\s?)\s?(\d+(?:[.,]\d{1,2})?)"
    r"|(\d+(?:[.,]\d{1,2})?)\s?(?:USD|SGD|EUR|CHF|€|元|円|美元|kr\b|zł|₹|₺|₫|฿)")

# A claim that the app costs money to download now. Past tense ("when it was a paid download", "refunds
# a paid download") is a true statement about earlier buyers and doesn't count.
PAID_DOWNLOAD_RE = re.compile(r"\bpaid[- ](?:download|app)\b", re.IGNORECASE)
PAST_TENSE_RE = re.compile(r"(?:\b(?:was|were|had been)|\brefund(?:s|ed)?(?: of)?)\s+(?:a\s+|an\s+|the\s+)?$",
                           re.IGNORECASE)
PAID_CLAIMS_RE = re.compile(
    r"\bpay (?:\S+ ){0,2}(?:to|before you) download\b|\bcosts? (?:\S+ ){0,2}to download\b"
    r"|\bbuy (?:the app|it|this app) for\b|\bpaid once, before download\b",
    re.IGNORECASE)


def clean(text):
    """One kind of hyphen and space, so "distraction‑free" (a non-breaking hyphen) reads as typed."""
    for ch in "‐‑‒­":
        text = text.replace(ch, "-")
    return text.replace(" ", " ").replace(" ", " ")


def free_hits(text):
    """Each word or phrase (any language) saying something costs nothing. Left out: "<word>-free" and a
    few "<word> free" pairs meaning "without" (ad-free, clutter free), free-form and the like, free up,
    feel free, free of <anything but charge, cost, payment, fees>, free from, free update(s)."""
    text = clean(text)
    hits = []
    for rx in FREE_RE:
        for m in rx.finditer(text):
            before, after = text[:m.start()], text[m.end():]
            low_before, low_after = before.lower(), after.lower()
            if before.endswith("-"):
                # "ad-free" means without ads; "cost-free" and "fee-free" mean costs nothing.
                if not re.search(r"\b(?:cost|costs|fee|fees|charge|charges|payment|price|money)-$", low_before):
                    continue
            if rx.pattern == r"\bfree\b":
                if BENIGN_FREE_COMPOUNDS.match(text, m.start()):
                    continue
                prev = re.findall(r"([\w-]+)\s+$", low_before)
                if prev and prev[0] in BENIGN_BEFORE_FREE:
                    continue
                if re.match(r"\s+up\b", low_after) or low_before.rstrip().endswith("feel"):
                    continue
                if re.match(r"\s+from\b", low_after):
                    continue
                if re.match(r"\s+of\b", low_after) and not re.match(r"\s+of\s+(?:charge|cost|payment|fees?)\b", low_after):
                    continue
                if re.match(r"\s+updates?\b", low_after):
                    continue
            hits.append(m.group(0))
    hits += [m.group(0) for m in NO_COST_RE.finditer(text)]
    return hits


def paid_hits(text):
    text = clean(text)
    hits = []
    for m in PAID_DOWNLOAD_RE.finditer(text):
        if not PAST_TENSE_RE.search(text[max(0, m.start() - 30):m.start()]):  # "…was a paid download"
            hits.append(m.group(0))
    hits += [m.group(0) for m in PAID_CLAIMS_RE.finditer(text)]
    return hits


def price_word_hits(text):
    text = clean(text)
    hits = free_hits(text)
    hits += [m.group(0) for m in PRICE_WORDS_RE.finditer(text)]
    hits += [m.group(0) for m in MONEY_RE.finditer(text)]
    return hits


# Saying that a feature needs the purchase, with no amount. Apple 2.3.2: "make sure your app description,
# screenshots, and previews clearly indicate whether any featured items, levels, subscriptions, etc. require
# additional purchases". Read by check_fields for screenshot captions only. (Owner, 23 Nov 2026: "the new
# subline is not clear, i'd prefer the earlier version of in app purchase")
DISCLOSURE_RE = re.compile(r"\bin-app purchases?\b|App\s?内购买|App\s?內購買|アプリ内購入", re.IGNORECASE)


DISCLOSURE_QUOTE_RE = re.compile(r"require\s+additional\s+purchases", re.IGNORECASE)
# Only a caption that says it comes with, or needs, the purchase discloses it, and "No in-app purchases" says the opposite
# (security-reviewer, 24 Nov 2026). A negation counts only beside the purchase: 无限 in "解锁无限语音输入" means unlimited.
POSITIVE_RE = re.compile(
    r"\b(?:with|needs?|requires?|by|through)\s+(?:(?:an?|the|one)\s+)?in-app purchases?\b"
    r"|(?:为|為|一项|一項|需要?|通过|透過)\s*App\s?[内內](?:购买|購買)|アプリ内購入(?:で|が必要|により)", re.IGNORECASE)
NEGATED_RE = re.compile(
    r"(?:\b(?:not|never|no longer|cannot|without)\s+(?:even\s+)?|n['’]t\s+(?:\w+\s+)?)(?:with|needs?|needing|requires?|requiring|by|through)\b"
    r"|\bno(?:body|thing| one)?\b[^.!?;,—–-]{0,20}\b(?:needs?|requires?)\b"
    r"|\b(?:needs?|requires?)\s+no\b|\bin-app purchases?\b[^.!?;,]{0,15}\b(?:not|never|no longer|unnecessary)\b"
    r"|\bin-app purchases?\b[^.!?;,]{0,10}n['’]t\b"
    r"|(?:无需|無需|没有|沒有|不需要|不需|不含|不用|不必|不为|不為|免|无|無|零)\s*(?:任何|通过|透過|额外|額外)?\s*App\s?[内內]"
    r"|(?:不|无|無|未)(?:需要?|通过|透過|为|為)\s*(?:任何)?\s*App\s?[内內]"
    r"|App\s?[内內](?:购买|購買)(?:项目|項目)?\s*(?:为零|為零|并非|並非|不需要|不需|不用|无需|無需)"
    r"|アプリ内購入[^。、]{0,12}(?:なし|無し|不要|ません|ない|いらず|ゼロ)", re.IGNORECASE)


def discloses_purchase_only(text):
    """True when the text names the in-app purchase in one of the phrases above and holds no other price
    word: an amount, "free", "one-time", "subscription" or any other word of price_word_hits still counts."""
    text = clean(text)
    return (bool(POSITIVE_RE.search(text)) and not NEGATED_RE.search(text)
            and not price_word_hits(DISCLOSURE_RE.sub(" ", text)))


def to_number(raw):
    raw = raw.strip()
    if re.fullmatch(r"\d+,\d{1,2}", raw):
        raw = raw.replace(",", ".")
    raw = raw.replace(",", "")
    return float(raw)


def amounts(text):
    out = []
    for m in MONEY_RE.finditer(clean(text)):
        try:
            out.append((m.group(0), to_number(m.group(1) or m.group(2))))
        except ValueError:
            pass
    return out


def words_of(text):
    """Words, with their combining marks kept (Indian scripts and Thai write vowels as marks: splitting on
    `[^\\W_]+` cut "ফ্রন্ট" into single letters, so every shared letter read as a repeated word)."""
    out, cur = [], []
    for ch in text:
        if ch != "_" and unicodedata.category(ch)[0] in "LNM":
            cur.append(ch)
        elif cur:
            out.append("".join(cur))
            cur = []
    if cur:
        out.append("".join(cur))
    return out


def language_of(locale):
    return locale.split("-")[0].split("_")[0].lower()


# ---------------------------------------------------------------- record parsing

def norm(s):
    return re.sub(r"\s+", " ", s.replace(" ", " ")).strip()


def split_cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    cells, cur, i = [], "", 0
    while i < len(line):
        if line[i] == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            cur += "|"
            i += 2
            continue
        if line[i] == "|":
            cells.append(cur.strip())
            cur = ""
        else:
            cur += line[i]
        i += 1
    cells.append(cur.strip())
    return cells


def parse_table(lines):
    rows, header = [], None
    for line in lines:
        if not line.strip().startswith("|"):
            if header is not None and rows:
                break
            continue
        cells = split_cells(line)
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append({header[i]: (cells[i] if i < len(cells) else "") for i in range(len(header))})
    return rows


def field_kind(title):
    base = title.split(":")[0].strip().lower().replace("’", "'")
    return base if base in KINDS else None


def purchase_of(title):
    m = re.match(r"^purchase [^:]+:\s*(\S+)", title, re.IGNORECASE)
    return m.group(1) if m else None


class Record:
    def __init__(self, path, text=None):
        self.path = path
        self.text = text if text is not None else open(path, encoding="utf-8").read()
        self.sections = {}
        current = None
        for line in self.text.splitlines():
            m = re.match(r"^## (.+?)\s*$", line)
            if m:
                current = m.group(1).strip().lower()
                self.sections.setdefault(current, [])
                continue
            if current is not None:
                self.sections[current].append(line)
        self.header = {}
        for line in self.sections.get("header", []):
            m = re.match(r"^\s*-\s*([^:]+):\s*(.*?)\s*$", line)
            if m:
                self.header[m.group(1).strip().lower()] = m.group(2)
        self.fields = self._fields()

    def table(self, name):
        return parse_table(self.sections.get(name.lower(), []))

    def _fields(self):
        """{title: (kind, locale, text)} from '### <Field> (<locale>)' headings, each followed by one
        fenced block."""
        out, title, fence, buf = {}, None, False, []
        for line in self.sections.get("fields", []):
            if not fence:
                m = re.match(r"^### (.+?)\s*$", line)
                if m:
                    title = m.group(1).strip()
                    continue
                if line.strip().startswith("```") and title:
                    fence, buf = True, []
                    continue
            else:
                if line.strip().startswith("```"):
                    fence = False
                    lm = re.match(r"^(.*?)(?:\s*\(([^()]+)\))?$", title)
                    name, locale = lm.group(1).strip(), (lm.group(2) or "—")
                    out[title] = (field_kind(name), locale, "\n".join(buf).strip("\n"))
                    title = None
                    continue
                buf.append(line)
        return out

    def get(self, key, default=""):
        return self.header.get(key.lower(), default)

    def languages(self):
        return [l.strip() for l in self.get("languages").split(",") if l.strip()]


# ---------------------------------------------------------------- sentences

ABBREV = re.compile(r"(?:\b(?:e\.g|i\.e|etc|vs|Mr|Mrs|Dr|No|St|U\.S)\.|^\s*\d+\.)$")
SPLIT = re.compile(r"(?<=[.!?])\s+|(?<=[.!?][\"”’)])\s+|(?<=[。！？])")
BULLET = re.compile(r"^\s*(?:[•\-*·]\s+)")


def split_sentences(line):
    parts = [p for p in SPLIT.split(line) if p and p.strip()]
    merged = []
    for p in parts:
        if merged and ABBREV.search(merged[-1]):
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    return [norm(p) for p in merged if norm(p)]


def units_of(kind, text):
    how = KINDS[kind]["units"]
    if how is None:
        return []
    if how == "whole":
        return [norm(text)] if norm(text) else []
    lines = [BULLET.sub("", l) for l in text.splitlines() if l.strip()]
    if how == "lines":
        return [norm(l) for l in lines]
    out = []
    for l in lines:
        out += split_sentences(l)
    return out


# ---------------------------------------------------------------- the check

class Result:
    def __init__(self, today):
        self.today = today
        self.failures = []   # (key, message)
        self.cannot = []     # messages: couldn't check
        self.notes = []      # listed in the report, don't fail

    def fail(self, code, where, message):
        self.failures.append((f"{code} | {where}", message))

    def cant(self, message):
        self.cannot.append(message)

    def note(self, message):
        self.notes.append(message)


def parse_date(s):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def empty_value(s):
    """A proof or source that proves nothing."""
    s = (s or "").strip().lower()
    return (not s or bool(re.fullmatch(r"[\W_]*", s)) or "not proved" in s or "not recorded" in s
            or bool(re.match(r"(?:todo|tbd|tbc|pending|none|n/a|unknown|not yet|later|soon|\(not)", s))
            or bool(re.search(r"\b(?:will|to be) (?:be )?(?:test|tested|checked|proved|done|run)\b", s)))


def missing_value(s):
    """A setting's value that wasn't seen ("none" can be a real answer, so it counts)."""
    s = (s or "").strip().lower()
    return (not s or bool(re.fullmatch(r"[\W_]*", s)) or "not recorded" in s
            or bool(re.match(r"(?:todo|tbd|unknown|\?)", s)))


def git_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return os.path.dirname(os.path.abspath(path))
        d = parent


SECRET_LABEL = (r"(?:password|passcode|passwd|pwd|pin|api[ _-]?key|secret|token|demo account|reviewer account|"
                r"test account|sandbox account|sign[- ]?in|log[- ]?in|user ?name|credentials?)")
SECRET_SAFE_VALUE = re.compile(
    r"(?i)^(?:kept|in|see|stored|named|the|not|none|n/a|—|-|a|an|from|on|at|with|through|needed|required|"
    r"by|only|its|it's|is|are|was|for|and|or|to|no|nothing|never|value|item|optional|<)\b|^[<(\[`]")


def entropy(s):
    counts = {c: s.count(c) for c in set(s)}
    return -sum(n / len(s) * math.log2(n / len(s)) for n in counts.values())


def secret_like(v):
    """A value that looks made up rather than an English word: digits, mixed case inside, or symbols."""
    v = v.strip(".,;:!?\"'()")
    return len(v) >= 4 and (bool(re.search(r"\d", v)) or bool(re.search(r"[a-z][A-Z]|[A-Z]{2,}[a-z]", v))
                            or bool(re.search(r"[^\w\s.,'-]", v)))


CAMEL_WORDS = re.compile(r"^(?:[A-Z][a-z]{1,}|[a-z]{2,}|[A-Z]{2,}(?=[A-Z][a-z]|\d|$)|\d{1,3}(?!\d))+$")


def camel_name(tok):
    """A code name such as FreeLimitTests/testAnEarlierBuyerHasNoLimit: words of two letters or more."""
    parts = [p for p in re.split(r"[/_=+-]", tok) if p]
    return bool(parts) and all(CAMEL_WORDS.match(p) and len(re.findall(r"[A-Z]?[a-z]{2,}|[A-Z]{2,}", p)) >= 2 for p in parts)


def check_secrets(rec, res):
    """The whole record but the screenshots' SHA-256 column. Reported by line, never by value.
    After ':' or '=' any value counts but a few safe words ("kept in…"); after 'is', a dash, a table
    bar or a space, only a value that looks made up (digits, mixed case, symbols), so "your password is
    encrypted" and "password-protected" don't count. A table whose header names a secret counts every
    filled cell in that column."""
    section, in_shots, secret_cols = "(top)", False, None
    public = [a.strip().lower() for a in rec.get("public addresses").split(",") if a.strip()]
    for n, line in enumerate(rec.text.replace("\\|", "\x00").splitlines(), 1):
        m = re.match(r"^## (.+?)\s*$", line)
        if m:
            section, in_shots = m.group(1), m.group(1).strip().lower() == "screenshots"
        if in_shots:
            line = re.sub(r"`[0-9a-fA-F]{64}`", "", line)
        found = []
        if line.strip().startswith("|"):
            cells = [c.replace("\x00", "|").strip() for c in line.strip().strip("|").split("|")]
            if secret_cols is None:
                secret_cols = [i for i, c in enumerate(cells) if re.fullmatch(r"(?i)(?:demo |test |reviewer )?" + SECRET_LABEL + r"s?", c)]
            elif not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                for i in secret_cols:
                    if i < len(cells) and cells[i] and not SECRET_SAFE_VALUE.match(cells[i]):
                        found.append("password, key or account given by value")
        else:
            secret_cols = None
        line = line.replace("\x00", "|")
        for lm in re.finditer(SECRET_LABEL + r"(?P<sep>\s*[:=]\s*|\s+is\s+|\s+[-—]\s+|\s*\|\s*|\s+)(?P<v>[^\s|]+)",
                              line, re.IGNORECASE):
            strong = lm.group("sep").strip() in (":", "=")
            v = lm.group("v")
            if strong and not SECRET_SAFE_VALUE.match(v):
                found.append("password, key or account given by value")
            elif not strong and secret_like(v) and not SECRET_SAFE_VALUE.match(v):
                found.append("password, key or account given by value")
        if re.search(r"(?i)\bpass\s*[:=]\s*(?!kept\b|in\b|see\b)\S", line):
            found.append("password, key or account given by value")
        for em in re.finditer(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", line):
            if em.group(0).lower() not in public:
                found.append("email address (list a public one under Header, 'Public addresses')")
        shapes = [
            ("API key", r"\b(?:sk|pk|rk)[-_](?:live|test|proj)?[-_]?[A-Za-z0-9]{16,}"),
            ("API key", r"\b(?:ghp|gho|ghs|xox[bpas])[-_][A-Za-z0-9-]{10,}|\bAIza[0-9A-Za-z_-]{20,}|\bAKIA[0-9A-Z]{16}\b"),
            ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
            ("long hex value (use a short commit hash)", r"(?<![0-9A-Fa-f])[0-9a-fA-F]{32,}(?![0-9A-Fa-f])"),
            ("phone number", r"(?<![\w.$/:+-])\+\d[\d\s().-]{6,}\d(?![\w-])"),
            ("phone number", r"(?<![\w.$/:+×x-])(?:\(\d{2,4}\)\s?)?\d{3,4}[\s.-]\d{3,4}(?:[\s.-]\d{3,4})?(?![\w.:×-])"),
        ]
        for what, p in shapes:
            if re.search(p, line):
                found.append(what)
        for tm in re.finditer(r"(?<![\w/.:+=-])[A-Za-z0-9+/=_-]{24,}(?![\w/.+=-])", line):
            tok = tm.group(0)
            if camel_name(tok):
                continue  # a name written in CamelCase, such as a test's
            mixed = re.search(r"[A-Z]", tok) and re.search(r"[a-z]", tok) and re.search(r"\d", tok)
            lower_digits = re.search(r"[a-z]", tok) and len(re.findall(r"\d", tok)) >= 4
            if (mixed and entropy(tok) > 3.5) or (lower_digits and entropy(tok) > 3.8):
                found.append("random-looking token")
        for what in dict.fromkeys(found):
            res.fail("secret", f"line {n}", f"line {n} ({section}) holds something shaped like a {what}: "
                     "name where it's kept, never the value (the value isn't shown here)")


def named_purchase(sentence, value, purchases, cues):
    """The purchases of this price whose own words ('Words that name it') are in the sentence, as whole
    words. Generic words ("unlock", "in-app purchase") never name one: "for US$8.99 and unlock every note"
    could be the app's own price."""
    low = sentence.lower()
    return [pid for pid, p in purchases.items() if p == value
            and any(re.search(r"(?<!\w)" + re.escape(c) + r"(?!\w)", low) for c in cues.get(pid, []))]


def check_sentence_price(res, where, s, price, purchases, cues):
    """The contradiction rules for one sentence of a field or a page."""
    frees = free_hits(s)
    if price > 0 and frees:
        res.fail("price-contradiction", f"{where}: {s}",
                 f"{where} says \"{frees[0]}\" while the store's price is {price:.2f}: \"{s}\"")
    paid = paid_hits(s)
    if price == 0 and paid:
        res.fail("price-contradiction", f"{where}: {s}",
                 f"{where} says \"{paid[0]}\" while the store's price is 0: \"{s}\"")
    for shown, value in amounts(s):
        if price > 0 and value == price:
            continue
        if not named_purchase(s, value, purchases, cues):
            res.fail("price-contradiction", f"{where}: {s}",
                     f"{where} names {shown}, which is neither the app's price ({price:.2f}) nor a purchase's "
                     f"named in the same sentence: \"{s}\"")


def purchase_cues(rec):
    cues = {}
    for r in rec.table("Purchases"):
        words = [w.strip().lower() for w in (r.get("words that name it") or "").split(",") if w.strip()]
        cues[r.get("product id", "")] = words
    return cues


def check_fields(rec, res, price, purchases):
    quotes = {r.get("id", ""): r for r in rec.table("Apple quotes")}
    claims = {r.get("id", ""): r for r in rec.table("Claims")}
    smap = {}
    for r in rec.table("Sentence map"):
        smap[(r.get("field", ""), norm(r.get("sentence", "")))] = r
    used = set()
    cues = purchase_cues(rec)

    for cid, c in claims.items():
        if empty_value(c.get("proof")):
            res.fail("claim", cid, f"claim {cid} has no proof (\"{c.get('proof', '')}\"): {c.get('claim', '')}")
        if empty_value(c.get("source")):
            res.fail("claim", cid, f"claim {cid} has no source")

    for qid, q in quotes.items():
        src, read = q.get("source", ""), parse_date(q.get("read", ""))
        if not re.match(r"https://(?:[\w-]+\.)*apple\.com/", src):
            res.fail("quote", qid, f"quote {qid} isn't from an apple.com page: {src}")
        if not read or read > res.today:
            res.fail("quote", qid, f"quote {qid} has no date read, or a date in the future")
        elif (res.today - read).days > QUOTE_MAX_DAYS:
            res.fail("quote", qid, f"quote {qid} was read {read}, over {QUOTE_MAX_DAYS} days ago: read it again")

    by_locale = {}
    for title, (kind, locale, text) in rec.fields.items():
        if kind is None:
            res.fail("unmapped", title, f"field \"{title}\" isn't a known field ({', '.join(sorted(KINDS))})")
            continue
        spec = KINDS[kind]
        by_locale.setdefault(locale, {})[kind] = text
        if locale != "—" and language_of(locale) not in LANGUAGES:
            res.fail("language", locale, f"{title}: the check has no price words for \"{locale}\"; add its "
                     "words for free, price and pay to submission_check.py first")

        if spec["limit"]:
            n, unit = spec["limit"]
            size = len(text.encode("utf-8")) if unit == "bytes" else len(text)
            if size > n:
                res.fail("limit", title, f"{title}: {size} {unit}, over Apple's {n}")
            if spec.get("min") and size < spec["min"]:
                res.fail("limit", title, f"{title}: {size} {unit}, under Apple's {spec['min']}")

        if kind in ("review notes", "purchase review notes"):
            check_asks(res, title, text)

        pieces = units_of(kind, text) if spec["units"] else [norm(k) for k in text.split(",") if norm(k)]
        for s in pieces:
            check_sentence_price(res, title, s, price, purchases, cues)
            words = price_word_hits(s)
            if words and spec["price"] == "never":
                row = smap.get((title, s))
                allowed = [a.strip() for a in (row or {}).get("allowed by", "").split(",") if a.strip()
                           and a.strip() not in ("—", "-")]
                # The quote named must be 2.3.2's own: an unrelated Apple quote allows nothing.
                disclosed = (kind == "screenshot captions" and discloses_purchase_only(s)
                             and bool([a for a in allowed if a in quotes and DISCLOSURE_QUOTE_RE.search(
                                 quotes[a].get("quote", ""))]))
                if not disclosed:
                    res.fail("price-word", f"{title}: {s}",
                             f"{title} holds price words ({', '.join(sorted(set(words)))}); Apple 2.3.7 keeps "
                             f"pricing out of this field, and nothing can allow it: \"{s}\"")
                for a in (allowed if disclosed else []):
                    if a not in quotes:
                        res.fail("quote", a, f"'Allowed by' names {a}, which isn't in Apple quotes")
            elif words and spec["price"] == "allowance":
                row = smap.get((title, s))
                allowed = [a.strip() for a in (row or {}).get("allowed by", "").split(",") if a.strip()
                           and a.strip() not in ("—", "-")]
                if not [a for a in allowed if a in quotes]:
                    res.fail("price-word", f"{title}: {s}",
                             f"{title} holds price words ({', '.join(sorted(set(words)))}) with no Apple quote "
                             f"in its sentence-map row's 'Allowed by': \"{s}\"")
                for a in allowed:
                    if a not in quotes:
                        res.fail("quote", a, f"'Allowed by' names {a}, which isn't in Apple quotes")

        for s in units_of(kind, text):
            row = smap.get((title, s))
            if row is None:
                res.fail("unmapped", f"{title}: {s}", f"no sentence-map row for {title}: \"{s}\"")
                continue
            used.add((title, s))
            claim = (row.get("claim") or "").strip()
            if not claim:
                res.fail("unmapped", f"{title}: {s}", f"empty claim for {title}: \"{s}\"")
            elif claim.lower() == "no claim":
                res.note(f"no claim: {title}: \"{s}\"")
            else:
                for cid in [c.strip() for c in claim.split(",") if c.strip()]:
                    if cid not in claims:
                        res.fail("claim", f"{title}: {s}", f"{title} maps to claim {cid}, which isn't in the "
                                 f"claims list: \"{s}\"")

    for key in smap:
        if key not in used:
            res.note(f"stale sentence-map row (no such sentence now): {key[0]}: \"{key[1]}\"")

    for locale, kinds in by_locale.items():
        seen = {}
        for kind in ("name", "subtitle", "keywords"):
            tokens = words_of(kinds.get(kind, "").lower())
            counts = {}
            stop = STOP | STOP_BY_LANGUAGE.get(language_of(locale), set())
            for t in tokens:
                if t in stop:
                    continue
                counts[t] = counts.get(t, 0) + 1
                if t in seen and seen[t] != kind:
                    res.fail("repeat-word", f"{locale}: {t}", f"\"{t}\" is in both the {seen[t]} and the {kind} "
                             f"({locale}): Owner's copy rule, never repeat a word across them")
                seen.setdefault(t, kind)
            if kind == "keywords":
                for t, n in counts.items():
                    if n > 1:
                        res.fail("repeat-word", f"{locale}: {t}", f"\"{t}\" is in the keywords {n} times ({locale})")


def check_complete(rec, res, siblings):
    """Every field App Store Connect will show, and the pages Apple links to, must be in the record:
    anything left out keeps whatever App Store Connect holds and is never checked."""
    langs = rec.languages()
    if not langs:
        res.cant("the Header has no 'Languages' (every language the version has in App Store Connect)")
    have = {(k, loc) for _, (k, loc, _) in rec.fields.items()}
    first = rec.get("first version").strip().lower() in ("yes", "true")
    for loc in langs:
        for kind in PER_LANGUAGE + ([] if first else ["what's new"]):
            if (kind, loc) not in have:
                res.cant(f"the record has no {kind} ({loc})")
    for _, (k, loc, _) in rec.fields.items():
        if loc != "—" and langs and loc not in langs:
            res.fail("language", loc, f"a field in {loc}, which isn't in the Header's Languages")
    if not any(k == "review notes" for k, _ in have):
        res.cant("the record has no review notes")
    others = [o for o in siblings if o.get("version") == rec.get("version")]
    for r in rec.table("Purchases"):
        pid = r.get("product id", "")
        for kind in ("purchase display name", "purchase description"):
            for loc in langs:
                found = any(k == kind and l == loc and purchase_of(t) == pid
                            for rr in [rec] + others for t, (k, l, _) in rr.fields.items())
                if not found:
                    res.cant(f"no {kind} for {pid} ({loc}) in this record or another platform's of this version")
    pages = [p.get("page", "").lower() for p in rec.table("Web pages")]
    for need in REQUIRED_PAGES:
        if not any(p.startswith(need.lower()) for p in pages):
            res.cant(f"no '{need}' row under Web pages")


def check_live_state(rec, res):
    rows = rec.table("Live state")
    purchases = [r.get("product id", "") for r in rec.table("Purchases")]
    needed = ["Release option"] + [f"Purchase {p}" for p in purchases if p]
    for need in needed:
        found = [r for r in rows if r.get("item", "").lower().startswith(need.lower())]
        if not found:
            res.cant(f"live state: no row for \"{need}\" (Owner's picture of that App Store Connect page)")
            continue
        for r in found:
            d = parse_date(r.get("date", ""))
            if missing_value(r.get("value")):
                res.cant(f"live state: \"{r.get('item')}\" isn't recorded: Owner's picture is needed")
            elif not d or d > res.today or (res.today - d).days > LIVE_STATE_MAX_DAYS:
                res.cant(f"live state: \"{r.get('item')}\" is dated {r.get('date') or 'never'}: it must be from the "
                         f"last {LIVE_STATE_MAX_DAYS} days, never later than today")
            if empty_value(r.get("source")):
                res.cant(f"live state: \"{r.get('item')}\" has no source")


def check_app_level(rec, res):
    rows = {r.get("item", "").lower(): r for r in rec.table("App-level items")}
    for item in REQUIRED_APP_LEVEL:
        r = next((v for k, v in rows.items() if k.startswith(item.lower())), None)
        if r is None:
            res.fail("app-level", item, f"app-level item \"{item}\" isn't recorded")
            continue
        proved = r.get("last proved", "")
        d = parse_date(proved)
        if proved.lower().startswith("due") and d:
            if d < res.today:
                res.fail("app-level", item, f"\"{item}\" was due {d} and isn't done")
            else:
                res.note(f"app-level item due later: {item}: {r.get('value', '')} (due {d})")
            continue
        if not d or d > res.today or missing_value(r.get("value")):
            res.fail("app-level", item, f"\"{item}\" has no value or no date last proved")
        elif (res.today - d).days > APP_LEVEL_MAX_DAYS:
            res.fail("app-level", item, f"\"{item}\" was last proved {d}, over a year ago")


def check_screenshots(rec, res, root):
    rows = rec.table("Screenshots")
    if not rows:
        res.fail("screenshot", "none", "no screenshots recorded (file, SHA-256, the command that made it)")
    for r in rows:
        f = r.get("file", "").strip("`")
        path = os.path.join(root, f)
        if not os.path.isfile(path):
            res.fail("screenshot", f, f"screenshot not found: {f}")
            continue
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        if digest != r.get("sha-256", "").strip("`").lower():
            res.fail("screenshot", f, f"screenshot changed since it was recorded: {f}")
        if empty_value(r.get("captured by")):
            res.fail("screenshot", f, f"no capture command for {f}")


def check_siblings(rec, res, siblings):
    mine = {(k, loc): t for _, (k, loc, t) in rec.fields.items() if k in ("name", "subtitle")}
    my_privacy = next((r.get("url", "") for r in rec.table("Web pages")
                       if r.get("page", "").lower().startswith("privacy")), "")
    for other in siblings:
        if other.get("version") != rec.get("version"):
            continue
        theirs = {(k, loc): t for _, (k, loc, t) in other.fields.items() if k in ("name", "subtitle")}
        for key in set(mine) & set(theirs):
            if norm(mine[key]) != norm(theirs[key]):
                res.fail("shared-field", f"{key[0]} ({key[1]})", f"the {key[0]} ({key[1]}) differs from "
                         f"{os.path.basename(other.path)}: \"{mine[key]}\" against \"{theirs[key]}\"; Apple keeps one")
        their_privacy = next((r.get("url", "") for r in other.table("Web pages")
                              if r.get("page", "").lower().startswith("privacy")), "")
        if my_privacy and their_privacy and my_privacy != their_privacy:
            res.fail("shared-field", "privacy page", f"the privacy page differs from "
                     f"{os.path.basename(other.path)}; Apple keeps one for the whole app")


BLOCK_TAGS = r"p|li|ul|ol|h\d|div|section|article|header|footer|main|nav|tr|td|th|dd|dt|dl|table|blockquote|figcaption|summary|details|title"


def page_parts(raw):
    """(text lines, meta and title texts, JSON-LD objects, microdata prices) of a page. The source's own
    line breaks are joined first, so a sentence wrapped in the HTML reads as one."""
    ld_raw = re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", raw, re.S | re.I)
    ld, bad = [], 0
    for block in ld_raw:
        try:
            ld.append(json.loads(block))
        except ValueError:
            bad += 1
    metas = []
    for tag in re.findall(r"<meta\b[^>]*>", raw, re.I):
        key = re.search(r"\b(?:name|property|itemprop)\s*=\s*[\"']([^\"']+)", tag, re.I)
        content = re.search(r"\bcontent\s*=\s*\"([^\"]*)\"|\bcontent\s*=\s*'([^']*)'", tag, re.I)
        if key and content and (key.group(1).lower() in ("description", "keywords")
                                or key.group(1).lower().startswith(("og:", "twitter:"))):
            metas.append(html.unescape(content.group(1) if content.group(1) is not None else content.group(2)))
    micro = [html.unescape(m) for m in
             re.findall(r"itemprop\s*=\s*[\"'](?:price|lowPrice|highPrice)[\"'][^>]*\bcontent\s*=\s*[\"']([^\"']*)", raw, re.I)]
    micro += [html.unescape(m) for m in
              re.findall(r"<[^>]*\bitemprop\s*=\s*[\"'](?:price|lowPrice|highPrice)[\"'](?![^>]*\bcontent=)[^>]*>([^<]+)<", raw, re.I)]
    metas += [html.unescape(m) for m in re.findall(r"\balt\s*=\s*\"([^\"]+)\"", raw, re.I)]
    body = re.sub(r"<(script|style|noscript|template)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.S)
    body = re.sub(r"\s+", " ", body)
    body = re.sub(rf"<br\s*/?>|</?(?:{BLOCK_TAGS})\b[^>]*>", "\n", body, flags=re.I)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    lines = [norm(l) for l in body.splitlines() if norm(l)]
    return lines, metas, ld, micro, bad


def walk_ld(node, texts, prices):
    """Every string (texts) and every price with what its own object names (prices): an offer's name,
    description, category or itemOffered, never its parent's, so the app's own offer is never taken
    for a purchase's because the app's description mentions the purchase."""
    if isinstance(node, dict):
        own = [node.get(k) for k in ("name", "description", "category")]
        item = node.get("itemOffered")
        if isinstance(item, dict):
            own += [item.get("name"), item.get("description")]
        elif isinstance(item, str):
            own.append(item)
        context = " ".join(v for v in own if isinstance(v, str))
        for k, v in node.items():
            if k in ("price", "lowPrice", "highPrice") and isinstance(v, (str, int, float)):
                prices.append((str(v), context))
            else:
                walk_ld(v, texts, prices)
    elif isinstance(node, list):
        for v in node:
            walk_ld(v, texts, prices)
    elif isinstance(node, str):
        texts.append(node)


def check_pages(rec, res, price, purchases, fetch):
    cues = purchase_cues(rec)
    for r in rec.table("Web pages"):
        url = r.get("url", "").strip("<>` ")
        if not url.startswith("https://"):
            res.cant(f"web page without an exact https address: {url or r.get('page', '')}")
            continue
        try:
            raw = fetch(url)
        except Exception as error:  # noqa: BLE001 — any failure means the page wasn't read
            res.cant(f"web page couldn't be read: {url} ({error})")
            continue
        lines, metas, ld, micro, bad = page_parts(raw)
        if bad:
            res.cant(f"{url}: {bad} structured-data block(s) couldn't be read")
        texts, prices = [], []
        for block in ld:
            walk_ld(block, texts, prices)
        for raw_price, context in prices:
            m = re.search(r"\d+(?:[.,]\d+)?", raw_price)
            if not m:
                continue
            value = to_number(m.group(0))
            if value == price:
                continue
            if named_purchase(context, value, purchases, cues):
                continue
            res.fail("web-price", f"{url}: {raw_price}", f"{url}: a structured price of {raw_price} is neither the "
                     f"store's ({price:.2f}) nor a purchase's named beside it")
        for raw_price in micro:
            m = re.search(r"\d+(?:[.,]\d+)?", raw_price)
            if m and to_number(m.group(0)) != price:
                res.fail("web-price", f"{url}: {raw_price}", f"{url}: a page price of {raw_price} isn't the "
                         f"store's ({price:.2f})")
        for text in lines + metas + texts:
            for s in split_sentences(norm(clean(text))):
                check_sentence_price(res, url, s, price, purchases, cues)


def check_drift(rec, res, live):
    if not live or norm(str(live.get("version", ""))) != norm(rec.get("version")):
        res.note(f"drift: not checked, the store shows version {live.get('version') if live else '?'}, "
                 f"this record is {rec.get('version')}")
        return
    loc = {"us": "en-US", "gb": "en-GB", "au": "en-AU", "ca": "en-CA"}.get(rec.get("store country", "us"), "en-US")
    for kind, key in (("description", "description"), ("what's new", "releaseNotes")):
        mine = next((t for _, (k, l, t) in rec.fields.items() if k == kind and l == loc), None)
        theirs = live.get(key)
        if mine is None or theirs is None:
            continue
        if norm(mine) != norm(theirs):
            res.fail("drift", kind, f"the live {kind} differs from the record ({loc}): read the store and "
                     f"bring the record up to date, or find what changed")


# ---------------------------------------------------------------- asking Apple to bend a rule

# Review notes and replies give facts: how to test, and why. Three kinds of sentence ask Apple to bend a rule
# instead (each part of a kind must be in one clause). Tested 19 Nov 2026 (Exploration/studio-v6/
# review-notes-check-test.py): all six real requests on record stopped, among them Easy Keyboard's notes and the
# reply drafted after Easy Notes 1.1's first rejection; no notes Apple approved stopped, in 91 store files of six
# apps. On ten sentences written after the list (review-notes-check-fresh-test.py) it stopped 0 of 5 new requests
# and 2 of 5 fine lines, so it stops known wordings only: new ones are the App Review checker's job.
ASK_ACCEPT = re.compile(r"\b(?:un)?acceptable\b|\bnot allowed\b|\bpermitted\b", re.I)
ASK_ASK = re.compile(r"\btell us\b|\blet us know\b|\bsay which\b|\bconfirm\b|\badvise\b|\bif\b|\bwhether\b|\?", re.I)
ASK_WHICH = re.compile(r"\b(?:say|tell us|let us know) which\b", re.I)
ASK_DROP = re.compile(r"\b(?:remove|drop|take out|leave out)\b|\bbuild without\b", re.I)
ASK_TERMS = re.compile(
    r"\bapprove\b[^.?!]{0,60}\b(?:on (?:that|this|the) basis|anyway|regardless|as (?:it is|is|submitted))\b"
    r"|\b(?:make|grant|allow) (?:us )?an exception\b|\bon (?:that|this) basis\b", re.I)
ASK_CHANGE = re.compile(r"\b(?:will|'ll|becomes?|goes|changes?|switch(?:es)?|moves?|going to|set|sets|update[sd]?)\b",
                        re.I)
ASK_WHEN = re.compile(
    r"\b(?:when|once|after|before|at|on|upon|until)\b[^.?!]{0,30}\b(?:released?|release day|approved|approval)\b"
    r"|\bin (?:a|the) (?:future|next|coming) (?:version|update|release|build)\b"
    r"|\b(?:a|the) later (?:version|update|release|build)\b", re.I)


def asks_apple(sentence):
    """The kinds of request in one sentence, each found within one clause (split at ';')."""
    out = []
    for s in re.split(r"(?<=;)\s+", clean(sentence).replace("’", "'")):
        if (ASK_ACCEPT.search(s) and ASK_ASK.search(s)) or (ASK_WHICH.search(s) and ASK_DROP.search(s)):
            out.append("asks what Apple will accept")
        if ASK_TERMS.search(s):
            out.append("asks approval on our terms")
        if ASK_CHANGE.search(s) and ASK_WHEN.search(s):
            out.append("promises a later change")
    return list(dict.fromkeys(out))


def check_asks(res, title, text):
    for s in units_of("review notes", text):
        found = asks_apple(s)
        if found:
            res.fail("asks-apple", f"{title}: {s}",
                     f"{title} {' and '.join(found)}: \"{s}\". Notes and replies give facts; a build or listing that "
                     "doesn't fit a rule is changed before it's sent")


# ---------------------------------------------------------------- what Owner decided

DECIDED_FILE = "features/DECIDED.md"
DECIDED_HEADER = ["item", "language", "exact value", "owner's words", "date"]
DECIDED_MAX = 1_000_000  # bytes (unsourced): a list is a page of text
DECIDED_LINE_MAX = 2000  # characters in one line (unsourced)
# Control characters, direction marks and characters that show as nothing, anywhere in the list (a line break is \n only).
DECIDED_HIDDEN = re.compile("[\x00-\x09\x0b-\x1f\x7f-\x9f\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180e\u200b-\u200f"
                            "\u2028-\u202e\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0\U000e0000-\U000e0fff]")
GIT = "/Library/Developer/CommandLineTools/usr/bin/git"
# Nothing from outside the repository: no system or global settings, no replaced objects, no fetch, no prompt.
GIT_ENV = {"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_ALLOW_PROTOCOL": ""}
GIT_SECONDS = 10  # unsourced


def git_read(root, *args):
    """What git prints, or None when it fails."""
    r = subprocess.run([GIT, "--no-replace-objects", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-C",
                        root, *args], env=GIT_ENV, stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_SECONDS)
    return r.stdout if r.returncode == 0 else None


def blob_id(data, length):
    h = hashlib.sha256 if length == 64 else hashlib.sha1
    return h(b"blob %d\0" % len(data) + data).hexdigest()


def read_decided(root, strict=False):
    """(the list's text, None) or (None, why not): features/DECIDED.md as last committed, and only when the copy on
    disk is the same. A list changed to make the check pass is refused until it is committed, and that commit waits
    for Owner. strict (the sending tool): .git is a real folder of this repository, never a pointer to another."""
    path = os.path.join(root, *DECIDED_FILE.split("/"))
    try:
        if strict:
            dot = os.path.join(root, ".git")
            if not stat.S_ISDIR(os.lstat(dot).st_mode):
                return None, f"{plain_shown(root)} isn't a repository's own folder (a worktree or a pointer to another)"
            at = git_read(root, "rev-parse", "--absolute-git-dir")
            if at is None or os.path.realpath(at.decode("utf-8", "replace").rstrip("\n")) != os.path.realpath(dot):
                return None, f"{plain_shown(root)} isn't a repository's own folder"
        top = git_read(root, "rev-parse", "--show-toplevel")
        if top is None or os.path.realpath(top.decode("utf-8", "replace").rstrip("\n")) != os.path.realpath(root):
            return None, f"{plain_shown(root)} isn't the top of a git repository, so what Owner decided can't be read"
        oid = (git_read(root, "rev-parse", "--verify", "-q", "HEAD:" + DECIDED_FILE) or b"").decode("ascii", "replace").strip()
        committed = git_read(root, "cat-file", "blob", oid) if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", oid) else None
        if committed is not None and blob_id(committed, len(oid)) != oid:
            return None, f"{DECIDED_FILE} in this repository isn't what its commit names (a damaged object)"
    except (OSError, subprocess.SubprocessError) as error:
        return None, f"git couldn't read what Owner decided ({type(error).__name__})"
    disk = None
    try:
        for p in (os.path.dirname(path), path):
            if stat.S_ISLNK(os.lstat(p).st_mode):
                return None, f"{DECIDED_FILE} or its folder is a link: it must be a plain file"
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None, f"{DECIDED_FILE} isn't a plain file"
        with open(path, "rb") as f:
            disk = f.read(DECIDED_MAX + 1)
    except FileNotFoundError:
        pass
    except OSError as error:
        return None, f"{DECIDED_FILE} can't be read ({type(error).__name__})"
    if committed is None and disk is None:
        return None, f"no list: {DECIDED_FILE} isn't in this repository. Owner confirms the app's lines first"
    if committed is None:
        return None, f"{DECIDED_FILE} isn't in the last commit: commit it first"
    if disk is None:
        return None, f"{DECIDED_FILE} is committed but missing on disk"
    if disk != committed:
        return None, f"{DECIDED_FILE} on disk isn't the committed one: commit the change first (that waits for Owner)"
    if len(disk) > DECIDED_MAX:
        return None, f"{DECIDED_FILE} is too large to read"
    try:
        return committed.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, f"{DECIDED_FILE} isn't UTF-8"


BRANCHES_MAX = 200  # unsourced: more than any project here has


def list_history(root, res):
    """Notes: when the list last changed on this branch, and other branches that hold another list (this copy may be
    behind). Nothing is proved by them; they show a change no prompt saw, such as a merge."""
    def short(b):
        return plain_shown((b or b"").decode("utf-8", "replace").strip())[:200]
    try:
        last = git_read(root, "log", "-1", "--no-show-signature", "--no-ext-diff", "--no-textconv", "--no-color",
                        "--format=%cs %h %s", "HEAD", "--", DECIDED_FILE)
        if last:
            res.note(f"what Owner decided: {DECIDED_FILE} last changed {short(last)}")
        refs = git_read(root, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads") or b""
        lines = refs.decode("utf-8", "replace").splitlines()
        mine, others = git_read(root, "rev-parse", "--verify", "-q", "HEAD:" + DECIDED_FILE), []
        for line in lines[:BRANCHES_MAX]:
            name, _, commit = line.rpartition(" ")
            theirs = git_read(root, "rev-parse", "--verify", "-q", f"{commit}:{DECIDED_FILE}")
            if theirs and theirs != mine:
                others.append(name)
    except (OSError, subprocess.SubprocessError):
        res.note(f"what Owner decided: the history of {DECIDED_FILE} couldn't be read")
        return
    if others:
        res.note(f"what Owner decided: {DECIDED_FILE} differs on {len(others)} other branch(es), so this one may be behind: "
                 + plain_shown(", ".join(others[:5])))
    if len(lines) > BRANCHES_MAX:
        res.note(f"what Owner decided: only {BRANCHES_MAX} of {len(lines)} branches were compared")


def plain_shown(s):
    """Text from a file made safe to show: control characters and direction marks as \\u{...}."""
    return DECIDED_HIDDEN.sub(lambda m: f"\\u{{{ord(m.group(0)):04x}}}", s.replace("\n", " ⏎ ").replace("\t", " "))


DECIDED_LANGUAGE = re.compile(r"^(?:all|[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)$")
DECIDED_PRICE = re.compile(r"^(?:Free|US\$(\d{1,4}(?:\.\d{2})?))$")


def parse_decided(text, today):
    """([{item, pid, language, value, price}], [problems]): the rows of the one '## App Store' table, strictly. Every
    other section is for people, and the guard alone reads it."""
    rows, bad, inside, sections, header, level = [], [], False, 0, None, 0
    for n, line in enumerate(text.split("\n"), 1):
        where = f"line {n} of {DECIDED_FILE}"
        if DECIDED_HIDDEN.search(line):
            bad.append((where, f"{where} holds a control character, direction mark or other hidden character"))
            continue
        if len(line) > DECIDED_LINE_MAX:
            bad.append((where, f"{where} is over {DECIDED_LINE_MAX} characters"))
            continue
        m = re.match(r" {0,3}(#{1,6}) (.*)$", line)
        if m and inside and len(m.group(1)) > level:
            bad.append((where, f"{where}: no heading may sit inside the App Store section"))
            continue
        if m:
            inside, level = m.group(2).strip().lower().startswith("app store"), len(m.group(1))
            sections += inside
            header = None
            continue
        if not inside or not line.strip():
            continue
        if "```" in line or "~~~" in line or "<!--" in line or "-->" in line:
            bad.append((where, f"{where}: no code box or comment may sit in the App Store table"))
            continue
        if not line.strip().startswith("|"):
            bad.append((where, f"{where}: only the table may sit in the App Store section (each line starts with '|')"))
            continue
        cells = split_cells(line)
        low = [c.lower().replace("’", "'") for c in cells]
        if header is None:
            header = low
            if low != DECIDED_HEADER:
                bad.append((where, f"{where}: the table's columns must be Item, Language, Exact value, Owner's words, Date"))
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c) and any(cells):
            continue
        if len(cells) != 5:
            bad.append((where, f"{where} has {len(cells)} cells, not 5 (a '|' inside a value is written '\\|')"))
            continue
        item, language, value, words, date = cells
        item = item.strip("` ")
        pm = re.fullmatch(r"purchase price (\S+)", item, re.IGNORECASE)
        kind = "purchase price" if pm else item.lower()
        if not pm and kind not in ("name", "subtitle", "app price"):
            bad.append((where, f"{where}: \"{plain_shown(item)}\" isn't an item the check reads (name, subtitle, app price, "
                        "purchase price <product ID>); other decisions go in another section"))
            continue
        row = {"item": kind, "pid": pm.group(1) if pm else None, "value": value, "language": None, "price": None}
        if kind in ("name", "subtitle"):
            if not DECIDED_LANGUAGE.match(language):
                bad.append((where, f"{where}: the language must be all, en or one language such as de-DE"))
                continue
            row["language"] = language
        else:
            price = DECIDED_PRICE.match(value)
            if language not in ("", "—", "-") or not price:
                bad.append((where, f"{where}: a price has no language (—) and reads Free or US$4.99"))
                continue
            row["price"] = float(price.group(1) or 0)
        d = parse_date(date)
        if not value:
            bad.append((where, f"{where} has no value"))
        elif not re.search(r"[\"“][^\"“”]*\w[^\"“”]*[\"”]", words):
            bad.append((where, f"{where} has no words of Owner's in quotes"))
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or not d or d > today:
            bad.append((where, f"{where} has no date (YYYY-MM-DD), or a date later than today"))
        else:
            rows.append(row)
    if sections != 1:
        bad.append(("App Store section", f"{DECIDED_FILE} must have exactly one '## App Store' section; it has {sections}"))
    return rows, bad


def decided_covers(row, locale):
    lang = row["language"].lower()
    return lang in ("all", locale.lower()) or ("-" not in lang and locale.lower().startswith(lang + "-"))


def check_decided(rec, res, price, purchases, decided, live=None, strict=False):
    """decided: (the list's text, None) or (None, why not), as read_decided gives it. Once Apple's lookup shows this
    version live there is nothing left to submit: a missing list or line is then a note, never a false claim. In the
    sending tool's run (strict) it always fails: Apple's lookup may show another platform's version."""
    text, problem = decided
    is_live = bool(live) and norm(str(live.get("version", ""))) == norm(rec.get("version"))

    def missing(where, message):
        if is_live and not strict:
            res.note("what Owner decided: " + message)
        else:
            res.fail("decided", where, message + " (the listing isn't said to be wrong: it has nothing to compare with)")

    if problem:
        if problem.startswith("no list"):
            missing("the list", problem)
        else:
            res.fail("decided", "the list", problem)
        return
    rows, bad = parse_decided(text, res.today)
    for where, message in bad:
        res.fail("decided", where, message)
    if bad:
        return
    seen = set()
    for r in rows:
        key = (r["item"], r["pid"], (r["language"] or "").lower())
        if key in seen:
            res.fail("decided", "a double line", f"{DECIDED_FILE} has two lines for {plain_shown(decided_title(r))}")
        seen.add(key)

    def differs(what, mine, his):
        same = unicodedata.normalize("NFKC", norm(mine)) == unicodedata.normalize("NFKC", norm(his))
        res.fail("decided", what, f"the {what} is \"{plain_shown(mine)}\"; Owner decided \"{plain_shown(his)}\" "
                 f"({DECIDED_FILE})" + (" (they look the same, but their characters differ)" if same else ""))

    texts = {}
    for title, (kind, locale, value) in rec.fields.items():
        if kind in ("name", "subtitle"):
            if (kind, locale) in texts:
                res.fail("decided", f"{kind} ({locale})", f"the record holds two {kind} fields for {locale}")
            texts[(kind, locale)] = value
    pids = [r.get("product id", "") for r in rec.table("Purchases") if r.get("product id")]
    for pid in sorted({p for p in pids if pids.count(p) > 1}):
        res.fail("decided", f"purchase price {plain_shown(pid)}", f"the record has two Purchases rows for {plain_shown(pid)}")
    langs = rec.languages()
    needed = [l for l in langs if language_of(l) == "en"] or langs
    for kind in ("name", "subtitle"):
        for locale in sorted(set(langs) | {l for k, l in texts if k == kind}):
            covering = [r for r in rows if r["item"] == kind and decided_covers(r, locale)]
            what = f"{kind} ({locale})"
            if len(covering) > 1:
                res.fail("decided", what, f"{DECIDED_FILE} has {len(covering)} lines that cover the {what}; only one may")
            elif covering and (kind, locale) in texts:
                if texts[(kind, locale)] != covering[0]["value"]:
                    differs(what, texts[(kind, locale)], covering[0]["value"])
            elif not covering and locale in needed:
                missing(what, f"{DECIDED_FILE} has no line for the {what}: Owner confirms it first")
            elif not covering:
                res.note(f"not on Owner's list, so not compared: the {what}")

    def money(v):
        return "Free" if v == 0 else f"US${v:.2f}"

    release = [r for r in rec.table("At release") if re.search(r"\bprice\b", r.get("item", ""), re.IGNORECASE)
               and not re.search(r"\bpurchase\b", r.get("item", ""), re.IGNORECASE)]
    wanted, where = price, "store's price"
    if len(release) > 1:
        res.fail("decided", "app price", "the record has more than one 'Price at release' row")
    elif release and not is_live:  # once live, the store's own price counts: a forgotten change shows
        m = PRICE_AT_RELEASE.match(release[0].get("value", "").strip())
        wanted, where = (float(m.group(1)) if m else None), "record's price at release"
    if live is None:
        pictured = next((r.get("value", "").strip() for r in rec.table("Live state") if r.get("item", "").lower() == "price"), "")
        if not re.match(r"(?i)(?:free\b|US\$)", pictured):
            res.cant(f"the pictured price \"{plain_shown(pictured)}\" isn't Free or in US$, so it can't be compared with "
                     "what Owner decided")
    if live and str(live.get("currency") or "USD").upper() != "USD":
        res.cant(f"what Owner decided is in US$, and the store's price is in {live.get('currency')}: set 'Store country: us'")
    line = [r for r in rows if r["item"] == "app price"]
    if not line:
        missing("app price", f"{DECIDED_FILE} has no line for the app price: Owner confirms it first")
    elif wanted is None:
        res.fail("decided", "app price", "the record's 'Price at release' can't be read")
    elif len(line) == 1 and line[0]["price"] != wanted:
        res.fail("decided", "app price", f"the {where} is {money(wanted)}; Owner decided {money(line[0]['price'])} "
                 f"({DECIDED_FILE})")
    listed = {r["pid"]: r for r in rows if r["item"] == "purchase price"}
    for pid, amount in purchases.items():
        if pid not in listed:
            missing(f"purchase price {pid}", f"{DECIDED_FILE} has no line for purchase price {plain_shown(pid)}: Owner confirms it first")
        elif amount is not None and listed[pid]["price"] != amount:
            res.fail("decided", f"purchase price {pid}", f"the record's price for {plain_shown(pid)} is {money(amount)}; Owner decided "
                     f"{money(listed[pid]['price'])} ({DECIDED_FILE})")
        raw = next((r.get("price (us$)", "") for r in rec.table("Purchases") if r.get("product id", "") == pid), "")
        if not re.fullmatch(r"(?:US\$\s?)?\d{1,4}(?:\.\d{1,2})?", raw.strip()):
            res.cant(f"the price \"{plain_shown(raw)}\" of {plain_shown(pid)} under Purchases isn't a US$ amount")
        for r in rec.table("Live state"):  # Owner's picture, where it shows the price
            shown_prices = [v for _, v in amounts(r.get("value", ""))]
            if pid not in listed or not shown_prices or not re.match(
                    rf"purchase {re.escape(pid)}(?![\w.])", r.get("item", "").strip(), re.IGNORECASE):
                continue
            if "US$" not in r.get("value", "").replace(" ", "").replace("USD", "US$"):
                res.cant(f"the live state of {plain_shown(pid)} shows a price that isn't in US$")
            elif set(shown_prices) != {listed[pid]["price"]}:
                res.fail("decided", f"purchase price {pid} in the live state", f"App Store Connect shows "
                         f"{money(shown_prices[0])} for {plain_shown(pid)}; Owner decided {money(listed[pid]['price'])} ({DECIDED_FILE})")
    for pid in listed:
        if pid not in purchases:
            res.note(f"on Owner's list, but not in this record: purchase price {plain_shown(pid)}")


def decided_title(row):
    return row["item"] + (f" {row['pid']}" if row["pid"] else "") + (f" ({row['language']})" if row["language"] else "")


# ---------------------------------------------------------------- the App Review check's verdict

# The App Review checker's verdicts that let the texts be pasted: its VERDICT line (agents/app-review-specialist.md,
# Output: "VERDICT: READY | NOT READY (<n> blockers) | READY WITH RISKS (<n>)"), never its route line for a rejection
# (FIX FIRST, REPLY, APPEAL). Its risks go to Owner in his report (submission-process.md, part F).
READY_RE = re.compile(r"^(?:VERDICT:\s*)?READY(?:\s+WITH\s+RISKS(?:\s*\(\d+\))?)?$", re.I)


def fingerprint(texts):
    """16 hex digits of SHA-256 over every text to paste, each with its title. Any change to any text, or a text
    added or taken out, gives a new one. Short, so the secret search never takes it for a key."""
    blob = json.dumps(sorted(texts.items()), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def section_rows(lines):
    """Every row of every table in a section, in order: a row added after a blank line or a note still counts, so
    the bottom row is the last one written."""
    rows, header = [], None
    for line in lines:
        if not line.strip().startswith("|"):
            continue
        cells = split_cells(line)
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        low = [c.lower() for c in cells]
        if header is None or low == header:
            header = low
            continue
        rows.append({header[i]: (cells[i] if i < len(cells) else "") for i in range(len(header))})
    return rows


def record_texts(rec):
    return {title: text for title, (_, _, text) in rec.fields.items()}


def check_review_verdict(rec, res, texts):
    """The gate: the texts are pasted only after the App Review checker has read these exact texts. After both
    of Apple's messages on Easy Notes 1.1 (16 and 17 Nov 2026) no App Review check ran, though a written rule
    asked for one (PlainTextEditor/docs/price-mistake-review.md: "A written rule was skipped twice"). It can't
    tell a verdict typed in without a run, or a checker misled by its brief."""
    fp = fingerprint(texts)
    rows = [r for r in section_rows(rec.sections.get("app review check", [])) if any(v.strip() for v in r.values())]
    if not rows:
        res.fail("no-app-review-check", fp, "no App Review check row: the App Review checker reads this file and "
                 f"this output first, then its VERDICT line, the date and the fingerprint {fp} go in a row at the "
                 "bottom of '## App Review check'")
        return
    r = rows[-1]
    verdict, d, seen = norm(r.get("verdict", "")), parse_date(r.get("date", "")), r.get("fingerprint", "").strip("` ")
    if not READY_RE.match(verdict):
        res.fail("no-app-review-check", fp, f"the bottom row's verdict is \"{verdict or 'empty'}\": only the checker's "
                 "VERDICT line counts (READY or READY WITH RISKS); fix what it found, then it reads the new text")
    elif not d or d > res.today:
        res.fail("no-app-review-check", fp, "the App Review check row has no date, or a date later than today")
    elif seen != fp:
        res.fail("no-app-review-check", fp, f"the texts changed since the App Review checker read them (its "
                 f"fingerprint {seen or 'none'}, now {fp}): it reads them again")
    elif empty_value(r.get("report")):
        res.fail("no-app-review-check", fp, "the App Review check row doesn't say where the checker's report is")


def fenced_text(lines):
    """The first fenced block in a section's lines, or None."""
    buf, inside = [], False
    for line in lines:
        if line.strip().startswith("```"):
            if inside:
                return "\n".join(buf).strip("\n")
            inside = True
            continue
        if inside:
            buf.append(line)
    return None


def check_reply(path, today=None, text=None):
    """A reply to App Review, drafted in a file beside the record: printed to paste only on a pass."""
    if text is None and not os.path.isfile(path):
        print(f"COULDN'T CHECK: no reply file at {path}")
        return 2
    rec = Record(path, text)
    reply = fenced_text(rec.sections.get("reply", []))
    if not reply or not reply.strip():
        print(f"COULDN'T CHECK: {path} has no '## Reply' section holding the reply in one fenced block")
        return 2
    res = Result(today or datetime.date.today())
    check_secrets(rec, res)
    check_asks(res, "Reply", reply)
    check_review_verdict(rec, res, {"Reply": reply})
    overridden = apply_overrides(rec, res)
    return report(rec, res, overridden, heading=f"Reply to App Review: {path}", texts={"Reply": reply})


class SameHostRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new, old = urllib.parse.urlparse(newurl), urllib.parse.urlparse(req.full_url)
        if new.hostname != old.hostname or new.scheme != "https":
            raise urllib.error.URLError(f"redirected away ({new.scheme}://{new.hostname})")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(SameHostRedirects)


def lookup(app_id, country, platform):
    entity = "&entity=desktopSoftware" if platform == "mac" else ""
    url = f"https://itunes.apple.com/lookup?id={int(app_id)}&country={urllib.parse.quote(country)}{entity}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with OPENER.open(req, timeout=20) as response:
        data = json.load(response)
    results = data.get("results") or []
    return results[0] if results else None


def fetch_page(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with OPENER.open(req, timeout=20) as response:
        return response.read().decode("utf-8", "replace")


def decided_of(rec, root, strict):
    """(the list, None) or (None, why not) for a record: of the repository it sits in. In strict mode that repository is
    the one the sending tool named and tied to the app, or nothing is read."""
    home = git_root(rec.path)
    if strict and root is not None and os.path.realpath(home) != os.path.realpath(root):
        return None, "the record isn't in the repository the sending tool named"
    return read_decided(home, strict)


# ---------------------------------------------------------------- dropped-rank

# The stores searched for a language when the record's '## Search phrases' table names none. Mouse Aide's
# baselines (Store/submissions/1.5/baseline) track these.
RANK_STORES = {"en-US": ["us"], "en-GB": ["gb"], "de-DE": ["de"], "zh-Hans": ["cn"], "zh-Hant": ["tw", "hk"],
               "fr-FR": ["fr"], "ja": ["jp"], "es-ES": ["es"]}
RANK_MAX_SEARCHES = 120
# Unsourced: a gap chosen to stay well under any rate limit; Apple's own figure for its search was not read for this.
RANK_PAUSE = 3.0
CJK = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]")


def version_key(v):
    try:
        return tuple(int(x) for x in v.strip().split("."))
    except ValueError:
        return None


def previous_record(rec):
    """The record of the version before this one, same platform file, in Store/submissions/<version>/; or None."""
    here = os.path.dirname(os.path.abspath(rec.path))
    root, name = os.path.dirname(here), os.path.basename(rec.path)
    mine = version_key(rec.get("version") or os.path.basename(here))
    if mine is None or not os.path.isdir(root):
        return None
    best = None
    for d in os.listdir(root):
        k = version_key(d)
        p = os.path.join(root, d, name)
        if k is not None and k < mine and os.path.isfile(p) and (best is None or k > best[0]):
            best = (k, p)
    return Record(best[1]) if best else None


def search_words(kind, text):
    """The words a search field holds: keywords split at commas (and each one's words), name and subtitle at spaces
    and punctuation. Latin words lowercased; Chinese and Japanese kept as runs of characters."""
    parts = text.split(",") if kind == "keywords" else [text]
    out = set()
    for part in parts:
        part = part.strip().lower()
        if not part:
            continue
        for chunk in re.split(r"[\s,.:;!?()\[\]\"'“”‘’、，。：；！？（）「」『』【】&+/\-–—·•]+", part):
            if chunk:
                out.add(chunk)
        if kind == "keywords" and " " in part:
            out.add(part)
    return out


def word_in(word, text):
    if CJK.search(word):
        return word in text
    return re.search(r"(?<![0-9a-zà-ÿß])" + re.escape(word) + r"(?![0-9a-zà-ÿß])", text) is not None


def search_fields(rec, locale):
    return {kind: text for _, (kind, loc, text) in rec.fields.items()
            if loc == locale and kind in ("name", "subtitle", "keywords")}


def search_rank(term, country, platform):
    """The app IDs Apple's public search lists for a term in a store, in order (top 200)."""
    entity = "macSoftware" if platform == "mac" else "software"
    url = ("https://itunes.apple.com/search?term=" + urllib.parse.quote(term) + "&country=" +
           urllib.parse.quote(country) + "&entity=" + entity + "&limit=200")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with OPENER.open(req, timeout=20) as response:
        data = json.load(response)
    return [r.get("trackId") for r in data.get("results") or []]


def check_dropped_rank(rec, res, search=None, previous=None, pause=None):
    """dropped-rank: each word the previous version's search fields had in a language and this one doesn't, searched
    alone and in every '## Search phrases' row that contains it, in that language's stores."""
    prev = previous_record(rec) if previous is None else previous
    if prev is None:
        res.note("no previous version's record beside this one: no search word compared (dropped-rank)")
        return
    search = search or search_rank
    pause = RANK_PAUSE if pause is None else pause
    try:
        app_id = int(rec.get("app id"))
    except ValueError:
        res.cant("dropped-rank: the record's app ID isn't a number")
        return
    phrases = [(r.get("phrase", "").strip().lower(), [c.strip().lower() for c in re.split(r"[,\s]+", r.get("stores", ""))
                                                       if c.strip()])
               for r in rec.table("Search phrases") if r.get("phrase", "").strip()]
    done, asked, losses = {}, 0, 0
    for locale in rec.languages():
        before, now = search_fields(prev, locale), search_fields(rec, locale)
        if not before:
            continue
        now_text = " ".join(now.values()).lower()
        now_words = set()
        for kind, text in now.items():
            now_words |= search_words(kind, text)
        dropped = sorted({w for kind, text in before.items() for w in search_words(kind, text)
                          if w not in now_words and not word_in(w, now_text) and len(w) > 1})
        stores = RANK_STORES.get(locale)
        for word in dropped:
            tries = [(word, stores)] + [(ph, st or stores) for ph, st in phrases if ph != word and word_in(word, ph)]
            for phrase, where in tries:
                if not where:
                    res.cant(f"dropped-rank: no store known for {locale}; add it to the phrase's row under "
                             "'## Search phrases'")
                    break
                for country in where:
                    if (phrase, country) not in done:
                        if asked >= RANK_MAX_SEARCHES:
                            res.cant(f"dropped-rank: more than {RANK_MAX_SEARCHES} searches needed; not all "
                                     "dropped words were checked")
                            return
                        if asked and pause:
                            import time
                            time.sleep(pause)
                        asked += 1
                        try:
                            done[(phrase, country)] = search(phrase, country, rec.get("platform"))
                        except (urllib.error.URLError, ValueError, TimeoutError, OSError) as error:
                            res.cant(f"dropped-rank: Apple's search for '{phrase}' in {country} couldn't be read "
                                     f"({error})")
                            done[(phrase, country)] = None
                    ids = done[(phrase, country)]
                    if ids and app_id in ids:
                        losses += 1
                        res.fail("dropped-rank", f"{locale}: {word}",
                                 f"'{phrase}' ranks {ids.index(app_id) + 1} in {country.upper()} today (Apple's public "
                                 f"search), and {prev.get('version')}'s fields had '{word}' that {rec.get('version')} "
                                 "drops. Keep the word, or show Owner old -> new with this rank and put his words in "
                                 "an override for this key.")
    res.note(f"dropped-rank: {asked} search(es) against {prev.get('version')}'s fields, {losses} rank(s) at risk")


def run_check(rec, today=None, live=None, fetch=fetch_page, siblings=(), root=None, strict=False, live_state=None,
              command=None, decided=None, search=None, previous=None, rank_pause=None):
    """The full check. live: the lookup's result (None for a new app: the price then comes from the
    live-state row "Price", Owner's picture). decided: what read_decided gives (the self-test passes its own list;
    everything else reads the repository's)."""
    res = Result(today or datetime.date.today())
    purchases = {}
    for r in rec.table("Purchases"):
        try:
            purchases[r.get("product id", "")] = to_number(re.sub(r"[^\d.,]", "", r.get("price (us$)", "")))
        except ValueError:
            purchases[r.get("product id", "")] = None
            res.cant(f"the price of {r.get('product id', '?')} under Purchases can't be read")
    if live is not None:
        if not isinstance(live.get("price"), (int, float)):
            res.cant("Apple's lookup gave no price for this app")
            return res, None
        price = float(live["price"])
        res.note(f"store price now: {live.get('formattedPrice', price)} (Apple's lookup)")
    else:
        row = next((r for r in rec.table("Live state") if r.get("item", "").lower() == "price"), None)
        d = parse_date((row or {}).get("date", ""))
        if not row or not d or d > res.today or (res.today - d).days > LIVE_STATE_MAX_DAYS:
            res.cant("no live price: the store's lookup has no result and no recent picture of the price page")
            return res, None
        value = row.get("value", "").strip().lower()
        try:
            price = 0.0 if value.startswith("free") else to_number(re.sub(r"[^\d.,]", "", value))
        except ValueError:
            res.cant(f"the price in the live state can't be read: {row.get('value')}")
            return res, None
        res.note(f"store price now: {row.get('value')} (from {row.get('source')}, {d})")
    check_secrets(rec, res)
    check_complete(rec, res, siblings)
    check_fields(rec, res, price, purchases)
    if decided is None:
        decided = decided_of(rec, root, strict)
        list_history(git_root(rec.path), res)
    check_decided(rec, res, price, purchases, decided, live, strict)
    check_review_verdict(rec, res, record_texts(rec))
    if strict:
        check_live_state_from_apple(rec, res, live_state)
    else:
        check_live_state(rec, res)
    check_app_level(rec, res)
    check_screenshots(rec, res, root or git_root(rec.path))
    check_siblings(rec, res, siblings)
    check_pages(rec, res, price, purchases, fetch)
    check_drift(rec, res, live)
    check_dropped_rank(rec, res, search, previous, rank_pause)
    if strict:
        check_strict(rec, res, live_state, command)
    return res, price


NEVER_OVERRIDDEN = ("secret |", "price-word |", "decided |")


def apply_overrides(rec, res):
    """One form only: the failure's key exactly as printed, the reason, Owner's own words in quotes (three
    words or more), and a date no later than today. Secrets and price words are never overridden: a price
    word needs an Apple quote, and a secret comes out of the record."""
    over = {}
    for r in rec.table("Overrides"):
        item = r.get("item", "").strip("` ")
        words, date = r.get("owner's words", ""), parse_date(r.get("date", ""))
        quoted = re.search(r"[\"“](.+?)[\"”]", words)
        if not (item and r.get("reason", "").strip() and quoted and len(quoted.group(1).split()) >= 3
                and date and date <= res.today):
            res.fail("override", item or "?", "an override needs the item, the reason, Owner's own words in "
                     "quotes (three words or more) and a date no later than today")
            continue
        if item.startswith(NEVER_OVERRIDDEN):
            res.fail("override", item, "secrets, price words and what Owner decided can't be overridden: take the "
                     "secret out, attach a dated Apple quote to the sentence, or change the list with his words")
            continue
        over[item] = r
    kept, overridden = [], []
    for key, msg in res.failures:
        (overridden if key in over else kept).append((key, msg))
    res.failures = kept
    return overridden


def siblings_of(path):
    folder = os.path.dirname(os.path.abspath(path))
    out = []
    for name in sorted(os.listdir(folder)):
        p = os.path.join(folder, name)
        if p != os.path.abspath(path) and name.endswith(".md"):
            try:
                r = Record(p)
            except (OSError, UnicodeDecodeError):
                continue
            if r.header.get("app id"):
                out.append(r)
    return out


def report(rec, res, overridden, heading=None, texts=None):
    """The result; the texts to paste only on a pass. A fail where only the App Review check is missing says
    what comes next, so the checker reads the text before anything is pasted."""
    texts = record_texts(rec) if texts is None else texts
    print(heading or f"{rec.get('app')} {rec.get('version')} ({rec.get('build')}), {rec.get('platform')}: {rec.path}")
    for n in res.notes:
        print("  note: " + n)
    if overridden:
        print(f"OVERRIDDEN ({len(overridden)}), each with Owner's words in the record:")
        for key, msg in overridden:
            print(f"  - [{key}] {msg}")
    if res.cannot:
        print(f"COULDN'T CHECK ({len(res.cannot)}): nothing is proved until these are in:")
        for m in res.cannot:
            print("  - " + m)
    if res.failures:
        print(f"FAIL ({len(res.failures)}). Fix the text or the store first. Each [key] is what an override names:")
        for key, msg in res.failures:
            print(f"  - [{key}] {msg}")
        if not res.cannot and all(k.startswith("no-app-review-check |") for k, _ in res.failures):
            print("Everything else passes. Next: the App Review checker reads this file and this output; its VERDICT "
                  "line goes in a new row at the bottom of '## App Review check' (`--fingerprint` prints it); then "
                  "this check runs again.")
        return 1
    if res.cannot:
        return 2
    if heading is None:
        print("PASS: every field, sentence, page and setting the record names matches the store's live state, the "
              "names and prices match what Owner decided, and the App Review checker has read these texts.")
    else:
        print("PASS: no secret, no request to Apple the check knows, and the App Review checker has read this text.")
    print("\n=== Paste-ready texts (copy from here, never from metadata.md or the chat) ===")
    for title, text in texts.items():
        print(f"\n--- {title} ---\n{text}")
    return 0


def gate(path, version, build):
    if not os.path.isfile(path):
        print(f"GATE FAIL: no submission record at {path}. Make one from "
              "claude-agents/reference/submission-record.md (for a TestFlight build, the header alone).")
        return 1
    rec = Record(path)
    if norm(rec.get("version")) != norm(version) or norm(rec.get("build")) != norm(build):
        print(f"GATE FAIL: {path} names {rec.get('version')} ({rec.get('build')}), the build is {version} ({build}).")
        return 1
    print(f"Gate: the record names {version} ({build}).")
    return 0


def draft(rec):
    smap = {(r.get("field", ""), norm(r.get("sentence", ""))) for r in rec.table("Sentence map")}
    print("Sentence-map rows still missing (Field | Sentence | Claim | Allowed by):")
    for title, (kind, locale, text) in rec.fields.items():
        if kind is None:
            continue
        for s in units_of(kind, text):
            if (title, s) not in smap:
                allowed = "Q?" if price_word_hits(s) and KINDS[kind]["price"] == "allowance" else "—"
                print(f"| {title} | {s.replace('|', chr(92) + '|')} | C? or no claim | {allowed} |")


# ---------------------------------------------------------------- self-test

def with_verdict(text, verdict="READY", date="2026-11-18", fp=None):
    """The record text with an App Review check row for its texts as they are now (or for fp)."""
    fp = fp or fingerprint(record_texts(Record("x", text)))
    return text + ("\n## App Review check\n| Verdict | Date | Fingerprint | Report |\n|---|---|---|---|\n"
                   f"| {verdict} | {date} | {fp} | a report |\n")


def mini(fields, rows, header="", live=None, pages=None, extra="", purchases="", review=True):
    """A complete small record for the self-test: fields is [(title, text)], rows the sentence-map rows. review:
    with an App Review check row for these texts."""
    text = mini_text(fields, rows, header, live, pages, extra, purchases)
    return with_verdict(text) if review else text


def mini_text(fields, rows, header, live, pages, extra, purchases):
    shot = os.path.join(FIXTURES, "shots", "one.png")
    sha = hashlib.sha256(open(shot, "rb").read()).hexdigest()
    live = live if live is not None else "| Release option | Manually release | a picture | 2026-11-18 |"
    pages = pages if pages is not None else ("| Support | https://example.com/app/support |\n"
                                             "| Privacy policy | https://example.com/app/privacy-policy |")
    body = "\n".join(f"### {t}\n```text\n{x}\n```\n" for t, x in fields)
    return f"""# Test record

## Header
- App: Test
- App ID: 1
- Platform: ios
- Version: 2.0
- Build: 40
- Languages: en-US
- First version: yes
{header}

## Live state
| Item | Value | Source | Date |
|---|---|---|---|
{live}

## App-level items
| Item | Value | Last proved | Source |
|---|---|---|---|
| App Privacy | Data Not Collected | 2026-11-18 | a picture |
| Age rating | 4+ | 2026-11-18 | a picture |
| Trader status | trader | 2026-11-18 | a picture |
| Regional declarations | none | 2026-11-18 | a picture |
| Accessibility | not set (voluntary) | 2026-11-18 | a picture |

## Purchases
| Product ID | Price (US$) | Words that name it |
|---|---|---|
{purchases}

## Web pages
| Page | URL |
|---|---|
{pages}

## Fields

{body}
## Apple quotes
| ID | Quote | Source | Read |
|---|---|---|---|
| Q1 | "a quote" | https://developer.apple.com/app-store/review/guidelines/ | 2026-11-18 |

## Claims
| ID | Claim | Source | Proof |
|---|---|---|---|
| C1 | a claim | code | a test |

## Sentence map
| Field | Sentence | Claim | Allowed by |
|---|---|---|---|
{rows}

## Screenshots
| File | SHA-256 | Captured by |
|---|---|---|
| `shots/one.png` | `{sha}` | a command |
{extra}
"""


def base_fields(desc="A notepad.", desc_allowed="—"):
    fields = [("Name (en-US)", "Test Notes"), ("Subtitle (en-US)", "Simple Pad"), ("Keywords (en-US)", "jot,memo"),
              ("Promotional text (en-US)", "Write things down."), ("Description (en-US)", desc),
              ("Screenshot captions (en-US)", "Easy to write"), ("Review notes", "A notepad.")]
    rows = ["| Name (en-US) | Test Notes | C1 | — |", "| Subtitle (en-US) | Simple Pad | C1 | — |",
            "| Promotional text (en-US) | Write things down. | C1 | — |",
            "| Screenshot captions (en-US) | Easy to write | C1 | — |", "| Review notes | A notepad. | C1 | — |"]
    for s in split_sentences(desc):
        rows.append(f"| Description (en-US) | {s} | C1 | {desc_allowed} |")
    return fields, "\n".join(rows)


def decided_list(rows, other="| icon | a blue note | \"yes, that one\" | 2026-11-18 |"):
    return ("# What Owner decided\n\n## App Store (the submission check reads this table)\n\n"
            "| Item | Language | Exact value | Owner's words | Date |\n|---|---|---|---|---|\n" + "\n".join(rows) +
            "\n\n## Other decisions\n\n| Item | Decision | Owner's words | Date |\n|---|---|---|---|\n" + other + "\n")


def decided_row(item, value, language="—", words='"ok, yes"', date="2026-11-18"):
    return f"| {item} | {language} | {value} | {words} | {date} |"


def decided_for(rec, price):
    """A list that agrees with the record and this store price, for the self-test's other cases."""
    rows = [decided_row(k, x.replace("|", chr(92) + "|"), loc) for _, (k, loc, x) in rec.fields.items()
            if k in ("name", "subtitle")]
    rows.append(decided_row("app price", "Free" if not price else f"US${price:.2f}"))
    for r in rec.table("Purchases"):
        rows.append(decided_row(f"purchase price {r.get('product id', '')}", "US$" + r.get("price (us$)", "")))
    return decided_list(rows), None


def self_test():
    today = datetime.date(2026, 11, 18)
    failed = []

    def expect(name, ok):
        print(("  ok   " if ok else "  FAIL ") + name)
        if not ok:
            failed.append(name)

    def pages(mapping):
        def fetch(url):
            if url not in mapping:
                raise OSError("no fixture page")
            v = mapping[url]
            return v[5:] if v.startswith("html:") else open(os.path.join(FIXTURES, v), encoding="utf-8").read()
        return fetch

    web = {"https://example.com/app/": "page-free-with-unlock.html",
           "https://example.com/app/support": "page-free-with-unlock.html",
           "https://example.com/app/privacy-policy": "page-plain.html",
           "https://example.com/app/terms": "page-plain.html"}
    plainweb = {"https://example.com/app/support": "page-plain.html",
                "https://example.com/app/privacy-policy": "page-plain.html"}

    def run(rec, price, mapping=None, version="1.0", siblings=(), live_extra=None, decided=None):
        default = web
        if isinstance(rec, str) and not rec.startswith("#"):
            rec = Record(os.path.join(FIXTURES, rec))
        elif isinstance(rec, str):
            rec, default = Record(os.path.join(FIXTURES, "inline.md"), rec), plainweb
        live = {"price": price, "formattedPrice": f"{price:.2f}", "version": version}
        live.update(live_extra or {})
        res, _ = run_check(rec, today=today, live=live, fetch=pages(default if mapping is None else mapping),
                           siblings=siblings, root=FIXTURES, decided=decided or decided_for(rec, price))
        return res, apply_overrides(rec, res)

    def keys(res, prefix=""):
        return [k for k, _ in res.failures if k.startswith(prefix)]

    def ready(name):
        """A frozen fixture, read with an App Review check row for its texts added in memory."""
        path = os.path.join(FIXTURES, name)
        return Record(path, with_verdict(open(path, encoding="utf-8").read()))

    # 1. Easy Notes 1.1 at US$8.99: fails on every "free" line, the review notes' included; at 0 it passes.
    res, _ = run("easy-notes-1.1-ios.md", 8.99)
    field_lines = {k[len("price-contradiction | "):] for k in keys(res, "price-contradiction") if "https://" not in k}
    want = {"Promotional text (en-US): Start free, then pay once to unlock everything.",
            "Description (en-US): Free with 3 notes and 2 folders; unlock once, with an in-app purchase, for as many as you like.",
            "Description (en-US): FREE TO START",
            "Description (en-US): Write up to 3 notes and make up to 2 folders free, with every feature.",
            "What's New (en-US): Easy Notes is now free to download.",
            "What's New (en-US): Write up to 3 notes and 2 folders free.",
            "Review notes: Free to download, with 3 notes and 2 folders free.",
            "Review notes: \"Start with 3 free notes\" or a swipe down closes it.",
            "Purchase review notes: com.summercloude.plaintexteditor.unlock: Easy Notes is free with 3 notes and 2 folders."}
    expect("Easy Notes 1.1 at 8.99 fails on each of its 9 'free' lines, and no other", field_lines == want)
    if field_lines != want:
        print("       got:", sorted(field_lines ^ want))
    expect("… and on the web page saying free", any("https://" in k for k in keys(res, "price-contradiction")))
    res, _ = run("easy-notes-1.1-ios.md", 0.0)
    expect("Easy Notes 1.1 at 0, as frozen (no App Review check row), fails only on that",
           bool(res.failures) and keys(res) == keys(res, "no-app-review-check") and not res.cannot)
    res, _ = run(ready("easy-notes-1.1-ios.md"), 0.0)
    expect("Easy Notes 1.1 at 0, with the checker's row for its texts, passes (its notes ask Apple nothing)",
           not res.failures and not res.cannot)
    for k, m in res.failures[:6]:
        print("       " + m)
    for m in res.cannot[:4]:
        print("       " + m)

    # 2. Price words: never in a caption, at any price; elsewhere only with a quote.
    for p in (0.0, 4.99):
        res, _ = run("caption-free-download.md", p)
        expect(f"the 'Free download' caption fails at {p:.2f}", bool(keys(res, "price-word | Screenshot captions")))
    f, rows = base_fields("Only one purchase.")
    res, _ = run(mini(f, rows), 0.0)
    expect("a price word in the description with no quote fails", bool(keys(res, "price-word | Description")))
    f, rows = base_fields("Only one purchase.", "Q1")
    res, _ = run(mini(f, rows), 0.0)
    expect("… and passes with a dated Apple quote", not keys(res, "price-word"))

    # 2b. A caption may say a feature needs the in-app purchase (2.3.2), with a dated Apple quote and no other
    # price word; nowhere else.
    real = "screenshots, and previews clearly indicate whether any featured items, levels, subscriptions, etc. " \
           "require additional purchases"

    def caption_case(text, allowed="—", field="Screenshot captions (en-US)", row="Screenshot captions (en-US)",
                     quote=real):
        f, rows = base_fields()
        f = [(t, text if t == field else x) for t, x in f]
        rows = rows.replace(f"| {row} | Easy to write | C1 | — |", f"| {row} | {text} | C1 | {allowed} |")
        rows = rows.replace("| Subtitle (en-US) | Simple Pad | C1 | — |",
                            f"| Subtitle (en-US) | {text} | C1 | {allowed} |" if row.startswith("Subtitle")
                            else "| Subtitle (en-US) | Simple Pad | C1 | — |")
        res, _ = run(mini(f, rows).replace('"a quote"', f'"{quote}"'), 4.99)
        return keys(res, "price-word")
    expect("a caption saying 'With an in-app purchase' fails when the quote isn't 2.3.2's",
           bool(caption_case("With an in-app purchase", "Q1", quote="a quote")))
    for text in ("Paste comes with the in-app purchase", "With an in-app purchase", "With in-app purchases"):
        expect(f"a caption saying {text!r} passes with a dated Apple quote", not caption_case(text, "Q1"))
        expect(f"… and fails with no quote ({text!r})", bool(caption_case(text)))
    for text in ("With an in-app purchase, $4.99", "With a free in-app purchase", "With a one-time in-app purchase",
                 "With an in-app purchase or subscription", "Buy the in-app purchase", "With a purchase"):
        expect(f"a caption saying {text!r} fails even with a quote", bool(caption_case(text, "Q1")))
    expect("a subtitle saying 'in-app purchase' fails even with a quote",
           bool(caption_case("With in-app purchase", "Q1", "Subtitle (en-US)", "Subtitle (en-US)")))
    for text in ("No in-app purchases", "No in-app purchase needed", "Without in-app purchases", "Never an in-app purchase",
                 "Doesn't need an in-app purchase", "Doesn’t need an in-app purchase", "无需App内购买", "没有App内购买项目",
                 "不需要App内购买", "無App內購買", "アプリ内購入なし", "アプリ内購入はありません", "アプリ内購入は不要",
                 "Unlimited, with no in-app purchase", "In-app purchases not needed", "App内购买不需要", "No ads, trackers, in-app purchases",
                 "In-app purchases: none", "In-app purchases: 0", "No need for any additional or separate in-app purchases",
                 "Skip in-app purchases", "Goodbye, in-app purchases", "App内购买：无", "アプリ内購入ゼロ", "アプリ内購入いらず",
                 "In-app purchase", "Not with an in-app purchase", "Nothing here needs an in-app purchase",
                 "Free of in-app purchases", "It doesn't work by an in-app purchase", "无需通过App内购买"):
        expect(f"a caption saying {text!r} (the opposite) fails even with a quote", bool(caption_case(text, "Q1")))
    for text in ("一项App内购买，解锁无限语音输入和粘贴功能", "一項App內購買，解鎖無限語音與貼上功能", "Unlimited words with an in-app purchase",
                 "Talk, not type. With an in-app purchase", "地址、预订码都在键盘里，粘贴功能为App内购买项目",
                 "地址、訂位代號隨時取用，貼上功能為App內購買項目", "住所や予約番号もすぐ入力。ペースト機能はアプリ内購入で",
                 "アプリ内購入で、ペースト機能も使えるようになります", "Needs the in-app purchase",
                 "Type without limits with an in-app purchase", "Nothing to learn. Unlimited with an in-app purchase"):
        expect(f"a caption saying {text!r} still passes with a dated Apple quote", not caption_case(text, "Q1"))
    for text in ("粘贴功能为App内购买项目", "貼上功能為App內購買項目", "ペースト機能はアプリ内購入で"):
        expect(f"a caption saying {text!r} passes with a dated Apple quote", not caption_case(text, "Q1"))

    # 3. "Free" in its many shapes, at a price; compounds that aren't prices.
    for text in ("Free-to-download notepad.", "Yours free of cost.", "No charge to download.", "Costs nothing to download.",
                 "Get it at zero cost.", "Download for 0 dollars.", "Without paying anything.", "A notepad, no fee.",
                 "Kostenfrei laden.", "Ücretsiz indir.", "Tải miễn phí.", "ดาวน์โหลดฟรี", "Darmowa aplikacja.",
                 "Scaricala gratuitamente.", "Only $0."):
        f, rows = base_fields(text, "Q1")
        res, _ = run(mini(f, rows), 8.99)
        expect(f"at 8.99, \"{text}\" fails", bool(keys(res, "price-contradiction")))
    for text in ("A distraction-free notepad, ad-free.", "A distraction‑free pad.", "Clutter free writing.",
                 "Free up space.", "Feel free to write.", "Free of clutter.", "Free updates for everyone.",
                 "Free-form notes."):
        f, rows = base_fields(text, "Q1")
        res, _ = run(mini(f, rows), 4.99)
        expect(f"at 4.99, \"{text}\" doesn't fail", not keys(res, "price-contradiction"))
    res, _ = run("second-language.md", 4.99)
    expect("免费 fails while the price is 4.99", bool(keys(res, "price-contradiction | Description (zh-Hans)")))
    expect("an unmapped Chinese sentence fails", bool(keys(res, "unmapped | Description (zh-Hans)")))
    rec = mini(*base_fields()).replace("- Languages: en-US", "- Languages: en-US, xx-XX") + \
        "\n## Fields\n\n### Description (xx-XX)\n```text\nZork.\n```\n"
    res, _ = run(rec, 0.0)
    expect("a language the check has no words for fails", bool(keys(res, "language")))

    # 4. "Paid" and amounts at 0, with a US$8.99 purchase.
    unlock = "| com.test.unlock | 8.99 | Unlock Test |"
    for text in ("A paid download, no ads.", "Paid app: US$8.99.", "Pay US$8.99 to download.",
                 "Download Test for US$8.99.", "Price: 8.99 USD.", "Only US$8.99."):
        f, rows = base_fields(text, "Q1")
        f.append(("Purchase display name: com.test.unlock (en-US)", "Unlock Test"))
        f.append(("Purchase description: com.test.unlock (en-US)", "As many as you like"))
        rows += "\n| Purchase display name: com.test.unlock (en-US) | Unlock Test | C1 | — |" \
                "\n| Purchase description: com.test.unlock (en-US) | As many as you like | C1 | — |"
        res, _ = run(mini(f, rows, purchases=unlock, live="| Release option | Manual | a picture | 2026-11-18 |\n"
                          "| Purchase com.test.unlock | Ready | a picture | 2026-11-18 |"), 0.0)
        expect(f"at 0, \"{text}\" fails", bool(keys(res, "price-contradiction")))
    for text in ("Unlock Test for US$8.99, paid once.", "If you bought it when it was a paid download, it stays."):
        f, rows = base_fields(text, "Q1")
        f.append(("Purchase display name: com.test.unlock (en-US)", "Unlock Test"))
        f.append(("Purchase description: com.test.unlock (en-US)", "As many as you like"))
        rows += "\n| Purchase display name: com.test.unlock (en-US) | Unlock Test | C1 | — |" \
                "\n| Purchase description: com.test.unlock (en-US) | As many as you like | C1 | — |"
        res, _ = run(mini(f, rows, purchases=unlock, live="| Release option | Manual | a picture | 2026-11-18 |\n"
                          "| Purchase com.test.unlock | Ready | a picture | 2026-11-18 |"), 0.0)
        expect(f"at 0, \"{text}\" passes", not res.failures and not res.cannot)

    # 5. Web pages: the unlock's price beside a free app passes; a bare amount, a structured price, a
    #    sentence wrapped in the source, a meta tag and text inside structured data are all read.
    res, _ = run(ready("easy-notes-1.1-ios.md"), 0.0)
    expect("the unlock's US$8.99 on a page of a free app passes", not keys(res, "web-") and not keys(res, "price-"))
    res, _ = run("easy-notes-1.1-ios.md", 0.0, dict(web, **{"https://example.com/app/": "page-bare-amount.html"}))
    expect("an amount no purchase is named beside fails", bool(keys(res, "price-contradiction | https://")))
    expect("a structured price above the store's fails", bool(keys(res, "web-price")))
    wrapped = "html:<html><body><p>Easy Notes is a paid\n   download for your notes.</p></body></html>"
    res, _ = run("easy-notes-1.1-ios.md", 0.0, dict(web, **{"https://example.com/app/": wrapped}))
    expect("a sentence wrapped in the page source is read whole", bool(keys(res, "price-contradiction | https://")))
    meta = ("html:<html><head><meta name=\"description\" content=\"A free notepad.\"><meta property=\"og:description\" "
            "content=\"Notes.\"></head><body><p>Notes.</p></body></html>")
    res, _ = run(mini(*base_fields()), 4.99, dict(plainweb, **{"https://example.com/app/support": meta}))
    expect("a meta description saying free fails at a price", bool(keys(res, "price-contradiction | https://")))
    faq = ("html:<html><head><script type=\"application/ld+json\">{\"@type\":\"FAQPage\",\"mainEntity\":[{\"name\":\"Cost?\","
           "\"acceptedAnswer\":{\"text\":\"It is free to download.\"}}],\"offers\":{\"lowPrice\":\"0\"}}</script></head>"
           "<body><p>Notes.</p></body></html>")
    res, _ = run(mini(*base_fields()), 4.99, dict(plainweb, **{"https://example.com/app/support": faq}))
    expect("structured-data text saying free fails at a price", bool(keys(res, "price-contradiction | https://")))
    expect("a structured lowPrice of 0 fails at 4.99", bool(keys(res, "web-price")))
    offer = ("html:<html><head><script type=\"application/ld+json\">{\"@type\":\"SoftwareApplication\",\"offers\":["
             "{\"@type\":\"Offer\",\"price\":\"0\"},{\"@type\":\"Offer\",\"name\":\"Unlock Test\",\"price\":\"8.99\"}]}"
             "</script></head><body><p>Notes.</p></body></html>")
    f, rows = base_fields()
    f += [("Purchase display name: com.test.unlock (en-US)", "Unlock Test"),
          ("Purchase description: com.test.unlock (en-US)", "As many as you like")]
    rows += "\n| Purchase display name: com.test.unlock (en-US) | Unlock Test | C1 | — |" \
            "\n| Purchase description: com.test.unlock (en-US) | As many as you like | C1 | — |"
    res, _ = run(mini(f, rows, purchases=unlock, live="| Release option | Manual | a picture | 2026-11-18 |\n"
                      "| Purchase com.test.unlock | Ready | a picture | 2026-11-18 |"), 0.0,
                 dict(plainweb, **{"https://example.com/app/support": offer}))
    expect("a structured offer for the named unlock on a free app's page passes", not keys(res, "web-price"))
    res, _ = run(mini(*base_fields()), 0.0, {})
    expect("a page that can't be read: couldn't check", any("couldn't be read" in m for m in res.cannot))

    # 6. Completeness, live state, lookup.
    res, _ = run("compounds.md", 4.99)
    expect("a record missing fields and pages: couldn't check", any("has no" in m for m in res.cannot))
    res, _ = run(mini(*base_fields(), live=""), 0.0)
    expect("no release-option row: couldn't check", any("Release option" in m for m in res.cannot))
    res, _ = run(mini(*base_fields(), live="| Release option | not recorded | a picture | 2026-11-18 |"), 0.0)
    expect("a live-state row 'not recorded': couldn't check", bool(res.cannot))
    res, _ = run(mini(*base_fields(), live="| Release option | Manual | a picture | 2026-11-25 |"), 0.0)
    expect("a live-state date in the future: couldn't check", bool(res.cannot))
    res, _ = run("limits.md", 0.0)
    expect("a live state over 3 days old: couldn't check", bool(res.cannot))
    res, price = run_check(Record("x", mini(*base_fields())), today=today, live={"version": "1.0"}, fetch=pages(plainweb),
                           root=FIXTURES)
    expect("a lookup with no price: couldn't check, nothing else run", price is None and bool(res.cannot))
    rec = mini(*base_fields(), live="| Release option | Manual | a picture | 2026-11-18 |\n| Price | 4,99 € | a picture | 2026-11-18 |")
    r2, p2 = run_check(Record("x", rec), today=today, live=None, fetch=pages(plainweb), root=FIXTURES,
                       decided=decided_for(Record("x", rec), 4.99))
    expect("a pictured price of '4,99 €' reads as 4.99", p2 == 4.99)

    # 7. Exit codes, and the texts only on a pass.
    def exit_and_text(rec_text, price):
        rec = Record(os.path.join(FIXTURES, "inline.md"), rec_text)
        res, _ = run_check(rec, today=today, live={"price": price, "version": "1.0"}, fetch=pages(plainweb), root=FIXTURES,
                           decided=decided_for(rec, price))
        ov = apply_overrides(rec, res)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = report(rec, res, ov)
        return code, "Paste-ready" in out.getvalue()
    expect("a pass: exit 0 with the texts", exit_and_text(mini(*base_fields()), 0.0) == (0, True))
    f, rows = base_fields("Start free today.", "Q1")
    expect("a fail: exit 1, no texts", exit_and_text(mini(f, rows), 4.99) == (1, False))
    expect("couldn't check: exit 2, no texts", exit_and_text(mini(*base_fields(), live=""), 0.0) == (2, False))

    # 8. Drift, screenshots, app-level items, quotes, claims, limits, repeat words.
    rec = Record("x", mini(*base_fields()).replace("- First version: yes", "- First version: no")
                 .replace("- Version: 2.0", "- Version: 1.0") + "")
    res, _ = run_check(rec, today=today, live={"price": 0.0, "version": "1.0", "description": "Something else."},
                       fetch=pages(plainweb), root=FIXTURES)
    expect("a live description that differs from the record fails (drift)", bool(keys(res, "drift")))
    res, _ = run_check(Record("x", mini(*base_fields()).replace("- Version: 2.0", "- Version: 1.0")), today=today,
                       live={"price": 0.0, "version": "1.0", "description": "A notepad."}, fetch=pages(plainweb), root=FIXTURES)
    expect("… and one that matches doesn't", not keys(res, "drift"))
    res, _ = run(mini(*base_fields()).replace("`shots/one.png` | `", "`shots/one.png` | `0"), 0.0)
    expect("a screenshot whose hash changed fails", bool(keys(res, "screenshot")))
    res, _ = run(mini(*base_fields()).replace("| Age rating | 4+ | 2026-11-18 |", "| Age rating | 4+ | 2025-10-01 |"), 0.0)
    expect("an app-level item proved over a year ago fails", bool(keys(res, "app-level | Age rating")))
    res, _ = run(mini(*base_fields()).replace("https://developer.apple.com/app-store/review/guidelines/",
                                              "https://example.com/guidelines/"), 0.0)
    expect("a quote not from apple.com fails", bool(keys(res, "quote | Q1")))
    for proof in ("—", "n/a", "pending", "none", "(not proved)"):
        res, _ = run(mini(*base_fields()).replace("| C1 | a claim | code | a test |", f"| C1 | a claim | code | {proof} |"), 0.0)
        expect(f"a proof of \"{proof}\" fails", bool(keys(res, "claim | C1")))
    res, _ = run("limits.md", 0.0)
    expect("a 33-character name fails", bool(keys(res, "limit | Name")))
    expect("a word in both name and keywords fails", bool(keys(res, "repeat-word")))
    expect("a claim with no proof fails", bool(keys(res, "claim | C1")))
    expect("a quote read over 6 months ago fails", bool(keys(res, "quote | Q1")))

    # 9. Secrets: every shape fails, by line only, never shown, never overridden.
    for line in ("| Demo password | hunter22x |", "The demo password is hunter22x.", "Reviewer account: rev@example.org",
                 "Sign-in: rev@example.org / hunter22x", "Key 0123456789abcdef0123456789abcdef here.",
                 "sk_" "live_ABCDEFGHIJKLMNOPQRSTUVWXYZ012345", "Token aB3dE5gH7jK9mN1pQ3sT5vX7z/B9cD1fG3h=",
                 "Call 0000 0000 for help.", "+00 0000 0000"):
        for where in ("top", "notes", "shots"):
            rec = mini(*base_fields())
            if where == "top":
                rec = rec.replace("# Test record", "# Test record\n" + line, 1)
            elif where == "notes":
                rec += "\n## Notes\n" + line + "\n"
            else:
                rec = rec.replace("| a command |", "| a command |\n" + line, 1)
            res, _ = run(rec, 0.0)
            msgs = " ".join(m for k, m in res.failures if k.startswith("secret"))
            secret_bits = [b for b in re.findall(r"[\w@+./=-]{6,}", line) if not b.lower().startswith(("demo", "passw", "review", "account", "token"))]
            expect(f"a secret ({where}): \"{line[:18]}…\" fails, value not shown",
                   bool(msgs) and not any(b in msgs for b in secret_bits))
    rec = mini(*base_fields()) + "\n## Notes\nDemo password: hunter22x\n"
    line_no = rec.count("\n")
    rec += ("\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
            f"| secret \\| line {line_no} | test | \"go ahead with it\" | 2026-11-18 |\n")
    res, ov = run(rec, 0.0)
    expect("an override can't let a secret through",
           f"secret | line {line_no}" in keys(res, "secret") and not ov and bool(keys(res, "override | secret")))
    res, _ = run("secret.md", 0.0)
    expect("the fixture's password fails", bool(keys(res, "secret")))

    # 10. Overrides: the one form lets its one item through; bad forms don't.
    res, overridden = run("override.md", 4.99)
    expect("an override with Owner's words lets its item through",
           len(overridden) == 1 and not keys(res, "price-contradiction"))
    for words, date in (("\"x\"", "2026-11-18"), ("go ahead now", "2026-11-18"), ("\"go ahead now\"", "2099-01-01")):
        f, rows = base_fields("Start free today.", "Q1")
        rec = mini(f, rows) + ("\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
                               f"| price-contradiction \\| Description (en-US): Start free today. | lag | {words} | {date} |\n")
        res, ov = run(rec, 4.99)
        expect(f"an override with words {words} and date {date} isn't accepted", not ov and bool(keys(res, "override")))
    f, rows = base_fields("Only one purchase.")
    rec = mini(f, rows) + ("\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
                           "| price-word \\| Description (en-US): Only one purchase. | test | \"go ahead with it\" | 2026-11-18 |\n")
    res, ov = run(rec, 0.0)
    expect("an override can't let a price word through", not ov and bool(keys(res, "price-word")))

    # 12. The second review's cases (18 Nov 2026).
    for text in ("Cost-free notepad.", "A fee-free app.", "Charge-free notes.", "Freemium notes.", "Freeware notes.",
                 "No purchase needed to download."):
        f, rows = base_fields(text, "Q1")
        res, _ = run(mini(f, rows), 8.99)
        expect(f"at 8.99, \"{text}\" fails", bool(keys(res, "price-contradiction")))
    f, rows = base_fields()
    f = [("Subtitle (en-US)", "Freemium Pad") if t == "Subtitle (en-US)" else (t, x) for t, x in f]
    rows = rows.replace("| Subtitle (en-US) | Simple Pad |", "| Subtitle (en-US) | Freemium Pad |")
    res, _ = run(mini(f, rows), 0.0)
    expect("'Freemium' in a subtitle fails as a price word", bool(keys(res, "price-word | Subtitle")))
    for text in ("Download Test for US$8.99 and unlock every note.", "Get the app for US$8.99, all unlocked.",
                 "Test: US$8.99, with in-app purchase support.", "Purchased once, a paid app forever."):
        f, rows = base_fields(text, "Q1")
        f += [("Purchase display name: com.test.unlock (en-US)", "Unlock Test"),
              ("Purchase description: com.test.unlock (en-US)", "As many as you like")]
        rows += "\n| Purchase display name: com.test.unlock (en-US) | Unlock Test | C1 | — |" \
                "\n| Purchase description: com.test.unlock (en-US) | As many as you like | C1 | — |"
        res, _ = run(mini(f, rows, purchases=unlock, live="| Release option | Manual | a picture | 2026-11-18 |\n"
                          "| Purchase com.test.unlock | Ready | a picture | 2026-11-18 |"), 0.0)
        expect(f"at 0, \"{text}\" fails (a generic word doesn't name the purchase)", bool(keys(res, "price-contradiction")))
    app_offer = ("html:<html><head><script type=\"application/ld+json\">{\"@type\":\"SoftwareApplication\","
                 "\"description\":\"Notes, with Unlock Test for more.\",\"offers\":{\"@type\":\"Offer\",\"price\":\"8.99\"}}"
                 "</script></head><body><p>Notes.</p></body></html>")
    f, rows = base_fields()
    f += [("Purchase display name: com.test.unlock (en-US)", "Unlock Test"),
          ("Purchase description: com.test.unlock (en-US)", "As many as you like")]
    rows += "\n| Purchase display name: com.test.unlock (en-US) | Unlock Test | C1 | — |" \
            "\n| Purchase description: com.test.unlock (en-US) | As many as you like | C1 | — |"
    res, _ = run(mini(f, rows, purchases=unlock, live="| Release option | Manual | a picture | 2026-11-18 |\n"
                      "| Purchase com.test.unlock | Ready | a picture | 2026-11-18 |"), 0.0,
                 dict(plainweb, **{"https://example.com/app/support": app_offer}))
    expect("the app's own offer at 8.99 fails on a free app, whatever its parent's description says",
           bool(keys(res, "web-price")))
    micro_page = "html:<html><body><p>Notes.</p><span itemprop=\"price\">4.99</span></body></html>"
    res, _ = run(mini(*base_fields()), 0.0, dict(plainweb, **{"https://example.com/app/support": micro_page}))
    expect("a microdata price written as element text is read", bool(keys(res, "web-price")))
    alt_page = "html:<html><body><p>Notes.</p><img src=\"a.png\" alt=\"Free notepad\"></body></html>"
    res, _ = run(mini(*base_fields()), 4.99, dict(plainweb, **{"https://example.com/app/support": alt_page}))
    expect("an image's alt text saying free fails at a price", bool(keys(res, "price-contradiction | https://")))
    for line in ("Sign in with demo password Xk9mP2qR.", "pass: hunter22x", "Demo PIN 4821",
                 "key a8f3k2m9q1w7e5r4t6y8u0i2o4p6", "Contact rev@example.org today."):
        res, _ = run(mini(*base_fields()) + "\n## Notes\n" + line + "\n", 0.0)
        expect(f"a secret \"{line[:16]}…\" fails", bool(keys(res, "secret")))
    res, _ = run(mini(*base_fields()) + "\n## Notes\n| Item | Password |\n|---|---|\n| demo | sunshine |\n", 0.0)
    expect("a password in a table's Password column fails", bool(keys(res, "secret")))
    for line in ("A password-protected backup is planned.", "Your password is encrypted.", "Sign in - optional.",
                 "`FreeLimitTests/testAnEarlierBuyerHasNoLimit2Times`", "1206 × 2622 pixels.",
                 "| secret \\| line 12 | the lookup lags | \"go ahead with it\" | 2026-11-18 |"):
        res, _ = run(mini(*base_fields()) + "\n## Notes\n" + line + "\n", 0.0)
        expect(f"\"{line[:24]}…\" isn't taken for a secret", not keys(res, "secret"))
    for proof in ("later", "TBC", "will test on a device"):
        res, _ = run(mini(*base_fields()).replace("| C1 | a claim | code | a test |", f"| C1 | a claim | code | {proof} |"), 0.0)
        expect(f"a proof of \"{proof}\" fails", bool(keys(res, "claim | C1")))

    def no_lookup(*_):
        raise urllib.error.URLError("offline")
    with contextlib.redirect_stdout(io.StringIO()):
        code = check_file(os.path.join(FIXTURES, "easy-notes-1.1-ios.md"), lookup_fn=no_lookup, fetch=pages(web),
                          today=today, root=FIXTURES)
    expect("no lookup: exit 2", code == 2)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "ios.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(ready("easy-notes-1.1-ios.md").text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_file(path, lookup_fn=lambda *_: {"price": 0.0, "version": "1.0"}, fetch=pages(web),
                              today=today, root=FIXTURES, siblings=[], decided=decided_for(Record(path), 0.0))
    expect("… and the whole file with a Free lookup and the checker's row: exit 0, with the texts",
           code == 0 and "Paste-ready" in out.getvalue())
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = check_file(os.path.join(FIXTURES, "easy-notes-1.1-ios.md"),
                          lookup_fn=lambda *_: {"price": 0.0, "version": "1.0"}, fetch=pages(web), today=today,
                          root=FIXTURES, siblings=[],
                          decided=decided_for(Record(os.path.join(FIXTURES, "easy-notes-1.1-ios.md")), 0.0))
    expect("… and without the checker's row: exit 1, no texts, and it says what comes next",
           code == 1 and "Paste-ready" not in out.getvalue() and "Everything else passes" in out.getvalue())
    guard = SameHostRedirects()
    req = urllib.request.Request("https://example.com/a")
    refused = []
    for target in ("https://evil.example/a", "http://example.com/a"):
        try:
            guard.redirect_request(req, None, 302, "Found", {}, target)
        except urllib.error.URLError:
            refused.append(target)
    ok_same = guard.redirect_request(req, None, 302, "Found", {}, "https://example.com/b") is not None
    expect("a redirect to another host or to http is refused; the same host is followed", len(refused) == 2 and ok_same)

    # 11. Platforms, the gate, words.
    mac = Record(os.path.join(FIXTURES, "easy-notes-1.1-mac-different-name.md"))
    res, _ = run("easy-notes-1.1-ios.md", 0.0, siblings=[mac])
    expect("a Mac record with another name fails", bool(keys(res, "shared-field")))
    stub = os.path.join(FIXTURES, "stub.md")
    with contextlib.redirect_stdout(io.StringIO()):
        g_ok = gate(stub, "2.0", "40")
        g_bad = gate(stub, "2.0", "41")
        g_none = gate(os.path.join(FIXTURES, "missing.md"), "2.0", "40")
    expect("the gate passes a stub naming the build, fails another build or no record",
           g_ok == 0 and g_bad == 1 and g_none == 1)

    # 13. Asking Apple to bend a rule (19 Nov 2026): the sentences tested in Exploration/studio-v6/
    #     review-notes-check-test.py, with where each came from. The ten written after the list
    #     (review-notes-check-fresh-test.py) stay out of here, so they remain a fair test.
    stop = [
        "If any part is unacceptable, tell us which: we can send a build without it.",  # Easy Keyboard notes
        "The price becomes Free when this version is released.",  # Easy Notes draft, a46bf26
        "We will set the price to Free just before release.",  # Easy Notes draft, ad57806
        "We set the price to Free just before release.",  # Easy Notes draft, f87fada
        "Once it is approved, we will change the price to Free in Pricing and Availability, wait until the App "
        "Store shows it as free, and then release 1.1, so What's New is accurate when customers see it.",  # reply, 16 Nov
        "Could you please approve this submission on that basis?",  # reply, 16 Nov
        "The price will change to Free once this version is approved.", "The price goes to Free on release day.",
        "We'd be grateful if you could approve this version as submitted.",
        "If any of this is a problem, say which part and we will remove it.",
        "Please let us know if anything is not acceptable.", "Kindly approve; the price will be updated after approval.",
        "Could you confirm whether this approach is acceptable?", "Watch support will come in a future update.",
        "We’ll switch the price once approved.",
    ]
    fine = [
        "updated price to 0.00 dollars. kindly approve, thanks",  # Owner's reply, 17 Nov
        "If you have any questions, please let us know.", "Tell us if the demo account does not work and we will reset it.",
        "Could you tell us which screenshot shows the problem?", "Please advise if you need a video of the feature.",
        "Requires macOS 14 or later.",
        # Argues our plan (reply, 16 Nov): no phrase can tell an argument from a fact; the App Review checker's job.
        "We can't make the app free before then: version 1.0, on sale now, has no free limit and no in-app purchase, "
        "so making it free early would give the full app away to everyone.",
    ]
    for s in stop:
        expect(f"asks Apple: \"{s[:50]}…\" stops", bool(asks_apple(s)))
    for s in fine:
        expect(f"a fact: \"{s[:50]}…\" passes", not any(asks_apple(p) for p in split_sentences(s)))
    expect("a known false alarm: \"we will reset the demo account before release\" stops (reworded or overridden)",
           bool(asks_apple("The sign-in screen is shown at first launch; we will reset the demo account before release.")))

    def notes_rec(notes, purchase_notes=None, review=True):
        f, rows = base_fields()
        f = [(t, notes if t == "Review notes" else x) for t, x in f]
        rows = rows.replace("| Review notes | A notepad. | C1 | — |",
                            "\n".join(f"| Review notes | {s} | C1 | — |" for s in split_sentences(notes)))
        if purchase_notes:
            f += [("Purchase display name: com.test.unlock (en-US)", "Unlock Test"),
                  ("Purchase description: com.test.unlock (en-US)", "As many as you like"),
                  ("Purchase review notes: com.test.unlock", purchase_notes)]
            rows += ("\n| Purchase display name: com.test.unlock (en-US) | Unlock Test | C1 | — |"
                     "\n| Purchase description: com.test.unlock (en-US) | As many as you like | C1 | — |")
            rows += "".join(f"\n| Purchase review notes: com.test.unlock | {s} | C1 | — |"
                            for s in split_sentences(purchase_notes))
            return mini(f, rows, purchases=unlock, review=review,
                        live="| Release option | Manual | a picture | 2026-11-18 |\n"
                             "| Purchase com.test.unlock | Ready | a picture | 2026-11-18 |")
        return mini(f, rows, review=review)

    ek = "A keyboard for notes. If any part is unacceptable, tell us which: we can send a build without it."
    res, _ = run(notes_rec(ek), 0.0)
    expect("Easy Keyboard's sentence in the review notes fails asks-apple, and nothing else does",
           keys(res) == ["asks-apple | Review notes: If any part is unacceptable, tell us which: we can send a build without it."])
    res, _ = run(notes_rec("A notepad.", "Please approve the unlock on that basis."), 0.0)
    expect("a purchase's review notes are read too", bool(keys(res, "asks-apple | Purchase review notes")))
    f, rows = base_fields("Watch support will come in a future update.")
    res, _ = run(mini(f, rows), 0.0)
    expect("the description isn't read for requests (only notes and replies are)", not keys(res, "asks-apple"))
    rec = notes_rec(ek) + ("\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
                           "| asks-apple \\| Review notes: If any part is unacceptable, tell us which: we can send a "
                           "build without it. | test | \"send it as it is\" | 2026-11-18 |\n")
    res, ov = run(rec, 0.0)
    expect("an asks-apple fail can be overridden in Owner's words", len(ov) == 1 and not res.failures)

    # 14. The gate: the texts are pasted only after the App Review checker read these exact texts.
    plain = mini(*base_fields(), review=False)
    res, _ = run(plain, 0.0)
    expect("no App Review check row fails", keys(res) == keys(res, "no-app-review-check") and bool(keys(res)))
    fp = fingerprint(record_texts(Record("x", plain)))
    for verdict, date, why in (("NOT READY (1 blockers)", "2026-11-18", "a NOT READY verdict"),
                               ("READY", "2026-11-25", "a date later than today"),
                               ("READY", "", "no date"), ("", "2026-11-18", "an empty verdict")):
        res, _ = run(with_verdict(plain, verdict, date), 0.0)
        expect(f"{why} fails", bool(keys(res, "no-app-review-check")))
    for verdict in ("READY", "READY WITH RISKS (2)", "VERDICT: READY"):
        res, _ = run(with_verdict(plain, verdict), 0.0)
        expect(f"a verdict of \"{verdict}\" for these texts passes", not res.failures and not res.cannot)
    for verdict in ("READY WITH RISKS (2) — NOT READY", "REPLY (facts only)", "READY?"):
        res, _ = run(with_verdict(plain, verdict), 0.0)
        expect(f"a verdict of \"{verdict}\" fails (only the VERDICT line's READY forms count)",
               bool(keys(res, "no-app-review-check")))
    res, _ = run(with_verdict(plain) + f"| NOT READY (1 blockers) | 2026-11-18 | {fp} | a report |\n", 0.0)
    expect("the bottom row counts: a NOT READY row added under a READY one fails", bool(keys(res, "no-app-review-check")))
    for between in ("\n", "\nRead again after build 41.\n"):
        res, _ = run(with_verdict(plain) + between + f"| NOT READY (1 blockers) | 2026-11-18 | {fp} | a report |\n", 0.0)
        expect(f"… also after a {'blank line' if between == chr(10) else 'note line'}",
               bool(keys(res, "no-app-review-check")))
    res, _ = run(with_verdict(plain, fp="0123456789abcdef"), 0.0)
    expect("a row for other texts fails (the texts changed since)", bool(keys(res, "no-app-review-check")))
    f, rows = base_fields("A notepad, now with folders.")
    changed = with_verdict(mini(f, rows, review=False), fp=fp)
    res, _ = run(changed, 0.0)
    expect("one sentence changed after the check: fails", bool(keys(res, "no-app-review-check")))
    res, _ = run(with_verdict(plain).replace("| a report |", "| — |"), 0.0)
    expect("a row that doesn't say where the report is fails", bool(keys(res, "no-app-review-check")))
    over = ("\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
            f"| no-app-review-check \\| {fp} | test | \"send it without the check\" | 2026-11-18 |\n")
    res, ov = run(plain + over, 0.0)
    expect("an override in Owner's words covers the exact texts it names", len(ov) == 1 and not res.failures)
    res, ov = run(mini(f, rows, review=False) + over, 0.0)
    expect("… and not texts changed after it", not ov and bool(keys(res, "no-app-review-check")))

    # 15. Replies: printed to paste only on a pass.
    def reply_doc(body, verdict=True):
        doc = f"# Reply to App Review: Test 2.0, 2026-11-18\n\n## Reply\n```text\n{body}\n```\n"
        return with_verdict(doc, fp=fingerprint({"Reply": body})) if verdict else doc

    def reply_run(doc):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_reply("reply-2026-11-18.md", today=today, text=doc)
        return code, out.getvalue()
    good = ("Thank you for your review. Guideline 2.3: the price is now Free in every country. "
            "Build 13 has the new What's New.")
    code, out = reply_run(reply_doc(good))
    expect("a reply of facts, read by the checker: exit 0, printed to paste", code == 0 and good in out)
    bad = ("Once it is approved, we will change the price to Free. Could you please approve this submission on "
           "that basis?")
    code, out = reply_run(reply_doc(bad))
    expect("the reply drafted on 16 Nov: exit 1, both sentences named, not printed to paste",
           code == 1 and out.count("[asks-apple |") == 2 and "Paste-ready" not in out)
    code, out = reply_run(reply_doc(good, verdict=False))
    expect("a reply the checker hasn't read: exit 1, not printed to paste", code == 1 and "Paste-ready" not in out)
    code, out = reply_run(reply_doc(good).replace("Build 13", "Build 14", 1))
    expect("a reply changed after the check: exit 1", code == 1 and "Paste-ready" not in out)
    code, out = reply_run("# Reply\n\nJust text, no box.\n")
    expect("a file with no Reply box: couldn't check (exit 2)", code == 2)
    code, out = reply_run(reply_doc(good) + "\n## Notes\nDemo password: hunter22x\n")
    expect("a secret in the reply file fails, value not shown", code == 1 and "hunter22x" not in out)
    mail = good + " Write to help@example.com with any question."
    code, out = reply_run(reply_doc(mail))
    expect("an email address in a reply fails unless its Header lists it as public", code == 1)
    code, out = reply_run("## Header\n- Public addresses: help@example.com\n\n" + reply_doc(mail))
    expect("… and passes once listed there", code == 0 and mail in out)

    # 17. What Owner decided (24 Nov 2026): names, English subtitles and prices against features/DECIDED.md.
    ek_langs = ["en-US", "en-GB", "zh-Hans", "zh-Hant", "ja", "es-MX", "es-ES", "fr-FR", "pt-BR", "de-DE", "ru", "tr",
                "ar-SA", "hi", "id"]
    right, wrong = "Easy Keyboard: AI Voice Typing", "Easy Keyboard: Voice Typing"

    def ek_rec(names=None, subs=None, desc="A keyboard."):
        names, subs = names or {}, subs or {}
        f, rows = [], []
        for loc in ek_langs:
            for kind, x in (("Name", names.get(loc, right)), ("Subtitle", subs.get(loc, "Dictation to Text")),
                            ("Keywords", "jot"), ("Promotional text", "Talk."), ("Description", desc),
                            ("Screenshot captions", "Talk")):
                f.append((f"{kind} ({loc})", x))
                if kind != "Keywords":
                    rows.append(f"| {kind} ({loc}) | {x} | C1 | — |")
        f.append(("Review notes", "A keyboard."))
        rows.append("| Review notes | A keyboard. | C1 | — |")
        f += [("Purchase display name: com.test.unlock (%s)" % l, "Unlock Test") for l in ek_langs]
        f += [("Purchase description: com.test.unlock (%s)" % l, "As much as you like") for l in ek_langs]
        rows += [f"| Purchase display name: com.test.unlock ({l}) | Unlock Test | C1 | — |" for l in ek_langs]
        rows += [f"| Purchase description: com.test.unlock ({l}) | As much as you like | C1 | — |" for l in ek_langs]
        text = mini(f, "\n".join(rows), purchases="| com.test.unlock | 8.99 | Unlock Test |",
                    live="| Release option | Manual | a picture | 2026-11-18 |\n| Purchase com.test.unlock | Ready | a picture | 2026-11-18 |")
        return text.replace("- Languages: en-US", "- Languages: " + ", ".join(ek_langs))

    ek_rows = [decided_row("name", right, "all"), decided_row("subtitle", "Dictation to Text", "en"),
               decided_row("app price", "Free"), decided_row("purchase price com.test.unlock", "US$8.99")]

    def dec(rec_text, rows, price=0.0, other=None, text=None):
        """The decided keys of one run."""
        listed = text if text is not None else decided_list(rows) if other is None else decided_list(rows, other)
        res, ov = run(rec_text, price, decided=(listed, None))
        return keys(res, "decided"), res, ov
    k, res, _ = dec(ek_rec(), ek_rows)
    expect("decided: a record that matches its four lines passes", not k and not res.failures and not res.cannot)
    for m in [m for _, m in res.failures][:3] + res.cannot[:3]:
        print("       " + m)
    for loc in ek_langs:
        k, res, _ = dec(ek_rec({loc: wrong}), ek_rows)
        expect(f"decided: the 14 Nov title in {loc} alone is refused, and only that", k == [f"decided | name ({loc})"])
    msg = next(m for key, m in res.failures if key.startswith("decided"))
    expect("decided: … and both texts are shown", right in msg and wrong in msg)
    k, _, _ = dec(ek_rec({"en-US": wrong}, desc=f"{right}."), ek_rows)
    expect("decided: … even when the right name stands elsewhere in the record", k == ["decided | name (en-US)"])
    for value in (right + " ", right.replace(":", "："), right.lower(), right.replace(" ", "\u00a0", 1)):
        k, _, _ = dec(ek_rec({"en-US": value}), ek_rows)
        expect(f"decided: {value!r} isn't the name", k == ["decided | name (en-US)"])
    k, _, _ = dec(ek_rec(subs={"en-GB": "Speech to Text"}), ek_rows)
    expect("decided: another English subtitle is refused", k == ["decided | subtitle (en-GB)"])
    k, res, _ = dec(ek_rec(subs={"de-DE": "Diktat"}), ek_rows)
    expect("decided: a German subtitle with no line is only noted",
           not k and any("subtitle (de-DE)" in n for n in res.notes))
    k, _, _ = dec(ek_rec(subs={"de-DE": "Diktat"}), ek_rows + [decided_row("subtitle", "Sprechen", "de-DE")])
    expect("decided: … and refused once it has a line that differs", k == ["decided | subtitle (de-DE)"])
    for price, value, ok in ((0.0, "Free", True), (0.0, "US$4.99", False), (4.99, "Free", False), (4.99, "US$4.99", True),
                             (4.99, "US$14.99", False), (14.99, "US$4.99", False)):
        k, _, _ = dec(mini(*base_fields()), [decided_row("name", "Test Notes", "all"), decided_row("subtitle", "Simple Pad", "en"),
                                             decided_row("app price", value)], price)
        expect(f"decided: a store price of {price} against {value}: {'passes' if ok else 'refused'}",
               (not k) == ok and (ok or k == ["decided | app price"]))
    k, _, _ = dec(ek_rec(), ek_rows[:3] + [decided_row("purchase price com.test.unlock", "US$14.99")])
    expect("decided: a purchase at another price is refused", k == ["decided | purchase price com.test.unlock"])
    for i, what in enumerate(("name", "subtitle", "app price", "purchase price")):
        k, _, _ = dec(ek_rec(), ek_rows[:i] + ek_rows[i + 1:])
        expect(f"decided: no line for the {what} is refused", bool(k) and all(x.startswith("decided | " + what) for x in k))
    k, _, _ = dec(ek_rec(), [])
    expect("decided: a list with only its header is refused", len(k) >= 4)
    for extra, why in ((decided_row("name", right, "all"), "the same line twice"),
                       (decided_row("name", right, "de-DE"), "'all' and a language"),
                       (decided_row("subtitle", "Dictation to Text", "en-US"), "'en' and en-US"),
                       (decided_row("app price", "Free"), "two app prices"),
                       (decided_row("purchase price com.test.unlock", "US$8.99"), "two prices of one purchase")):
        k, _, _ = dec(ek_rec(), ek_rows + [extra])
        expect(f"decided: {why} is refused", bool(k))
    for extra, why in ((decided_row("title", right, "all"), "an unknown item"),
                       (decided_row("App name", right, "all"), "an unknown item that looks like one"),
                       (decided_row("purchase price", "US$8.99"), "a purchase price with no product ID"),
                       (decided_row("subtitle", "Diktat", "German"), "a language in words"),
                       (decided_row("subtitle", "Diktat", ""), "a text with no language"),
                       (decided_row("purchase price com.test.b", "8.99"), "a price with no US$"),
                       (decided_row("purchase price com.test.b", "US$8.9"), "a price with one decimal"),
                       (decided_row("purchase price com.test.b", "US$8.99", "en"), "a price with a language"),
                       (decided_row("subtitle", "Diktat", "de", words="yes"), "words with no quotes"),
                       (decided_row("subtitle", "Diktat", "de", words='" "'), "empty words"),
                       (decided_row("subtitle", "Diktat", "de", date="2026-11-19"), "a date later than today"),
                       (decided_row("subtitle", "Diktat", "de", date="18 Nov"), "a date in words"),
                       (decided_row("subtitle", "", "de"), "no value"),
                       ("| subtitle | de | Dik|tat | \"yes\" | 2026-11-18 |", "a bare '|' in a value"),
                       (decided_row("subtitle", "Dik\u202etat", "de"), "a direction mark"),
                       (decided_row("subtitle", "Dik\x1b[2Jtat", "de"), "a terminal escape"),
                       ("```", "a code box"), ("<!--", "a comment"),
                       ('subtitle | de | Diktat | "ok, yes" | 2026-11-18 |', "a line with no first bar"),
                       ("- subtitle, German: Diktat", "a bullet"), ("### German", "a heading")):
        k, res, _ = dec(ek_rec(), ek_rows + [extra])
        expect(f"decided: {why} in the table is refused",
               bool(k) and not any(STRICT_BAD.search(m) for _, m in res.failures))
    live_now = dict(live_extra={"version": "2.0"})
    nothing_listed = (None, "no list: features/DECIDED.md isn't in this repository")
    res, _ = run(ek_rec(), 0.0, decided=nothing_listed)
    expect("decided: no list is refused, and says it isn't a false claim",
           keys(res, "decided") == ["decided | the list"] and any("isn't said to be wrong" in m for _, m in res.failures))
    res, _ = run(ek_rec(), 0.0, decided=nothing_listed, **live_now)
    expect("decided: … and only noted once the version is live",
           not keys(res, "decided") and any("no list" in n for n in res.notes))
    res, _ = run(ek_rec(), 0.0, decided=(decided_list(ek_rows[:2]), None), **live_now)
    expect("decided: missing lines are only noted once the version is live", not keys(res, "decided"))
    res, _ = run(ek_rec({"ja": wrong}), 0.0, decided=(decided_list(ek_rows), None), **live_now)
    expect("decided: a wrong name is still refused once live", keys(res, "decided") == ["decided | name (ja)"])
    res, _ = run(ek_rec(), 0.0, decided=(None, "features/DECIDED.md on disk isn't the committed one"), **live_now)
    expect("decided: a list that can't be trusted is still refused once live", bool(keys(res, "decided")))
    at_release = ("\n## At release\n| Item | Value | When | Owner's words | Date |\n|---|---|---|---|---|\n"
                  "| Price at release | US$ 2.99 | from release day | \"yes at release day\" | 2026-11-18 |\n")
    base = [decided_row("name", "Test Notes", "all"), decided_row("subtitle", "Simple Pad", "en")]
    k, _, _ = dec(mini(*base_fields()) + at_release, base + [decided_row("app price", "US$2.99")], 0.0)
    expect("decided: before release the record's price at release is compared", not k)
    res, _ = run(mini(*base_fields()) + at_release, 0.0, decided=(decided_list(base + [decided_row("app price", "US$2.99")]), None),
                 **live_now)
    expect("decided: … after release the store's own is, so a forgotten change is refused",
           keys(res, "decided") == ["decided | app price"])
    k, _, _ = dec(mini(*base_fields()) + at_release.replace("US$ 2.99", "2.99 dollars"),
                  base + [decided_row("app price", "US$2.99")], 2.99)
    expect("decided: a price at release that can't be read is refused", k == ["decided | app price"])
    k, _, _ = dec(mini(*base_fields()) + at_release.replace("| Price at release |", "| Price on release day |"),
                  base + [decided_row("app price", "Free")], 0.0)
    expect("decided: … also in other words", k == ["decided | app price"])
    k, _, _ = dec(ek_rec().replace("| Purchase com.test.unlock | Ready |", "| Purchase com.test.unlock | Ready; US$4.99 |"), ek_rows)
    expect("decided: a purchase pictured at another price is refused",
           k == ["decided | purchase price com.test.unlock in the live state"])
    k, _, _ = dec(ek_rec().replace("| Purchase com.test.unlock | Ready |", "| Purchase com.test.unlock | Ready; US$8.99 |"), ek_rows)
    expect("decided: … and one pictured at his price passes", not k)
    res, _ = run(mini(*base_fields()), 0.0, live_extra={"currency": "SGD"},
                 decided=(decided_list(base + [decided_row("app price", "Free")]), None))
    expect("decided: a store price that isn't in US$: couldn't check", any("SGD" in m for m in res.cannot))
    two = decided_list(ek_rows) + "\n## App Store (again)\n"
    swapped = (decided_list(ek_rows).replace("## App Store (the submission check reads this table)", "## Earlier")
               + "\n\u2028## App Store\u2028| Item | Language | Exact value | Owner's words | Date |\u2028" +
               "\u2028".join(ek_rows) + "\n")
    rows_, bad_ = parse_decided(swapped, today)
    expect("decided: a table hidden behind line separators is refused, and not read", bool(bad_) and not rows_)
    for ch in ("\r", "\x0b", "\x85", "\u2029", "\u00ad", "\u200b", "\ufe0f", "\U000e0041", "\t"):
        _, bad_ = parse_decided(decided_list(ek_rows) + f"a note{ch}here\n", today)
        expect(f"decided: a hidden character ({ch!r}) anywhere in the list is refused", bool(bad_))
    _, bad_ = parse_decided(decided_list(ek_rows) + "## x" + " " * 50000 + "y\n", today)
    expect("decided: a very long line is refused, at once", bool(bad_))
    k, _, _ = dec(ek_rec().replace("| com.test.unlock | 8.99 | Unlock Test |", "| com.test.unlock | 4.99 | Unlock Test |\n"
                                   "| com.test.unlock | 8.99 | Unlock Test |"), ek_rows)
    expect("decided: two Purchases rows for one product are refused", "decided | purchase price com.test.unlock" in k)
    for pictured, ok in (("US$4.99", True), ("US$ 4.99", True), ("S$4.99", False), ("SGD 4.99", False), ("4.99", False)):
        rec4 = mini(*base_fields(), live="| Release option | Manual | a picture | 2026-11-18 |\n| Price | %s | a picture | 2026-11-18 |" % pictured)
        r4, _ = run_check(Record("x", rec4), today=today, live=None, fetch=pages(plainweb), root=FIXTURES,
                          decided=decided_for(Record("x", rec4), 4.99))
        expect(f"decided: a new app pictured at {pictured}: {'compared' if ok else 'couldn' + chr(39) + 't check'}",
               any("isn't Free or in US$" in m for m in r4.cannot) != ok and not keys(r4, "decided"))
    for value, why in (("S$8.99", "Purchases in S$"), ("€8.99", "Purchases in euro"), ("8,99", "a decimal comma")):
        _, res, _ = dec(ek_rec().replace("| com.test.unlock | 8.99 |", f"| com.test.unlock | {value} |"), ek_rows)
        expect(f"decided: {why}: couldn't check", any("isn't a US$ amount" in m for m in res.cannot))
    for live_value, why, fails in (("Ready; US$4.99 (family US$8.99)", "two pictured amounts", True), ("Ready; S$8.99", "a pictured S$", False)):
        k, res, _ = dec(ek_rec().replace("| Purchase com.test.unlock | Ready |", f"| Purchase com.test.unlock | {live_value} |"), ek_rows)
        expect(f"decided: {why}: refused or couldn't check", bool(k) == fails and (fails or bool(res.cannot)))
    k, _, _ = dec(ek_rec().replace("| Purchase com.test.unlock | Ready |", "| Purchase com.test.unlock price | Ready; US$4.99 |"), ek_rows)
    expect("decided: a pictured purchase row with more words is read too", bool(k))
    k, _, _ = dec(mini(*base_fields()) + at_release.replace("| Price at release |", "| New app price |"),
                  base + [decided_row("app price", "Free")], 0.0)
    expect("decided: a price at release under another name is compared", k == ["decided | app price"])
    strict_live, _ = run_check(Record("x", mini(*base_fields())), today=today, live={"price": 0.0, "version": "2.0"},
                               fetch=pages(plainweb), root=FIXTURES, strict=True, decided=nothing_listed)
    expect("decided: in the sending tool's run no list is refused even when the lookup shows this version",
           keys(strict_live, "decided") == ["decided | the list"])
    euro = mini(*base_fields(), live="| Release option | Manual | a picture | 2026-11-18 |\n| Price | 4,99 € | a picture | 2026-11-18 |")
    r3, _ = run_check(Record("x", euro), today=today, live=None, fetch=pages(plainweb), root=FIXTURES,
                      decided=decided_for(Record("x", euro), 4.99))
    expect("decided: a pictured price that isn't in US$: couldn't check", any("isn't Free or in US$" in m for m in r3.cannot))
    k, _, _ = dec(ek_rec(), None, text=two)
    expect("decided: two App Store sections are refused", bool(k))
    k, _, _ = dec(ek_rec(), None, text=decided_list(ek_rows).replace("## App Store", "## Store"))
    expect("decided: no App Store section is refused", bool(k))
    k, _, _ = dec(ek_rec(), None, text=decided_list(ek_rows).replace("| Exact value |", "| Value |"))
    expect("decided: other columns are refused", bool(k))
    pipe_fields, pipe_rows = base_fields()
    pipe_fields = [(x, "Test | Notes" if x == "Name (en-US)" else y) for x, y in pipe_fields]
    k, _, _ = dec(mini(pipe_fields, pipe_rows), [decided_row("name", "Test \\| Notes", "all"),
                                                  decided_row("subtitle", "Simple Pad", "en"), decided_row("app price", "Free")])
    expect("decided: a '|' written '\\|' in a value is read as '|'", not k)
    over = ("\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
            "| decided \\| name (en-US) | test | \"send it as it is\" | 2026-11-18 |\n")
    k, res, ov = dec(ek_rec({"en-US": wrong}) + over, ek_rows)
    expect("decided: an override can't let a difference through",
           k == ["decided | name (en-US)"] and not ov and bool(keys(res, "override")))
    dup = mini(*base_fields()).replace("### Subtitle (en-US)", "### Name: second (en-US)\n```text\nOther\n```\n\n### Subtitle (en-US)")
    k, _, _ = dec(dup, [decided_row("name", "Test Notes", "all"), decided_row("subtitle", "Simple Pad", "en"),
                        decided_row("app price", "Free")])
    expect("decided: two name fields for one language are refused", bool(k))

    # 17b. The list as git holds it, in throwaway repositories.
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(GIT_ENV, HOME=tmp, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")

        def g(repo, *a):
            return subprocess.run([GIT, "-C", repo, *a], env=env, capture_output=True, check=True)

        def repo(name, listed=None, commit=True):
            d = os.path.join(tmp, name)
            os.makedirs(os.path.join(d, "features"))
            subprocess.run([GIT, "init", "-q", "-b", "main", d], env=env, check=True, capture_output=True)
            open(os.path.join(d, "a.txt"), "w").write("a\n")
            if listed is not None:
                open(os.path.join(d, "features", "DECIDED.md"), "w", encoding="utf-8").write(listed)
            if commit:
                g(d, "add", "-A")
                g(d, "commit", "-q", "-m", "first")
            return d
        good = decided_list(ek_rows)

        def why(d):
            return read_decided(d)[1] or ""
        d = repo("plain", good)
        expect("list: committed and the same on disk is read", read_decided(d) == (good, None))
        f = os.path.join(d, "features", "DECIDED.md")
        open(f, "a", encoding="utf-8").write("| x |\n")
        expect("list: changed but not committed is refused", "isn't the committed one" in why(d))
        g(d, "add", "-A")
        expect("list: … also when staged", "isn't the committed one" in why(d))
        os.unlink(f)
        expect("list: committed but missing on disk is refused", "missing on disk" in why(d))
        os.symlink(os.path.join(tmp, "elsewhere"), f)
        expect("list: a link is refused", "link" in why(d))
        expect("list: no list is refused", "no list" in why(repo("none")))
        expect("list: never committed is refused", "isn't in the last commit" in why(repo("new", good, commit=False)))
        d2 = repo("later")
        open(os.path.join(d2, "features", "DECIDED.md"), "w", encoding="utf-8").write(good)
        expect("list: new and not committed is refused", "isn't in the last commit" in why(d2))
        d3 = repo("sub", good)
        expect("list: a folder inside a repository is refused", "isn't the top" in why(os.path.join(d3, "features")))
        os.makedirs(os.path.join(tmp, "bare"))
        expect("list: no repository is refused", "isn't the top" in why(os.path.join(tmp, "bare")))
        wt = os.path.join(tmp, "wt")
        g(d3, "worktree", "add", "-q", wt)
        expect("list: a worktree's own commit is read", read_decided(wt) == (good, None))
        expect("list: … but never in the sending tool's run", "isn't a repository's own folder" in (read_decided(wt, True)[1] or ""))
        expect("list: the repository's own folder is read in the sending tool's run", read_decided(d3, True) == (good, None))
        ptr = os.path.join(tmp, "ptr")
        os.makedirs(os.path.join(ptr, "features"))
        open(os.path.join(ptr, ".git"), "w").write(f"gitdir: {os.path.join(d3, '.git')}\n")
        open(os.path.join(ptr, "features", "DECIDED.md"), "w", encoding="utf-8").write(good)
        expect("list: a pointer to another repository is refused in the sending tool's run", read_decided(ptr, True)[0] is None)
        d5 = repo("damaged", good)
        oid = g(d5, "rev-parse", "HEAD:features/DECIDED.md").stdout.decode().strip()
        fake = good.replace(right, wrong)
        obj = os.path.join(d5, ".git", "objects", oid[:2], oid[2:])
        os.chmod(obj, 0o644)
        open(obj, "wb").write(zlib.compress(b"blob %d\0" % len(fake.encode()) + fake.encode()))
        open(os.path.join(d5, "features", "DECIDED.md"), "w", encoding="utf-8").write(fake)
        expect("list: an object planted under the committed name is refused", read_decided(d5)[0] is None)
        expect("list: a record outside the repository the tool named is refused", "isn't in the repository" in (
            decided_of(Record(os.path.join(d3, "r.md"), ek_rec()), d5, True)[1] or ""))
        marker = os.path.join(tmp, "ran")
        hook = os.path.join(tmp, "hook.sh")
        open(hook, "w").write(f"#!/bin/sh\ntouch {marker}\ncat\n")
        os.chmod(hook, 0o755)
        g(d3, "checkout", "-q", "-b", "older")
        open(os.path.join(d3, "features", "DECIDED.md"), "w", encoding="utf-8").write(good.replace(right, wrong))
        g(d3, "commit", "-qam", "another list")
        g(d3, "checkout", "-q", "main")
        note = Result(today)
        list_history(d3, note)
        expect("list: another branch's other list is noted", any("older" in n for n in note.notes))
        expect("list: … and when the list last changed", any("last changed" in n and "first" in n for n in note.notes))
        note = Result(today)
        list_history(d, note)
        expect("list: … and no branch is noted when none differs", not any("differs" in n for n in note.notes))
        d4 = repo("planted", good)
        for key, v in (("core.fsmonitor", hook), ("filter.x.smudge", hook), ("filter.x.clean", hook),
                       ("diff.x.textconv", hook), ("core.hooksPath", tmp), ("core.pager", hook), ("core.sshCommand", hook)):
            g(d4, "config", key, v)
        open(os.path.join(d4, ".git", "info", "attributes"), "w").write("* filter=x diff=x\n")
        expect("list: the repository's own settings run nothing", read_decided(d4) == (good, None)
               and not os.path.exists(marker))
        blob = subprocess.run([GIT, "-C", d4, "hash-object", "-w", "--stdin", "--no-filters"], env=env, input=b"other\n",
                              capture_output=True, check=True).stdout.decode().strip()
        g(d4, "replace", g(d4, "rev-parse", "HEAD:features/DECIDED.md").stdout.decode().strip(), blob)
        expect("list: a replaced object isn't believed", read_decided(d4) == (good, None))
        rec_dir = os.path.join(d3, "Store", "submissions", "2.0")
        os.makedirs(rec_dir)
        rp = os.path.join(rec_dir, "ios.md")

        def whole(text):
            open(rp, "w", encoding="utf-8").write(text)
            with contextlib.redirect_stdout(io.StringIO()) as o:
                code = check_file(rp, lookup_fn=lambda *_: {"price": 0.0, "version": "1.0"}, fetch=pages(plainweb),
                                  today=today, root=FIXTURES, siblings=[])
            return code, o.getvalue()
        code, out = whole(ek_rec())
        expect("list: the whole check on a file in a repository that matches: exit 0", code == 0)
        code, out = whole(ek_rec({"ja": wrong}))
        expect("list: … and with one wrong name: exit 1, the key named, no texts",
               code == 1 and "[decided | name (ja)]" in out and "Paste-ready" not in out)
        new = good.replace(right, wrong)
        open(os.path.join(d3, "features", "DECIDED.md"), "w", encoding="utf-8").write(new)
        code, out = whole(ek_rec({l: wrong for l in ek_langs}))
        expect("list: the list edited to match, not committed: exit 1", code == 1 and "isn't the committed one" in out)
        g(d3, "add", "-A")
        g(d3, "commit", "-q", "-m", "His new name")
        code, out = whole(ek_rec({l: wrong for l in ek_langs}))
        expect("list: … and passes once his change is committed", code == 0)

    # 16. Strict mode and the send set (store-send, DETAILS §3).
    shot_sha = hashlib.sha256(open(os.path.join(FIXTURES, "shots", "one.png"), "rb").read()).hexdigest()

    def strict_text(extra="", shot_row=None, fields=None):
        f, rows = fields or base_fields()
        text = mini(f, rows)
        old = f"| File | SHA-256 | Captured by |\n|---|---|---|\n| `shots/one.png` | `{shot_sha}` | a command |"
        row = shot_row if shot_row is not None else (
            f"| `shots/one.png` | `{shot_sha}` | a command | en-US | IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE | 1 |")
        new = ("| File | SHA-256 | Captured by | Language | Display | Position |\n|---|---|---|---|---|---|\n" + row)
        assert old in text
        return text.replace(old, new) + extra

    def live_ok(**kw):
        d = {"source": "App Store Connect", "read": today.isoformat(), "version_state": "PREPARE_FOR_SUBMISSION",
             "release_type": "AFTER_APPROVAL", "purchases": {}, "display_groups": ["IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE"],
             "us_price_points": ["0.99", "2.99"]}
        d.update(kw)
        return d

    def srun(text, live_state=None, command=None, decided=None):
        rec = Record(os.path.join(FIXTURES, "inline.md"), text)
        price = 2.99 if "Price at release" in text else 0.0
        res, _ = run_check(rec, today=today, live={"price": 0.0, "formattedPrice": "0.00", "version": "1.0"},
                           fetch=pages(plainweb), root=FIXTURES, strict=True, live_state=live_state, command=command,
                           decided=decided or decided_for(rec, price))
        return res

    def clean(res):
        return not res.failures and not res.cannot

    def sending(code, date="2026-11-18", words='"both yes please"'):
        return ("\n## Sending\n| Command | Date | Owner's words | Send code |\n|---|---|---|---|\n"
                f"| submit | {date} | {words} | {code} |\n")

    good = strict_text()
    expect("strict: a clean record passes without the live state, and leaves it to the tool",
           clean(srun(good)) and any("left to store-send" in n for n in srun(good).notes))
    expect("strict: … and with App Store Connect's live state", clean(srun(good, live_ok())))
    over = ("\n## Overrides\n| Item | Reason | Owner's words | Date |\n|---|---|---|---|\n"
            "| `limit | Name (en-US)` | a reason | \"go ahead anyway\" | 2026-11-18 |\n")
    expect("strict: any override refused", bool(keys(srun(good + over), "strict-override")))
    esc = strict_text(fields=base_fields(desc="A notepad.\x1b[2J"))
    expect("strict: a terminal escape in a field refused", bool(keys(srun(esc), "strict-control")))
    bidi = good + "\n## Notes\nA note ‮ with a direction mark.\n"
    expect("strict: a direction mark anywhere in the record refused", bool(keys(srun(bidi), "strict-control")))
    stale = good.replace("A notepad.\n```", "A different notepad.\n```", 1)
    expect("strict: an App Review row that doesn't match the texts now refused",
           bool(keys(srun(stale), "no-app-review-check")))
    nocols = strict_text(shot_row=f"| `shots/one.png` | `{shot_sha}` | a command |  |  |  |")
    expect("strict: a screenshot with no Language, Display or Position refused",
           len(keys(srun(nocols), "strict-screenshot")) >= 3)
    gap = strict_text(shot_row=f"| `shots/one.png` | `{shot_sha}` | a command | en-US | "
                               "IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE | 2 |")
    expect("strict: positions with a gap refused", bool(keys(srun(gap), "strict-screenshot")))
    expect("strict: a display group App Store Connect doesn't have refused",
           bool(keys(srun(good, live_ok(display_groups=["MAC_PROFILE"])), "strict-screenshot")))
    expect("strict: live state not read today: couldn't check", bool(srun(good, live_ok(read="2026-11-17")).cannot))
    expect("strict: live state not from App Store Connect: couldn't check",
           bool(srun(good, {"source": "a picture"}).cannot))
    unlock = "| com.example.unlock | 4.99 | the unlock |"
    f, rows = base_fields()
    ptext = mini(f, rows, purchases=unlock)
    old = f"| File | SHA-256 | Captured by |\n|---|---|---|\n| `shots/one.png` | `{shot_sha}` | a command |"
    ptext = ptext.replace(old, "| File | SHA-256 | Captured by | Language | Display | Position |\n|---|---|---|---|---|---|\n"
                          f"| `shots/one.png` | `{shot_sha}` | a command | en-US | IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE | 1 |")
    expect("strict: a purchase that isn't approved refused",
           bool(keys(srun(ptext, live_ok(purchases={"com.example.unlock": "WAITING_FOR_REVIEW"})), "strict-purchase")))
    price_ok = ("\n## At release\n| Item | Value | When | Owner's words | Date |\n|---|---|---|---|---|\n"
                "| Price at release | US$ 2.99 | from release day | \"yes at release day\" | 2026-11-18 |\n")
    expect("strict: a well-formed price row passes", clean(srun(good + price_ok, live_ok())))
    expect("strict: a price at release that isn't what Owner decided is refused, whatever the price now",
           keys(srun(good + price_ok, live_ok(), decided=decided_for(Record("x", good), 0.0)), "decided") == ["decided | app price"])
    expect("strict: a name that isn't what Owner decided is refused",
           keys(srun(good, live_ok(), decided=(decided_for(Record("x", good), 0.0)[0].replace("Test Notes", "Other"), None)),
                "decided") == ["decided | name (en-US)"])
    expect("strict: a malformed price row refused",
           bool(keys(srun(good + price_ok.replace("US$ 2.99", "2.99 dollars")), "strict-price")))
    expect("strict: a price row without Owner's words refused",
           bool(keys(srun(good + price_ok.replace("\"yes at release day\"", "yes")), "strict-price")))
    expect("strict: a price that isn't an Apple US price point refused",
           bool(keys(srun(good + price_ok.replace("2.99", "2.97"), live_ok()), "strict-price")))
    code16 = send_code(send_set_bytes(Record("x.md", good)))[:SEND_CODE_SHOWN]
    expect("strict: submit with no Sending row refused", bool(keys(srun(good, live_ok(), "submit"), "strict-sending")))
    expect("strict: submit with Owner's words, today and the right code passes",
           clean(srun(good + sending(code16), live_ok(), "submit")))
    expect("strict: a wrong send code refused",
           bool(keys(srun(good + sending("0" * 16), live_ok(), "submit"), "strict-sending")))
    expect("strict: a Sending row from another day refused",
           bool(keys(srun(good + sending(code16, date="2026-11-17"), live_ok(), "submit"), "strict-sending")))
    expect("strict: a Sending row without words in quotes refused",
           bool(keys(srun(good + sending(code16, words="yes"), live_ok(), "submit"), "strict-sending")))
    changed = good.replace("Write things down.", "Write it all down.")
    expect("strict: a text changed after Owner's yes changes the code, so the row no longer matches",
           send_code(send_set_bytes(Record("x.md", changed)))[:SEND_CODE_SHOWN] != code16)
    s = send_set(Record("x.md", good + price_ok))
    expect("send set: texts by language, review notes, URLs, MANUAL, the price; never the captions",
           s["localizations"]["en-US"].get("promotionalText") == "Write things down."
           and s["localizations"]["en-US"].get("supportUrl") == "https://example.com/app/support"
           and s["review_notes"] == "A notepad." and s["release_type"] == "MANUAL" and s["price"]["us"] == "2.99"
           and "Easy to write" not in json.dumps(s))
    other_shot = good.replace(shot_sha, "a" * 64)
    expect("send set: a different screenshot hash changes the code",
           send_code(send_set_bytes(Record("x.md", other_shot))) != send_code(send_set_bytes(Record("x.md", good))))
    expect("send set: the same record gives the same bytes",
           send_set_bytes(Record("x.md", good)) == send_set_bytes(Record("y.md", good)))

    # 18. dropped-rank (Owner, 5 Dec 2026: "Yes, add it"): a word the previous version had and this one drops,
    # while the app ranks for it today.
    def rank_rec(version, sub, kw, zh_sub, zh_kw, extra=""):
        return Record(f"/nonexistent/{version}/mac.md", f"""# T
## Header
- App: Mouse Aide
- App ID: 6804877042
- Platform: mac
- Version: {version}
- Build: 1
- Languages: en-US, zh-Hans

## Fields
### Name (en-US)
```text
Mouse Aide: Reverse Scroll
```
### Subtitle (en-US)
```text
{sub}
```
### Keywords (en-US)
```text
{kw}
```
### Subtitle (zh-Hans)
```text
{zh_sub}
```
### Keywords (zh-Hans)
```text
{zh_kw}
```
{extra}""")

    old_r = rank_rec("2.0", "Custom buttons, wheel, speed", "natural,horizontal,customize", "右键菜单：复制路径、新建文件",
                     "三指轻点,外接鼠标")
    new_r = rank_rec("2.1", "Right-click menu, copy path", "natural,trackpad", "右键菜单复制路径，自定义按键",
                     "三指轻点", extra="## Search phrases\n| Phrase | Stores |\n|---|---|\n| custom mouse buttons | us, de |\n")
    asked_for = []

    def fake_search(term, country, platform):
        asked_for.append((term, country))
        ranks = {("custom mouse buttons", "de"): [1, 6804877042], ("horizontal", "us"): [6804877042],
                 ("外接鼠标", "cn"): [5, 6, 6804877042]}
        return ranks.get((term, country), [1, 2, 3])

    res = Result(today)
    check_dropped_rank(new_r, res, fake_search, old_r, 0)
    k = sorted(key for key, _ in res.failures)
    expect("dropped-rank: fails for each dropped word the app still ranks for, by phrase and store",
           k == ["dropped-rank | en-US: buttons", "dropped-rank | en-US: custom", "dropped-rank | en-US: horizontal", "dropped-rank | zh-Hans: 外接鼠标"])
    if k != ["dropped-rank | en-US: buttons", "dropped-rank | en-US: custom", "dropped-rank | en-US: horizontal", "dropped-rank | zh-Hans: 外接鼠标"]:
        print("       got:", k)
    expect("dropped-rank: the message names the rank and the store",
           any("ranks 2 in DE" in m for _, m in res.failures))
    expect("dropped-rank: a Chinese run still inside the new text (右键菜单) is not searched",
           not any(t == "右键菜单" for t, _ in asked_for))
    expect("dropped-rank: words kept (natural, 三指轻点) are not searched",
           not any(t in ("natural", "三指轻点") for t, _ in asked_for))
    expect("dropped-rank: a dropped word with no rank (customize, wheel, speed) passes",
           not any(key.endswith(("customize", "wheel", "speed")) for key, _ in res.failures))

    res = Result(today)
    check_dropped_rank(old_r, res, fake_search, old_r, 0)
    expect("dropped-rank: nothing dropped, nothing searched, nothing fails", not res.failures and not res.cannot)

    def broken(term, country, platform):
        raise urllib.error.URLError("offline")
    res = Result(today)
    check_dropped_rank(new_r, res, broken, old_r, 0)
    expect("dropped-rank: a search that can't be read is 'couldn't check', never a pass",
           bool(res.cannot) and not res.failures)

    res = Result(today)
    check_dropped_rank(rank_rec("1.0", "a", "b", "c", "d"), res, fake_search, None, 0)
    expect("dropped-rank: no previous record is a note, not a fail",
           not res.failures and any("no previous version" in n for n in res.notes))

    with tempfile.TemporaryDirectory() as tmp:
        for v in ("1.5", "2.0", "2.1", "10.0"):
            os.makedirs(os.path.join(tmp, v))
            open(os.path.join(tmp, v, "mac.md"), "w").write(f"# x\n## Header\n- Version: {v}\n")
        os.makedirs(os.path.join(tmp, "baseline"))
        found = previous_record(Record(os.path.join(tmp, "2.1", "mac.md")))
        expect("dropped-rank: the previous record is the highest lower version (2.0, not 1.5 or 10.0)",
               found is not None and found.get("version") == "2.0")

    print("self-test " +("PASS" if not failed else f"FAIL ({len(failed)})"))
    return 0 if not failed else 1


# ---------------------------------------------------------------- strict mode and the send set (store-send)
#
# Used by store-send (claude-agents/tools/store-send). Plan: Exploration/studio-v6/store-sending/DETAILS.md §3; Owner,
# 21 Nov 2026: "both yes". Off unless --strict is given, so every other run is unchanged.
#
# Strict mode adds, on top of the full check: no override at all (an override means the submission goes by hand); no
# control character, terminal escape or direction mark anywhere in the record (the tool shows record text on Owner's
# screen); the Screenshots columns (Language, Display, Position); a well-formed "Price at release" row when one is
# named; the live state read from App Store Connect by the tool (--live-state) in place of Owner's pictures; and, for
# a command that sends, the bottom Sending row for that command, dated today, with Owner's words and the send code.
# On a strict pass, --send-set prints the one set of data the tool may send, as one line of JSON on stdout; the send
# code is the SHA-256 of exactly those bytes (without the newline).

STRICT_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f؜​-‏  ‪-‮"
                        "⁠-⁩﻿]")
SEND_CODE_SHOWN = 16  # characters shown to people: 64 bits (security review, DETAILS §3 gate 10)
SEND_COMMANDS = ("submit",)
PLATFORMS = {"ios": "IOS", "macos": "MAC_OS", "mac": "MAC_OS", "tvos": "TV_OS", "visionos": "VISION_OS"}
VERSION_FIELDS = {"keywords": "keywords", "promotional text": "promotionalText", "description": "description",
                  "what's new": "whatsNew"}
INFO_FIELDS = {"name": "name", "subtitle": "subtitle"}
URL_PAGES = {"support": "supportUrl", "marketing": "marketingUrl", "privacy": "privacyPolicyUrl"}
PRICE_AT_RELEASE = re.compile(r"^US\$\s?(\d{1,4}(?:\.\d{2})?)$")


def quoted_words(s):
    q = re.search(r"[\"“](.+?)[\"”]", s or "")
    return q.group(1) if q and len(q.group(1).split()) >= 3 else None


def check_live_state_from_apple(rec, res, live_state):
    """In strict mode the live state comes from App Store Connect, read by the tool, never from pictures. Without it
    (the run before the password, and the chat's run for Owner's report) it is left to the tool's second run."""
    if live_state is None:
        res.note("live state: left to store-send, which reads it from App Store Connect and runs this check again")
        return
    if not isinstance(live_state, dict) or live_state.get("source") != "App Store Connect":
        res.cant("live state: the input isn't App Store Connect's state as store-send reads it")
        return
    if parse_date(str(live_state.get("read", ""))) != res.today:
        res.cant("live state: not read today")
    if not live_state.get("version_state"):
        res.cant("live state: no version state")
    if not live_state.get("release_type") and live_state.get("version_state") != "MISSING":
        res.cant("live state: no release option")
    states = live_state.get("purchases") or {}
    for r in rec.table("Purchases"):
        pid = r.get("product id", "")
        if not pid:
            continue
        if pid not in states:
            res.cant(f"live state: App Store Connect has no purchase {pid}")
        elif states[pid] != "APPROVED":
            res.fail("strict-purchase", pid, f"purchase {pid} is {states[pid]} in App Store Connect: a purchase that "
                     "isn't approved goes by hand")


def check_strict(rec, res, live_state, command):
    overrides = [r for r in rec.table("Overrides") if any(v.strip() for v in r.values())]
    if overrides:
        res.fail("strict-override", f"{len(overrides)} row(s)", "the record has an override: store-send never sends a "
                 "record with one; this submission is pasted by hand")
    for n, line in enumerate(rec.text.splitlines(), 1):
        if STRICT_BAD.search(line):
            res.fail("strict-control", f"line {n}", f"line {n} holds a control character, terminal escape or "
                     "direction mark")
    langs, groups = rec.languages(), {}
    known = set((live_state or {}).get("display_groups") or [])
    for r in rec.table("Screenshots"):
        f = r.get("file", "").strip("`")
        lang, disp, pos = r.get("language", "").strip(), r.get("display", "").strip("` "), r.get("position", "").strip()
        if lang not in langs:
            res.fail("strict-screenshot", f, f"{f}: its Language \"{lang}\" isn't one of the Header's Languages")
        if not re.fullmatch(r"[A-Z0-9_]{2,64}", disp):
            res.fail("strict-screenshot", f, f"{f}: its Display \"{disp}\" isn't a display group name")
        elif live_state is not None and disp not in known:
            res.fail("strict-screenshot", f, f"{f}: App Store Connect has no display group {disp}")
        if not re.fullmatch(r"[1-9]|10", pos):
            res.fail("strict-screenshot", f, f"{f}: its Position \"{pos}\" isn't 1 to 10")
        else:
            groups.setdefault((lang, disp), []).append(int(pos))
    for (lang, disp), ps in sorted(groups.items()):
        if sorted(ps) != list(range(1, len(ps) + 1)):
            res.fail("strict-screenshot", f"{lang} {disp}", f"the positions for {lang} {disp} aren't 1 to {len(ps)} "
                     "with no gap or repeat")
    for r in rec.table("At release"):
        if r.get("item", "").strip().lower() != "price at release":
            continue
        m = PRICE_AT_RELEASE.match(r.get("value", "").strip())
        d = parse_date(r.get("date", ""))
        if (not m or r.get("when", "").strip().lower() != "from release day"
                or not quoted_words(r.get("owner's words", "")) or not d or d > res.today):
            res.fail("strict-price", "Price at release", "the Price at release row must read: | Price at release | "
                     "US$ <amount> | from release day | \"<Owner's words>\" | <date> |")
        elif live_state is not None and m.group(1) not in set(live_state.get("us_price_points") or []):
            res.fail("strict-price", "Price at release", f"US${m.group(1)} isn't one of Apple's US price points")
    if command in SEND_COMMANDS:
        code = send_code(send_set_bytes(rec))[:SEND_CODE_SHOWN]
        rows = [r for r in section_rows(rec.sections.get("sending", []))
                if r.get("command", "").strip("` ").lower() == command]
        r = rows[-1] if rows else None
        if r is None:
            res.fail("strict-sending", command, f"no Sending row for {command}: Owner's words, today's date and the "
                     f"send code {code}")
        elif parse_date(r.get("date", "")) != res.today:
            res.fail("strict-sending", command, "the Sending row isn't dated today")
        elif not quoted_words(r.get("owner's words", "")):
            res.fail("strict-sending", command, "the Sending row has no words of Owner's in quotes (three or more)")
        elif r.get("send code", "").strip("` ").lower() != code:
            res.fail("strict-sending", command, f"the Sending row's code isn't this record's send code {code}: the "
                     "record changed after Owner's yes")


def send_set(rec):
    """The one set of data store-send may send, from the record alone (never the live state)."""
    langs = rec.languages()
    locs = {loc: {} for loc in langs}
    review_notes = None
    for title, (kind, loc, text) in rec.fields.items():
        if kind in VERSION_FIELDS and loc in locs:
            locs[loc][VERSION_FIELDS[kind]] = text
        elif kind in INFO_FIELDS and loc in locs:
            locs[loc][INFO_FIELDS[kind]] = text
        elif kind == "review notes" and purchase_of(title) is None:
            review_notes = text
    urls = {}
    for r in rec.table("Web pages"):
        page = r.get("page", "").strip().lower()
        for prefix, attr in URL_PAGES.items():
            if page.startswith(prefix):
                urls[attr] = r.get("url", "").strip()
    for loc in locs:
        locs[loc].update(urls)
    shots = []
    for r in rec.table("Screenshots"):
        pos = r.get("position", "").strip()
        shots.append({"file": r.get("file", "").strip("`"), "sha256": r.get("sha-256", "").strip("`").lower(),
                      "language": r.get("language", "").strip(), "display": r.get("display", "").strip("` "),
                      "position": int(pos) if re.fullmatch(r"\d+", pos) else 0})
    shots.sort(key=lambda s: (s["language"], s["display"], s["position"]))
    price = None
    for r in rec.table("At release"):
        if r.get("item", "").strip().lower() == "price at release":
            m = PRICE_AT_RELEASE.match(r.get("value", "").strip())
            price = {"us": m.group(1) if m else None, "start": "release day"}
    return {"schema": "store-send/1", "app_id": rec.get("app id").strip(),
            "platform": PLATFORMS.get(rec.get("platform").strip().lower(), rec.get("platform").strip().upper()),
            "version": rec.get("version").strip(), "build": rec.get("build").strip(), "release_type": "MANUAL",
            "languages": langs, "localizations": locs, "review_notes": review_notes, "screenshots": shots,
            "price": price}


def send_set_bytes(rec):
    return json.dumps(send_set(rec), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def send_code(data):
    return hashlib.sha256(data).hexdigest()


def offline_lookup(path):
    """For tests only: Apple's lookup answer from a saved file. store-send's production build never passes it."""
    def fn(app_id, country, platform):
        return json.load(open(path, encoding="utf-8"))
    return fn


def offline_pages(folder):
    """For tests only: each web page from a saved file named after its address."""
    def fn(url):
        name = re.sub(r"[^A-Za-z0-9]+", "_", url).strip("_") + ".html"
        return open(os.path.join(folder, name), encoding="utf-8").read()
    return fn


def strict_main(args):
    """--strict: the record's bytes from a file or from input (--record -, with --record-path naming where it lives),
    the full check plus strict mode; on a pass, --send-set prints the set (stdout holds the JSON line only) and
    --send-code its code. The report goes to stderr when the set is printed."""
    out = sys.stderr if args.send_set else sys.stdout
    bundle_live = None
    if args.record == "-":
        if not args.record_path:
            print("COULDN'T CHECK: --record - needs --record-path", file=out)
            return 2
        data = sys.stdin.buffer.read()
        path = os.path.abspath(args.record_path)
        if args.live_state == "-":
            # One input from store-send: {"record": <the record's bytes, base64>, "live_state": {...}}, so neither
            # passes through a file another program could change in between.
            try:
                bundle = json.loads(data.decode("utf-8"))
                data = base64.b64decode(bundle["record"], validate=True)
                bundle_live = bundle["live_state"]
            except (ValueError, KeyError, TypeError):
                print("COULDN'T CHECK: the input from store-send can't be read", file=out)
                return 2
    else:
        path = os.path.abspath(args.record)
        try:
            data = open(path, "rb").read()
        except OSError:
            print(f"COULDN'T CHECK: no record at {path}", file=out)
            return 2
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        print("COULDN'T CHECK: the record isn't UTF-8", file=out)
        return 2
    rec = Record(path, text=text)
    for need in ("app id", "platform", "version", "build"):
        if not rec.header.get(need):
            print(f"COULDN'T CHECK: the record's Header has no {need}", file=out)
            return 2
    live_state = bundle_live
    if args.live_state and args.live_state != "-":
        try:
            live_state = json.load(open(args.live_state, encoding="utf-8"))
        except (OSError, ValueError):
            print("COULDN'T CHECK: the live state can't be read", file=out)
            return 2
    lookup_fn = offline_lookup(args.lookup_json) if args.lookup_json else lookup
    fetch = offline_pages(args.pages_dir) if args.pages_dir else fetch_page
    today = datetime.date.fromisoformat(args.today) if args.today else None
    try:
        live = lookup_fn(rec.get("app id"), rec.get("store country", "us") or "us", rec.get("platform"))
    except (urllib.error.URLError, ValueError, TimeoutError, OSError) as error:
        print(f"COULDN'T CHECK: Apple's lookup couldn't be read ({error}).", file=out)
        return 2
    root = os.path.abspath(args.repo_root) if args.repo_root else None
    res, _ = run_check(rec, today=today, live=live, fetch=fetch, siblings=siblings_of(path), root=root, strict=True,
                       live_state=live_state, command=args.command)
    with contextlib.redirect_stdout(out):
        code = report(rec, res, [], heading=f"{rec.get('app')} {rec.get('version')} ({rec.get('build')}), strict: "
                      f"{path}", texts={})
    # `look` sends nothing, so it gets the set to compare with whatever the check says; every other command only on a
    # strict pass.
    if code != 0 and args.command != "look":
        return code
    data = send_set_bytes(rec)
    if args.send_set:
        sys.stdout.buffer.write(data + b"\n")
        sys.stdout.flush()
    if args.send_code:
        print(f"send code: {send_code(data)[:SEND_CODE_SHOWN]}", file=out)
    return code


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--record")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--version")
    ap.add_argument("--build")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--reply")
    ap.add_argument("--fingerprint", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--record-path")
    ap.add_argument("--repo-root")
    ap.add_argument("--live-state")
    ap.add_argument("--command", choices=["submit", "look", "withdraw"])
    ap.add_argument("--send-set", action="store_true")
    ap.add_argument("--send-code", action="store_true")
    ap.add_argument("--lookup-json")
    ap.add_argument("--pages-dir")
    ap.add_argument("--today")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if args.reply and args.record:
        ap.error("give --record or --reply, not both")
    if args.fingerprint:
        path = args.reply or args.record
        if not path or not os.path.isfile(path):
            ap.error("--fingerprint needs an existing --record or --reply file")
        rec = Record(path)
        texts = {"Reply": fenced_text(rec.sections.get("reply", [])) or ""} if args.reply else record_texts(rec)
        if not any(t.strip() for t in texts.values()):
            print(f"COULDN'T FINGERPRINT: {path} has no text to paste (" +
                  ("no '## Reply' box)" if args.reply else "no fields under '## Fields')"))
            return 2
        fp = fingerprint(texts)
        print(f"Fingerprint of the {len(texts)} text(s) to paste: {fp}")
        print("Once the App Review checker has read them, this row goes at the bottom of '## App Review check' "
              "(its VERDICT line, never its route line such as REPLY, and where its report is):")
        print(f"| <its verdict line, e.g. READY WITH RISKS (2)> | {datetime.date.today().isoformat()} | {fp} | "
              "<where the checker's report is> |")
        return 0
    if args.reply:
        return check_reply(args.reply)
    if not args.record:
        ap.error("--record or --reply is needed")
    if args.strict:
        return strict_main(args)
    if args.send_set or args.send_code or args.live_state or args.command or args.record_path:
        ap.error("--send-set, --send-code, --live-state, --command and --record-path need --strict")
    if args.gate:
        if not (args.version and args.build):
            ap.error("--gate needs --version and --build")
        return gate(args.record, args.version, args.build)
    if not os.path.isfile(args.record):
        print(f"COULDN'T CHECK: no record at {args.record}")
        return 2
    rec = Record(args.record)
    if args.draft:
        draft(rec)
        return 0
    return check_file(args.record)


def check_file(path, lookup_fn=lookup, fetch=fetch_page, today=None, root=None, siblings=None, decided=None):
    """The full check of one record file, as the command line runs it; the exit code."""
    rec = Record(path)
    for need in ("app id", "platform", "version", "build"):
        if not rec.header.get(need):
            print(f"COULDN'T CHECK: the record's Header has no {need}")
            return 2
    try:
        live = lookup_fn(rec.get("app id"), rec.get("store country", "us") or "us", rec.get("platform"))
    except (urllib.error.URLError, ValueError, TimeoutError, OSError) as error:
        print(f"COULDN'T CHECK: Apple's lookup couldn't be read ({error}). Nothing is proved; don't submit.")
        return 2
    res, price = run_check(rec, today=today, live=live, fetch=fetch,
                           siblings=siblings_of(path) if siblings is None else siblings, root=root, decided=decided)
    overridden = apply_overrides(rec, res) if price is not None else []
    return report(rec, res, overridden)


if __name__ == "__main__":
    sys.exit(main())
