#!/usr/bin/env bash
# Ticket 40: the lesson page of a stored answer whose `options` is "oops",
# on a real `next dev` with a throwaway data folder. It checks the page with
# the working tree, then with chat.tsx from BASE (the control), and then
# restores chat.tsx. It also sends the bad answer to a second, open question.
# Run it from a clean checkout. Delete .next/dev after it: a smoke run on the
# cache it left aborted in Turbopack once. Usage: bash .../40/bad-answer-page.sh PORT BASE
set -u
cd "$(dirname "$0")/../../.." || exit 1
PORT="$1"; BASE="$2"; URL="http://127.0.0.1:$PORT"; FAILS=0
if ! git diff --quiet -- components/chat.tsx; then echo "chat.tsx has uncommitted edits"; exit 1; fi
if ss -ltn | grep -q "[:.]$PORT "; then echo "port $PORT is busy"; exit 1; fi
TMP="$(mktemp -d)"; mkdir -p "$TMP/data" "$TMP/auth"
export LH_DATA_DIR="$TMP/data" LH_AUTH_FILE="$TMP/auth/auth.json" LH_IGNORE_ENV_KEYS=1
unset LH_DESKTOP_SERVER LH_DESKTOP_API_SECRET ANTHROPIC_AUTH_TOKEN ANTHROPIC_OAUTH_TOKEN AZURE_OPENAI_API_KEY GOOGLE_CLOUD_API_KEY CLOUDFLARE_API_KEY COPILOT_GITHUB_TOKEN
kill_tree() { local c; for c in $(ps -o pid= --ppid "$1"); do kill_tree "$c"; done; kill "$1" 2>/dev/null; }
SERVER=""
trap 'if [ -n "$SERVER" ]; then kill_tree "$SERVER"; fi; git checkout -q -- components/chat.tsx AGENTS.md' EXIT
check() { if [ "$2" = "$3" ]; then echo "ok: $1 ($2)"; else echo "FAIL: $1: got $2, want $3"; FAILS=$((FAILS + 1)); fi; }

read -r BAD OPEN < <(npx tsx .scratch/external-teacher/40/seed-bad-answer.ts)
echo "commit $(git rev-parse HEAD), base $BASE, data $TMP, lessons $BAD $OPEN"
npx next dev -H 127.0.0.1 -p "$PORT" > "$TMP/server.log" 2>&1 &
SERVER=$!
for _ in $(seq 60); do curl -s -o /dev/null "$URL/api/chats" && break; sleep 1; done

page() { curl -s -o "$TMP/page.html" -w '%{http_code}' "$URL/chat/$BAD"; }
check "page of the bad record" "$(page)" 200
check "the text after the bad record is on the page" "$(grep -c 'Next, composites' "$TMP/page.html" | sed 's/^[1-9].*/yes/')" yes

BODY="{\"chatId\":\"$OPEN\",\"input\":{\"type\":\"answer\",\"toolCallId\":\"p1\",\"answer\":{\"kind\":\"quiz\",\"questionText\":\"q\",\"dontKnow\":false,\"answers\":[],\"options\":\"oops\",\"answeredAt\":\"2026-12-23T00:00:00Z\"}}}"
check "the same bad answer on an open question" "$(curl -s -o "$TMP/reply" -w '%{http_code}' -X POST "$URL/api/chat" -H "Origin: $URL" -H 'Content-Type: application/json' --data "$BODY")" 400
cat "$TMP/reply"; echo

git show "$BASE:components/chat.tsx" > components/chat.tsx
sleep 5
check "control: the page with $BASE's chat.tsx" "$(page)" 500
grep -m1 -E "TypeError" "$TMP/server.log"
if [ "$FAILS" = 0 ]; then echo PASS; else echo "FAIL $FAILS"; exit 1; fi
