#!/usr/bin/env python3
"""Verify settings written by the reviewed build through a v0.5.0 rollback."""
import json
import os
from pathlib import Path
import shutil
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[4]
SEAT = ROOT / ".seat-tmp"
URL = os.environ["LH_URL"].rstrip("/")
DATA = Path(os.environ["LH_DATA_DIR"]).resolve()
AUTH = Path(os.environ["LH_AUTH_FILE"]).resolve()
PHASE = os.environ["SETTINGS_PHASE"]
COPY_DATA = SEAT / "settings-downgrade-data"
LOG = SEAT / f"settings-continuity-{PHASE}.jsonl"
LOG.write_text("", encoding="utf-8")

print(f"LH_DATA_DIR={DATA}")
print(f"LH_AUTH_FILE={AUTH}")
print(f"LH_URL={URL}")

class Failure(Exception):
    pass

def record(kind, step, value):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "step": step, "value": value}, ensure_ascii=False) + "\n")

def request(step, method, path, body=None, expect=200):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(URL + path, data=data, method=method, headers={"Content-Type": "application/json", "User-Agent": "adversary-d-settings-probe"})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            raw = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        status = e.code
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = {"unparsed_body": raw[:1000]}
    record("http", step, {"method": method, "url": URL + path, "request": body, "status": status, "body": parsed})
    if status != expect:
        raise Failure(f"{step}\n{method} {URL + path}\nstatus {status}, required {expect}\nbody {raw[:800]!r}")
    return parsed

def settings_file():
    return DATA / "settings.json"

def read_raw():
    return json.loads(settings_file().read_text(encoding="utf-8"))

def head():
    appearance = {"theme": "default", "colors": {"surface": "#112233", "accent": "#334455"}, "compactSessionList": True, "transcriptMaxWidth": 46, "expandByDefault": {"userThinking": False}}
    dictation = {"engine": "groq", "language": "en", "groqModel": "whisper-large-v3-turbo"}
    agent = {"workerRequestConcurrency": 3, "models": {"sideQuestion": {"thinkingLevel": "high"}}, "search": {"engine": "deepseek-search"}}
    request("write appearance settings", "PUT", "/api/settings/appearance", appearance)
    request("write dictation settings", "PUT", "/api/settings/dictation", dictation)
    request("write agent settings", "PUT", "/api/settings/agent", agent)
    raw = read_raw()
    record("file", "reviewed settings raw", raw)
    checks = [
        raw.get("appearance", {}).get("theme") == "default",
        raw.get("appearance", {}).get("colors", {}).get("surface") == "#112233",
        raw.get("appearance", {}).get("compactSessionList") is True,
        raw.get("appearance", {}).get("transcriptMaxWidth") == 46,
        raw.get("appearance", {}).get("expandByDefault", {}).get("userThinking") is False,
        raw.get("dictation", {}).get("engine") == "groq",
        raw.get("dictation", {}).get("groqModel") == "whisper-large-v3-turbo",
        raw.get("agent", {}).get("workerRequestConcurrency") == 3,
        raw.get("agent", {}).get("models", {}).get("sideQuestion", {}).get("thinkingLevel") == "high",
        raw.get("agent", {}).get("search", {}).get("engine") == "deepseek-search",
    ]
    if not all(checks):
        raise Failure(f"reviewed settings raw\nactual {raw!r}\nrequired the new appearance, dictation and agent keys written by the reviewed build")
    COPY_DATA.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(settings_file(), COPY_DATA / "settings.json")
    print(f"PASS settings head fixture settings={settings_file()} copy={COPY_DATA / 'settings.json'} log={LOG}")

def v050():
    got = request("v050 settings read", "GET", "/api/settings")
    if "settings" not in got:
        raise Failure(f"v050 settings read\nactual {got!r}\nrequired a settings field, proving v0.5.0 can read the file")
    before = read_raw()
    record("file", "v050 settings before save", before)
    graph = {"enabled": True, "rendering": False, "extractionChunkTokens": 500}
    request("v050 graph settings save", "PUT", "/api/settings/graph", graph)
    after = read_raw()
    record("file", "v050 settings after save", after)
    if after.get("graph") != graph:
        raise Failure(f"v050 graph settings save\nactual graph {after.get('graph')!r}\nrequired {graph!r}")
    appearance = after.get("appearance") or {}
    dictation = after.get("dictation") or {}
    agent = after.get("agent") or {}
    forbidden = [
        ("appearance.theme", "theme" in appearance),
        ("appearance.colors", "colors" in appearance),
        ("appearance.compactSessionList", "compactSessionList" in appearance),
        ("appearance.transcriptMaxWidth", "transcriptMaxWidth" in appearance),
        ("appearance.expandByDefault", "expandByDefault" in appearance),
        ("dictation.engine", "engine" in dictation),
        ("dictation.groqModel", "groqModel" in dictation),
        ("agent.workerRequestConcurrency", "workerRequestConcurrency" in agent),
        ("agent.models.sideQuestion", "sideQuestion" in (agent.get("models") or {})),
        ("agent.search.engine deepseek-search", (agent.get("search") or {}).get("engine") == "deepseek-search"),
    ]
    present = [name for name, bad in forbidden if bad]
    if present:
        raise Failure(f"v050 settings after save\nkeys still present: {present!r}\nraw {after!r}\nrequired v0.5.0 to drop the reviewed build's new keys on its next save")
    if dictation.get("language") != "en":
        raise Failure(f"v050 settings after save\ndictation {dictation!r}\nrequired the old language key to survive")
    print(f"PASS settings v050 rollback settings={settings_file()} log={LOG}")

try:
    if PHASE == "head":
        head()
    elif PHASE == "v050":
        v050()
    else:
        raise Failure(f"unknown SETTINGS_PHASE {PHASE!r}")
except Failure as e:
    print("SETTINGS CONTINUITY FAILURE")
    print(str(e))
    print(f"log={LOG}")
    sys.exit(1)
