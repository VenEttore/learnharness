#!/usr/bin/env python3
"""Supplemental live probe for cursor, answer-form and refusal behavior."""
import json
import os
import shlex
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SEAT = ROOT / ".seat-tmp"
DATA = SEAT / "main-data"
AUTH = SEAT / "main-auth.json"
PORT = int((SEAT / "main-port").read_text().strip())
BASE = f"http://127.0.0.1:{PORT}"
INPUTS = SEAT / "probe-edge-inputs"
LOG = SEAT / "probe-edge-behaviors.jsonl"
INPUTS.mkdir(parents=True, exist_ok=True)
LOG.write_text("", encoding="utf-8")

ENV = os.environ.copy()
ENV.update({"LH_URL": BASE, "LH_DATA_DIR": str(DATA), "LH_AUTH_FILE": str(AUTH), "TEMP": str(SEAT), "TMP": str(SEAT), "TMPDIR": str(SEAT)})
print(f"LH_DATA_DIR={DATA}")
print(f"LH_AUTH_FILE={AUTH}")
print(f"LH_URL={BASE}")

class Failure(Exception):
    pass

def record(kind, step, value):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "step": step, "value": value}, ensure_ascii=False) + "\n")

def desc(cmd):
    return shlex.join(str(x) for x in cmd)

def lh(step, args, payload=None, expect=0):
    cmd = ["node", str(ROOT / "scripts" / "lh.mjs"), *map(str, args)]
    if payload is not None:
        path = INPUTS / (step.lower().replace(" ", "-") + ".in")
        path.write_text(payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        cmd += ["--file", str(path)]
    p = subprocess.run(cmd, text=True, capture_output=True, env=ENV, cwd=ROOT, timeout=180)
    try:
        body = json.loads(p.stdout)
    except Exception:
        body = {"unparsed_stdout": p.stdout}
    record("command", step, {"command": desc(cmd), "exit": p.returncode, "stdout": p.stdout, "stderr": p.stderr, "json": body})
    if p.returncode != expect:
        raise Failure(f"{step}\nexact command: {desc(cmd)}\nexit {p.returncode}, required {expect}\nstdout {p.stdout!r}\nstderr {p.stderr!r}")
    return body, p

def show(step, lesson):
    body, _ = lh(step, ["show", lesson])
    if body.get("ok") is not True:
        raise Failure(f"{step}\nrequired show ok:true, got {body!r}")
    return body

def turn(step, kind, lesson, after, payload, expect=0):
    return lh(step, [kind, lesson, "--after", after], payload, expect=expect)[0]

def fetch(step, path, expect=200):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "adversary-d-edge-probe"})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            text = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        status = e.code
    record("page", step, {"url": BASE + path, "status": status, "bodyPrefix": text[:1200]})
    if status != expect:
        raise Failure(f"{step}\nfetch {BASE + path}\nstatus {status}, required {expect}\nbody {text[:500]!r}")
    return text

def post_text(step, lesson, text):
    body = {"chatId": lesson, "input": {"type": "text", "text": text}}
    req = urllib.request.Request(BASE + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "adversary-d-edge-probe"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            raw = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        status = e.code
    record("http", step, {"url": BASE + "/api/chat", "status": status, "request": body, "bodyPrefix": raw[:1200]})
    if status != 200 or "turn-settled" not in raw:
        raise Failure(f"{step}\nPOST /api/chat\nstatus {status}, body {raw[:500]!r}\nrequired 200 with a turn-settled event")
    return raw

def submit(step, lesson, after, payload, expect=0):
    return lh(step, ["submit", lesson, "--after", after], payload, expect=expect)[0]

def open_q(step, lesson):
    s = show(step, lesson)
    q = s.get("openQuestion")
    if not q:
        raise Failure(f"{step}\nrequired an open question, got {s!r}")
    return s, q

def main():
    no_key, _ = lh("create without key", ["lesson", "new", "--title", "edge"], expect=1)
    if no_key.get("code") != "key_required":
        raise Failure(f"create without key\nactual {no_key!r}\nrequired code key_required")

    key = f"adversary-d-edge-{os.getpid()}"
    created, _ = lh("create edge lesson", ["lesson", "new", "--title", "Edge behaviors", "--key", key, "--prompt", "I want the edge rules checked."])
    if created.get("ok") is not True or not created.get("id"):
        raise Failure(f"create edge lesson\nrequired ok and id, got {created!r}")
    lesson = created["id"]
    cursor = created["cursor"]

    first_text = "I will answer the learner's first request first."
    stale_first = turn("first say from lesson id", "say", lesson, lesson, first_text, expect=1)
    if stale_first.get("code") != "unread_input" or "I want the edge rules checked." not in json.dumps(stale_first.get("items", [])):
        raise Failure(f"first say from lesson id\nactual {stale_first!r}\nrequired unread_input carrying the prompt")
    first = turn("first say", "say", lesson, cursor, first_text)
    if first.get("ok") is not True:
        raise Failure(f"first say\nrequired ok, got {first!r}")
    repeat_start = turn("first say repeat from lesson id", "say", lesson, lesson, first_text)
    if repeat_start.get("repeat") is not True:
        raise Failure(f"first say repeat from lesson id\nactual {repeat_start!r}\nrequired repeat:true")
    cursor = first["cursor"]

    waited, wait_proc = lh("answer wait timeout", ["answer", lesson, "--wait", "--timeout", "1"], expect=2)
    if waited != {"ok": False, "error": "timeout"} or wait_proc.stdout.count("\n") != 1:
        raise Failure(f"answer wait timeout\nexit stdout {wait_proc.stdout!r}\nrequired exactly one JSON line {{\"ok\":false,\"error\":\"timeout\"}}")

    learner_text = "A learner typed this while the teacher was away."
    before_unread_cursor = cursor
    post_text("learner text input", lesson, learner_text)
    unread = turn("stale say after learner input", "say", lesson, before_unread_cursor, "This stale turn must not save.", expect=1)
    if unread.get("code") != "unread_input" or learner_text not in json.dumps(unread.get("items", []), ensure_ascii=False):
        raise Failure(f"stale say after learner input\nactual {unread!r}\nrequired unread_input carrying the learner text")
    cursor = unread["cursor"]
    reply = turn("reply after learner input", "say", lesson, cursor, "I read the learner's note and continue.")
    cursor = reply["cursor"]

    typed_ask = {"question": "In your own words, what must the low boundary never pass?"}
    posted = turn("typed ask post", "ask", lesson, cursor, typed_ask)
    cursor = posted["cursor"]
    ask_shown, q = open_q("typed ask shown", lesson)
    if q.get("options") != []:
        raise Failure(f"typed ask shown\noptions {q.get('options')!r}\nrequired [] for a typed ask")
    fetch("typed ask lesson page", f"/chat/{lesson}")
    fetch("typed ask card page", f"/chat/{lesson}/card")

    invalid_pick = submit("typed ask pick refusal", lesson, cursor, {"picks": [1]}, expect=1)
    if invalid_pick.get("code") != "invalid" or not invalid_pick.get("problems"):
        raise Failure(f"typed ask pick refusal\nactual {invalid_pick!r}\nrequired invalid with problems")
    still_open = show("typed ask still open", lesson)
    if not still_open.get("openQuestion"):
        raise Failure("typed ask pick refusal\nthe invalid answer closed the question\nrequired: still open")
    blocked = turn("say while question open", "say", lesson, cursor, "This must be refused.", expect=1)
    if blocked.get("code") != "open_question":
        raise Failure(f"say while question open\nactual {blocked!r}\nrequired open_question")

    typed_answer = "Low must stay at the first position that can still hold the target."
    answered = submit("typed ask submit", lesson, cursor, {"text": typed_answer})
    item = next((x for x in answered.get("items", []) if x.get("type") == "answer"), None)
    if not item or item.get("kind") != "ask" or item.get("text") != typed_answer:
        raise Failure(f"typed ask submit\nactual {answered!r}\nrequired one ask answer item carrying the typed text")
    answer_cursor = answered["cursor"]
    repeat_old = submit("typed ask exact retry old after", lesson, cursor, {"text": typed_answer})
    repeat_new = submit("typed ask exact retry new cursor", lesson, answer_cursor, {"text": typed_answer})
    if repeat_old.get("repeat") is not True or repeat_new.get("repeat") is not True:
        raise Failure(f"typed ask retries\nold {repeat_old!r}\nnew {repeat_new!r}\nrequired repeat:true for both")
    changed = submit("typed ask changed retry", lesson, cursor, {"text": typed_answer + " Changed."}, expect=1)
    if changed.get("code") != "answered":
        raise Failure(f"typed ask changed retry\nactual {changed!r}\nrequired answered")
    cursor = answer_cursor

    probe_payload = {
        "question": "After one comparison in 16 sorted items, at most how many positions can remain?",
        "options": [{"label": "EDGEALPHA At most 8", "value": "eight"}, {"label": "EDGEBRAVO At most 15", "value": "fifteen"}],
        "explanation": "One half is discarded.",
        "correctAnswer": "eight",
    }
    qpost = turn("skip probe post", "probe", lesson, cursor, probe_payload)
    probe_after = cursor
    cursor = qpost["cursor"]
    bad_conf = submit("probe bad confidence", lesson, cursor, {"picks": [1], "confidence": 31}, expect=1)
    if bad_conf.get("code") != "invalid" or not any("confidence" in x for x in bad_conf.get("problems", [])):
        raise Failure(f"probe bad confidence\nactual {bad_conf!r}\nrequired invalid with a confidence problem")
    skipped = submit("probe skip", lesson, cursor, {"skip": True})
    if not any(x.get("type") == "skip" for x in skipped.get("items", [])):
        raise Failure(f"probe skip\nactual {skipped!r}\nrequired a skip item")
    skip_cursor = skipped["cursor"]
    old_repeat = turn("probe resend old after", "probe", lesson, probe_after, probe_payload)
    if old_repeat.get("repeat") is not True:
        raise Failure(f"probe resend old after\nactual {old_repeat!r}\nrequired repeat:true")
    reasked = turn("probe reask after skip", "probe", lesson, skip_cursor, probe_payload)
    if reasked.get("ok") is not True or reasked.get("repeat") is True or not reasked.get("cursor") or reasked.get("cursor") == skip_cursor:
        raise Failure(f"probe reask after skip\nactual {reasked!r}\nrequired a new accepted question")
    cursor = reasked["cursor"]
    dk = submit("probe dontknow after reask", lesson, cursor, {"dontKnow": True})
    if not any(x.get("type") == "answer" and x.get("dontKnow") is True for x in dk.get("items", [])):
        raise Failure(f"probe dontknow after reask\nactual {dk!r}\nrequired a dontKnow answer item")
    cursor = dk["cursor"]

    assessment = {"assessment": {"strands": [{"strand": "Halving", "assessment": "Floor: knows one comparison halves the range."}], "summary": "Edge probe complete."}}
    bad_done = dict(assessment)
    bad_done["text"] = "probe-done must refuse this lead-in"
    refused_done = turn("probe-done text refusal", "probe-done", lesson, cursor, bad_done, expect=1)
    if refused_done.get("code") != "invalid":
        raise Failure(f"probe-done text refusal\nactual {refused_done!r}\nrequired invalid")
    done = turn("probe-done valid", "probe-done", lesson, cursor, assessment)
    cursor = done["cursor"]
    if show("phase after probe-done", lesson).get("phase") != "plan":
        raise Failure("phase after probe-done\nrequired plan")

    cyclic = "graph TD\n  aa[A] --> bb[B]\n  bb --> aa\n"
    bad_plan = turn("cyclic plan refusal", "plan", lesson, cursor, cyclic, expect=1)
    if bad_plan.get("code") != "invalid":
        raise Failure(f"cyclic plan refusal\nactual {bad_plan!r}\nrequired invalid")
    plan_text = "graph TD\n  halving[Halving] --> boundary[Boundary]\n"
    planned = turn("valid plan", "plan", lesson, cursor, plan_text)
    cursor = planned["cursor"]
    replaced = turn("replace edge plan", "plan", lesson, cursor, "graph TD\n  halving[Halving] --> count[Counting]\n")
    cursor = replaced["cursor"]
    plan_now = show("edge plan shown", lesson).get("plan")
    if plan_now.get("version") != 1 or [n.get("id") for n in plan_now.get("nodes", [])] != ["halving", "count"]:
        raise Failure(f"edge plan shown\nplan {plan_now!r}\nrequired replacement nodes with version still 1")
    bad_quiz = {"type": "check", "nodeId": "missing", "question": "Bad node?", "options": [{"label": "Yes", "value": "yes"}, {"label": "No", "value": "no"}], "explanation": "x", "correctAnswer": "yes"}
    node_refusal = turn("quiz missing node refusal", "quiz", lesson, cursor, bad_quiz, expect=1)
    if node_refusal.get("code") != "invalid" or "halving" not in json.dumps(node_refusal.get("problems", [])):
        raise Failure(f"quiz missing node refusal\nactual {node_refusal!r}\nrequired invalid naming a current plan node")

    closing = turn("edge closing say", "say", lesson, cursor, "The edge rules are closed: input order, retries, skips and plan-node checks all hold.")
    closing_id = closing["cursor"]
    view = lh("edge extract view", ["extract-view", lesson])[0]
    batches = view.get("batches") or []
    if not batches or closing_id not in batches[0].get("messageIds", []):
        raise Failure(f"edge extract view\nbatches {batches!r}\nrequired first batch containing closing id {closing_id}")
    findings = {
        "messageIds": batches[0]["messageIds"],
        "findings": {"propositions": [{"id": "p1", "name": "Cursor safety", "statement": "A bot-run lesson refuses stale writes when unread learner input exists.", "aliases": [], "messageId": closing_id}], "chains": [{"premises": ["p1"], "conclusion": "p1"}]},
        "verdicts": {"links": []},
    }
    chained = lh("findings chain refusal", ["findings", lesson], findings, expect=1)[0]
    if chained.get("code") != "chains_not_accepted":
        raise Failure(f"findings chain refusal\nactual {chained!r}\nrequired chains_not_accepted")
    empty_find = INPUTS / "empty-find.json"
    empty_find.write_text("{}", encoding="utf-8")
    bad_find = lh("bad graph find", ["graph", "find", "--file", str(empty_find)], expect=1)[0]
    if bad_find.get("code") != "bad_find" or not bad_find.get("problems"):
        raise Failure(f"bad graph find\nactual {bad_find!r}\nrequired bad_find with problems")

    valid_findings = {
        "messageIds": batches[0]["messageIds"],
        "findings": {"propositions": [{"id": "p1", "name": "Cursor safety", "statement": "A bot-run lesson refuses stale writes when unread learner input exists.", "aliases": [], "messageId": closing_id}], "chains": []},
        "verdicts": {"links": []},
    }
    merged = lh("edge findings submit", ["findings", lesson], valid_findings)[0]
    if not (merged.get("ok") is True and merged.get("merged") is True and merged.get("nodes") == 1 and merged.get("chains") == 0):
        raise Failure(f"edge findings submit\nactual {merged!r}\nrequired merged:true nodes:1 chains:0")
    resent = lh("edge findings exact resend", ["findings", lesson], valid_findings)[0]
    if resent.get("alreadyRead") is not True or resent.get("merged") is not False:
        raise Failure(f"edge findings exact resend\nactual {resent!r}\nrequired alreadyRead:true merged:false")
    empty_view = lh("edge extract view empty", ["extract-view", lesson])[0]
    if empty_view.get("batches") != []:
        raise Failure(f"edge extract view empty\nactual batches {empty_view.get('batches')!r}\nrequired []")
    fetch("edge final lesson page", f"/chat/{lesson}")
    fetch("edge final card page", f"/chat/{lesson}/card")
    print(f"PASS edge behaviors lesson={lesson} log={LOG}")

try:
    main()
except Failure as e:
    print("EDGE PROBE FAILURE")
    print(str(e))
    print(f"log={LOG}")
    sys.exit(1)
