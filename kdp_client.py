#!/usr/bin/env python3
"""Client for the Ghost Writer KDP Ready Pack service (export-kdp skill). Standard library only.
The job token is stored in kdp/.job.json (git-ignored) and never printed."""
import argparse, hashlib, json, os, re, shutil, signal, struct, subprocess, sys, time, urllib.error, urllib.request, webbrowser, zipfile
from pathlib import Path

signal.signal(signal.SIGPIPE, signal.SIG_DFL) if hasattr(signal, "SIGPIPE") else None
ROOT = Path(__file__).resolve().parent
KDP = ROOT / "kdp"
JOBS = KDP / ".job.json"
BUILD = KDP / ".build"
NAMES = {"pdf": "interior.pdf", "epub": "book.epub"}
TRIMS = ["5x8", "5.25x8", "5.5x8.5", "6x9", "6.14x9.21", "7x10", "8.25x8.25", "8.5x8.5", "8.5x11", "8.27x11.69"]
PACK_ITEMS = ["print", "ebook", "CHECKLIST.md", "metadata.json", "report.json"]


def die(msg, code=1):
    print(msg)
    sys.exit(code)


def config():
    p = ROOT / "book.config.json"
    return json.loads(p.read_text()) if p.exists() else {}


def api():
    return (config().get("kdp", {}).get("api_url") or os.environ.get("GHOST_WRITER_KDP_API")
            or "https://api.claudeghostwriter.com").rstrip("/")


# ---------- HTTP ----------
def request(method, url, body=None, token=None, timeout=60, raw=False):
    headers = {"Accept": "application/json", "User-Agent": "ghost-writer-export-kdp"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            content = r.read()
            return content if raw else (json.loads(content) if content else {})
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())
        except Exception:
            err = {}
        code = err.get("error", "")
        print(f"ERROR {e.code} {code}")
        if err.get("message"):
            print(err["message"])
        hints = {
            "not_found": "Unknown job or wrong token (the local record may be from another server).",
            "preview_limit": "No free previews left on this job: pay, or start a new job.",
            "bad_email": "That is not an email address.",
            "rate_limited": "Too many requests: try again later.",
        }
        if code.startswith("status_"):
            print(f"The job is now '{code[7:]}': run `python3 kdp_client.py status`.")
        elif code.startswith("missing_upload:"):
            print(f"File {code.split(':', 1)[1]} didn't arrive: run `python3 kdp_client.py upload JOB`.")
        elif code.startswith("bad_file_size:"):
            print(f"File {code.split(':', 1)[1]} is empty or over 5 GB.")
        elif code in hints:
            print(hints[code])
        sys.exit(1)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        die(f"The KDP Ready Pack service isn't reachable right now ({getattr(e, 'reason', e)}). Nothing was sent and nothing was charged.")


def put_file(url, path):
    data = Path(path).read_bytes()
    req = urllib.request.Request(url, data=data, method="PUT", headers={"Content-Length": str(len(data))})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            r.read()
    except urllib.error.HTTPError as e:
        die(f"ERROR {e.code} upload of {Path(path).name} failed (link expired? run `upload JOB`).")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        die(f"Upload of {Path(path).name} interrupted ({getattr(e, 'reason', e)}): run `python3 kdp_client.py upload JOB`.")
    print(f"  uploaded {Path(path).name} ({len(data) // 1024} KB)")


# ---------- local job store ----------
def ensure_ignored():
    try:
        r = subprocess.run(["git", "check-ignore", "-q", str(JOBS)], cwd=ROOT, capture_output=True)
        inside = subprocess.run(["git", "rev-parse"], cwd=ROOT, capture_output=True).returncode == 0
        if inside and r.returncode != 0:
            die("kdp/.job.json is not ignored by git: add it to .gitignore first.")
    except FileNotFoundError:
        pass


def load():
    return json.loads(JOBS.read_text()) if JOBS.exists() else {"jobs": []}


def save(store):
    ensure_ignored()
    KDP.mkdir(exist_ok=True)
    tmp = JOBS.with_suffix(".tmp")
    tmp.write_text(json.dumps(store, indent=2, ensure_ascii=False))
    os.replace(tmp, JOBS)


def find(store, ref):
    for j in store["jobs"]:
        if j["job_id"] == ref or j["job_id"].startswith(ref):
            return j
    die(f"Job {ref} is not in kdp/.job.json. For paid packs: /ghost-writer:export-kdp recover")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def update(job, st):
    for k in ("status", "reason", "preview_url", "previews_left"):
        if k in st:
            job[k] = st[k]
    for k in ("checkout_url", "pay_by"):
        job[k] = st.get(k)  # cleared once paid


def show(st):
    for k in ("status", "reason", "message", "action", "checkout_url", "pay_by", "preview_url", "previews_left"):
        if st.get(k) not in (None, ""):
            print(f"{k}: {st[k]}")
    if st.get("status") == "failed" and st.get("error"):
        print(f"error (for support): {st['error']}")
    if st.get("preview"):
        print("preview: available (run `preview JOB`)")


def get_status(job):
    return request("GET", f"{api()}/jobs/{job['job_id']}", token=job["token"])


# ---------- files ----------
def parse_files(items):
    files = {}
    for it in items:
        role, _, path = it.partition("=")
        if role not in ("manuscript", "pdf", "epub", "cover") or not path:
            die(f"Bad --file {it}: use role=PATH with role manuscript|pdf|epub|cover")
        if not Path(path).is_file():
            die(f"File not found: {path}")
        files[role] = path
    if "manuscript" in files and "pdf" in files:
        die("Send one interior source: manuscript OR pdf, never both.")
    out = []
    for role, path in files.items():
        p = Path(path)
        if role == "manuscript":
            name = p.name if p.name.endswith("-final.md") else p.stem + "-final.md"
        elif role == "cover":
            name = "cover-front" + p.suffix.lower()
        else:
            name = NAMES[role]
        out.append({"role": role, "name": name, "path": str(p), "sha256": sha(p), "size": p.stat().st_size})
    return out


def send(job, uploads, files):
    by = {f["name"]: f for f in files}
    for u in uploads:
        f = by.get(u["name"])
        if not f:
            die(f"The service asked for {u['name']}, which is not among the files.")
        put_file(u["url"], f["path"])
    st = request("POST", f"{api()}/jobs/{job['job_id']}/uploaded", token=job["token"])
    return st


# ---------- commands ----------
def c_pricing(a):
    p = request("GET", f"{api()}/pricing")
    pn = p.get("price_now") or {}
    if not pn.get("amount"):
        die("ERROR: no price returned. Nothing sent.")
    print(f"price: {pn.get('label')}")
    print(f"amount: {pn['amount']} {pn.get('currency')}  vat_included: {pn.get('vat_included')}")
    for i in p.get("includes", []):
        print(f"  - {i}")


def strip_front(text):
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            return parts[1], parts[2]
    return "", text


def c_assemble(a):
    cfg = config()
    chdir = ROOT / "chapters"
    files = sorted(chdir.glob("*.md"))
    order = []
    outline = ROOT / "outline.md"
    if outline.exists():
        for m in re.finditer(r"\*\*File\*\*:\s*`?([^`\s]+)", outline.read_text()):
            p = ROOT / m.group(1) if (ROOT / m.group(1)).exists() else chdir / Path(m.group(1)).name
            if p.exists() and p not in order:
                order.append(p)
    rest = [f for f in files if f not in order]
    rest.sort(key=lambda f: (0 if f.name.startswith("00-") else 2 if f.name.startswith("99-") else 1, f.name))
    order += rest
    title, subtitle = cfg.get("title", "Untitled"), cfg.get("subtitle", "")
    author = (cfg.get("author_profile") or {}).get("name") or (cfg.get("author") or {}).get("name", "")
    out = [f"# {title}"]
    if subtitle:
        out.append(f"### {subtitle}")
    if author:
        out.append(f"*{author}*")
    out.append("")
    draft = []
    for f in order:
        fm, body = strip_front(f.read_text())
        meta = dict(re.findall(r'^(\w+):\s*"?(.*?)"?\s*$', fm, re.M))
        if meta.get("status", "complete") != "complete":
            draft.append(f.name)
        body = body.split("## Demolition Log")[0]
        heading = meta.get("title")
        if not heading:
            m = re.search(r"^# (.+)$", body, re.M)
            heading = m.group(1) if m else f.stem
            if m:
                body = body.replace(m.group(0), "", 1)
        if meta.get("part") and not getattr(a, "no_part", False):
            heading = f"{meta['part']} — {heading}" if meta["part"] not in heading else heading
        body = re.sub(r"^(#{2,5}) ", lambda m: "#" * min(6, len(m.group(1)) + 1) + " ", body, flags=re.M) \
            if re.search(r"^## ", body, re.M) else body
        out += ["---", "", f"## {heading}", "", body.strip(), ""]
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    dest = Path(a.out) if a.out else BUILD / f"{slug}-final.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(out).rstrip() + "\n")
    print(dest)
    print("chapters not complete: " + (", ".join(draft) if draft else "none"))


def c_pdfinfo(a):
    data = Path(a.file).read_bytes()
    boxes = re.findall(rb"/MediaBox\s*\[\s*([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s*\]", data)
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    if not boxes:
        die("Page size unknown: the preview will check it.")
    x0, y0, x1, y1 = map(float, boxes[0])
    w, h = (x1 - x0) / 72, (y1 - y0) / 72
    match = None
    for t in TRIMS:
        tw, th = map(float, t.split("x"))
        if abs(w - tw) <= 0.01 and abs(h - th) <= 0.01:
            match = f"KDP {t}"
        elif abs(w - tw - 0.125) <= 0.01 and abs(h - th - 0.25) <= 0.01:
            match = f"KDP {t} with bleed"
    print(f"{w:.2f} x {h:.2f} in = {match or 'not a KDP size'}, {pages} pages")


def img_size(path):
    with open(path, "rb") as f:
        head = f.read(26)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", head[16:24])
        if head[:2] == b"\xff\xd8":
            f.seek(2)
            while True:
                b = f.read(1)
                while b and b != b"\xff":
                    b = f.read(1)
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    return None
                if b[0] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    f.read(3)
                    h, w = struct.unpack(">HH", f.read(4))
                    return w, h
                ln = struct.unpack(">H", f.read(2))[0]
                f.seek(ln - 2, 1)
    try:
        from PIL import Image
        return Image.open(path).size
    except Exception:
        return None


def c_imginfo(a):
    s = img_size(a.file)
    if not s:
        die("Size unknown: the preview will check it.")
    w, h = s
    tw, th = map(float, a.trim.split("x"))
    bw, bh = tw + 0.125, th + 0.25
    dpi = min(w / bw, h / bh)
    verdict = "OK" if dpi >= 300 else ("WARNING (300 needed)" if dpi >= 200 else "ERROR (under 200)")
    print(f"{w} x {h} px -> {dpi:.0f} DPI on the front panel {bw:.3f} x {bh:.2f} in (trim {a.trim} + bleed): {verdict}")
    print(f"needed for 300 DPI: {round(bw * 300)} x {round(bh * 300)} px")
    print(f"ratio {h / w:.3f}:1 (eBook 1.6:1){'' if abs(h / w - 1.6) < 0.01 else ' -> cropped for the eBook cover'}")


def c_create(a):
    options = json.loads(Path(a.options).read_text())
    files = parse_files(a.file)
    r = request("POST", f"{api()}/jobs", body={"options": options, "files": [{"name": f["name"], "size": f["size"]} for f in files]})
    if not isinstance(r, dict) or "job_id" not in r or "job_token" not in r:
        die(f"Unexpected response from the service, keys: {list(r) if isinstance(r, dict) else type(r)}")
    store = load()
    job = {"job_id": r["job_id"], "token": r["job_token"], "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "title": options.get("metadata", {}).get("title", ""), "status": "awaiting_upload", "reason": None,
           "checkout_url": r.get("checkout_url"), "pay_by": None, "preview_url": None, "previews_left": None,
           "downloaded": False, "files": files}
    store["jobs"].append(job)
    save(store)
    print(f"job: {job['job_id']}  (price: {(r.get('price') or {}).get('label', r.get('price'))})")
    st = send(job, r.get("uploads", []), files)
    update(job, st)
    save(store)
    show(st)


def c_upload(a, reupload=False):
    store = load()
    job = find(store, a.job)
    if reupload:
        changed = [f for f in job["files"] if not Path(f["path"]).is_file() or sha(f["path"]) != f["sha256"]]
        if changed and not a.accept_changes:
            print("These files changed or are missing since they were sent:")
            for f in changed:
                print(f"  {f['path']}")
            die("Restore the originals, or run again with --accept-changes to send the current ones.", 2)
        for f in job["files"]:
            f["sha256"], f["size"] = sha(f["path"]), Path(f["path"]).stat().st_size
    r = request("POST", f"{api()}/jobs/{job['job_id']}/upload-urls", token=job["token"])
    if r.get("previews_left_after_upload") is not None:
        print(f"free previews left after this one: {r['previews_left_after_upload']}")
    st = send(job, r.get("uploads", []), job["files"])
    update(job, st)
    save(store)
    show(st)


def c_fix(a):
    store = load()
    job = find(store, a.job)
    files = parse_files(a.file)
    r = request("POST", f"{api()}/jobs/{job['job_id']}/upload-urls", body={"files": [{"name": f["name"], "size": f["size"]} for f in files]}, token=job["token"])
    left = r.get("previews_left_after_upload", r.get("previews_left"))
    if left is not None:
        print(f"free previews left after this one: {left}")
    st = send(job, r.get("uploads", []), files)
    job["files"] = files
    update(job, st)
    save(store)
    show(st)


def c_status(a):
    store = load()
    if not store["jobs"] and not JOBS.exists():
        die("No kdp/.job.json here. For paid packs: /ghost-writer:export-kdp recover")
    jobs = [find(store, a.job)] if getattr(a, "job", None) else store["jobs"]
    shown = 0
    for job in jobs:
        if not getattr(a, "job", None):
            if job.get("downloaded") or (job.get("status") == "expired" and job.get("expired_shown")):
                continue
        st = get_status(job)
        update(job, st)
        if st.get("status") == "expired":
            job["expired_shown"] = True
        print(f"--- job {job['job_id'][:8]} — {job.get('title', '')}")
        show(st)
        shown += 1
    save(store)
    if not shown:
        print("No pending jobs.")


def c_wait(a):
    store = load()
    job = find(store, a.job)
    stops = {"ready", "failed", "expired", "awaiting_upload"}
    if a.until == "preview":
        stops.add("awaiting_payment")
    start, last = time.time(), None
    while True:
        st = get_status(job)
        update(job, st)
        save(store)
        if st.get("status") != last:
            print(f"[{time.strftime('%H:%M:%S')}] {st.get('status')}" + (f" ({st['reason']})" if st.get("reason") else ""))
            last = st.get("status")
        if st.get("status") in stops:
            show(st)
            return
        if time.time() - start > a.timeout:
            print("Timed out while waiting.")
            show(st)
            return
        time.sleep(5 if st.get("status") == "previewing" else a.interval)


ICON = {"error": "❌", "warn": "⚠️", "ok": "✅"}


def print_preflight(lines):
    rank = {"error": 0, "warn": 1, "ok": 2}
    for p in sorted(lines or [], key=lambda p: rank.get(p.get("level"), 3)):
        print(f"{ICON.get(p.get('level'), '•')} {p.get('area')} — {p.get('message')}")
        if p.get("fix") and p.get("level") != "ok":
            print(f"   How to fix: {p['fix']}")


def c_preview(a):
    store = load()
    job = find(store, a.job)
    st = get_status(job)
    update(job, st)
    save(store)
    pv = st.get("preview")
    if not pv:
        show(st)
        return
    for k in ("trim", "pages", "spine_in", "errors", "warnings", "images", "until"):
        if k in pv:
            print(f"{k}: {pv[k]}")
    print(f"previews_left: {st.get('previews_left')}  pay_by: {st.get('pay_by')}")
    print(f"preview_url: {st.get('preview_url')}")
    print_preflight(pv.get("preflight"))


def c_open(a):
    store = load()
    job = find(store, a.job)
    st = get_status(job)
    update(job, st)
    save(store)
    url = st.get("preview_url" if a.what == "preview" else "checkout_url")
    if not url:
        die(f"No {a.what} link for this job right now (status {st.get('status')}).")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    print(url)


def c_report(a):
    p = Path(a.path) if getattr(a, "path", None) else KDP / "report.json"
    r = json.loads(p.read_text())
    print(f"ok: {r.get('ok')}  ebook_built_from_manuscript: {r.get('ebook_built_from_manuscript')}")
    for k in ("ebook", "interior", "print", "cover"):
        if k in r:
            print(f"{k}: {json.dumps(r[k], ensure_ascii=False)}")
    print_preflight(r.get("preflight"))


def c_download(a):
    store = load()
    job = find(store, a.job)
    r = request("POST", f"{api()}/jobs/{job['job_id']}/download-link", token=job["token"])
    data = request("GET", r["download_url"], raw=True, timeout=600)
    BUILD.mkdir(parents=True, exist_ok=True)
    zpath = BUILD / f"kdp-pack-{job['job_id'][:8]}.zip"
    zpath.write_bytes(data)
    stage = BUILD / "unpack"
    shutil.rmtree(stage, ignore_errors=True)
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            if n.startswith("/") or ".." in Path(n).parts:
                die(f"Unsafe path in the pack: {n}")
        z.extractall(stage)
    prev = KDP / "pack-previous"
    moved = False
    for item in PACK_ITEMS:
        old, new = KDP / item, stage / item
        if old.exists():
            same = old.is_file() and new.is_file() and old.read_bytes() == new.read_bytes()
            if not same:
                if not moved:
                    shutil.rmtree(prev, ignore_errors=True)
                    prev.mkdir(parents=True)
                    moved = True
                shutil.move(str(old), str(prev / item))
            else:
                old.unlink()
    for item in stage.iterdir():
        shutil.move(str(item), str(KDP / item.name))
    job["downloaded"] = True
    save(store)
    print(f"Pack unpacked into {KDP}" + (" (previous pack moved to kdp/pack-previous/)" if moved else ""))
    if (KDP / "report.json").exists():
        c_report(argparse.Namespace(path=None))


def c_render(a):
    pages = [int(x) - 1 for x in a.pages.split(",")] if a.pages else None
    pdf = KDP / "print" / "interior.pdf"
    try:
        import fitz
    except ImportError:
        print(f"Open in a viewer: {pdf}, {KDP / 'print' / 'cover-paperback.pdf'}, {KDP / 'print' / 'cover-preview.png'}")
        return
    doc = fitz.open(pdf)
    if pages is None:
        pages = [0, 2]
        for i, pg in enumerate(doc):
            if i > 3 and pg.get_text().strip():
                pages.append(i)
                break
    out = BUILD / "render"
    out.mkdir(parents=True, exist_ok=True)
    for i in pages:
        if 0 <= i < len(doc):
            p = out / f"page-{i + 1}.png"
            doc[i].get_pixmap(dpi=110).save(p)
            print(p)
    print(KDP / "print" / "cover-preview.png")


def c_recover(a):
    r = request("POST", f"{api()}/recover", body={"email": a.email})
    print(r.get("message", r))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("pricing").set_defaults(f=c_pricing)
    p = sp.add_parser("assemble"); p.add_argument("--out"); p.add_argument("--no-part", action="store_true"); p.set_defaults(f=c_assemble)
    p = sp.add_parser("pdfinfo"); p.add_argument("file"); p.set_defaults(f=c_pdfinfo)
    p = sp.add_parser("imginfo"); p.add_argument("file"); p.add_argument("--trim", default="6x9"); p.set_defaults(f=c_imginfo)
    p = sp.add_parser("create"); p.add_argument("--options", required=True); p.add_argument("--file", action="append", required=True); p.set_defaults(f=c_create)
    p = sp.add_parser("upload"); p.add_argument("job"); p.set_defaults(f=lambda a: c_upload(a))
    p = sp.add_parser("reupload"); p.add_argument("job"); p.add_argument("--accept-changes", action="store_true"); p.set_defaults(f=lambda a: c_upload(a, True))
    p = sp.add_parser("fix"); p.add_argument("job"); p.add_argument("--file", action="append", required=True); p.set_defaults(f=c_fix)
    p = sp.add_parser("status"); p.add_argument("job", nargs="?"); p.set_defaults(f=c_status)
    p = sp.add_parser("pending"); p.set_defaults(f=c_status, job=None)
    p = sp.add_parser("wait"); p.add_argument("job"); p.add_argument("--until", choices=["preview", "ready"], default="ready")
    p.add_argument("--interval", type=int, default=15); p.add_argument("--timeout", type=int, default=900); p.set_defaults(f=c_wait)
    p = sp.add_parser("preview"); p.add_argument("job"); p.set_defaults(f=c_preview)
    p = sp.add_parser("open"); p.add_argument("job"); p.add_argument("what", choices=["preview", "checkout"]); p.set_defaults(f=c_open)
    p = sp.add_parser("download"); p.add_argument("job"); p.set_defaults(f=c_download)
    p = sp.add_parser("report"); p.add_argument("path", nargs="?"); p.set_defaults(f=c_report)
    p = sp.add_parser("render"); p.add_argument("--pages"); p.set_defaults(f=c_render)
    p = sp.add_parser("recover"); p.add_argument("--email", required=True); p.set_defaults(f=c_recover)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
