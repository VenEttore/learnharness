#!/usr/bin/env bash
# The part of the repo check that covers the fork: every test file that names
# bot-run lessons, lh, the question card, the bot's graph routes or the stores
# the fork guards. The full check takes 21 to 35 minutes on ATHENA; the
# sub-orchestrator runs it and records the result in the ticket.
# Needs `npm ci` and `npm run plugins:setup` first.
set -u
cd "$(dirname "$0")/../../.." || exit 9
export NODE_ENV=test
node node_modules/tsx/dist/cli.mjs --test --test-concurrency=2 \
	tests/bot-run-*.test.ts tests/bot-run-*.test.tsx tests/lh-*.test.ts \
	tests/graph-reads.test.ts tests/graph-findings.test.ts \
	tests/question-card-*.test.ts tests/question-card-*.test.tsx \
	tests/render-bot-run-lesson.test.tsx tests/coverage-ring-refresh.test.tsx \
	tests/store-writes-atomic.test.ts tests/antigravity-resume-store.test.ts \
	tests/teaching-tool-results.test.ts tests/option-letters.test.ts
