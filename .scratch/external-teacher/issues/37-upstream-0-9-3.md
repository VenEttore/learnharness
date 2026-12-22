# 37: Merge upstream v0.9.3 in one step

Status: claimed
Blocked by: 36
Risk: pre-release
Gate: none (ticket 42 benches it)
Host: linuxdev
Touches: unknown

Matt decided on 2026-12-22 to replace steps 3 and 4 (v0.7.0, upstream/main) with one merge of the v0.9.3 release tag. After this ticket, the fork merges upstream only for a security fix or a feature Matt asks for.

A trial merge of the ticket 36 tip with v0.9.3 has 25 conflict hunks in 11 files: app/chat/[id]/page.tsx (1), components/chat.tsx (7), components/extraction-coverage.tsx (3), components/graph-view.tsx (1), components/question-dock.tsx (2), components/session.ts (1), docs/plugin-api/README.md (1, generated), src/agent/subagents/extraction.ts (1), src/server/chat-handler.ts (1), src/store/chats.ts (2), tests/chat-dev-render.test.tsx (5).

The main use of this fork is a learner who talks to a Grok Bot in the bot's own chat. The lesson page is secondary. Where a fork edit to a page file is only polish and costs a conflict, prefer upstream's version, and say so in the ticket.

Settled decisions:
- ADR 0001: a Bot Teacher writes native records through the external routes. LearnHarness makes no model call for a bot-run lesson.
- D2: chat saves keep the whole-file promise. Upstream's Windows in-place fallback stays off for chat saves. Upstream 0.9.x also has code that requires an atomic rename for native turns. Keep the fork's stricter rule for every chat save.
- D4: one shuffle function. `lh submit` (`questionDataOf`) calls upstream's `questionDisplayOptions`, so the page, the card and `lh` number options the same way.
- D5: side questions, plugin questions and plugin problems are refused in a bot-run lesson with 422 `bot_run_lesson`, before any model call.
- Next.js `agentUpgrade` stays at its default.

## Work

- [ ] `git merge --no-ff v0.9.3`. For each conflict, record the file and the choice in the ticket.
- [ ] Keep the fork's guards: the bot-run early return in chat-handler.ts, the auto-wake gate in session-core.ts, the send path in chat.tsx, `driver` and `externalKey` on chat records, the graph `source` tag, the findings route's use of the merger (src/core/graph.ts changed upstream).
- [ ] List every upstream path between v0.6.1 and v0.9.3 that can call a model or continue a lesson (for example the Antigravity provider, saved-session queries, plugin agents and workers, community plugins, speech-to-text). Show that a bot-run lesson cannot reach a model through each one. Add a test for each path that needs a guard.
- [ ] Report every change to the saved format of chats, graph files or settings, and whether the 0.5.0 build (the one on the box) can read them.
- [ ] `lh extract-view` returns the current upstream extractor and auditor instructions, and `lh findings` accepts what they produce.
- [ ] Correct docs/external-teacher.md only where this merge makes it wrong (start commands, prompt file names, tool names). Ticket 41 rewrites the guide.
- [ ] Update phase-c-smoke.sh for the merged behaviour.
- [ ] Run `npm audit` and list the critical and high findings with the package that brings in each one. Do not fix them.

## Check

The command in docs/agents/check.md, and `bash .scratch/external-teacher/phase-c-smoke.sh <port>` PASS. Compare failures with a clean v0.9.3 checkout on the same machine. The merge must add none.

## Comments
