#!/usr/bin/env bash
# Ticket 40: ../41/seat-check.sh (the fork's part of the repo check) and the
# other test files of this ticket. Needs `npm ci` and `npm run plugins:setup`.
set -u
cd "$(dirname "$0")/../../.." || exit 9
export NODE_ENV=test
node node_modules/tsx/dist/cli.mjs --test --test-concurrency=2 \
	tests/answer-shape.test.tsx tests/session-core.test.ts tests/retry-failed-turn.test.ts \
	tests/native-input-images.test.ts tests/answer-authored-text.test.ts < /dev/null || exit 1
bash .scratch/external-teacher/41/seat-check.sh < /dev/null
