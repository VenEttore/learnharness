#!/usr/bin/env bash
# Phase C smoke run (ticket 14). Starts LearnHarness with the start lines
# from docs/external-teacher.md section 1, with the data dir, the key file
# (LH_AUTH_FILE) and the log in a fresh temp directory, then teaches a scripted no-key lesson through `lh`.
# In sections 5 to 8 the learner's input goes through the page's own
# routes (POST /api/chat, the dismiss route). Section 9d teaches a second
# lesson as docs/external-teacher.md says to teach in chat: its commands
# are read from that guide, each question takes one turn and one submit,
# and `lh show` never runs. "Reference" below is
# docs/external-teacher-reference.md.
#
# Usage: bash .scratch/external-teacher/phase-c-smoke.sh [port]
# Output: one block per step; the last line is PASS or FAIL with a count.
# It stops only the server it started (its process tree, by PID), and it
# fails if something still listens on the port after that.
# Runs on Linux and in Git Bash on Windows.
set -u
case "$(uname -s)" in MINGW* | MSYS* | CYGWIN*) WINDOWS=1 ;; *) WINDOWS=0 ;; esac
if [ "$WINDOWS" = 1 ]; then
	PLATFORM_TOOLS="netstat taskkill"
	# jq for Windows ends each line with CRLF; -b makes it LF.
	jq() { command jq -b "$@"; }
else
	PLATFORM_TOOLS="ss ps"
fi
for tool in node npx jq curl git awk sed grep sha256sum $PLATFORM_TOOLS; do
	type -P "$tool" >/dev/null || { echo "FAIL: $tool is not on PATH; nothing was started"; exit 1; }
done
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PORT="${1:-3000}"
export LH_URL="http://127.0.0.1:$PORT"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/lh-phase-c-XXXXXX")" || exit 1
DATA="$TMP/lh-data"
LOG="$TMP/lh-server.log"
LH=(node "$REPO/scripts/lh.mjs")
FAILS=0
SERVER_PID=""

say() { printf '\n== %s\n' "$*"; }
ok() { printf 'ok: %s\n' "$*"; }
bad() { printf 'FAIL: %s\n' "$*"; FAILS=$((FAILS + 1)); }

# listeners PORT: one line for each TCP listener on PORT, the local address
# first. Exit 2 when the list cannot be read, so that a failed read never
# looks like a free port.
listeners() {
	local out
	if [ "$WINDOWS" = 1 ]; then
		out="$(netstat -ano | tr -d '\r')" && grep -q LISTENING <<<"$out" || return 2
		awk -v p=":$1" '$1 == "TCP" && $4 == "LISTENING" && substr($2, length($2) - length(p) + 1) == p { print $2, "pid " $5 }' <<<"$out"
	else
		out="$(ss -ltnp 2>/dev/null)" && grep -q '^State' <<<"$out" || return 2
		awk -v p=":$1" '$1 == "LISTEN" && substr($4, length($4) - length(p) + 1) == p { print $4, $6 }' <<<"$out"
	fi
}
# kill_tree PID: the process and every descendant. PID is a PID of this
# shell. On Windows that is an MSYS PID, and taskkill needs the Windows one.
kill_tree() {
	local pid=$1 child
	if [ "$WINDOWS" = 1 ]; then
		child="$(cat "/proc/$pid/winpid" 2>/dev/null)" && taskkill //T //F //PID "$child" >/dev/null 2>&1
		return
	fi
	for child in $(ps -o pid= --ppid "$pid" 2>/dev/null); do kill_tree "$child"; done
	kill "$pid" 2>/dev/null
}
# stop_server: stops the server's process tree. Fails if the port still has
# a listener after 15 s, or if that cannot be read.
stop_server() {
	[ -n "$SERVER_PID" ] || return 0
	kill_tree "$SERVER_PID"
	SERVER_PID=""
	local left
	for _ in $(seq 1 30); do
		if left="$(listeners "$PORT")"; then
			[ -z "$left" ] && return 0
		else
			left="unknown: the listeners could not be read"
		fi
		sleep 0.5
	done
	echo "still listening on port $PORT after the stop: $left"
	return 1
}
cleanup() {
	if [ -n "${JUNK_PID:-}" ]; then kill_tree "$JUNK_PID"; fi
	stop_server || { echo "FAIL: the server is still running"; exit 1; }
}
trap cleanup EXIT

# lh_run EXPECTED_EXIT JQ_CHECK ARGS... [<<< stdin]: runs lh, prints the
# command, reply and exit, then checks the exit code and a jq predicate
# on the reply. The reply is left in $OUT.
OUT=""
lh_run() {
	local want=$1 check=$2
	shift 2
	printf '$ lh %s\n' "$*"
	OUT="$("${LH[@]}" "$@")"
	local code=$?
	printf '%s\n[exit %s]\n' "$OUT" "$code"
	if [ "$code" != "$want" ]; then bad "lh $1: exit $code, want $want"; return 1; fi
	if ! jq -e "$check" >/dev/null 2>&1 <<<"$OUT"; then bad "lh $1: reply fails $check"; return 1; fi
	ok "lh $1 ($check)"
}
cursor() { C="$(jq -r .cursor <<<"$OUT")"; }

# page POST_PATH JSON: what the page sends, with the page's Origin.
page() {
	printf '$ page POST %s %s\n' "$1" "$2"
	local reply
	reply="$(curl -s -o "$TMP/page.out" -w '%{http_code}' -X POST "$LH_URL$1" \
		-H 'Content-Type: application/json' -H "Origin: $LH_URL" --data "$2")"
	printf '%s\n[http %s]\n' "$(head -c 400 "$TMP/page.out")" "$reply"
	if [ "$reply" = 200 ]; then ok "page POST $1"; else bad "page POST $1: http $reply"; fi
}
# page_answer ANSWER_JSON_WITHOUT_ANSWEREDAT: answers the open question
# through POST /api/chat the way the dock does ({chatId, input:{type:
# "answer", toolCallId, answer}}), taking toolCallId from GET /api/chats/:id
# like the page.
page_answer() {
	local call
	call="$(curl -s "$LH_URL/api/chats/$L" -H "Origin: $LH_URL" | jq -r '
		[.messages[] | select(.role=="assistant") | .content[] | select(.type=="toolCall") | .id] as $calls
		| [.messages[] | select(.role=="toolResult") | .toolCallId] as $done
		| ($calls - $done) | last')"
	page /api/chat "$(jq -nc --arg L "$L" --arg t "$call" --argjson a "$1" \
		'{chatId:$L, input:{type:"answer", toolCallId:$t, answer:($a + {answeredAt:(now|todate)})}}')"
}

cd "$REPO" || exit 1
echo "repo $REPO, port $PORT, temp $TMP"
echo "commit $(git rev-parse HEAD)"
echo "node $(node -v)"

say "1. Start LearnHarness (guide section 1; paths under $TMP)"
BUSY="$(listeners "$PORT")" || { echo "FAIL: cannot read the listening ports"; exit 1; }
if [ -n "$BUSY" ]; then echo "port $PORT is busy ($BUSY); pass another port"; exit 1; fi
unset LH_DESKTOP_SERVER LH_DESKTOP_API_SECRET
unset ANTHROPIC_AUTH_TOKEN ANTHROPIC_OAUTH_TOKEN AZURE_OPENAI_API_KEY GOOGLE_CLOUD_API_KEY CLOUDFLARE_API_KEY COPILOT_GITHUB_TOKEN
mkdir -p "$DATA" "$TMP/lh-auth"
LH_DATA_DIR="$DATA" LH_AUTH_FILE="$TMP/lh-auth/auth.json" LH_IGNORE_ENV_KEYS=1 nohup npx next dev -H 127.0.0.1 -p "$PORT" > "$LOG" 2>&1 &
SERVER_PID=$!
echo "server pid $SERVER_PID"
ls -a "$REPO" | grep -E '^\.env' && bad ".env file in the repo" || ok "no .env* file in the repo"

say "2. Wait until lh show no-such-lesson exits 1 (guide section 1)"
for _ in $(seq 1 120); do
	"${LH[@]}" show no-such-lesson >/dev/null 2>&1
	[ $? = 1 ] && break
	sleep 3
done
lh_run 1 '.ok==false and .code=="not_found"' show no-such-lesson
printf '$ grep -E %s %s\n' "'Local: +http://127\\.0\\.0\\.1:$PORT'" "$LOG"
grep -E "Local: +http://127\.0\.0\.1:$PORT" "$LOG" && ok "log shows the loopback Local line" || bad "no Local line in the log"

printf '$ ln -sf %s %s; lh show no-such-lesson (through the link)\n' "$REPO/scripts/lh.mjs" "$TMP/bin/lh"
# nativestrict: without it, Git Bash's ln makes a copy, not a link.
mkdir -p "$TMP/bin" && MSYS=winsymlinks:nativestrict ln -sf "$REPO/scripts/lh.mjs" "$TMP/bin/lh"
[ -L "$TMP/bin/lh" ] || bad "no symlink was made (on Windows, turn on Developer Mode)"
OUT="$("$TMP/bin/lh" show no-such-lesson)"; code=$?
printf '%s\n[exit %s]\n' "$OUT" "$code"
[ "$code" = 1 ] && jq -e '.code=="not_found"' >/dev/null <<<"$OUT" && ok "lh runs through a symlink (guide section 1)" || bad "lh through a symlink"

say "3. The port is loopback-only"
LISTEN="$(listeners "$PORT")" || bad "cannot read the listening ports"
echo "$LISTEN"
if [ -z "$LISTEN" ]; then bad "the server is not in the list of listeners"
elif grep -vqE "^127\.0\.0\.1:" <<<"$LISTEN"; then bad "something listens on $PORT beyond 127.0.0.1"
else ok "only 127.0.0.1:$PORT listens"; fi
IPS="$(node -p 'Object.values(os.networkInterfaces()).flat().filter((a) => a.family === "IPv4" && !a.internal).map((a) => a.address).join(" ")')"
[ -n "$IPS" ] || bad "no other IPv4 address to try"
for ip in $IPS; do
	printf '$ curl http://%s:%s/\n' "$ip" "$PORT"
	curl -s -m 5 -o /dev/null "http://$ip:$PORT/"
	code=$?
	echo "[curl exit $code]"
	if [ "$code" = 7 ]; then ok "$ip:$PORT refuses the connection"; else bad "$ip:$PORT answered or hung (curl exit $code)"; fi
done
# Since upstream 0.6.0, proxy.ts refuses a Host that is neither localhost
# nor an IP before any route runs (403, no code). The fork's own check
# still refuses a non-loopback IP Host (forbidden_host).
printf '$ curl -H "Host: example.com" %s/api/external/chats/x\n' "$LH_URL"
reply="$(curl -s -w '\n%{http_code}' -H 'Host: example.com' "$LH_URL/api/external/chats/x")"
echo "$reply"
[ "$(tail -n1 <<<"$reply")" = 403 ] && jq -e '.error|test("host name is not allowed")' >/dev/null 2>&1 <<<"$(sed '$d' <<<"$reply")" && ok "forged Host name is refused (proxy.ts, 403)" || bad "forged Host name was not refused"
printf '$ curl -H "Host: 10.9.8.7:%s" %s/api/external/chats/x\n' "$PORT" "$LH_URL"
body="$(curl -s -H "Host: 10.9.8.7:$PORT" "$LH_URL/api/external/chats/x")"
echo "$body"
jq -e '.code=="forbidden_host"' >/dev/null <<<"$body" && ok "forged non-loopback IP Host is refused (forbidden_host)" || bad "forged IP Host was not refused"
printf '$ curl -H "Origin: http://evil.example" %s/api/external/chats/x\n' "$LH_URL"
body="$(curl -s -H 'Origin: http://evil.example' "$LH_URL/api/external/chats/x")"
echo "$body"
jq -e '.code=="forbidden_origin"' >/dev/null <<<"$body" && ok "browser Origin is refused" || bad "browser Origin was not refused"

say "4. Exit 3 and usage refusals (reference sections 2 and 5)"
# A port the system just gave out and took back. A fixed one can be in use:
# Windows can run a service on port 9.
CLOSED="$(node -e 'const s = require("net").createServer().listen(0, "127.0.0.1", () => { console.log(s.address().port); s.close(); })')"
printf '$ LH_URL=http://127.0.0.1:%s lh show x\n' "$CLOSED"
OUT="$(LH_URL="http://127.0.0.1:$CLOSED" "${LH[@]}" show x)"; code=$?
printf '%s\n[exit %s]\n' "$OUT" "$code"
[ "$code" = 3 ] && jq -e '.code=="unreachable" and (.error|test("is not reachable")) and .guide=="docs/external-teacher.md"' >/dev/null <<<"$OUT" \
	&& ok "unreachable: exit 3" || bad "unreachable reply"
lh_run 1 '.code=="key_required"' lesson new --title "No key"
lh_run 1 '.code=="usage"' say x --text hi
lh_run 1 '.code=="usage"' say x <<<"no after"
lh_run 1 '.code=="usage"' probe x --after y <<<'{not json'
lh_run 1 '.code=="usage"' answer x --timeout 5
lh_run 1 '.code=="usage"' frobnicate

say "5. Create the lesson (guide section 2)"
lh_run 0 '.ok and .existing==false and .title=="Binary search" and (.items|length)==1 and .items[0].type=="message" and .items[0].text=="I want to understand why binary search is fast." and .cursor==.items[0].id' \
	lesson new --title 'Binary search' --key binary-search-1 --prompt 'I want to understand why binary search is fast.'
L="$(jq -r .id <<<"$OUT")"; cursor
lh_run 0 ".existing==true and .id==\"$L\"" lesson new --title 'Binary search' --key binary-search-1 --prompt 'I want to understand why binary search is fast.'
[ -f "$DATA/chats/$L.json" ] && ok "chats/$L.json exists" || bad "no chats/$L.json"
code="$(curl -s -o /dev/null -w '%{http_code}' "$LH_URL/chat/$L")"
[ "$code" = 200 ] && ok "page /chat/$L answers 200" || bad "page /chat/$L: http $code"
lh_run 1 ".code==\"unread_input\" and (.items|length)==1 and .cursor==\"$C\"" say "$L" --after "$L" <<<"Hello."
lh_run 0 '.phase=="probe" and .plan==null and .openQuestion==null' show "$L"

say "6. Probe: ask, probe, recall, probe-done, with a say between questions"
lh_run 0 '.ok' ask "$L" --after "$C" <<'EOF'
{"text":"Before we start, I'd like to know where you're headed.","question":"What do you want to be able to do with binary search?","options":[{"label":"Explain why it takes log n steps","value":"why-log-n"},{"label":"Write it without off-by-one bugs","value":"write-it"},{"label":"Both","value":"both"}]}
EOF
cursor; ASKED_AT="$C"
lh_run 1 '.code=="open_question"' say "$L" --after "$C" <<<"Too soon."
page_answer '{"kind":"ask","questionText":"What do you want to be able to do with binary search?","dontKnow":false,"answers":[{"index":1,"label":"Explain why it takes log n steps","value":"why-log-n"}]}'
lh_run 0 '(.items|length)==1 and .items[0].type=="answer" and .items[0].kind=="ask" and .items[0].answers==[{"index":1,"label":"Explain why it takes log n steps"}]' answer "$L"
FIRST="$OUT"
lh_run 0 '.ok' answer "$L"
[ "$(jq -c .items <<<"$FIRST")" = "$(jq -c .items <<<"$OUT")" ] && ok "answer twice returns the same items" || bad "answer twice differed"
lh_run 0 '(.items|length)==1' answer "$L" --wait --timeout 5
cursor
lh_run 1 '.code=="unread_input"' say "$L" --after "$ASKED_AT" <<<"Thanks."
lh_run 1 '.code=="bad_after"' say "$L" --after no-such-message <<<"Thanks."
lh_run 0 '.ok and (.repeat|not)' say "$L" --after "$C" <<<"Good goal. Let's see what you already know."
SAID_AFTER="$C"; cursor
lh_run 0 '.ok and .repeat==true' say "$L" --after "$SAID_AFTER" <<<"Good goal. Let's see what you already know."
lh_run 0 '(.items|length)==0' answer "$L"
printf '$ lh answer %s --wait --timeout 3\n' "$L"
OUT="$("${LH[@]}" answer "$L" --wait --timeout 3)"; code=$?
printf '%s\n[exit %s]\n' "$OUT" "$code"
[ "$code" = 2 ] && [ "$OUT" = '{"ok":false,"error":"timeout"}' ] && ok "--wait timeout: exit 2" || bad "--wait timeout reply"
lh_run 1 '.code=="wrong_phase" and .phase=="probe" and (.allowed|index("probe")) and (.allowed|index("quiz")|not)' quiz "$L" --after "$C" <<'EOF'
{"type":"predict","nodeId":"halving","question":"Too early?","options":[{"label":"A","value":"a"},{"label":"B","value":"b"}],"explanation":"x","correctAnswer":"a"}
EOF

lh_run 0 '.ok' probe "$L" --after "$C" <<'EOF'
{"question":"Binary search on 1,000 sorted items takes at most about how many comparisons?","options":[{"label":"About 10","value":"ten"},{"label":"About 100","value":"hundred"},{"label":"About 500","value":"five-hundred"}],"explanation":"Each comparison halves the range, and 2^10 = 1024, so about 10 halvings reach one item.","correctAnswer":"ten"}
EOF
lh_run 0 '.openQuestion.tool=="probe"' show "$L"
page_answer '{"kind":"quiz","tool":"probe","questionText":"Binary search on 1,000 sorted items takes at most about how many comparisons?","options":[{"index":1,"label":"About 100"},{"index":2,"label":"About 10"},{"index":3,"label":"About 500"},{"index":4,"label":"I don'"'"'t know"}],"dontKnow":false,"answers":[{"index":2,"label":"About 10","value":"ten"}],"thinking":"2^10 is about 1000","confidence":70,"correct":true,"correctIndices":[2],"explanation":"Each comparison halves the range, and 2^10 = 1024, so about 10 halvings reach one item."}'
lh_run 0 '.items[0].kind=="quiz" and .items[0].answers==[{"index":2,"label":"About 10"}] and .items[0].correct==true and .items[0].confidence==70 and .items[0].thinking=="2^10 is about 1000" and .items[0].dontKnow==false' answer "$L"
cursor
lh_run 0 '.ok' say "$L" --after "$C" <<<"Right: about 10."
cursor

printf '%s\n' '{"question":"Why does binary search need the list to be sorted?","correctAnswer":"Each step compares the target with the middle item and throws away the half that cannot contain it. Only sorted order guarantees that everything in the discarded half is on the wrong side of the target."}' > "$TMP/recall.json"
lh_run 0 '.ok' recall "$L" --after "$C" --file "$TMP/recall.json"
page_answer '{"kind":"explain","tool":"recall","questionText":"Why does binary search need the list to be sorted?","dontKnow":false,"answers":[],"text":"So you can throw away the half that is on the wrong side."}'
lh_run 0 '.items[0].kind=="explain" and .items[0].text=="So you can throw away the half that is on the wrong side."' answer "$L"
cursor
lh_run 0 '.ok' say "$L" --after "$C" <<<"That matches the answer I committed."
cursor

lh_run 1 '.code=="invalid"' probe-done "$L" --after "$C" <<'EOF'
{"text":"Lead-in is refused here.","assessment":{"strands":[{"strand":"Sorted order","assessment":"Solid."}],"summary":"x"}}
EOF
lh_run 0 '.ok' probe-done "$L" --after "$C" <<'EOF'
{"assessment":{"strands":[{"strand":"Sorted order","assessment":"Solid: knows binary search needs sorted input and why."},{"strand":"Logarithms","assessment":"Floor: knows 2^10 is about 1000. Ceiling: cannot connect halving to log2 n."}],"summary":"Goal: explain why binary search takes log n steps. Start from repeated halving."}}
EOF
cursor
lh_run 0 '.phase=="plan"' show "$L"

say "7. Plan"
lh_run 1 '.code=="wrong_phase" and .phase=="plan"' probe "$L" --after "$C" <<'EOF'
{"question":"Late probe?","options":[{"label":"A","value":"a"},{"label":"B","value":"b"}],"explanation":"x","correctAnswer":"a"}
EOF
lh_run 1 '.code=="invalid" and (.problems|tostring|test("plan_init"))' quiz "$L" --after "$C" <<'EOF'
{"type":"predict","nodeId":"halving","text":"Let's start at the first node.","question":"You compare the target with the middle of 16 sorted items and it is smaller. How many items can still hold the target?","options":[{"label":"7 or 8","value":"half"},{"label":"15","value":"all-but-one"},{"label":"16","value":"all"}],"explanation":"Everything from the middle up is larger than the target, so only the lower half is left.","correctAnswer":"half"}
EOF
lh_run 0 '.ok' say "$L" --after "$C" <<'EOF'
You already know why the list must be sorted. We'll build from halving: what one comparison throws away, how many halvings reach one item, and why that count is log2 n.
EOF
cursor
lh_run 1 '.code=="invalid"' plan "$L" --after "$C" <<'EOF'
graph TD
  a --> b
  b --> a
EOF
lh_run 0 '.ok' plan "$L" --after "$C" <<'EOF'
graph TD
  sorted[Sorted order] --> halving[One comparison halves the range]
  halving --> count[Counting halvings]
  count --> logn[Why that count is log2 n]
EOF
cursor
lh_run 0 '.phase=="plan" and .plan!=null' show "$L"
lh_run 0 '.ok' ask "$L" --after "$C" <<'EOF'
{"question":"Does this plan work for you?","options":[{"label":"Yes, let's start","value":"yes"},{"label":"I'd like to change something","value":"change"}]}
EOF
page_answer '{"kind":"ask","questionText":"Does this plan work for you?","dontKnow":false,"answers":[{"index":1,"label":"Yes, let'"'"'s start","value":"yes"}]}'
lh_run 0 '.items[0].answers[0].label=="Yes, let'"'"'s start"' answer "$L"
cursor

say "8. Teach: quiz, then an answer through POST /api/chat, lh answer, lh show"
lh_run 1 '.code=="invalid" and (.problems|tostring|test("halving|logn|sorted|count"))' quiz "$L" --after "$C" <<'EOF'
{"type":"predict","nodeId":"no-such-node","question":"Which node?","options":[{"label":"A","value":"a"},{"label":"B","value":"b"}],"explanation":"x","correctAnswer":"a"}
EOF
lh_run 0 '.ok' quiz "$L" --after "$C" <<'EOF'
{"type":"predict","nodeId":"halving","text":"Let's start at the first node.","question":"You compare the target with the middle of 16 sorted items and it is smaller. How many items can still hold the target?","options":[{"label":"7 or 8","value":"half"},{"label":"15","value":"all-but-one"},{"label":"16","value":"all"}],"explanation":"Everything from the middle up is larger than the target, so only the lower half is left.","correctAnswer":"half"}
EOF
QUIZ_AFTER="$C"
lh_run 0 '.phase=="teach" and .openQuestion.tool=="quiz"' show "$L"
page_answer '{"kind":"quiz","tool":"quiz","questionType":"predict","questionText":"You compare the target with the middle of 16 sorted items and it is smaller. How many items can still hold the target?","options":[{"index":1,"label":"16"},{"index":2,"label":"7 or 8"},{"index":3,"label":"15"},{"index":4,"label":"I don'"'"'t know"}],"dontKnow":false,"answers":[{"index":3,"label":"15","value":"all-but-one"}],"confidence":50,"correct":false,"correctIndices":[2],"explanation":"Everything from the middle up is larger than the target, so only the lower half is left."}'
lh_run 0 '(.items|length)==1 and .items[0].kind=="quiz" and .items[0].correct==false and .items[0].confidence==50 and .items[0].answers==[{"index":3,"label":"15"}] and .openQuestion==null' answer "$L"
cursor
lh_run 0 '.ok' say "$L" --after "$C" <<<"Not quite: everything from the middle up is larger, so only the lower half is left."
cursor
lh_run 0 '.ok and .repeat==true' quiz "$L" --after "$QUIZ_AFTER" <<'EOF'
{"type":"predict","nodeId":"halving","text":"Let's start at the first node.","question":"You compare the target with the middle of 16 sorted items and it is smaller. How many items can still hold the target?","options":[{"label":"7 or 8","value":"half"},{"label":"15","value":"all-but-one"},{"label":"16","value":"all"}],"explanation":"Everything from the middle up is larger than the target, so only the lower half is left.","correctAnswer":"half"}
EOF
lh_run 0 '.ok' explain "$L" --after "$C" <<'EOF'
{"type":"check","nodeId":"logn","question":"In your own words, why does binary search on n items take about log2 n steps?","correctAnswer":"Each step halves the remaining range. After k steps n/2^k items remain, and the search ends when that reaches 1, so k = log2 n."}
EOF
SKIP_AFTER="$C"
call="$(curl -s "$LH_URL/api/chats/$L" | jq -r '[.messages[] | select(.role=="assistant") | .content[] | select(.type=="toolCall") | .id] | last')"
page "/api/chats/$L/dismiss" "$(jq -nc --arg t "$call" '{input:{type:"dismiss",toolCallId:$t,answer:{kind:"explain",questionText:"In your own words, why does binary search on n items take about log2 n steps?",dontKnow:false,answers:[],dismissed:true,answeredAt:(now|todate)}}}')"
lh_run 0 "(.items|length)==1 and .items[0].type==\"skip\" and .items[0].kind==\"explain\" and .items[0].toolCallId==\"$call\"" answer "$L"
cursor
lh_run 0 '.ok and .repeat==true' explain "$L" --after "$SKIP_AFTER" <<'EOF'
{"type":"check","nodeId":"logn","question":"In your own words, why does binary search on n items take about log2 n steps?","correctAnswer":"Each step halves the remaining range. After k steps n/2^k items remain, and the search ends when that reaches 1, so k = log2 n."}
EOF
lh_run 0 '.ok and (.repeat|not)' explain "$L" --after "$C" <<'EOF'
{"type":"check","nodeId":"logn","question":"In your own words, why does binary search on n items take about log2 n steps?","correctAnswer":"Each step halves the remaining range. After k steps n/2^k items remain, and the search ends when that reaches 1, so k = log2 n."}
EOF
page_answer '{"kind":"explain","tool":"explain","questionType":"check","questionText":"In your own words, why does binary search on n items take about log2 n steps?","dontKnow":false,"answers":[],"text":"Each step halves it, so you can only halve log2 n times."}'
page /api/chat "$(jq -nc --arg L "$L" '{chatId:$L, input:{type:"text", text:"can we slow down?"}}')"
lh_run 0 '(.items|length)==2 and .items[0].kind=="explain" and .items[1].type=="message" and .items[1].text=="can we slow down?"' answer "$L"
cursor
lh_run 0 '.ok' say "$L" --after "$C" <<<"Yes. You built it: each comparison halves the range, so n items need about log2 n steps."
cursor
lh_run 0 ".phase==\"teach\" and .openQuestion==null and (.items|length)==0 and .cursor==\"$C\" and (.plan|tostring|test(\"logn\")) and ([.messages[].calls[]?.tool]|index(\"probe_done\")) and ([.messages[]|select(.role==\"toolResult\")]|length)>=8" show "$L"

say "8b. A side question on the bot-run lesson is refused (ticket 36, D5)"
# The page's side-question POST (components/use-side-thread.ts), anchored
# on the Bot Teacher's last message. Refused before any model lookup: 422
# bot_run_lesson, and the chat file is unchanged.
msg="$(curl -s "$LH_URL/api/chats/$L" -H "Origin: $LH_URL" | jq -r '[.messages[] | select(.role=="assistant") | .id] | last')"
before="$(sha256sum < "$DATA/chats/$L.json")"
side="$(jq -nc --arg m "$msg" '{anchor:{messageId:$m, partId:($m + "-t0"), blockIndex:0, blockText:"halves"}, text:"Why does it halve?"}')"
printf '$ page POST /api/chats/%s/side-chats %s\n' "$L" "$side"
reply="$(curl -s -w '\n%{http_code}' -X POST "$LH_URL/api/chats/$L/side-chats" -H 'Content-Type: application/json' -H "Origin: $LH_URL" --data "$side")"
printf '%s\n' "$reply"
code="$(tail -n1 <<<"$reply")"; body="$(sed '$d' <<<"$reply")"
if [ "$code" = 422 ] && jq -e '.code=="bot_run_lesson"' >/dev/null 2>&1 <<<"$body"; then ok "side question refused: 422 bot_run_lesson"; else bad "side question: http $code, $body"; fi
retry="$(curl -s -w '\n%{http_code}' -X POST "$LH_URL/api/chats/$L/side-chats" -H 'Content-Type: application/json' -H "Origin: $LH_URL" --data '{"threadId":"side_x","retry":true}')"
printf '%s\n' "$retry"
if [ "$(tail -n1 <<<"$retry")" = 422 ] && jq -e '.code=="bot_run_lesson"' >/dev/null 2>&1 <<<"$(sed '$d' <<<"$retry")"; then ok "side retry refused: 422 bot_run_lesson"; else bad "side retry: $retry"; fi
[ "$(sha256sum < "$DATA/chats/$L.json")" = "$before" ] && ok "the chat file is unchanged" || bad "the side question changed the chat file"
lh_run 0 ".cursor==\"$C\" and (.items|length)==0" show "$L"

say "9. Other lessons: empty create, not_bot_run, bad_reply"
lh_run 0 '.ok and .existing==false and .cursor==.id and ((.items // [])|length)==0' lesson new --title "Empty" --key empty-1
E="$(jq -r .id <<<"$OUT")"
lh_run 0 '.ok' say "$E" --after "$E" <<<"Hello, where shall we start?"
model="$(curl -s -X POST "$LH_URL/api/chats" -H 'Content-Type: application/json' -H "Origin: $LH_URL" --data '{"title":"model lesson"}' | jq -r .id)"
echo "model lesson $model"
lh_run 1 '.code=="not_bot_run"' show "$model"
node -e 'const s = require("http").createServer((q, r) => { r.writeHead(404, { "Content-Type": "text/html" }); r.end("<html>not json</html>"); }).listen(0, "127.0.0.1", () => console.log(s.address().port))' > "$TMP/junk-port" 2>&1 &
JUNK_PID=$!
for _ in $(seq 1 50); do [ -s "$TMP/junk-port" ] && break; sleep 0.2; done
JPORT="$(cat "$TMP/junk-port")"
printf '$ LH_URL=http://127.0.0.1:%s lh show x\n' "$JPORT"
OUT="$(LH_URL="http://127.0.0.1:$JPORT" "${LH[@]}" show x)"; code=$?
printf '%s\n[exit %s]\n' "$OUT" "$code"
[ "$code" = 1 ] && jq -e '.code=="bad_reply"' >/dev/null <<<"$OUT" && ok "bad_reply: exit 1" || bad "bad_reply reply"

say "9b. Answers outside the page: lh submit (ticket 21)"
lh_run 0 '.ok' lesson new --title "Submit" --key submit-1 --prompt "Binary search, from my phone."
S="$(jq -r .id <<<"$OUT")"; cursor
lh_run 0 '.ok' probe "$S" --after "$C" <<'EOF'
{"question":"Binary search on 1,000 sorted items takes at most about how many comparisons?","options":[{"label":"About 10","value":"ten"},{"label":"About 100","value":"hundred"},{"label":"About 500","value":"five-hundred"}],"explanation":"Each comparison halves the range, and 2^10 = 1024, so about 10 halvings reach one item.","correctAnswer":"ten"}
EOF
cursor
code="$(curl -s -o "$TMP/card.html" -w '%{http_code}' "$LH_URL/chat/$S/card")"
[ "$code" = 200 ] && grep -q "About 10" "$TMP/card.html" && ok "card /chat/$S/card answers 200 with the question" || bad "card: http $code"
lh_run 1 '.code=="invalid" and (.problems|tostring|test("confidence")) and (.options|length)==3' submit "$S" --after "$C" <<'EOF'
{"picks":[1]}
EOF
N="$(jq -r '.options[] | select(.label=="About 10") | .number' <<<"$OUT")"
CARD_N="$(sed 's/<li /\n<li /g' "$TMP/card.html" | grep 'data-testid="card-option"' | grep '<p>About 10</p>' | sed -E 's/.*data-number="([0-9]+)".*/\1/')"
echo "card number of About 10: lh $N, card page $CARD_N"
[ -n "$N" ] && [ "$N" = "$CARD_N" ] && ok "lh submit numbers options as the card page does" || bad "lh submit's number ($N) differs from the card's ($CARD_N)"
lh_run 1 '.code=="usage"' submit "$S" --after "$C" <<'EOF'
{"picks":[null],"confidence":70}
EOF
lh_run 0 '.ok' show "$S"
[ "$(jq '[.messages[]|select(.role=="toolResult")]|length' <<<"$OUT")" = 0 ] && ok "refused submits saved nothing" || bad "a refused submit saved something"
printf '{"picks":[%s],"confidence":70,"thinking":"2^10 is about 1000, so $n$ halves to 1 in $k$ steps"}\n' "$N" > "$TMP/submit.json"
lh_run 0 ".repeat==false and .items[0].type==\"answer\" and .items[0].answers==[{\"index\":$N,\"label\":\"About 10\"}] and .items[0].correct==true and .items[0].confidence==70 and (.items[0].thinking|test(\"[$]n[$]\")) and .openQuestion==null" submit "$S" --after "$C" --file "$TMP/submit.json"
SUBMIT_CURSOR="$(jq -r .cursor <<<"$OUT")"
lh_run 0 ".repeat==true and .cursor==\"$SUBMIT_CURSOR\"" submit "$S" --after "$C" --file "$TMP/submit.json"
lh_run 0 '.ok' show "$S"
[ "$(jq '[.messages[]|select(.role=="toolResult")]|length' <<<"$OUT")" = 1 ] && ok "the retry saved nothing" || bad "the retry saved a second answer"
lh_run 1 '.code=="answered"' submit "$S" --after "$C" <<'EOF'
{"dontKnow":true}
EOF
lh_run 0 '(.items|length)==1 and .items[0].correct==true' answer "$S"
cursor
lh_run 0 '.ok' say "$S" --after "$C" <<<"Right: about 10."
cursor
lh_run 0 '.ok' recall "$S" --after "$C" <<'EOF'
{"question":"Why does binary search need the list to be sorted?","correctAnswer":"Each step compares the target with the middle item and throws away the half that cannot contain it."}
EOF
cursor
lh_run 0 '.items[0].kind=="explain" and .items[0].text=="So the half you drop cannot hold it."' submit "$S" --after "$C" <<'EOF'
{"text":"So the half you drop cannot hold it."}
EOF
cursor
lh_run 0 '.ok' say "$S" --after "$C" <<<"That matches the answer I committed."
cursor
lh_run 0 '.ok' probe "$S" --after "$C" <<'EOF'
{"question":"Which list can binary search use?","options":[{"label":"1, 3, 7, 9","value":"sorted"},{"label":"9, 1, 7, 3","value":"unsorted"}],"explanation":"Only sorted order lets each comparison rule out a half.","correctAnswer":"sorted"}
EOF
cursor
lh_run 0 '.items[0].type=="answer" and .items[0].dontKnow==true and (.items[0]|has("confidence")|not)' submit "$S" --after "$C" <<'EOF'
{"dontKnow":true}
EOF
cursor
lh_run 0 '.ok' say "$S" --after "$C" <<<"No problem; sorted order is what lets each step drop a half."
cursor
lh_run 0 '.ok' ask "$S" --after "$C" <<'EOF'
{"question":"Shall we go on?","options":[{"label":"Yes","value":"yes"},{"label":"Later","value":"later"}]}
EOF
cursor
lh_run 0 '.items[0].type=="skip" and .items[0].kind=="ask" and .openQuestion==null' submit "$S" --after "$C" <<<'{"skip":true}'
lh_run 0 '.repeat==true' submit "$S" --after "$C" <<<'{"skip":true}'

say "9c. Lesson close: the knowledge graph (reference section 7, \"Close a lesson\"; tickets 30 and 32)"
# graph_status: /api/graph/status's graphDataRevision, the number the
# lesson page's coverage ring and the graph view watch.
graph_status() { curl -s "$LH_URL/api/graph/status" -H "Origin: $LH_URL" | jq '.graphDataRevision'; }
# ring: the lesson page's coverage numbers (GET /api/chats/:id .coverage).
ring() { curl -s "$LH_URL/api/chats/$L" -H "Origin: $LH_URL" | jq -c '.coverage | {uncoveredCount, uncoveredTokens}'; }
lh_run 0 '.ok and .sessions==[]' graph sessions
# The page's Extract control and its job poll (ticket 37). On an ordinary
# lesson with no model the first answers 503 models_not_configured.
before="$(sha256sum < "$DATA/chats/$L.json")"
printf '$ page POST /api/graph/coverage/extract {"chatId":"%s"}\n' "$L"
reply="$(curl -s -w '\n%{http_code}' -X POST "$LH_URL/api/graph/coverage/extract" -H 'Content-Type: application/json' -H "Origin: $LH_URL" --data "{\"chatId\":\"$L\"}")"
printf '%s\n' "$reply"
[ "$(tail -n1 <<<"$reply")" = 200 ] && jq -e '.started==false' >/dev/null 2>&1 <<<"$(sed '$d' <<<"$reply")" && ok "the Extract control starts no extraction on a bot-run lesson" || bad "Extract control: $reply"
printf '$ page GET /api/jobs?chatId=%s\n' "$L"
reply="$(curl -s -w '\n%{http_code}' "$LH_URL/api/jobs?chatId=$L" -H "Origin: $LH_URL")"
printf '%s\n' "$reply"
[ "$(tail -n1 <<<"$reply")" = 200 ] && jq -e '.jobs==[]' >/dev/null 2>&1 <<<"$(sed '$d' <<<"$reply")" && ok "the job poll lists no job" || bad "job poll: $reply"
[ "$(sha256sum < "$DATA/chats/$L.json")" = "$before" ] && ok "the chat file is unchanged" || bad "the Extract control or the job poll changed the chat file"
REV0="$(graph_status)"; RING0="$(ring)"
echo "graphDataRevision $REV0, ring $RING0"
jq -e '.uncoveredCount > 0' >/dev/null <<<"$RING0" && ok "the ring shows unread teacher text before findings" || bad "ring before findings: $RING0"
lh_run 0 '.ok and (.batches|length)>=1 and .prompt==.batches[0].view and (.prompt|test("TEACHER \\[")) and .method.extractor.tool=="submit_findings" and (.method.extractor.instructions|test("extraction stage")) and (.method.extractor.instructions|startswith("LearnHarness does not accept chains from a Bot Teacher")) and .method.extractor.parameters.properties.chains.maxItems==0 and (.method.extractor.parameters.properties.propositions.items.properties.messageId.description|test("TEACHER")) and .method.auditor.tool=="submit_review" and (.method.auditor.instructions|test("submit_review")) and (.method.auditor.parameters.properties.links|type=="object")' extract-view "$L"
VIEW="$OUT"
jq -n '{propositions:[
	{id:"p1",name:"Halving the search range",statement:"Each comparison in binary search discards the half of the remaining sorted range that cannot hold the target.",aliases:[]},
	{id:"p2",name:"Binary search step count",statement:"Binary search on n sorted items takes about log2 n comparisons.",aliases:[]}]}' > "$TMP/drafts.json"
lh_run 0 '.ok and ([.matches[].propositionId]==["p1","p2"])' graph find --file "$TMP/drafts.json"
jq -n --argjson v "$VIEW" --slurpfile d "$TMP/drafts.json" '
	($v.batches[0].messageIds) as $ids
	| {messageIds:$ids,
	   findings:{propositions:[$d[0].propositions[0] + {messageId:$ids[0]}, $d[0].propositions[1] + {messageId:$ids[-1]}],
	             chains:[]},
	   verdicts:{links:[]}}' > "$TMP/findings.json"
echo "the same findings with a chain are refused and write nothing"
jq '.findings.chains=[{premises:["p1"],conclusion:"p2"}]' "$TMP/findings.json" > "$TMP/with-chain.json"
lh_run 1 '.ok==false and .code=="chains_not_accepted" and (.message|test("\"chains\": \\[\\]")) and (.cursor|type=="string")' findings "$L" --file "$TMP/with-chain.json"
REV_REFUSED="$(graph_status)"
[ "$REV_REFUSED" = "$REV0" ] && ok "graphDataRevision unchanged after the refused chain" || bad "graphDataRevision moved after a refusal: $REV0 -> $REV_REFUSED"
cat "$TMP/findings.json"
lh_run 0 '.ok and .merged==true and .nodes==2 and .chains==0 and .newFacts==2 and .linkedFacts==0 and .learnerLine=="This lesson added 2 new facts to your graph."' findings "$L" --file "$TMP/findings.json"
while [ "$(jq -r '.remaining // 0' <<<"$OUT")" -gt 0 ]; do
	lh_run 0 '.ok and (.batches|length)>=1' extract-view "$L" || break
	jq -n --argjson v "$OUT" '{messageIds:$v.batches[0].messageIds, findings:{propositions:[],chains:[]}, verdicts:{links:[]}}' > "$TMP/empty.json"
	lh_run 0 '.ok and .merged==true and .nodes==0' findings "$L" --file "$TMP/empty.json" || break
done
jq -e '.remaining==0 and .learnerLine=="This lesson added 2 new facts to your graph."' >/dev/null <<<"$OUT" && ok "the last findings reply carries the count line for the learner" || bad "last findings reply: $OUT"
echo "rerun the first batch's findings (a missed close run again)"
lh_run 0 '.ok and .merged==false and .alreadyRead==true and .learnerLine=="This lesson added 2 new facts to your graph."' findings "$L" --file "$TMP/findings.json"
lh_run 0 '.ok and .batches==[] and .prompt==null and (.digest|test("Binary search step count")) and (.digest|test("⇒")|not)' extract-view "$L"
printf '$ grep -c %s %s %s\n' "'\"source\":\"external\"'" "$DATA/graph/nodes.jsonl" "$DATA/graph/chains.jsonl"
tagged_nodes="$(grep -c '"source":"external"' "$DATA/graph/nodes.jsonl")"; tagged_chains="$(cat "$DATA/graph/chains.jsonl" 2>/dev/null | grep -c '"source":"external"')"
echo "tagged node lines $tagged_nodes, tagged chain lines $tagged_chains"
[ "$tagged_nodes" -ge 2 ] && [ "$tagged_chains" = 0 ] && ok "the bot's facts are tagged source external, and it wrote no chain" || bad "tagged lines: nodes $tagged_nodes, chains $tagged_chains"
lh_run 0 "[.sessions[]|select(.id==\"$L\")][0].propositions==2" graph sessions
lh_run 0 '[.propositions[].name]|index("Binary search step count")' graph propositions "$L"
REV1="$(graph_status)"; RING1="$(ring)"
echo "graphDataRevision $REV1, ring $RING1"
[ "$REV1" != "$REV0" ] && ok "graphDataRevision moved: the signal the ring and the graph view watch (the redraw itself is tests/coverage-ring-refresh.test.tsx)" || bad "graphDataRevision did not move"
jq -e '.uncoveredCount==0 and .uncoveredTokens==0' >/dev/null <<<"$RING1" && ok "the ring's numbers drained to zero" || bad "ring after findings: $RING1"

say "9d. The chat loop: two commands for each question, from probe to close, no lh show (ticket 41)"
GUIDE="$REPO/docs/external-teacher.md"
LOOP_LOG="$TMP/loop-commands.txt"
: > "$LOOP_LOG"
# loop EXPECTED_EXIT JQ_CHECK COMMAND ARGS...: lh_run, with the command logged.
loop() { echo "$3" >> "$LOOP_LOG"; lh_run "$@"; }
# guide_input KIND N: the heredoc of the guide's Nth `lh KIND` example.
guide_input() {
	awk -v start="lh $1 \"\$L\" --after \"\$C\" <<'EOF'" -v want="$2" '
		{ line = $0; sub(/^ +/, "", line) }
		on && line == "EOF" { exit }
		on { print (indent ? substr($0, indent + 1) : $0) }
		line == start && ++n == want { on = 1; indent = length($0) - length(line) }' "$GUIDE"
}
# ask_in_chat KIND N JQ_CHECK: asks the guide's Nth KIND example. The reply
# alone must hold what the chat message needs.
ask_in_chat() {
	guide_input "$1" "$2" > "$TMP/loop-in"
	[ -s "$TMP/loop-in" ] || bad "the guide has no example $2 of lh $1"
	loop 0 ".ok and (.openQuestion.options|type==\"array\") and .openQuestion.input.question != null and $3" "$1" "$S" --after "$C" --file "$TMP/loop-in"
	cursor
	printf 'chat message:\n%s\n\n%s\n%s\n' "$(jq -r .openQuestion.text <<<"$OUT")" "$(jq -r .openQuestion.input.question <<<"$OUT")" "$(jq -r '.openQuestion.options[]|"\(.number). \(.label)"' <<<"$OUT")"
}
# number_of LABEL: the number the chat message shows for LABEL.
number_of() { jq -r --arg l "$1" '.openQuestion.options[]|select(.label==$l)|.number' <<<"$OUT"; }
# saves JQ_CHECK JSON: the learner's answer.
saves() { loop 0 ".ok and .repeat==false and .openQuestion==null and (.items|length)==1 and $1" submit "$S" --after "$C" <<<"$2"; cursor; }

loop 0 '.ok and .existing==false' lesson new --title 'Binary search' --key chat-loop-1 --prompt 'I want to understand why binary search is fast.'
S="$(jq -r .id <<<"$OUT")"; cursor
ask_in_chat ask 1 '(.openQuestion.options|length)==2'
saves '.items[0].answers[0].label=="Explain why it takes log n steps"' "{\"picks\":[$(number_of 'Explain why it takes log n steps')]}"
ask_in_chat probe 1 '(.openQuestion.options|length)==3'
saves '.items[0].correct==true and .items[0].confidence==70' "{\"picks\":[$(number_of 'About 10')],\"confidence\":70}"
ask_in_chat recall 1 '.openQuestion.options==[]'
saves '.items[0].text=="So the half you drop cannot hold it."' '{"text":"So the half you drop cannot hold it."}'
guide_input probe-done 1 > "$TMP/loop-in"
loop 0 ".ok and .cursor==\"steer_probe_$S\" and (has(\"openQuestion\")|not)" probe-done "$S" --after "$C" --file "$TMP/loop-in"; cursor
guide_input plan 1 > "$TMP/loop-in"
loop 0 '.ok' plan "$S" --after "$C" --file "$TMP/loop-in"; cursor
ask_in_chat ask 2 '(.openQuestion.options|length)==2'
saves '.items[0].answers[0].index==1' '{"picks":[1]}'
QUIZ_AT="$C"
ask_in_chat quiz 1 '(.openQuestion.options|length)==3'
QUESTION="$(jq -c .openQuestion <<<"$OUT")"
echo "the quiz's reply was lost: the same command again returns the same open question"
lh_run 0 ".repeat==true and .cursor==\"$C\" and .openQuestion==$QUESTION" quiz "$S" --after "$QUIZ_AT" --file "$TMP/loop-in"
saves '.items[0].correct==true and .items[0].answers[0].label=="7 or 8"' "{\"picks\":[$(number_of '7 or 8')],\"confidence\":90,\"thinking\":\"The upper half is all bigger.\"}"
ask_in_chat explain 1 '.openQuestion.options==[]'
saves '.items[0].kind=="explain"' '{"text":"Halving 16 down to 1 takes log2 16 steps."}'
guide_input say 1 > "$TMP/loop-in"
grep -q "Each comparison halves the range" "$TMP/loop-in" && ok "the guide's closing say was read" || bad "no closing say in the guide"
loop 0 '.ok' say "$S" --after "$C" --file "$TMP/loop-in"; cursor
loop 0 '.ok and (.batches|length)==1' extract-view "$S"
VIEW="$OUT"
jq -e '(.prompt|test("Yes, sorted order is what makes a comparison useful")) and (.prompt|test("halvings leave"))' >/dev/null <<<"$VIEW" && ok "the teaching carried in the questions' text is in the extraction view" || bad "a question's text is missing from the extraction view"
jq -n '{propositions:[{id:"p1",name:"Halvings to one item",statement:"After k halvings, n items are down to n/2^k, so log2 n halvings reach one item.",aliases:[]}]}' > "$TMP/drafts.json"
loop 0 '.ok and .matches[0].propositionId=="p1" and (.matches[0]|has("id")|not)' graph find --file "$TMP/drafts.json"
jq -n --argjson v "$VIEW" --slurpfile d "$TMP/drafts.json" '($v.batches[0].messageIds) as $ids
	| {messageIds:$ids, findings:{propositions:[$d[0].propositions[0] + {messageId:$ids[-1]}], chains:[]}, verdicts:{links:[]}}' > "$TMP/findings.json"
loop 0 '.ok and .merged==true and .remaining==0 and .learnerLine=="This lesson added 1 new fact to your graph."' findings "$S" --file "$TMP/findings.json"
echo "chat message: $(jq -r .learnerLine <<<"$OUT")"
lh_run 0 '.batches==[] and .uncoveredCount==0 and (.items|length)==0' extract-view "$S"
jq -e '[.sessions[]|select(.id=="'"$S"'")][0].propositions==1' >/dev/null <<<"$("${LH[@]}" graph sessions)" && ok "the close added the one drafted fact and no other" || bad "the close added other facts"
echo "commands: $(tr '\n' ' ' < "$LOOP_LOG")"
QUESTIONS="$(grep -cE '^(ask|probe|recall|quiz|explain)$' "$LOOP_LOG")"
SUBMITS="$(grep -c '^submit$' "$LOOP_LOG")"
echo "questions $QUESTIONS, submits $SUBMITS, commands for each question $(((QUESTIONS + SUBMITS) / QUESTIONS))"
[ "$QUESTIONS" = 6 ] && [ "$SUBMITS" = 6 ] && ! grep -qE '^(show|answer)$' "$LOOP_LOG" && ok "two commands for each question, and no lh show or lh answer" || bad "the loop took more than two commands for a question"
echo "the count line saved with lh say, as the guide did before ticket 41, leaves the lesson unread again"
lh_run 0 '.ok' say "$S" --after "$C" <<<'This lesson added 1 new fact to your graph.'
lh_run 0 '(.batches|length)==1 and .uncoveredCount==1' extract-view "$S"

say "10. No model ran"
printf '$ grep -iE "agent|provider|api key|error" %s\n' "$LOG"
grep -iE "agent|provider|api key|error" "$LOG" || echo "(no matches)"
grep -qiE "turn refused|models_not_configured|Error:" "$LOG" && bad "the server log shows a model turn or an error" || ok "the server log shows no model turn and no error"

say "11. Stop the server"
stop_server && ok "nothing listens on port $PORT" || bad "the server is still running"

echo
if [ "$FAILS" = 0 ]; then echo "PASS"; else echo "FAIL: $FAILS check(s)"; fi
exit $((FAILS > 0))
