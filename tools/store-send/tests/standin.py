"""A local stand-in for the parts of Apple's App Store Connect API that store-send pass 1 uses, shaped from Apple's
documented examples (read 21 Nov 2026; see BUILD.md). 127.0.0.1 only, state in memory, standard library only.

Every request's sign-in is checked as Apple describes it for an INDIVIDUAL key ("Generating tokens for API requests",
read 29 Nov 2026): header alg ES256, the test key's kid, typ JWT; payload sub "user" and no iss, aud
appstoreconnect-v1, a life of at most two minutes; and the ES256 signature verified with /usr/bin/openssl against the
test key's public half. Tests can make any request fail, a screenshot fail processing, or the signing calls answer 200.
It has no route for choosing a build or for review submissions: store-send never sends them, and any write it sends is
logged before routing."""
import base64, http.server, json, os, re, subprocess, tempfile, threading, time, urllib.parse, uuid

OPENSSL = "/usr/bin/openssl"


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def der_sig(raw):
    """Raw r||s (64 bytes) to the DER form openssl verifies."""
    def integer(b):
        b = b.lstrip(b"\x00") or b"\x00"
        if b[0] & 0x80:
            b = b"\x00" + b
        return b"\x02" + bytes([len(b)]) + b
    body = integer(raw[:32]) + integer(raw[32:])
    return b"\x30" + bytes([len(body)]) + body


class State:
    def __init__(self, app_id, app_name, key_id, public_pem, work):
        self.app_id, self.app_name, self.key_id = app_id, app_name, key_id
        self.public_pem, self.work = public_pem, work
        self.lock = threading.Lock()
        self.writes, self.requests, self.tokens_bad = [], [], []
        self.versions, self.vlocs, self.infos, self.ilocs, self.review = {}, {}, {}, {}, {}
        self.builds, self.purchases, self.images, self.placements, self.submissions, self.items = {}, {}, {}, {}, {}, {}
        self.uploads = {}
        self.library_id = "lib-1"
        self.groups = ["IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE", "IPAD_PRO_3GEN_129_PROFILE", "MAC_PROFILE"]
        self.price_points = ["0.99", "1.99", "2.99", "4.99"]
        self.fail = {}            # (METHOD, path regex) -> (status, code)  for one or every call
        self.image_fail = False   # the next committed image ends FAILED
        # What the signing calls answer (setup needs 403 from each).
        self.probe_status = {"/v1/certificates": 403, "/v1/bundleIds": 403, "/v1/profiles": 403}
        self.hold = set()          # paths answered only after a long wait (a test interrupts the tool meanwhile)
        self.holding = threading.Event()
        self.other_app = False    # answer GET /v1/apps/{id} with another app's id
        self.verified = {}

    def new_id(self):
        return str(uuid.uuid4())

    # ---- seeds
    def add_info(self, state, locs):
        iid = self.new_id()
        self.infos[iid] = {"state": state}
        for loc, attrs in locs.items():
            self.ilocs[self.new_id()] = dict(attrs, locale=loc, info=iid)
        return iid

    def add_version(self, version, state, release="AFTER_APPROVAL", locs=None, platform="IOS"):
        vid = self.new_id()
        self.versions[vid] = {"versionString": version, "appVersionState": state, "releaseType": release,
                              "platform": platform, "build": None}
        for loc, attrs in (locs or {}).items():
            self.vlocs[self.new_id()] = dict(attrs, locale=loc, version=vid)
        return vid

    def add_build(self, version, build, state="VALID"):
        bid = self.new_id()
        self.builds[bid] = {"version": build, "pre": version, "processingState": state}
        return bid

    # ---- sign-in check
    def check_token(self, auth):
        if not auth.startswith("Bearer "):
            return "no bearer"
        tok = auth[7:]
        if tok in self.verified:
            return self.verified[tok]
        try:
            h, p, s = tok.split(".")
            header, payload, sig = json.loads(b64d(h)), json.loads(b64d(p)), b64d(s)
        except Exception:
            return "malformed"
        why = None
        if header.get("alg") != "ES256" or header.get("typ") != "JWT" or header.get("kid") != self.key_id:
            why = "bad header"
        elif payload.get("aud") != "appstoreconnect-v1" or payload.get("sub") != "user" or "iss" in payload \
                or not set(payload) <= {"sub", "iat", "exp", "aud", "scope"}:
            why = "bad payload (an individual key's token: sub user, no iss)"
        elif not (0 < payload.get("exp", 0) - payload.get("iat", 0) <= 120) or payload.get("exp", 0) < time.time():
            why = "bad life"
        elif len(sig) != 64:
            why = "bad signature length"
        else:
            with tempfile.TemporaryDirectory(dir=self.work) as d:
                pub, sg, data = (os.path.join(d, n) for n in ("pub.pem", "sig.der", "data"))
                open(pub, "w").write(self.public_pem)
                open(sg, "wb").write(der_sig(sig))
                open(data, "wb").write(f"{h}.{p}".encode())
                r = subprocess.run([OPENSSL, "dgst", "-sha256", "-verify", pub, "-signature", sg, data],
                                   capture_output=True)
                if r.returncode != 0:
                    why = "signature doesn't verify"
        self.verified[tok] = why
        return why


def make_handler(st, port_holder):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, status, obj=None, raw=None):
            body = raw if raw is not None else (json.dumps(obj).encode() if obj is not None else b"")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def err(self, status, code, title="error", detail=""):
            self.send(status, {"errors": [{"status": str(status), "code": code, "title": title, "detail": detail}]})

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def handle_any(self, method):
            u = urllib.parse.urlsplit(self.path)
            path, qs = u.path, urllib.parse.parse_qs(u.query)
            if path.startswith("/upload/"):
                return self.upload(method, path)
            why = st.check_token(self.headers.get("Authorization", ""))
            if why:
                st.tokens_bad.append(why)
                return self.err(401, "NOT_AUTHORIZED", "sign-in refused", why)
            raw = self.body()
            data = json.loads(raw) if raw else None
            if path in st.hold:
                st.holding.set()
                time.sleep(20)
            with st.lock:
                st.requests.append((method, path))
                if method != "GET":
                    st.writes.append((method, path))
                for (m, rx), (status, code) in list(st.fail.items()):
                    if m == method and re.fullmatch(rx, path):
                        return self.err(status, code, "refused by the test", "a test refusal")
                return self.route(method, path, qs, data)

        def upload(self, method, path):
            if method != "PUT":
                return self.send(405)
            iid = path.split("/")[2]
            st.uploads.setdefault(iid, b"")
            st.uploads[iid] += self.body()
            st.writes.append(("PUT", "/upload"))
            return self.send(200)

        def res(self, typ, id_, attrs, rels=None):
            d = {"type": typ, "id": id_, "attributes": attrs}
            if rels:
                d["relationships"] = rels
            return d

        def route(self, method, path, qs, data):
            s = st
            m = re.fullmatch
            if method == "GET" and path == "/v1/apps":
                return self.send(200, {"data": [self.res("apps", s.app_id, {"name": s.app_name}),
                                                self.res("apps", "1111111111", {"name": "Another App"})]})
            if m(r"/v1/apps/\d+/appPriceSchedule/manualPrices", path):
                return self.send(200, {"data": [self.res("appPrices", "p1", {})]})
            if m(r"/v2/appAvailabilities/\d+", path):
                return self.send(200, {"data": self.res("appAvailabilities", path.split("/")[3], {})})
            if method == "GET" and m(r"/v1/apps/(\d+)", path):
                aid = path.split("/")[3]
                if aid != s.app_id:
                    return self.err(404, "NOT_FOUND")
                return self.send(200, {"data": self.res("apps", "999" if s.other_app else aid, {"name": s.app_name})})
            if method == "GET" and m(r"/v1/apps/\d+/appStoreVersions", path):
                vs = [(vid, v) for vid, v in s.versions.items()
                      if v["versionString"] == qs.get("filter[versionString]", [v["versionString"]])[0]
                      and v["platform"] == qs.get("filter[platform]", [v["platform"]])[0]]
                return self.send(200, {"data": [self.res("appStoreVersions", vid, {k: v[k] for k in (
                    "versionString", "appVersionState", "releaseType", "platform")}) for vid, v in vs]})
            if method == "POST" and path == "/v1/appStoreVersions":
                a = data["data"]["attributes"]
                if any(v["versionString"] == a["versionString"] for v in s.versions.values()):
                    return self.err(409, "ENTITY_ERROR")
                vid = s.add_version(a["versionString"], "PREPARE_FOR_SUBMISSION", a.get("releaseType", "AFTER_APPROVAL"),
                                    platform=a["platform"])
                # Apple makes an editable app information for a new version, and copies the languages.
                live = [k for k, i in s.infos.items() if i["state"] == "READY_FOR_DISTRIBUTION"]
                if not any(i["state"] == "PREPARE_FOR_SUBMISSION" for i in s.infos.values()):
                    src = {l["locale"]: {k: l.get(k) for k in ("name", "subtitle", "privacyPolicyUrl")}
                           for l in s.ilocs.values() if live and l["info"] == live[0]}
                    s.add_info("PREPARE_FOR_SUBMISSION", src)
                return self.send(201, {"data": self.res("appStoreVersions", vid, {"versionString": a["versionString"]})})
            if m(r"/v1/appStoreVersions/[^/]+", path) and method == "PATCH":
                vid = path.split("/")[3]
                s.versions[vid].update(data["data"].get("attributes", {}))
                return self.send(200, {"data": self.res("appStoreVersions", vid, {})})
            if m(r"/v1/appStoreVersions/[^/]+/appStoreVersionLocalizations", path):
                vid = path.split("/")[3]
                return self.send(200, {"data": [self.res("appStoreVersionLocalizations", lid, {
                    k: l.get(k) for k in ("locale", "description", "keywords", "promotionalText", "whatsNew",
                                          "supportUrl", "marketingUrl")}) for lid, l in s.vlocs.items() if l["version"] == vid]})
            if m(r"/v1/appStoreVersions/[^/]+/build", path):
                b = s.versions[path.split("/")[3]]["build"]
                return self.send(200, {"data": self.res("builds", b, {}) if b else None})
            if m(r"/v1/appStoreVersions/[^/]+/appStoreReviewDetail", path):
                vid = path.split("/")[3]
                rd = [(rid, r) for rid, r in s.review.items() if r["version"] == vid]
                if not rd:
                    return self.send(200, {"data": None})
                rid, r = rd[0]
                return self.send(200, {"data": self.res("appStoreReviewDetails", rid, {"notes": r.get("notes"),
                                                                                       "contactEmail": "x"})})
            if path == "/v1/appStoreVersionLocalizations" and method == "POST":
                a = data["data"]["attributes"]
                lid = s.new_id()
                s.vlocs[lid] = dict(a, version=data["data"]["relationships"]["appStoreVersion"]["data"]["id"])
                return self.send(201, {"data": self.res("appStoreVersionLocalizations", lid, a)})
            if m(r"/v1/appStoreVersionLocalizations/[^/]+", path) and method == "PATCH":
                s.vlocs[path.split("/")[3]].update(data["data"]["attributes"])
                return self.send(200, {"data": {}})
            if m(r"/v1/appStoreVersionLocalizations/[^/]+/placements", path):
                lid = path.split("/")[3]
                ps = [(pid, p) for pid, p in s.placements.items() if p["loc"] == lid]
                ps.sort(key=lambda x: (x[1]["group"], x[1]["pos"]))
                inc = [self.res("appAssetLibraryImages", p["image"], {"referenceName": s.images[p["image"]]["referenceName"]})
                       for _, p in ps]
                return self.send(200, {"data": [self.res("appAssetLibraryPlacements", pid, {
                    "placementType": "APP_SCREENSHOT", "placementGroup": p["group"], "state": "ASSET_PROCESSING"},
                    {"image": {"data": {"type": "appAssetLibraryImages", "id": p["image"]}}}) for pid, p in ps],
                    "included": inc})
            if m(r"/v1/apps/\d+/appInfos", path):
                return self.send(200, {"data": [self.res("appInfos", iid, {"state": i["state"]}) for iid, i in s.infos.items()]})
            if m(r"/v1/appInfos/[^/]+/appInfoLocalizations", path):
                iid = path.split("/")[3]
                return self.send(200, {"data": [self.res("appInfoLocalizations", lid, {
                    k: l.get(k) for k in ("locale", "name", "subtitle", "privacyPolicyUrl")})
                    for lid, l in s.ilocs.items() if l["info"] == iid]})
            if m(r"/v1/appInfoLocalizations/[^/]+", path) and method == "PATCH":
                lid = path.split("/")[3]
                if s.infos[s.ilocs[lid]["info"]]["state"] == "READY_FOR_DISTRIBUTION":
                    s.writes.append(("LIVE-INFO-WRITE", path))
                s.ilocs[lid].update(data["data"]["attributes"])
                return self.send(200, {"data": {}})
            if path == "/v1/appInfoLocalizations" and method == "POST":
                a = data["data"]["attributes"]
                lid = s.new_id()
                s.ilocs[lid] = dict(a, info=data["data"]["relationships"]["appInfo"]["data"]["id"])
                return self.send(201, {"data": self.res("appInfoLocalizations", lid, a)})
            if path == "/v1/appStoreReviewDetails" and method == "POST":
                rid = s.new_id()
                s.review[rid] = {"notes": data["data"]["attributes"].get("notes"),
                                 "version": data["data"]["relationships"]["appStoreVersion"]["data"]["id"]}
                return self.send(201, {"data": self.res("appStoreReviewDetails", rid, {})})
            if m(r"/v1/appStoreReviewDetails/[^/]+", path) and method == "PATCH":
                s.review[path.split("/")[3]]["notes"] = data["data"]["attributes"]["notes"]
                return self.send(200, {"data": {}})
            if path == "/v1/builds":
                bs = [(bid, b) for bid, b in s.builds.items()
                      if b["version"] == qs.get("filter[version]", [""])[0] and b["pre"] == qs.get(
                          "filter[preReleaseVersion.version]", [""])[0]]
                return self.send(200, {"data": [self.res("builds", bid, {"version": b["version"],
                                                                         "processingState": b["processingState"]}) for bid, b in bs]})
            if m(r"/v1/apps/\d+/inAppPurchasesV2", path):
                return self.send(200, {"data": [self.res("inAppPurchases", k, {"productId": k, "state": v})
                                                for k, v in s.purchases.items()]})
            if m(r"/v1/apps/\d+/assetLibrary", path):
                return self.send(200, {"data": self.res("appAssetLibraries", s.library_id, {})})
            if path == "/v1/appAssetLibraryRefData":
                return self.send(200, {"data": [self.res("appAssetLibraryRefData", "ref-1", {
                    "placementProfileGroups": [{"groupId": g} for g in s.groups]})]})
            if m(r"/v1/apps/\d+/appPricePoints", path):
                return self.send(200, {"data": [self.res("appPricePoints", f"pp{i}", {"customerPrice": p})
                                                for i, p in enumerate(s.price_points)]})
            if path == "/v1/reviewSubmissions" and method == "GET":
                return self.send(200, {"data": [self.res("reviewSubmissions", k, {"state": v["state"]})
                                                for k, v in s.submissions.items()]})
            if m(r"/v1/appAssetLibraries/[^/]+/images", path):
                ref = qs.get("filter[referenceName]", [None])[0]
                return self.send(200, {"data": [self.res("appAssetLibraryImages", k, {"state": v["state"],
                                                                                    "referenceName": v["referenceName"]})
                                                for k, v in s.images.items() if ref is None or v["referenceName"] == ref]})
            if path == "/v1/appAssetLibraryImages" and method == "POST":
                a = data["data"]["attributes"]
                iid = s.new_id()
                s.images[iid] = {"state": "AWAITING_UPLOAD", "referenceName": a.get("referenceName"),
                                 "fileSize": a["fileSize"], "fileName": a["fileName"]}
                port = port_holder[0]
                ops = [{"method": "PUT", "url": f"http://127.0.0.1:{port}/upload/{iid}/1", "length": a["fileSize"],
                        "offset": 0, "requestHeaders": [{"name": "Content-Type", "value": "image/png"}]}]
                return self.send(201, {"data": self.res("appAssetLibraryImages", iid, dict(
                    s.images[iid], uploadOperations=ops))})
            if m(r"/v1/appAssetLibraryImages/[^/]+", path) and method == "PATCH":
                iid = path.split("/")[3]
                if data["data"]["attributes"].get("uploaded"):
                    if len(s.uploads.get(iid, b"")) != s.images[iid]["fileSize"]:
                        return self.err(409, "STATE_ERROR", "size mismatch")
                    s.images[iid]["state"] = "FAILED" if s.image_fail else "PREPARE_FOR_SUBMISSION"
                return self.send(200, {"data": self.res("appAssetLibraryImages", iid, s.images[iid])})
            if m(r"/v1/appAssetLibraryImages/[^/]+", path) and method == "GET":
                iid = path.split("/")[3]
                return self.send(200, {"data": self.res("appAssetLibraryImages", iid, {"state": s.images[iid]["state"]})})
            if m(r"/v1/appAssetLibraryImages/[^/]+", path) and method == "DELETE":
                iid = path.split("/")[3]
                if any(p["image"] == iid for p in s.placements.values()):
                    return self.err(409, "STATE_ERROR.ASSET_HAS_PLACEMENTS")
                s.images.pop(iid, None)
                return self.send(204)
            if path == "/v1/appAssetLibraryPlacements" and method == "POST":
                d = data["data"]
                loc = d["relationships"]["appStoreVersionLocalization"]["data"]["id"]
                group = d["attributes"]["placementGroup"]
                if group not in s.groups:
                    return self.err(422, "ENTITY_ERROR.ATTRIBUTE.INVALID")
                if sum(1 for p in s.placements.values() if p["loc"] == loc and p["group"] == group) >= 10:
                    return self.err(409, "STATE_ERROR.GROUP_FULL")
                pid = s.new_id()
                s.placements[pid] = {"loc": loc, "group": group, "image": d["relationships"]["image"]["data"]["id"],
                                     "pos": 99}
                return self.send(201, {"data": self.res("appAssetLibraryPlacements", pid, {})})
            if m(r"/v1/appAssetLibraryPlacements/[^/]+", path) and method == "DELETE":
                s.placements.pop(path.split("/")[3], None)
                return self.send(204)
            if path == "/v1/appAssetLibraryPlacementOrderingRequests" and method == "POST":
                for i, ref in enumerate(data["data"]["relationships"]["orderedPlacements"]["data"], 1):
                    s.placements[ref["id"]]["pos"] = i
                return self.send(201, {"data": self.res("appAssetLibraryPlacementOrderingRequests", s.new_id(), {})})
            if path in s.probe_status and method == "GET":
                if s.probe_status[path] == 200:
                    return self.send(200, {"data": []})
                return self.err(s.probe_status[path], "FORBIDDEN_ERROR")
            if path in ("/v1/users", "/v1/userInvitations"):
                return self.send(200, {"data": [self.res("users", "u1", {})]})
            if m(r"/v1/apps/\d+/betaGroups", path):
                return self.send(200, {"data": []})
            return self.err(404, "NOT_FOUND", "the stand-in has no such endpoint", path)

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

        def do_PATCH(self):
            self.handle_any("PATCH")

        def do_DELETE(self):
            self.handle_any("DELETE")

        def do_PUT(self):
            self.handle_any("PUT")
    return H


def serve(state):
    port_holder = [0]
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state, port_holder))
    port_holder[0] = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port_holder[0]
