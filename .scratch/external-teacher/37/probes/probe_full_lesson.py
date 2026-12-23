#!/usr/bin/env python3
"""Adversary D live probe: a full bot-run lesson through lh and the real dev server."""
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SEAT = ROOT / ".seat-tmp"
DATA = SEAT / "main-data"
AUTH = SEAT / "main-auth.json"
PORT = int((SEAT / "main-port").read_text().strip())
BASE = f"http://127.0.0.1:{PORT}"
INPUTS = SEAT / "probe-inputs"
LOG = SEAT / "probe-full-lesson.jsonl"
INPUTS.mkdir(parents=True, exist_ok=True)

ENV = os.environ.copy()
ENV.update({
    "LH_URL": BASE,
    "LH_DATA_DIR": str(DATA),
    "LH_AUTH_FILE": str(AUTH),
    "TEMP": str(SEAT),
    "TMP": str(SEAT),
    "TMPDIR": str(SEAT),
})

print(f"LH_DATA_DIR={DATA}")
print(f"LH_AUTH_FILE={AUTH}")
print(f"LH_URL={BASE}")

events = []
def log_event(kind, value):
    events.append({"kind": kind, "value": value})
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "value": value}, ensure_ascii=False) + "\n")

if LOG.exists():
    LOG.write_text("", encoding="utf-8")

class Failure(Exception):
    pass

def describe_cmd(cmd):
    return shlex.join(str(c) for c in cmd)

def fail(step, cmd, proc, expected):
    out = proc.stdout if proc else "<no process>"
    err = proc.stderr if proc else ""
    rc = proc.returncode if proc else "<none>"
    raise Failure(
        f"{step}\nexact command: {describe_cmd(cmd)}\nexit: {rc}\nstdout: {out!r}\nstderr: {err!r}\nrequired: {expected}"
    )

def run_lh(step, args, input_text=None, expect=0):
    cmd = ["node", str(ROOT / "scripts" / "lh.mjs"), *map(str, args)]
    proc = subprocess.run(cmd, input=input_text, text=True, capture_output=True, env=ENV, cwd=ROOT)
    log_event("command", {"step": step, "command": describe_cmd(cmd), "exit": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr})
    if proc.returncode != expect:
        fail(step, cmd, proc, f"exit {expect}")
    if proc.stderr:
        fail(step, cmd, proc, "empty stderr")
    if not proc.stdout.endswith("\n") or proc.stdout.count("\n") != 1:
        fail(step, cmd, proc, "exactly one JSON line")
    try:
        data = json.loads(proc.stdout)
    except Exception:
        fail(step, cmd, proc, "one parseable JSON line")
    return proc, data

def write_input(name, text):
    path = INPUTS / name
    path.write_text(text, encoding="utf-8")
    return path

def json_input(name, value):
    return write_input(name, json.dumps(value, ensure_ascii=False, separators=(",", ":")))

def fetch(step, path):
    url = BASE + path
    req = urllib.request.Request(url, headers={"User-Agent": "adversary-d-probe"})
    try:
        with urllib.request.urlopen(req, timeout=180) as res:
            body = res.read().decode("utf-8", "replace")
            status = res.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        status = e.code
    except Exception as e:
        log_event("page", {"step": step, "url": url, "error": repr(e)})
        raise Failure(f"{step}\nexact command: fetch {url}\nerror: {e!r}\nrequired: HTTP 200")
    log_event("page", {"step": step, "url": url, "status": status, "bodyPrefix": body[:1000]})
    if status != 200:
        raise Failure(f"{step}\nexact command: fetch {url}\nstatus: {status}\nbody prefix: {body[:1000]!r}\nrequired: HTTP 200")
    return body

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

def card_options(html):
    parser = CardOptions()
    parser.feed(html)
    return parser.options

def flat(text):
    return " ".join(text.split())

state = {"lesson": None, "cursor": None, "turns": [], "message_count": 0}

def chat_file(lesson):
    return DATA / "chats" / f"{lesson}.json"

def read_chat(step, lesson):
    path = chat_file(lesson)
    if not path.exists():
        raise Failure(f"{step}\nexact command: read {path}\nrequired: the lesson file exists")
    return json.loads(path.read_text(encoding="utf-8"))

def show(step, lesson):
    _, data = run_lh(step, ["show", lesson])
    if data.get("ok") is not True:
        raise Failure(f"{step}\nrequired: lh show ok:true, got {data!r}")
    return data

def check_pages(step, lesson):
    chat = fetch(step + " lesson page", f"/chat/{lesson}")
    card = fetch(step + " card page", f"/chat/{lesson}/card")
    return chat, card

def compare_card(step, lesson, shown):
    open_q = shown.get("openQuestion")
    if not open_q:
        return
    _, card = check_pages(step, lesson)
    rendered = card_options(card)
    expected = open_q.get("options") or []
    got_numbers = [o["number"] for o in rendered]
    want_numbers = [o["number"] for o in expected]
    if got_numbers != want_numbers:
        raise Failure(
            f"{step}\nexact command: fetch {BASE}/chat/{lesson}/card and lh show {lesson}\n"
            f"card numbers: {got_numbers!r}\nlh show numbers: {want_numbers!r}\nrequired: identical option numbering"
        )
    if len(rendered) != len(expected):
        raise Failure(f"{step}\ncard option count {len(rendered)} != lh show count {len(expected)}")
    # Every probe label starts with an ASCII marker that survives math rendering.
    for index, (render, exp) in enumerate(zip(rendered, expected), 1):
        marker = exp["label"].split(" ", 1)[0]
        if marker.isascii() and marker.isupper() and marker not in flat(render["text"]):
            raise Failure(
                f"{step}\nexact command: fetch {BASE}/chat/{lesson}/card\n"
                f"card option {index} text: {flat(render['text'])!r}\nrequired marker from lh show label {exp['label']!r}: {marker!r}"
            )

def save_turn(step, kind, content, json_payload=True):
    lesson = state["lesson"]
    after = state["cursor"]
    suffix = len(state["turns"])
    path = json_input(f"{suffix:02d}-{kind}.json", content) if json_payload else write_input(f"{suffix:02d}-{kind}.txt", content)
    args = [kind, lesson, "--after", after, "--file", str(path)]
    proc, data = run_lh(step, args)
    state["turns"].append({"kind": kind, "after": after, "path": path, "json": json_payload})
    if data.get("ok") is not True:
        fail(step, ["node", ROOT / "scripts" / "lh.mjs", *args], proc, "ok:true")
    state["cursor"] = data.get("cursor")
    return data

def say(step, text):
    return save_turn(step, "say", text, json_payload=False)

def post_question(step, kind, payload):
    result = save_turn(step + " post", kind, payload)
    shown = show(step + " show", state["lesson"])
    open_q = shown.get("openQuestion")
    if not open_q:
        raise Failure(f"{step}\nrequired: lh show reports an open question")
    compare_card(step, state["lesson"], shown)
    return result, shown, state["cursor"]

def count_results(shown, tool_call_id):
    return sum(1 for m in shown.get("messages", []) if m.get("role") == "toolResult" and m.get("toolCallId") == tool_call_id)

def submit(step, answer, verify=None):
    lesson = state["lesson"]
    qafter = state["cursor"]
    before = show(step + " before", lesson)
    open_q = before.get("openQuestion")
    if not open_q:
        raise Failure(f"{step}\nrequired: an open question before submit")
    path = json_input(f"submit-{len(state['turns']):02d}.json", answer)
    args = ["submit", lesson, "--after", qafter, "--file", str(path)]
    proc, data = run_lh(step + " submit", args)
    if data.get("ok") is not True or data.get("repeat") is not False:
        fail(step + " submit", ["node", ROOT / "scripts" / "lh.mjs", *args], proc, "ok:true repeat:false")
    tool_call_id = data.get("toolCallId")
    items = [x for x in data.get("items", []) if x.get("toolCallId") == tool_call_id]
    if len(items) != 1:
        raise Failure(f"{step}\nstdout: {json.dumps(data, ensure_ascii=False)}\nrequired: exactly one answer/skip item for the submitted question")
    item = items[0]
    if verify:
        problems = verify(item, before)
        if problems:
            raise Failure(f"{step}\nstdout: {json.dumps(data, ensure_ascii=False)}\nrequired: " + "; ".join(problems))
    state["cursor"] = data.get("cursor")

    # A byte-identical retry is a repeat and writes nothing.
    proc2, repeat = run_lh(step + " exact retry", args)
    if repeat.get("ok") is not True or repeat.get("repeat") is not True:
        fail(step + " exact retry", ["node", ROOT / "scripts" / "lh.mjs", *args], proc2, "ok:true repeat:true")
    after_retry = show(step + " after retry", lesson)
    if count_results(after_retry, tool_call_id) != 1:
        raise Failure(f"{step}\nrequired: the exact retry saves no second tool result")

    # A changed body for the same question is answered, not saved.
    changed = dict(answer)
    if answer.get("skip") is True:
        options = before["openQuestion"].get("options") or []
        if options:
            changed = {"picks": [options[0]["number"]]}
            if before["openQuestion"].get("tool") in {"probe", "quiz"}:
                changed["confidence"] = 50
        else:
            changed = {"text": "a different typed answer"}
    elif "text" in answer:
        changed["text"] = answer["text"] + " changed"
    elif "other" in answer:
        changed["other"] = (answer.get("other") or "") + " changed"
    elif "picks" in answer:
        changed["thinking"] = (answer.get("thinking") or "") + " changed"
    else:
        changed["dontKnow"] = False
    cpath = json_input(f"submit-{len(state['turns']):02d}-changed.json", changed)
    _, refused = run_lh(step + " changed retry", ["submit", lesson, "--after", qafter, "--file", str(cpath)], expect=1)
    if refused.get("code") != "answered":
        raise Failure(f"{step}\nchanged retry stdout: {json.dumps(refused, ensure_ascii=False)}\nrequired: code answered")
    return data, item, qafter, before

def expect_pick(correct=None, confidence=None, thinking=None, other=None, text=None, multi=False):
    def verify(item, before):
        problems = []
        if item.get("type") != "answer": problems.append("type answer")
        if correct is not None and item.get("correct") is not correct: problems.append(f"correct {correct}")
        if confidence is not None and item.get("confidence") != confidence: problems.append(f"confidence {confidence}")
        if thinking is not None and item.get("thinking") != thinking: problems.append("the thinking text round-trips")
        if other is not None and item.get("other") != other: problems.append("the other text round-trips")
        if text is not None and item.get("text") != text: problems.append("the typed text round-trips")
        for answer in item.get("answers", []):
            if "value" in answer: problems.append("answer items omit value")
            if not isinstance(answer.get("index"), int) or not answer.get("label"): problems.append("each answer carries index and label")
        return problems
    return verify

def skip_verify(item, before):
    return [] if item.get("type") == "skip" else ["type skip"]

def display_pick(shown, value):
    for option in shown["openQuestion"]["options"]:
        if option.get("value") == value:
            return option["number"]
    raise Failure(f"required: option value {value!r} in {shown['openQuestion']['options']!r}")

def rerun_original_turns(step):
    # Rerun every original turn exactly as first sent. The repeat check must
    # accept even across later answers, phase changes, and the plan rewrite.
    for i, turn in enumerate(state["turns"]):
        args = [turn["kind"], state["lesson"], "--after", turn["after"], "--file", str(turn["path"])]
        proc, data = run_lh(f"{step} rerun {i} {turn['kind']}", args)
        if data.get("ok") is not True or data.get("repeat") is not True:
            fail(f"{step} rerun {i} {turn['kind']}", ["node", ROOT / "scripts" / "lh.mjs", *args], proc, "ok:true repeat:true")

try:
    # Server identity and basic reply shape from the guide.
    proc, missing = run_lh("unknown lesson probe", ["show", "no-such-lesson"], expect=1)
    if missing != {"ok": False, "code": "not_found"}:
        fail("unknown lesson probe", ["node", ROOT / "scripts" / "lh.mjs", "show", "no-such-lesson"], proc, 'exactly {"ok":false,"code":"not_found"}')

    key = f"adversary-d-main-lesson-{os.getpid()}"
    create_args = ["lesson", "new", "--title", "Adversary binary search", "--key", key, "--prompt", "I want to understand why binary search is fast."]
    _, created = run_lh("create lesson", create_args)
    if not (created.get("ok") is True and created.get("existing") is False and created.get("id")):
        raise Failure(f"create lesson\nrequired ok:true existing:false id, got {created!r}")
    state["lesson"] = created["id"]
    state["cursor"] = created["cursor"]
    lesson = state["lesson"]
    if created.get("items", [{}])[0].get("text") != "I want to understand why binary search is fast.":
        raise Failure(f"create lesson\nrequired prompt echoed as an item, got {created!r}")
    if not chat_file(lesson).exists():
        raise Failure(f"create lesson\nrequired {chat_file(lesson)} to exist")

    _, again = run_lh("create same key rerun", create_args)
    if not (again.get("existing") is True and again.get("id") == lesson):
        raise Failure(f"create same key rerun\nrequired same lesson existing:true, got {again!r}")
    if len(read_chat("create same key rerun", lesson).get("messages", [])) != 1:
        raise Failure("create same key rerun\nrequired: no duplicate prompt message")

    first_answer_twice = []
    for n in range(2):
        _, ans = run_lh(f"empty answer read {n+1}", ["answer", lesson])
        first_answer_twice.append(ans.get("items"))
    if first_answer_twice[0] != first_answer_twice[1]:
        raise Failure("empty answer reads\nrequired: two reads return the same items in order")

    long_label = "ASKLONG " + ("a very long option label with  and math $\\alpha+\\beta$ " * 12) + "END"
    ask1 = {
        "text": "Before we start, I would like to know where you are headed.",
        "question": "What do you want to be able to do with binary search, including $\\log_2 n$ reasoning?",
        "options": [
            {"label": "ASKALPHA Explain why it takes $\\log_2 n$ steps", "value": "why-log-n", "description": "Reasoning about $\\log_2 n$"},
            {"label": "ASKBRAVO \u66f8\u304f: off-by-one \u3092\u907f\u3051\u305f\u3044", "value": "write-it", "description": "\u65e5\u672c\u8a9e\u306e\u8aac\u660e"},
            {"label": long_label, "value": "long"},
        ],
    }
    post_question("ask goal single", "ask", ask1)
    shown = show("ask goal shown", lesson)
    pick = display_pick(shown, "write-it")
    thinking = "I mainly care about implementation, although $\\log_2 n$ matters too."
    submit("ask goal pick", {"picks": [pick], "thinking": thinking}, expect_pick(thinking=thinking))
    say("reply after goal ask", "Understood. We will use implementation questions, and connect them to repeated halving.")

    ask_other_payload = {
        "question": "Which example should we use first?",
        "options": [
            {"label": "OTHERALPHA A sorted list of numbers", "value": "numbers"},
            {"label": "OTHERBRAVO \u5358\u8a9e\u306e\u30ea\u30b9\u30c8", "value": "words"},
        ],
    }
    post_question("ask single other", "ask", ask_other_payload)
    other_text = "\u65e5\u672c\u8a9e: 32 \u4ef6\u3067 $x_1 < x_2$"
    submit("ask single other submit", {"other": other_text}, expect_pick(other=other_text))
    say("reply after other ask", "We will use a small sorted list and track what each comparison removes.")

    ask_multi_payload = {
        "question": "Which constraints matter to you? Select all that apply.",
        "multiSelect": True,
        "options": [
            {"label": "MULTIALPHA Correctness at the boundaries", "value": "boundary"},
            {"label": "MULTIBRAVO Speed for one million items", "value": "speed"},
            {"label": "MULTIGAMMA \u4e2d\u592e\u5024 $\\lfloor n/2\\rfloor$ \u3092\u8ffd\u8de1", "value": "math"},
        ],
    }
    post_question("ask multi", "ask", ask_multi_payload)
    shown = show("ask multi shown", lesson)
    picks = [display_pick(shown, "boundary"), display_pick(shown, "math")]
    multi_thinking = "Both boundary correctness and the floor formula matter."
    multi_other = ": examples should be short"
    submit("ask multi submit", {"picks": list(reversed(picks)), "other": multi_other, "thinking": multi_thinking}, expect_pick(thinking=multi_thinking, other=multi_other, multi=True))
    say("reply after multi ask", "I will keep the boundary cases explicit and use short examples.")

    probe1 = {
        "text": "First, a quick probe.",
        "question": "Binary search on 1,000 sorted items takes at most about how many comparisons?",
        "options": [
            {"label": "PROBEALPHA About 10 because $2^{10}=1024$", "value": "ten"},
            {"label": "PROBEBRAVO About 100 because $\\sqrt{1000}\\approx32$", "value": "hundred"},
            {"label": "PROBELONG About 500 " + ("long \u65e5\u672c\u8a9e \u4e2d\u6587 \u0420\u0443\u0441\u0441\u043a\u0438\u0439 " * 20) + "END", "value": "five-hundred"},
        ],
        "explanation": "Each comparison halves the range, and $2^{10}=1024$.",
        "correctAnswer": "ten",
    }
    post_question("probe single", "probe", probe1)
    shown = show("probe single shown", lesson)
    wrong_pick = display_pick(shown, "hundred")
    probe_thinking = "I thought square root was closer."
    submit("probe single wrong", {"picks": [wrong_pick], "confidence": 30, "thinking": probe_thinking}, expect_pick(correct=False, confidence=30, thinking=probe_thinking))
    say("reply after wrong probe", "Not quite: each comparison discards half of what remains, not a fixed-size fraction.")

    probe_multi = {
        "question": "Which statements about binary search are true? Select all that apply.",
        "multiSelect": True,
        "options": [
            {"label": "PMALPHA It needs sorted input", "value": "sorted"},
            {"label": "PMBRAVO It inspects every item on every search", "value": "every"},
            {"label": "PMGAMMA One comparison can discard about half the range", "value": "half"},
            {"label": "PMDELTA \u4e8c\u4e57\u3053\u305d $\\Theta(n^2)$", "value": "quadratic"},
        ],
        "explanation": "Sorted order lets one comparison discard a half; the total cost is logarithmic.",
        "correctAnswer": ["sorted", "half"],
    }
    post_question("probe multi", "probe", probe_multi)
    shown = show("probe multi shown", lesson)
    correct_numbers = [display_pick(shown, "sorted"), display_pick(shown, "half")]
    submit("probe multi exact", {"picks": list(reversed(correct_numbers)), "confidence": 90}, expect_pick(correct=True, confidence=90, multi=True))
    say("reply after correct multi probe", "Exactly: sorted order and halving are the two key facts.")

    probe_dk = {
        "question": "After 3 halving comparisons, what fraction of the original range can remain?",
        "options": [
            {"label": "DKALPHA About $1/8$", "value": "eighth"},
            {"label": "DKBRAVO About $1/3$", "value": "third"},
        ],
        "explanation": "Three halvings multiply the range by $(1/2)^3=1/8$.",
        "correctAnswer": "eighth",
    }
    post_question("probe dontknow", "probe", probe_dk)
    submit("probe dontknow submit", {"dontKnow": True}, expect_pick(correct=False))
    say("reply after dontknow", "No problem. Three halvings leave one eighth of the original range.")

    recall_payload = {
        "question": "Why does binary search need the list to be sorted?",
        "correctAnswer": "Only sorted order guarantees that everything in the discarded half is on the wrong side of the target.",
    }
    post_question("recall typed", "recall", recall_payload)
    recall_text = "If the list is sorted, the middle comparison tells us which half cannot contain the target. 。"
    submit("recall typed submit", {"text": recall_text}, expect_pick(text=recall_text))
    say("reply after recall", "That is the right invariant: the discarded half cannot contain the target.")

    probe_skip = {
        "question": "Is linear search ever useful?",
        "options": [
            {"label": "SKIPALPHA Yes, for tiny or unsorted inputs", "value": "yes"},
            {"label": "SKIPBRAVO Never", "value": "never"},
        ],
        "explanation": "Linear search needs no sorted input and can be fine for tiny inputs.",
        "correctAnswer": "yes",
    }
    post_question("probe skip", "probe", probe_skip)
    submit("probe skip submit", {"skip": True}, skip_verify)
    say("reply after skip", "We can leave linear-search tradeoffs aside and continue with binary search.")

    assessment = {
        "assessment": {
            "strands": [
                {"strand": "Sorted order", "assessment": "Solid: explains why sorted input makes the discarded half safe."},
                {"strand": "Logarithms", "assessment": "Floor: knows repeated halving. Ceiling: cannot yet connect it fluently to log2 n."},
            ],
            "summary": "Goal: implement binary search while understanding why it takes log2 n steps.",
        }
    }
    save_turn("probe done", "probe-done", assessment)
    shown = show("phase after probe done", lesson)
    if shown.get("phase") != "plan":
        raise Failure(f"phase after probe done\nrequired phase plan, got {shown.get('phase')!r}")
    say("plan approach", "You already know why the list must be sorted. We will build from one comparison, to counting halvings, to why that count is log2 n.")

    plan1 = """graph TD
  sorted[Sorted order] --> halving[One comparison halves the range]
  halving --> count[Counting halvings]
  count --> logn[Why that count is log2 n]
"""
    save_turn("initial plan", "plan", plan1, json_payload=False)
    shown = show("initial plan shown", lesson)
    if [n["id"] for n in shown["plan"]["nodes"]] != ["sorted", "halving", "count", "logn"]:
        raise Failure(f"initial plan\nrequired four planned nodes, got {shown.get('plan')!r}")

    # A fresh probe is now outside its phase; a repeat of the old probe still passes.
    bad_probe_path = json_input("fresh-probe-in-plan.json", probe_dk)
    _, wrong_phase = run_lh("fresh probe wrong phase", ["probe", lesson, "--after", state["cursor"], "--file", str(bad_probe_path)], expect=1)
    if wrong_phase.get("code") != "wrong_phase" or wrong_phase.get("phase") != "plan":
        raise Failure(f"fresh probe wrong phase\nrequired code wrong_phase phase plan, got {wrong_phase!r}")

    plan2 = """graph TD
  halving[One comparison halves the range] --> count[Counting halvings]
  count --> logn[Why that count is log2 n]
  count --> implementation[Boundary-correct implementation]
"""
    save_turn("replace plan", "plan", plan2, json_payload=False)
    shown = show("replaced plan shown", lesson)
    if [n["id"] for n in shown["plan"]["nodes"]] != ["halving", "count", "logn", "implementation"]:
        raise Failure(f"replace plan\nrequired replacement node ids, got {shown.get('plan')!r}")
    say("tell learner plan replaced", "I replaced the plan: the lowest map is the current one, with boundary-correct implementation added.")

    confirm = {
        "question": "Does this plan work for you?",
        "options": [
            {"label": "CONFIRMALPHA Yes, let's start", "value": "yes"},
            {"label": "CONFIRMBRAVO I would like to change something", "value": "change"},
        ],
    }
    post_question("confirm plan", "ask", confirm)
    shown = show("confirm plan shown", lesson)
    yes = display_pick(shown, "yes")
    submit("confirm plan submit", {"picks": [yes]}, expect_pick())
    say("after plan confirmation", "Good. We start with what one comparison throws away.")

    quiz1 = {
        "type": "predict",
        "nodeId": "halving",
        "text": "Let's start at the first node.",
        "question": "You compare the target with the middle of 16 sorted items and it is smaller. How many items can still hold the target?",
        "options": [
            {"label": "TQALPHA 7 or 8 items, because only the lower half remains", "value": "half"},
            {"label": "TQBRAVO 15 items, because only the middle is excluded", "value": "all-but-one"},
            {"label": "TQLONG 16 items " + ("\u975e\u5e38\u306b\u9577\u3044\u4ee3\u66ff\u5022\u5019\u4e2d\u6587 " * 20) + "END", "value": "all"},
        ],
        "explanation": "Everything from the middle up is larger than the target, so only the lower half is left.",
        "correctAnswer": "half",
    }
    post_question("teach quiz single", "quiz", quiz1)
    shown = show("teach quiz single shown", lesson)
    if shown.get("phase") != "teach":
        raise Failure(f"teach quiz single\nrequired phase teach after tagged quiz, got {shown.get('phase')!r}")
    correct = display_pick(shown, "half")
    quiz_thinking = "The middle and upper half are all too large."
    submit("teach quiz single correct", {"picks": [correct], "confidence": 70, "thinking": quiz_thinking}, expect_pick(correct=True, confidence=70, thinking=quiz_thinking))
    say("reply after teach quiz single", "Right. One comparison can remove half the remaining range, including the middle when necessary.")

    # Replace the plan in teach, dropping the completed halving node. This is
    # a normal plan rewrite; the original quiz rerun must still count as a repeat.
    original_quiz_turn = next(t for t in state["turns"] if t["kind"] == "quiz")
    plan3 = """graph TD
  count[Counting halvings] --> logn[Why that count is log2 n]
  count --> implementation[Boundary-correct implementation]
"""
    save_turn("teach plan rewrite", "plan", plan3, json_payload=False)
    say("tell learner teach plan rewrite", "I updated the plan again: halving is now understood, so the current map starts at counting halvings.")
    args = ["quiz", lesson, "--after", original_quiz_turn["after"], "--file", str(original_quiz_turn["path"])]
    proc, repeat_dropped = run_lh("rerun quiz after node dropped", args)
    if repeat_dropped.get("ok") is not True or repeat_dropped.get("repeat") is not True:
        fail("rerun quiz after node dropped", ["node", ROOT / "scripts" / "lh.mjs", *args], proc, "ok:true repeat:true even though the rewrite dropped its node")

    quiz_multi = {
        "type": "check",
        "nodeId": "count",
        "question": "Which counts are consistent with repeated halving from 64 items? Select all that apply.",
        "multiSelect": True,
        "options": [
            {"label": "MQALPHA After 1 step, at most 32 items remain", "value": "one"},
            {"label": "MQBRAVO After 2 steps, at most 8 items remain", "value": "two-wrong"},
            {"label": "MQGAMMA After 6 steps, at most 1 item remains", "value": "six"},
            {"label": "MQDELTA \u6052\u7b49\u5f0f: $64/2^6=1$", "value": "identity"},
        ],
        "explanation": "After k steps at most $64/2^k$ items remain.",
        "correctAnswer": ["one", "six", "identity"],
    }
    post_question("teach quiz multi", "quiz", quiz_multi)
    shown = show("teach quiz multi shown", lesson)
    incomplete = [display_pick(shown, "one"), display_pick(shown, "six")]
    submit("teach quiz multi incomplete", {"picks": incomplete, "confidence": 50}, expect_pick(correct=False, confidence=50, multi=True))
    say("reply after incomplete multi quiz", "That misses one true statement: the identity 64/2^6 = 1 is exactly the halving count.")

    explain_payload = {
        "type": "check",
        "nodeId": "logn",
        "question": "In your own words, why does binary search on n items take about log2 n steps?",
        "correctAnswer": "Each step halves the remaining range. After k steps n/2^k items remain, and the search ends when that reaches 1, so k = log2 n.",
    }
    post_question("teach explain", "explain", explain_payload)
    explain_text = "Each step halves what is left, so the number of times n can be halved before one item remains is log2 n."
    submit("teach explain submit", {"text": explain_text}, expect_pick(text=explain_text))
    closing = say("closing say", "You built the central invariant: sorted order makes each comparison safe, repeated halving gives at most ceil(log2 n) comparisons, and the loop boundaries must preserve the remaining range.")

    # Readback consistency after the whole lesson.
    final_show = show("final show", lesson)
    if final_show.get("openQuestion") is not None or final_show.get("phase") != "teach":
        raise Failure(f"final show\nrequired teach with no open question, got phase {final_show.get('phase')!r} open {final_show.get('openQuestion')!r}")
    check_pages("final", lesson)

    # Option order snapshots in the saved answer record match the display order lh showed.
    chat = read_chat("final stored record", lesson)
    question_results = [m for m in chat.get("messages", []) if m.get("role") == "toolResult" and m.get("toolName") in {"probe", "quiz", "ask_user_question"}]
    if not question_results:
        raise Failure("final stored record\nrequired stored question results")
    for result in question_results:
        details = result.get("details") or {}
        for ans in details.get("answers", []) or []:
            options = details.get("options") or []
            matched = [o for o in options if o.get("index") == ans.get("index")]
            if not matched or matched[0].get("label") != ans.get("label"):
                raise Failure(
                    f"final stored record\nstored answer {ans!r}\noption snapshot {options!r}\nrequired: every saved pick's index names the same label in the stored display-order snapshot"
                )

    # Reruns of graph reads before extraction.
    graph_sessions = []
    for n in range(2):
        _, gs = run_lh(f"graph sessions preclose {n+1}", ["graph", "sessions"])
        graph_sessions.append(gs)
    if graph_sessions[0] != graph_sessions[1]:
        raise Failure("graph sessions preclose\nrequired: repeated read returns the same reply")

    # Extract-view, graph find, findings, and their reruns.
    extract_path = SEAT / "probe-view.json"
    proc, view = run_lh("extract view", ["extract-view", lesson])
    extract_path.write_text(json.dumps(view, ensure_ascii=False, indent=2), encoding="utf-8")
    if not (view.get("ok") is True and isinstance(view.get("batches"), list) and view["batches"]):
        raise Failure(f"extract view\nrequired at least one unread batch, got keys {sorted(view)!r}")
    if "method" not in view or "extractor" not in view["method"] or "auditor" not in view["method"]:
        raise Failure("extract view\nrequired method.extractor and method.auditor")
    instructions = view["method"]["extractor"].get("instructions", "")
    if "chains" not in instructions[:1000].lower():
        raise Failure("extract view\nrequired the bot rule about chains near the head of extractor instructions")
    batch = view["batches"][0]
    closing_id = closing["cursor"]
    if closing_id not in batch.get("messageIds", []):
        raise Failure(f"extract view\nclosing message {closing_id} not in first batch ids {batch.get('messageIds')!r}\nview {view.get('batches')!r}\nrequired: closing teacher passage in the first unread batch")

    _, find_query = run_lh("graph find query", ["graph", "find", "binary search repeated halving"])
    if not ("matches" in find_query and "candidates" in find_query):
        raise Failure(f"graph find query\nrequired matches and candidates, got {find_query!r}")
    drafts = {"propositions": [{"id": "p1", "name": "Binary search halving", "statement": "Each binary-search comparison halves the remaining sorted range, so about log2 n comparisons suffice.", "aliases": ["repeated halving"], "hints": ["binary search", "logarithmic"], "offset": 0}]}
    drafts_path = json_input("graph-find-drafts.json", drafts)
    _, find_file = run_lh("graph find file", ["graph", "find", "--file", str(drafts_path)])
    if not ("matches" in find_file and "candidates" in find_file):
        raise Failure(f"graph find file\nrequired matches and candidates, got {find_file!r}")

    findings = {
        "messageIds": batch["messageIds"],
        "findings": {
            "propositions": [{
                "id": "p1",
                "name": "Binary search halving",
                "statement": "Each binary-search comparison halves the remaining sorted range, so about log2 n comparisons suffice.",
                "aliases": ["repeated halving"],
                "messageId": closing_id,
            }],
            "chains": [],
        },
        "verdicts": {"links": []},
    }
    findings_path = json_input("findings-main.json", findings)
    _, merged = run_lh("findings submit", ["findings", lesson, "--file", str(findings_path)])
    if not (merged.get("ok") is True and merged.get("merged") is True and merged.get("nodes") == 1 and merged.get("chains") == 0):
        raise Failure(f"findings submit\nrequired merged:true nodes:1 chains:0, got {merged!r}")
    if merged.get("newFacts") != 1 or merged.get("linkedFacts") != 0 or "learnerLine" not in merged:
        raise Failure(f"findings submit\nrequired whole-lesson totals and learnerLine, got {merged!r}")

    nodes_file = DATA / "graph" / "nodes.jsonl"
    if not nodes_file.exists():
        raise Failure(f"findings submit\nrequired {nodes_file}")
    node_lines = [json.loads(line) for line in nodes_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    external = [
        line for line in node_lines
        if line.get("source") == "external" and any(p.get("chatId") == lesson for p in line.get("provenance", []))
    ]
    if len(external) != 1:
        raise Failure(f"findings submit\nnodes.jsonl lines {node_lines!r}\nrequired: exactly one source:external node line for this lesson")

    _, already = run_lh("findings exact resend", ["findings", lesson, "--file", str(findings_path)])
    if not (already.get("alreadyRead") is True and already.get("merged") is False):
        raise Failure(f"findings exact resend\nrequired alreadyRead:true merged:false, got {already!r}")
    node_lines_after = [json.loads(line) for line in nodes_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(node_lines_after) != len(node_lines):
        raise Failure("findings exact resend\nrequired: no additional graph node line")

    _, empty_view = run_lh("extract view after findings", ["extract-view", lesson])
    if empty_view.get("batches") != []:
        raise Failure(f"extract view after findings\nrequired batches [], got {empty_view.get('batches')!r}")
    _, sessions = run_lh("graph sessions after findings", ["graph", "sessions"])
    mine = [s for s in sessions.get("sessions", []) if s.get("id") == lesson]
    if len(mine) != 1 or mine[0].get("propositions") != 1 or mine[0].get("kind") != "chat":
        raise Failure(f"graph sessions after findings\nrequired this lesson once with one proposition, got {sessions!r}")
    _, props = run_lh("graph propositions after findings", ["graph", "propositions", lesson])
    if len(props.get("propositions", [])) != 1 or props["propositions"][0].get("name") != "Binary search halving":
        raise Failure(f"graph propositions after findings\nrequired the added fact, got {props!r}")
    _, props_unknown = run_lh("graph propositions unknown", ["graph", "propositions", "no-such-session"])
    if props_unknown.get("propositions") != []:
        raise Failure(f"graph propositions unknown\nrequired [], got {props_unknown!r}")

    # Every read is repeatable; every original turn reruns as a repeat.
    answer_reads = []
    for n in range(2):
        _, answer = run_lh(f"final answer read {n+1}", ["answer", lesson])
        answer_reads.append(answer)
    if answer_reads[0] != answer_reads[1]:
        raise Failure("final answer reads\nrequired: two reads return the same items in order")
    rerun_original_turns("final idempotency")
    check_pages("after all reruns", lesson)

    print(f"PASS full lesson probe lesson={lesson} events={len(events)} log={LOG}")
except Failure as e:
    print("PROBE FAILURE")
    print(str(e))
    print(f"log={LOG}")
    sys.exit(1)
