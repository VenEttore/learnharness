#!/usr/bin/env python3
"""Check the v0.5.0 downgrade contract against data the reviewed build wrote."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[4]
SEAT = ROOT / ".seat-tmp"
URL = os.environ["LH_URL"].rstrip("/")
DATA = Path(os.environ["LH_DATA_DIR"]).resolve()
AUTH = Path(os.environ["LH_AUTH_FILE"]).resolve()
SUMMARY_PATH = Path(os.environ["SEED_SUMMARY"]).resolve()
V050_ROOT = Path((SEAT / "v050-path").read_text(encoding="utf-8").strip()).resolve()
LH = ["node", str(V050_ROOT / "scripts" / "lh.mjs")]
LOG = SEAT / "v050-downgrade.jsonl"
LOG.write_text("", encoding="utf-8")

print(f"LH_DATA_DIR={DATA}")
print(f"LH_AUTH_FILE={AUTH}")
print(f"LH_URL={URL}")
print(f"V050_ROOT={V050_ROOT}")

class Failure(Exception):
    pass

def record(kind, step, value):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "step": step, "value": value}, ensure_ascii=False) + "\n")

def lh(step, args, expect=None):
    cmd = LH + args
    p = subprocess.run(cmd, text=True, capture_output=True, timeout=180)
    out = p.stdout.strip()
    err = p.stderr.strip()
    try:
        body = json.loads(out) if out else None
    except Exception:
        body = {"unparsed_stdout": out}
    record("command", step, {"command": " ".join(cmd), "exit": p.returncode, "stdout": out, "stderr": err, "json": body})
    if expect is not None and p.returncode != expect:
        raise Failure(f"{step}: exit {p.returncode}, required {expect}: {out} {err}")
    return body, p

def fetch(step, path):
    req = urllib.request.Request(URL + path, headers={"User-Agent": "adversary-d-downgrade-probe"})
    try:
        with urllib.request.urlopen(req, timeout=180) as res:
            body = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        status = e.code
    record("page", step, {"url": URL + path, "status": status, "bodyPrefix": body[:1200]})
    if status != 200:
        raise Failure(f"{step}: HTTP {status}, required 200: {body[:500]!r}")
    return body

def wait_ready():
    deadline = time.time() + 180
    last = None
    while time.time() < deadline:
        p = subprocess.run(LH + ["show", "no-such-lesson"], text=True, capture_output=True, timeout=60)
        last = (p.returncode, p.stdout.strip(), p.stderr.strip())
        if p.returncode == 1 and p.stdout.strip() == '{"ok":false,"code":"not_found"}':
            record("ready", "server ready", {"exit": p.returncode, "stdout": p.stdout.strip()})
            return
        time.sleep(2)
    raise Failure(f"server did not become ready; last={last!r}")

def raw_version(lesson):
    return json.loads((DATA / "chats" / f"{lesson}.json").read_text(encoding="utf-8")).get("version")

def main():
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    closed = summary["closed"]
    open_id = summary["open"]
    untouched = summary["untouched"]
    wait_ready()

    versions = {x: raw_version(x) for x in [closed, open_id, untouched]}
    if versions[closed] != 2 or versions[open_id] != 2 or versions[untouched] != 1:
        raise Failure(f"downgrade fixture\nversions {versions!r}\nrequired closed/open version 2 and untouched version 1")

    for label, lesson in [("closed", closed), ("open", open_id)]:
        body, p = lh(f"{label} version2 show on v050", ["show", lesson])
        required = '{"ok":false,"code":"not_found"}'
        if p.returncode != 1 or p.stdout.strip() != required:
            raise Failure(f"{label} version2 show on v050\nexit {p.returncode} stdout {p.stdout.strip()!r} stderr {p.stderr.strip()!r}\nrequired exit 1 stdout {required!r}")

    show, _ = lh("untouched show on v050", ["show", untouched], expect=0)
    if show.get("ok") is not True or show.get("id") != untouched or show.get("title") != "v050 untouched lesson":
        raise Failure(f"untouched show on v050\nactual {show!r}\nrequired the version-1 lesson the reviewed build never wrote")
    if len(show.get("messages", [])) != 2:
        raise Failure(f"untouched show on v050\nmessage count {len(show.get('messages', []))}\nrequired 2")
    fetch("untouched lesson page on v050", f"/chat/{untouched}")
    fetch("untouched card page on v050", f"/chat/{untouched}/card")

    find, _ = lh("graph find on v050", ["graph", "find", "binary search halving invariant"], expect=0)
    nodes_text = (DATA / "graph" / "nodes.jsonl").read_text(encoding="utf-8")
    node_id = json.loads(next(x for x in nodes_text.splitlines() if x.strip()))["id"]
    if node_id not in json.dumps(find):
        raise Failure(f"graph find on v050\nactual {find!r}\nrequired pre-existing graph node {node_id}")

    text = "After the rollback, the version-one lesson still accepts teacher text."
    payload = SEAT / "v050-downgrade-say.txt"
    payload.write_text(text, encoding="utf-8")
    say, _ = lh("untouched say on v050", ["say", untouched, "--after", show["cursor"], "--file", str(payload)], expect=0)
    if say.get("ok") is not True or not say.get("cursor"):
        raise Failure(f"untouched say on v050\nactual {say!r}\nrequired ok with a cursor")
    if raw_version(untouched) != 1:
        raise Failure(f"untouched say on v050\nstored version {raw_version(untouched)!r}\nrequired 1 because v0.5.0 writes its own schema version")
    again, _ = lh("untouched show after say on v050", ["show", untouched], expect=0)
    if text not in json.dumps(again, ensure_ascii=False):
        raise Failure(f"untouched show after say on v050\nactual {again!r}\nrequired the new teacher text")

    print(f"PASS v050 downgrade closed={closed} open={open_id} untouched={untouched} log={LOG}")

try:
    main()
except Failure as e:
    print("DOWNGRADE PROBE FAILURE")
    print(str(e))
    print(f"log={LOG}")
    sys.exit(1)
