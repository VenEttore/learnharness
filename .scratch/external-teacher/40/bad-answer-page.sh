#!/usr/bin/env bash
# Ticket 40: the lesson page of a stored answer whose `options` is "oops",
# on a real `next dev` with a throwaway data folder. It checks the page with
# the working tree, then with chat.tsx from BASE (the control), and then
# restores chat.tsx. It also sends the bad answer, and a list as the answer,
# to a second, open question.
# It stops only the server it started, by PID, and fails if the port still
# has a listener after that. Runs on Linux and in Git Bash on Windows.
# Run it from a clean checkout. Delete .next/dev after it: a smoke run on the
# cache it left aborted in Turbopack once. Usage: bash .../40/bad-answer-page.sh PORT BASE
set -u
cd "$(dirname "$0")/../../.." || exit 1
PORT="$1"; BASE="$2"; URL="http://127.0.0.1:$PORT"; FAILS=0
if ! git diff --quiet -- components/chat.tsx; then echo "chat.tsx has uncommitted edits"; exit 1; fi
case "$(uname -s)" in MINGW* | MSYS* | CYGWIN*) WINDOWS=1 ;; *) WINDOWS=0 ;; esac
# The next three functions are copies of the ones in ../phase-c-smoke.sh.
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
busy="$(listeners "$PORT")" || { echo "the listeners cannot be read; nothing was started"; exit 1; }
if [ -n "$busy" ]; then echo "port $PORT is busy: $busy"; exit 1; fi
TMP="$(mktemp -d)"; mkdir -p "$TMP/data" "$TMP/auth"
export LH_DATA_DIR="$TMP/data" LH_AUTH_FILE="$TMP/auth/auth.json" LH_IGNORE_ENV_KEYS=1
unset LH_DESKTOP_SERVER LH_DESKTOP_API_SECRET ANTHROPIC_AUTH_TOKEN ANTHROPIC_OAUTH_TOKEN AZURE_OPENAI_API_KEY GOOGLE_CLOUD_API_KEY CLOUDFLARE_API_KEY COPILOT_GITHUB_TOKEN
SERVER_PID=""
cleanup() {
	local stopped=0
	stop_server || stopped=1
	git checkout -q -- components/chat.tsx AGENTS.md
	[ "$stopped" = 0 ] || { echo "FAIL: the server is still running"; exit 1; }
}
trap cleanup EXIT
check() { if [ "$2" = "$3" ]; then echo "ok: $1 ($2)"; else echo "FAIL: $1: got $2, want $3"; FAILS=$((FAILS + 1)); fi; }

read -r BAD OPEN < <(npx tsx .scratch/external-teacher/40/seed-bad-answer.ts)
echo "commit $(git rev-parse HEAD), base $BASE, data $TMP, lessons $BAD $OPEN"
npx next dev -H 127.0.0.1 -p "$PORT" > "$TMP/server.log" 2>&1 &
SERVER_PID=$!
for _ in $(seq 60); do curl -s -o /dev/null "$URL/api/chats" && break; sleep 1; done

page() { curl -s -o "$TMP/page.html" -w '%{http_code}' "$URL/chat/$BAD"; }
check "page of the bad record" "$(page)" 200
check "the text after the bad record is on the page" "$(grep -c 'Next, composites' "$TMP/page.html" | sed 's/^[1-9].*/yes/')" yes

BODY="{\"chatId\":\"$OPEN\",\"input\":{\"type\":\"answer\",\"toolCallId\":\"p1\",\"answer\":{\"kind\":\"quiz\",\"questionText\":\"q\",\"dontKnow\":false,\"answers\":[],\"options\":\"oops\",\"answeredAt\":\"2026-12-23T00:00:00Z\"}}}"
check "the same bad answer on an open question" "$(curl -s -o "$TMP/reply" -w '%{http_code}' -X POST "$URL/api/chat" -H "Origin: $URL" -H 'Content-Type: application/json' --data "$BODY")" 400
cat "$TMP/reply"; echo
LIST="{\"chatId\":\"$OPEN\",\"input\":{\"type\":\"answer\",\"toolCallId\":\"p1\",\"answer\":[{\"index\":2,\"label\":\"Seven\",\"value\":\"7\"}]}}"
check "a list as the answer" "$(curl -s -o "$TMP/reply" -w '%{http_code}' -X POST "$URL/api/chat" -H "Origin: $URL" -H 'Content-Type: application/json' --data "$LIST")" 400
cat "$TMP/reply"; echo

MSYS_NO_PATHCONV=1 git show "$BASE:components/chat.tsx" > components/chat.tsx
sleep 5
check "control: the page with $BASE's chat.tsx" "$(page)" 500
grep -m1 -E "TypeError" "$TMP/server.log"
if [ "$FAILS" = 0 ]; then echo PASS; else echo "FAIL $FAILS"; exit 1; fi
