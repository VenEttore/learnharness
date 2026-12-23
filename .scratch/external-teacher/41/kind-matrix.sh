#!/usr/bin/env bash
# Prints what each question kind and each answer form returns, from a running
# LearnHarness. Use it to check a general statement in docs/external-teacher*.md
# against every kind. Usage: LH_URL=http://127.0.0.1:<port> kind-matrix.sh
# The server must use throwaway data.
set -u
: "${LH_URL:?set LH_URL to a server with throwaway data}"; export LH_URL
# jq for Windows ends each line with CRLF; -b makes it LF.
case "$(uname -s)" in MINGW* | MSYS* | CYGWIN*) jq() { command jq -b "$@"; } ;; esac
lh() { node "$(dirname "$0")/../../../scripts/lh.mjs" "$@"; }
S="$(date +%s)"
Q='"question":"Q?"'; O='"options":[{"label":"one","value":"a"},{"label":"two","value":"b"}]'
G='"explanation":"e","correctAnswer":"a"'; T='"type":"check","nodeId":"n1"'
new() { L=$(lh lesson new --title "m $1" --key "m-$S-$1" | jq -r .id); C=$L; }
turn() { local r; r=$(lh "$1" "$L" --after "$C" <<<"$2"); C=$(jq -r '.cursor // empty' <<<"$r"); jq -r --arg k "$3" '"turn   \($k): reply=\(keys|join(",")) input=\(.openQuestion.input|if .==null then "-" else (keys|join(",")) end) options=\(.openQuestion.options|if .==null then "-" else length end)"' <<<"$r"; }
ans() { local r; r=$(lh submit "$L" --after "$C" <<<"$1"); C=$(jq -r '.cursor // empty' <<<"$r"); jq -r --arg a "$1" '"answer \($a): ok=\(.ok) code=\(.code // "-") item=\((.items // [])[0]|if .==null then "-" else (keys|join(",")) end) correct=\((.items // [])[0].correct)"' <<<"$r"; }
teach() { turn probe-done '{"assessment":{"strands":[{"strand":"s","assessment":"a"}],"summary":"s"}}' probe-done; turn plan 'graph TD
  n1[One] --> n2[Two]' plan; }
new ask; turn say 'Hello.' say
turn ask "{$Q,$O}" "ask+options"; ans '{"picks":[1]}'
turn ask "{$Q,$O,\"text\":\"t\"}" "ask+options"; ans '{"other":"mine"}'
turn ask "{$Q}" "ask typed"; ans '{"text":"mine"}'
turn ask "{$Q}" "ask typed"; ans '{"skip":true}'
new probe
turn probe "{$Q,$O,$G}" probe; ans '{"picks":[1],"confidence":70}'
turn probe "{$Q,$O,$G,\"text\":\"2\"}" probe; ans '{"picks":[1]}'
C2=$C; echo "cursor after invalid: ${C:-none}"
ans '{"dontKnow":true}'
turn recall "{$Q,\"correctAnswer\":\"x\"}" recall; ans '{"text":"mine"}'
teach
turn quiz "{$T,$Q,$O,$G}" quiz; ans '{"picks":[2],"confidence":30,"thinking":"why"}'
turn explain "{$T,$Q,\"correctAnswer\":\"x\"}" explain; ans '{"text":"mine"}'
turn say 'Moved on.' say
echo "submit at the newest cursor after moving on:"; ans '{"text":"late"}'
echo "wrong phase, bad after, invalid turn, ask with correctAnswer:"
lh probe "$L" --after "$C" <<<"{$Q,$O,$G}" | jq -c 'del(.items)'
lh say "$L" --after nope <<<'x' | jq -c 'del(.items)'
lh quiz "$L" --after "$C" <<<"{$Q}" | jq -c 'del(.items)'
lh ask "$L" --after "$C" <<<"{$Q,$O,\"correctAnswer\":\"a\"}" | jq -c 'del(.items)'
