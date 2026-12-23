#!/usr/bin/env python3
"""Seed two bot-run lessons, graph data, and settings through one old server."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(os.environ["SEED_REPO"]).resolve()
WORKTREE = Path(os.environ.get("SEED_WORKTREE", Path(__file__).resolve().parents[4])).resolve()
SEAT = WORKTREE / ".seat-tmp"
URL = os.environ["LH_URL"].rstrip("/")
DATA = Path(os.environ["LH_DATA_DIR"]).resolve()
AUTH = Path(os.environ["LH_AUTH_FILE"]).resolve()
PREFIX = os.environ.get("SEED_PREFIX", "seed")
LOG = SEAT / f"{PREFIX}-seed.jsonl"
SUMMARY = SEAT / f"{PREFIX}-seed-summary.json"
INPUTS = SEAT / f"{PREFIX}-inputs"
INPUTS.mkdir(parents=True, exist_ok=True)
LOG.parent.mkdir(parents=True, exist_ok=True)
LOG.write_text("", encoding="utf-8")

print(f"LH_DATA_DIR={DATA}")
print(f"LH_AUTH_FILE={AUTH}")
print(f"LH_URL={URL}")

class Failure(Exception):
    pass

def record(kind, step, value):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "step": step, "value": value}, ensure_ascii=False) + "\n")

def payload_file(name, payload):
    path = INPUTS / name
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path

def lh(step, args, payload=None, expect=0):
    cmd = ["node", str(ROOT / "scripts" / "lh.mjs"), *args]
    if payload is not None:
        name = step.lower().replace(" ", "-").replace("/", "-") + ".in"
        cmd += ["--file", str(payload_file(name, payload))]
    p = subprocess.run(cmd, text=True, capture_output=True, timeout=300)
    out = p.stdout.strip()
    err = p.stderr.strip()
    try:
        body = json.loads(out) if out else None
    except Exception:
        body = {"unparsed_stdout": out}
    value = {"command": " ".join(cmd), "exit": p.returncode, "stdout": out, "stderr": err, "json": body}
    record("command", step, value)
    if p.returncode != expect:
        raise Failure(f"{step}: exit {p.returncode}, required {expect}: {out} {err}")
    return body

def http_json(step, method, path, body=None, expect=200):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(URL + path, data=data, method=method, headers={"content-type": "application/json"} if body is not None else {})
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
        parsed = {"unparsed_body": raw[:500]}
    record("http", step, {"method": method, "url": URL + path, "status": status, "body": parsed})
    if status != expect:
        raise Failure(f"{step}: HTTP {status}, required {expect}: {raw[:500]}")
    return parsed

def http_status(step, path):
    req = urllib.request.Request(URL + path)
    try:
        with urllib.request.urlopen(req, timeout=600) as res:
            body = res.read(200000).decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        body = e.read(200000).decode("utf-8", "replace")
        status = e.code
    record("page", step, {"url": URL + path, "status": status, "bodyPrefix": body[:2000]})
    if status != 200:
        raise Failure(f"{step}: HTTP {status}, required 200")

def wait_ready():
    deadline = time.time() + 600
    last = None
    while time.time() < deadline:
        p = subprocess.run(["node", str(ROOT / "scripts" / "lh.mjs"), "show", "no-such-lesson"], text=True, capture_output=True, timeout=180)
        last = (p.returncode, p.stdout.strip())
        if p.returncode == 1 and p.stdout.strip() == '{"ok":false,"code":"not_found"}':
            record("ready", "server ready", {"exit": p.returncode, "stdout": p.stdout.strip()})
            return
        time.sleep(2)
    raise Failure(f"server did not become ready; last={last!r}")

def show(step, lesson):
    body = lh(step, ["show", lesson])
    if body.get("ok") is not True:
        raise Failure(f"{step}: show not ok: {body!r}")
    return body

def turn(step, kind, lesson, after, payload):
    body = lh(step, [kind, lesson, "--after", after], payload)
    if body.get("ok") is not True or not body.get("cursor"):
        raise Failure(f"{step}: turn refused or cursor absent: {body!r}")
    return body["cursor"]

def say(step, lesson, after, text):
    return turn(step, "say", lesson, after, text)

def display_pick(show_body, value):
    matches = [o for o in (show_body.get("openQuestion") or {}).get("options", []) if o.get("value") == value]
    if len(matches) != 1:
        raise Failure(f"display pick {value}: matches {matches!r} in {(show_body.get('openQuestion') or {}).get('options')!r}")
    return matches[0]["number"]

def submit(step, lesson, after, payload):
    body = lh(step, ["submit", lesson, "--after", after], payload)
    if body.get("ok") is not True:
        raise Failure(f"{step}: submit refused: {body!r}")
    return body

def post_and_answer_probe(lesson, cursor):
    probe = {
        "question": "A sorted array has 32 items. After one binary-search comparison, at most how many items can remain?",
        "options": [
            {"label": "At most 16 items remain", "value": "sixteen"},
            {"label": "At most 31 items remain", "value": "thirty-one"},
            {"label": "32個残る (32 items remain)", "value": "thirty-two"},
            {"label": "At most 8 items remain", "value": "eight"},
        ],
        "explanation": "One comparison discards the middle item and the half that cannot contain the target, so at most half remains.",
        "correctAnswer": "sixteen",
    }
    qcursor = turn("closed probe post", "probe", lesson, cursor, probe)
    shown = show("closed probe shown", lesson)
    pick = display_pick(shown, "sixteen")
    answer = submit("closed probe submit", lesson, qcursor, {"picks": [pick], "confidence": 90, "thinking": "Each comparison halves the remaining range."})
    return say("closed probe reply", lesson, answer["cursor"], "Right. One comparison can remove half of the remaining range.")

def main():
    wait_ready()

    settings = http_json("write graph settings", "PUT", "/api/settings/graph", {"enabled": True, "rendering": False, "extractionChunkTokens": 500})
    if settings.get("settings", {}).get("graph") != {"enabled": True, "rendering": False, "extractionChunkTokens": 500}:
        raise Failure(f"settings write did not round-trip: {settings!r}")

    # A lesson taken through probe, plan, teach, and graph close.
    created = lh("closed lesson create", ["lesson", "new", "--title", f"{PREFIX} closed lesson", "--key", f"{PREFIX}-closed", "--prompt", "I want the halving invariant for binary search."])
    closed = created.get("id")
    if not closed:
        raise Failure(f"closed create missing id: {created!r}")
    cursor = created["cursor"]
    cursor = post_and_answer_probe(closed, cursor)
    done = {"assessment": {"strands": [{"strand": "Halving", "assessment": "Solid: can apply one halving step."}], "summary": "Goal: the halving invariant. Build repeated halving from one comparison."}}
    cursor = turn("closed probe done", "probe-done", closed, cursor, done)
    cursor = say("closed plan prose", closed, cursor, "We start with one comparison, then count repeated halvings.")
    mermaid = "graph TD\n  halving[One comparison halves the range] --> count[Counting halvings]\n  count --> logn[Why that count is log2 n]\n"
    cursor = turn("closed plan post", "plan", closed, cursor, mermaid)
    confirm = {"question": "Does this short plan work?", "options": [{"label": "Yes", "value": "yes"}, {"label": "Change it", "value": "change"}]}
    cursor = turn("closed plan confirm post", "ask", closed, cursor, confirm)
    shown = show("closed plan confirm shown", closed)
    yes = display_pick(shown, "yes")
    confirm_answer = submit("closed plan confirm submit", closed, cursor, {"picks": [yes]})
    cursor = say("closed teach start", closed, confirm_answer["cursor"], "Good. Now count what repeated halving leaves.")
    quiz = {
        "type": "check",
        "nodeId": "count",
        "question": "Starting with 32 items, at most how many items can remain after 5 perfect halvings?",
        "options": [
            {"label": "1 item", "value": "one"},
            {"label": "5 items", "value": "five"},
            {"label": "16 items", "value": "sixteen"},
        ],
        "explanation": "32/2^5 = 1.",
        "correctAnswer": "one",
    }
    qcursor = turn("closed teach quiz post", "quiz", closed, cursor, quiz)
    shown = show("closed teach quiz shown", closed)
    pick = display_pick(shown, "one")
    answer = submit("closed teach quiz submit", closed, qcursor, {"picks": [pick], "confidence": 100})
    items = answer.get("items", [])
    if not any(item.get("type") == "answer" and item.get("correct") is True for item in items):
        raise Failure(f"closed teach quiz did not read back correct: {answer!r}")
    closing_text = "You can now state the invariant: each comparison halves the remaining sorted range, so five halvings reduce 32 items to one."
    cursor = say("closed closing say", closed, answer["cursor"], closing_text)

    view = lh("closed extract view", ["extract-view", closed])
    batches = view.get("batches")
    if not batches:
        raise Failure(f"closed extract-view had no batches: {view!r}")
    batch = batches[0]
    if cursor not in batch.get("messageIds", []):
        raise Failure(f"closing id {cursor} absent from batch {batch!r}")
    findings = {
        "messageIds": batch["messageIds"],
        "findings": {"propositions": [{"id": "p1", "name": "Binary search halving invariant", "statement": "Each binary-search comparison halves the remaining sorted range, so repeated halving bounds the number of comparisons.", "aliases": ["halving invariant"], "messageId": cursor}], "chains": []},
        "verdicts": {"links": []},
    }
    merged = lh("closed findings", ["findings", closed], findings)
    if not (merged.get("ok") is True and merged.get("merged") is True and merged.get("nodes") == 1):
        raise Failure(f"closed findings did not merge one node: {merged!r}")
    empty = lh("closed extract view empty", ["extract-view", closed])
    if empty.get("batches") != []:
        raise Failure(f"closed extract-view after findings was not empty: {empty!r}")

    # A second lesson ends with its probe question still open; the upgraded
    # server must answer exactly this stored question.
    open_created = lh("open lesson create", ["lesson", "new", "--title", f"{PREFIX} open lesson", "--key", f"{PREFIX}-open", "--prompt", "I need the boundary rule."])
    open_id = open_created.get("id")
    if not open_id:
        raise Failure(f"open create missing id: {open_created!r}")
    open_probe = {
        "question": "When the target is below the middle item, which boundary move preserves every possible position?",
        "options": [
            {"label": "Move the right boundary just before the middle", "value": "right-before"},
            {"label": "Move the left boundary just after the middle", "value": "left-after"},
            {"label": "範囲全体を保持する (keep the whole range)", "value": "keep-all"},
            {"label": "Move both boundaries to the middle", "value": "both-middle"},
        ],
        "explanation": "The middle and every item above it are too large, so only positions before the middle can remain.",
        "correctAnswer": "right-before",
    }
    open_cursor = turn("open probe post", "probe", open_id, open_created["cursor"], open_probe)
    open_shown = show("open question preupgrade show", open_id)
    if not (open_shown.get("openQuestion") or {}).get("options"):
        raise Failure(f"open question missing options: {open_shown!r}")

    for label, lesson in [("closed", closed), ("open", open_id)]:
        http_status(f"{label} lesson page", f"/chat/{lesson}")
        http_status(f"{label} card page", f"/chat/{lesson}/card")

    settings_file = DATA / "settings.json"
    graph_dir = DATA / "graph"
    files = {}
    for base in [settings_file, graph_dir]:
        if base.is_file():
            files[str(base.relative_to(DATA))] = base.read_text(encoding="utf-8", errors="replace")
        elif base.is_dir():
            for p in sorted(base.iterdir()):
                if p.is_file():
                    files[str(p.relative_to(DATA))] = p.read_text(encoding="utf-8", errors="replace")[:20000]
    summary = {
        "closed": closed,
        "open": open_id,
        "openCursor": open_cursor,
        "closingCursor": cursor,
        "openQuestionOptions": open_shown["openQuestion"]["options"],
        "openQuestionInput": open_shown["openQuestion"]["input"],
        "files": files,
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"PASS seed prefix={PREFIX} closed={closed} open={open_id} summary={SUMMARY} log={LOG}")

try:
    main()
except Failure as e:
    print("SEED FAILURE")
    print(str(e))
    print(f"log={LOG}")
    sys.exit(1)
