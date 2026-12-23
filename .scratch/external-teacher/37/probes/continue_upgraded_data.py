#!/usr/bin/env python3
"""Continue pre-upgrade lessons and graph data on the reviewed build."""
import json
import os
from html.parser import HTMLParser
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
PREFIX = os.environ["SEED_PREFIX"]
SUMMARY_PATH = Path(os.environ["SEED_SUMMARY"]).resolve()
PRESHOW_PATH = os.environ.get("PRESHOW_PATH")
LOG = SEAT / f"{PREFIX}-upgrade.jsonl"
INPUTS = SEAT / f"{PREFIX}-upgrade-inputs"
INPUTS.mkdir(parents=True, exist_ok=True)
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
        path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path

def lh(step, args, payload=None, expect=0):
    cmd = ["node", str(ROOT / "scripts" / "lh.mjs"), *args]
    if payload is not None:
        cmd += ["--file", str(payload_file(step.lower().replace(" ", "-") + ".in", payload))]
    p = subprocess.run(cmd, text=True, capture_output=True, timeout=300)
    out = p.stdout.strip()
    err = p.stderr.strip()
    try:
        body = json.loads(out) if out else None
    except Exception:
        body = {"unparsed_stdout": out}
    record("command", step, {"command": " ".join(cmd), "exit": p.returncode, "stdout": out, "stderr": err, "json": body})
    if p.returncode != expect:
        raise Failure(f"{step}: exit {p.returncode}, required {expect}: {out} {err}")
    return body

def http_json(step, path, expect=200):
    req = urllib.request.Request(URL + path)
    try:
        with urllib.request.urlopen(req, timeout=300) as res:
            raw = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        status = e.code
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = {"unparsed_body": raw[:1000]}
    record("http", step, {"url": URL + path, "status": status, "body": parsed})
    if status != expect:
        raise Failure(f"{step}: HTTP {status}, required {expect}: {raw[:500]}")
    return parsed

def fetch(step, path):
    req = urllib.request.Request(URL + path, headers={"User-Agent": "adversary-d-upgrade-probe"})
    try:
        with urllib.request.urlopen(req, timeout=300) as res:
            body = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        status = e.code
    record("page", step, {"url": URL + path, "status": status, "bodyPrefix": body[:1500]})
    if status != 200:
        raise Failure(f"{step}: HTTP {status}, required 200: {body[:500]!r}")
    return body

def wait_ready():
    deadline = time.time() + 300
    last = None
    while time.time() < deadline:
        try:
            p = subprocess.run(["node", str(ROOT / "scripts" / "lh.mjs"), "show", "no-such-lesson"], text=True, capture_output=True, timeout=120)
            last = (p.returncode, p.stdout.strip())
            if p.returncode == 1 and p.stdout.strip() == '{"ok":false,"code":"not_found"}':
                record("ready", "server ready", {"exit": p.returncode, "stdout": p.stdout.strip()})
                return
        except subprocess.TimeoutExpired as e:
            last = ("timeout", repr(e))
        time.sleep(2)
    raise Failure(f"server did not become ready; last={last!r}")

class CardOptions(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.options = []
        self.active = None
        self.depth = 0
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "li" and attrs.get("data-testid") == "card-option":
            self.active = {"number": int(attrs.get("data-number", "0")), "text": ""}
            self.depth = 1
            return
        if self.active is not None:
            self.depth += 1
    def handle_endtag(self, tag):
        if self.active is None:
            return
        self.depth -= 1
        if self.depth <= 0 and tag == "li":
            self.options.append(self.active)
            self.active = None
            self.depth = 0
    def handle_data(self, data):
        if self.active is not None:
            self.active["text"] += data

class Letters(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.letters = []
    def handle_starttag(self, tag, attrs):
        letter = dict(attrs).get("data-option-letter")
        if letter:
            self.letters.append(letter)

def show(step, lesson):
    body = lh(step, ["show", lesson])
    if body.get("ok") is not True:
        raise Failure(f"{step}: show not ok: {body!r}")
    return body

def submit(step, lesson, after, payload):
    body = lh(step, ["submit", lesson, "--after", after], payload)
    if body.get("ok") is not True:
        raise Failure(f"{step}: submit refused: {body!r}")
    return body

def tool_quiz_results(show_body):
    out = []
    for message in show_body.get("messages", []):
        if message.get("role") == "toolResult" and message.get("tool") in {"probe", "quiz"}:
            try:
                parsed = json.loads(message.get("text", ""))
            except Exception:
                parsed = {}
            out.append((message, parsed))
    return out

def main():
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    closed = summary["closed"]
    open_id = summary["open"]
    wait_ready()

    # Settings written by the old build must still be visible unchanged.
    settings_body = http_json("settings read", "/api/settings")
    graph_settings = (settings_body.get("settings") or {}).get("graph")
    required_graph = {"enabled": True, "rendering": False, "extractionChunkTokens": 500}
    if graph_settings != required_graph:
        raise Failure(f"settings read\nactual graph settings: {graph_settings!r}\nrequired: {required_graph!r}")

    # The graph ledgers and positions written before the upgrade must read back
    # with the same single external fact before this probe writes anything.
    nodes_path = DATA / "graph" / "nodes.jsonl"
    positions_path = DATA / "graph" / "positions.json"
    format_path = DATA / "graph" / "format.json"
    if not nodes_path.exists() or not positions_path.exists() or not format_path.exists():
        raise Failure(f"graph files\nrequired nodes.jsonl, positions.json and format.json in {DATA / 'graph'}")
    before_nodes_text = nodes_path.read_text(encoding="utf-8")
    if summary["files"].get("graph/nodes.jsonl") is not None and before_nodes_text != summary["files"]["graph/nodes.jsonl"]:
        raise Failure("graph nodes before continuation\nrequired: byte-identical to the pre-upgrade ledger")
    node_lines = [json.loads(x) for x in before_nodes_text.splitlines() if x.strip()]
    if len(node_lines) != 1 or node_lines[0].get("source") != "external":
        raise Failure(f"graph nodes before continuation\nlines: {node_lines!r}\nrequired: one source:external fact")
    node_id = node_lines[0]["id"]
    positions = json.loads(positions_path.read_text(encoding="utf-8"))
    if node_id not in positions.get("positions", {}):
        raise Failure(f"graph positions\nrequired a position for {node_id}, got {positions!r}")
    if json.loads(format_path.read_text(encoding="utf-8")).get("version") != 1:
        raise Failure("graph format\nrequired version 1")

    # The closed lesson keeps its plan, grading, coverage read markers, and graph fact.
    closed_show = show("closed show upgraded", closed)
    if closed_show.get("phase") != "teach" or closed_show.get("openQuestion") is not None:
        raise Failure(f"closed show upgraded\nphase {closed_show.get('phase')!r} open {closed_show.get('openQuestion')!r}\nrequired teach with no open question")
    required_plan = {"nodes": [{"id": "halving", "title": "One comparison halves the range"}, {"id": "count", "title": "Counting halvings"}, {"id": "logn", "title": "Why that count is log2 n"}], "edges": [{"from": "halving", "to": "count"}, {"from": "count", "to": "logn"}], "version": 1}
    if closed_show.get("plan") != required_plan:
        raise Failure(f"closed show upgraded\nplan {closed_show.get('plan')!r}\nrequired {required_plan!r}")
    if PRESHOW_PATH:
        pre = json.loads(Path(PRESHOW_PATH).read_text(encoding="utf-8"))
        pre_pairs = [(m.get("toolCallId"), json.loads(m.get("text", "{}"))) for m in pre.get("messages", []) if m.get("role") == "toolResult" and m.get("tool") in {"probe", "quiz"}]
        post_pairs = [(m.get("toolCallId"), json.loads(m.get("text", "{}"))) for m in closed_show.get("messages", []) if m.get("role") == "toolResult" and m.get("tool") in {"probe", "quiz"}]
        for call, pre_result in pre_pairs:
            matches = [result for post_call, result in post_pairs if post_call == call]
            if len(matches) != 1 or matches[0].get("correct") != pre_result.get("correct") or matches[0].get("answers") != pre_result.get("answers"):
                raise Failure(f"closed grading continuity\ncall {call}\npre {pre_result!r}\npost matches {matches!r}\nrequired same grading and picks")
    correct_results = [result for _, result in tool_quiz_results(closed_show) if result.get("correct") is True]
    if len(correct_results) < 2:
        raise Failure(f"closed grading continuity\nrequired at least the pre-upgrade probe and teaching quiz to remain correct, got {tool_quiz_results(closed_show)!r}")

    first_view = lh("closed extract-view before new text", ["extract-view", closed])
    if first_view.get("batches") != []:
        raise Failure(f"closed extract-view before new text\nbatches {first_view.get('batches')!r}\nrequired [] because the old close marked the old text read")
    old_ids = {m.get("id") for m in closed_show.get("messages", [])}
    new_text = "After the upgrade, the same invariant still bounds the search: halving a sorted range cannot discard the target."
    added = lh("closed post-upgrade say", ["say", closed, "--after", closed_show["cursor"]], new_text)
    if added.get("ok") is not True or not added.get("cursor"):
        raise Failure(f"closed post-upgrade say\nrequired ok cursor, got {added!r}")
    new_cursor = added["cursor"]
    second_view = lh("closed extract-view after new text", ["extract-view", closed])
    batches = second_view.get("batches")
    if not batches or len(batches) != 1:
        raise Failure(f"closed extract-view after new text\nbatches {batches!r}\nrequired exactly one unread batch")
    ids = batches[0].get("messageIds", [])
    if ids != [new_cursor]:
        raise Failure(f"closed extract-view after new text\nbatch ids {ids!r}\nnew cursor {new_cursor}\nold message count {len(old_ids)}\nrequired exactly the post-upgrade say, proving pre-upgrade coverage still counts")
    props = lh("closed graph propositions", ["graph", "propositions", closed])
    propositions = props.get("propositions", [])
    if len(propositions) != 1 or propositions[0].get("nodeId") != node_id or propositions[0].get("name") != "Binary search halving invariant":
        raise Failure(f"closed graph propositions\nactual {props!r}\nrequired the one pre-upgrade fact {node_id}")
    find = lh("graph find old fact", ["graph", "find", "binary search halving invariant"])
    if node_id not in json.dumps(find):
        raise Failure(f"graph find old fact\nactual {find!r}\nrequired a match/candidate containing {node_id}")

    # Link a new extraction fact to the pre-upgrade node. This exercises the old
    # fact through the reviewed build's merge path rather than only through reads.
    linked_findings = {
        "messageIds": ids,
        "findings": {"propositions": [{"id": "p2", "name": "Halving preserves the target", "statement": "Halving a sorted binary-search range cannot discard the target when the boundary move follows the comparison.", "aliases": [], "messageId": new_cursor}], "chains": []},
        "verdicts": {"links": [{"id": "p2", "linkTo": node_id}]},
    }
    merged = lh("linked findings upgraded", ["findings", closed], linked_findings)
    if not (merged.get("ok") is True and merged.get("merged") is True and merged.get("nodes") == 0 and merged.get("chains") == 0):
        raise Failure(f"linked findings upgraded\nactual {merged!r}\nrequired merged:true nodes:0 chains:0")
    after_nodes = [json.loads(x) for x in nodes_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    linked_statement = linked_findings["findings"]["propositions"][0]["statement"]
    if len(after_nodes) != 2 or after_nodes[0] != node_lines[0]:
        raise Failure(f"linked findings upgraded\nnodes after merge {after_nodes!r}\nrequired the original ledger line plus exactly one linked-wording line")
    linked_line = after_nodes[1]
    linked_provenance = linked_line.get("provenance") or []
    if (linked_line.get("id") != node_id or linked_line.get("name") != "Halving preserves the target"
            or linked_line.get("statement") != linked_statement or linked_line.get("source") != "external"
            or not any(p.get("messageId") == new_cursor and p.get("chatId") == closed for p in linked_provenance)):
        raise Failure(f"linked findings upgraded\nlinked ledger line {linked_line!r}\nrequired existing id {node_id}, source external, incoming wording and provenance {new_cursor}")
    props_after = lh("closed graph propositions after link", ["graph", "propositions", closed])
    folded = props_after.get("propositions", [])
    if (len(folded) != 1 or folded[0].get("nodeId") != node_id
            or folded[0].get("name") != "Binary search halving invariant"
            or folded[0].get("statement") != node_lines[0].get("statement")
            or linked_statement not in (folded[0].get("aliases") or [])):
        raise Failure(f"closed graph propositions after link\nactual {props_after!r}\nrequired one folded node keeping the pre-upgrade name/statement with the linked wording as an alias")
    empty_view = lh("closed extract-view after linked findings", ["extract-view", closed])
    if empty_view.get("batches") != []:
        raise Failure(f"closed extract-view after linked findings\nbatches {empty_view.get('batches')!r}\nrequired []")

    # The question left open before the upgrade keeps the same displayed order.
    open_show = show("open show upgraded", open_id)
    open_q = open_show.get("openQuestion")
    if not open_q:
        raise Failure(f"open show upgraded\nrequired an open question, got {open_show!r}")
    pre_options = summary["openQuestionOptions"]
    post_options = open_q.get("options")
    if post_options != pre_options:
        raise Failure(f"open show upgraded\npre-upgrade options {pre_options!r}\npost-upgrade options {post_options!r}\nrequired byte-for-byte equivalent numbering, labels and values")

    lesson_html = fetch("open lesson page upgraded", f"/chat/{open_id}")
    card_html = fetch("open card page upgraded", f"/chat/{open_id}/card")
    parser = CardOptions()
    parser.feed(card_html)
    card_numbers = [o["number"] for o in parser.options]
    show_numbers = [o["number"] for o in post_options]
    if card_numbers != show_numbers:
        raise Failure(f"open card numbering\ncard {card_numbers!r}\nlh show {show_numbers!r}\nrequired identical")
    letters_parser = Letters()
    letters_parser.feed(lesson_html)
    letters = letters_parser.letters[:len(post_options)]
    required_letters = [chr(ord("A") + i) for i in range(len(post_options))]
    if letters != required_letters:
        raise Failure(f"open lesson letters\nletters in lesson page {letters_parser.letters!r}\nrequired first {len(post_options)} letters {required_letters!r} in display order")

    correct_value = "right-before"
    correct = [o for o in post_options if o.get("value") == correct_value]
    if len(correct) != 1:
        raise Failure(f"open correct option\nrequired one right-before option, got {post_options!r}")
    correct = correct[0]
    submitted = submit("open question submit upgraded", open_id, summary["openCursor"], {"picks": [correct["number"]], "confidence": 70, "thinking": "The middle is already too large."})
    answer_items = [x for x in submitted.get("items", []) if x.get("type") == "answer"]
    if len(answer_items) != 1 or answer_items[0].get("correct") is not True:
        raise Failure(f"open question submit upgraded\nactual {submitted!r}\nrequired one correct answer item")
    if answer_items[0].get("answers") != [{"index": correct["number"], "label": correct["label"]}]:
        raise Failure(f"open question submit upgraded\nanswers {answer_items[0].get('answers')!r}\nrequired index {correct['number']} label {correct['label']!r}")

    raw = json.loads((DATA / "chats" / f"{open_id}.json").read_text(encoding="utf-8"))
    if raw.get("version") != 2:
        raise Failure(f"open stored record\nversion {raw.get('version')!r}\nrequired 2 after the first post-upgrade save")
    result = next((m for m in raw.get("messages", []) if m.get("role") == "toolResult" and m.get("toolCallId") == open_q.get("toolCallId")), None)
    if result is None:
        raise Failure(f"open stored record\nrequired a tool result for {open_q.get('toolCallId')}")
    details = result.get("details") or {}
    authored = summary["openQuestionInput"]["options"]
    authored_pos = next(i for i, o in enumerate(authored, 1) if o.get("value") == correct_value)
    required_letter = chr(ord("A") + correct["number"] - 1)
    if (details.get("optionOrder") or {}).get(required_letter) != authored_pos:
        raise Failure(f"open stored record\noptionOrder {details.get('optionOrder')!r}\nrequired {required_letter}:{authored_pos} for display number {correct['number']}")
    try:
        compact = json.loads((result.get("content") or [{}])[0].get("text", "{}"))
    except Exception:
        compact = {}
    if (compact.get("answers") or [{}])[0].get("letter") != required_letter:
        raise Failure(f"open stored record\ncompact result {compact!r}\nrequired answer letter {required_letter}")

    for label, lesson in [("closed", closed), ("open", open_id)]:
        fetch(f"{label} final lesson page", f"/chat/{lesson}")
        fetch(f"{label} final card page", f"/chat/{lesson}/card")

    untouched = summary.get("untouched")
    if untouched:
        untouched_path = DATA / "chats" / f"{untouched}.json"
        before_bytes = untouched_path.read_bytes()
        untouched_show = show("untouched show upgraded", untouched)
        if untouched_show.get("id") != untouched:
            raise Failure(f"untouched show upgraded\nactual id {untouched_show.get('id')!r}\nrequired {untouched}")
        fetch("untouched lesson page upgraded", f"/chat/{untouched}")
        fetch("untouched card page upgraded", f"/chat/{untouched}/card")
        after_bytes = untouched_path.read_bytes()
        if after_bytes != before_bytes:
            raise Failure("untouched lesson\nthe reviewed build changed its file bytes during reads/page renders\nrequired: byte-identical because it was never saved by the reviewed build")
        raw_untouched = json.loads(after_bytes.decode("utf-8"))
        if summary.get("untouchedVersion") is not None and raw_untouched.get("version") != summary.get("untouchedVersion"):
            raise Failure(f"untouched lesson\nversion {raw_untouched.get('version')!r}\nrequired pre-upgrade version {summary.get('untouchedVersion')!r}")

    print(f"PASS upgrade continuity prefix={PREFIX} closed={closed} open={open_id} log={LOG}")

try:
    main()
except Failure as e:
    print("UPGRADE PROBE FAILURE")
    print(str(e))
    print(f"log={LOG}")
    sys.exit(1)
