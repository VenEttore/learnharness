# 37: Merge upstream v0.9.3 in one step

Status: resolved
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

- [x] `git merge --no-ff v0.9.3`. For each conflict, record the file and the choice in the ticket.
- [x] Keep the fork's guards: the bot-run early return in chat-handler.ts, the auto-wake gate in session-core.ts, the send path in chat.tsx, `driver` and `externalKey` on chat records, the graph `source` tag, the findings route's use of the merger (src/core/graph.ts changed upstream).
- [x] List every upstream path between v0.6.1 and v0.9.3 that can call a model or continue a lesson (for example the Antigravity provider, saved-session queries, plugin agents and workers, community plugins, speech-to-text). Show that a bot-run lesson cannot reach a model through each one. Add a test for each path that needs a guard.
- [x] Report every change to the saved format of chats, graph files or settings, and whether the 0.5.0 build (the one on the box) can read them.
- [x] `lh extract-view` returns the current upstream extractor and auditor instructions, and `lh findings` accepts what they produce.
- [x] Correct docs/external-teacher.md only where this merge makes it wrong (start commands, prompt file names, tool names). Ticket 41 rewrites the guide.
- [x] Update phase-c-smoke.sh for the merged behaviour.
- [x] Run `npm audit` and list the critical and high findings with the package that brings in each one. Do not fix them.

## Check

The command in docs/agents/check.md, and `bash .scratch/external-teacher/phase-c-smoke.sh <port>` PASS. Compare failures with a clean v0.9.3 checkout on the same machine. The merge must add none.

## Comments

### 2026-12-22, sub-orchestrator: merge of v0.9.3

One merge, `git merge --no-ff v0.9.3` (0f4252e2), into 976d8d27. Each conflict and the choice:

| File | Choice |
|---|---|
| `app/chat/[id]/page.tsx` | Upstream's page, plus the `botRun` prop. |
| `components/chat.tsx` (7 hunks) | Upstream's transcript renderer. Kept: the bot-run send path (no key or model check, no wait for a turn), no side-question entry, no setup prompt. Dropped: the "Replaced by a later plan" mark. It was polish, and it cost a conflict in the renderer that upstream rewrote. |
| `components/extraction-coverage.tsx` (3) | Upstream's file. It reads the coverage again on each activity event, and `lh findings` sends one. The fork's `components/graph-data-tick.ts` is deleted. |
| `components/graph-view.tsx` | Both. Upstream's load-error check, and the fork's redraw when the graph data changes. |
| `components/question-dock.tsx` (2) | The fork's `questionDataOf`, with upstream's option letters. |
| `components/session.ts` | Both options, `botRun` and `selectedModel`. |
| `docs/plugin-api/README.md` | Generated again from the merged types. |
| `src/agent/subagents/extraction.ts` | Upstream's split into `startExtraction` and `runExtraction`. The bot-run guard moved to `startExtraction`, because the Extract control now calls that function directly. |
| `src/server/chat-handler.ts` | Upstream's imports and the bot-run import. The bot-run early return is still the first step after the record is read. |
| `src/store/chats.ts` (2) | Upstream's file, with `driver` and `externalKey` on create. D2: no chat save uses the in-place fallback. |
| `tests/chat-dev-render.test.tsx` (5) | Upstream's file. |

Changes that git did not mark as conflicts:

- D4: upstream now returns the options and their letters from `questionDisplayOptions`. The card and `lh submit` use that function. The stored answer carries `optionOrder`, as an answer from the page does.
- `components/question-card.tsx` uses upstream's new plan layout, which measures the real font. The card still hides a map with labels below 10 px.
- `lh extract-view` and `lh findings` now make batches with the learner's extraction chunk setting. Upstream 0.9.3 gives that setting to its own extractor. Before, only the factory value (4096) was in use.
- `docs/agents/check.md` raises the Node heap for the typecheck. The clean v0.9.3 checkout also stops with exit 134 at the default heap on this host.

### 2026-12-22, sub-orchestrator: paths that can call a model, v0.6.1 to v0.9.3

A code reading of all 56 routes under `app/api`, the startup hook and the timers. No provider was contacted.

| Path | What stops a bot-run lesson | Test |
|---|---|---|
| Page input, continue, retry, a wake with queued messages, compaction, extraction after a turn, teacher tools, plugin teacher tools, plugin background tools | The early return in `chat-handler.ts`. All of these run only inside a turn. | `bot-run-page-input`, `bot-run-session` |
| Automatic `continue` from the page | The `botRun` gate in `session-core.ts`. | `bot-run-lesson-page`, `bot-run-session` |
| `POST /api/graph/coverage/extract` (changed: calls `startExtraction`) | New guard position in `startExtraction`, before the provider catalog refresh. | `bot-run-extraction`, smoke step 9c |
| New: the job poll restores a lost probe handoff and wakes the teacher | New guard in `listJobs`. The early return also refuses the wake. | New `bot-run-jobs` |
| Stale-job recovery (job poll; new: the activity feed also starts it) | New guard in `recoverStaleJobs`. | New `bot-run-jobs` |
| Side questions, and the Antigravity resume inside them | The refusal in `side-chat.ts` (422 `bot_run_lesson`), before and after the wait. | `bot-run-side-questions` |
| Plugin question and problem answers, plugin question dismissal | 422 `bot_run_lesson` (D5). | `bot-run-side-questions`, `bot-run-page-input` |
| Antigravity, Claude Code, ChatGPT and direct API engines | They run only when a path above starts them. | Same tests |
| Saved-session queries (`query_sessions`, `grep_sessions`) | They call no model. Only a model turn can use them. | None needed |
| Community plugin catalog, remote model catalog, STT settings routes | They call no model. The model catalog reads metadata from pi.dev at startup, with or without a bot-run lesson. | None needed |

Two groups have no lesson id, so no lesson guard can apply. A bot-run lesson does not start them:

- Notes import (`POST /api/graph/import`) and plugin services (`inference`, `agents`, `workers`). A person imports a file or uses a plugin. No plugin in this repo calls these services on its own.
- Dictation (`/api/stt/*`). The learner presses the microphone, and a speech model writes the text into the box. The fork had this before the merge. New in 0.9.3: OpenAI, Groq, a custom server and a local model. With no key, dictation does not run. It is input, not teaching, so it stays.

### 2026-12-22, sub-orchestrator: saved formats

0.5.0 is the build on the box. No format changed its version between 0.6.1 and 0.9.3.

| File | Change | Can 0.5.0 read it |
|---|---|---|
| `chats/<id>.json` | The version went from 1 to 2 in 0.6.x. A file gets version 2 when 0.9.3 saves it. New fields: `sideChats`, answer `images`, and in 0.9.x `optionOrder`, `cliContextUsed`, `antigravityResume`. | No. 0.5.0 hides the lesson from the list and refuses to save it. The file stays on disk. |
| `chats/<id>.json` that 0.9.3 did not save | None. | Yes. |
| `graph/*.jsonl`, `positions.json`, sources | No change. | Yes. |
| `settings.json` | New keys: theme, colors, transcript width, compact list, expand by default, dictation engine, `sideQuestion` role, worker concurrency, DeepSeek search. | Yes. The next save by 0.5.0 removes the new keys. |
| `auth.json` | New object value `LH_CUSTOM_STT_AUTH`, and new Qwen plan names. | Yes. The next key save by 0.5.0 removes the object value. |
| `jobs/<id>.json` | New kind `plugin`, new delivery kind `failure`, new result fields. | Yes. Plugin jobs end in an error. A bot-run lesson has no jobs. |
| `plugins/<id>/agents`, `plugins/<id>/tasks`, `themes/`, `model-catalog.json`, `dictation/models/` | New files. | Ignored. |

0.9.3 reads all older files. A rollback on the box needs the backup of the data folder from before the update (guide, "Updating"). Each lesson that 0.9.3 saved is hidden in 0.5.0 without it.

### 2026-12-22, sub-orchestrator: npm audit, critical and high

The merged tree and the clean v0.9.3 checkout report the same totals: 2 critical, 16 high. The fork adds none. Without development packages: 0 critical, 10 high.

| Severity | Package | Brought in by | Used at run time |
|---|---|---|---|
| critical | `shell-quote`, `concurrently` | `concurrently` (direct) | No |
| high | `plist`, `@electron/osx-sign`, `@electron/universal`, `app-builder-lib` | `electron-builder` | No |
| high | `tar` | `electron-builder` (`app-builder-lib`, `node-gyp`) | No |
| high | `brace-expansion` | `eslint`, `eslint-plugin-import`, `typescript-eslint` | No |
| high | `domutils`, `htmlparser2`, `linkedom` | `linkedom` (direct) | Yes |
| high | `parse5`, `hast-util-raw`, `hast-util-from-html` | `streamdown`, `@streamdown/math` | Yes |
| high | `es-toolkit` | `streamdown` (`mermaid`) | Yes |
| high | `zod`, `chromium-bidi`, `puppeteer-core` | `puppeteer-core` (direct) | Yes |

The plugin folders have their own lock files. None has a critical finding. High: `ws` in `coding-questions`, `drawing-pad`, `rich-code-blocks` and `ui-showcase` (from `puppeteer-core` and `@earendil-works/pi-ai`); `parse5`, `jsdom`, `domutils` and `css-select` in `rich-code-blocks` (from `isomorphic-tikzjax`); the `linkedom` and `puppeteer-core` groups again in `ui-showcase`.

### 2026-12-22, sub-orchestrator: code-review round 1 pass 1 on c28cd013: passed

Seats: Standards and Spec, both SWE-2.1 (thought level high). Change size: too large to read in one sitting (900 files). A split is not possible, because the ticket is one upstream merge. The seats reviewed the lines that differ from both parents.

- Standards: 0 hard violations, 2 judgement calls.
  - The check for a bot-run lesson was written out in two places in `src/server/jobs.ts`. Fixed: `jobs.ts` now calls `isBotRun` (mechanism: repeated-bot-run-check). `extraction.ts` keeps its own check, because agent code does not import server code.
  - The extraction guard returns the status `nothing_uncovered` for a lesson that has unread text. Kept. A new status needs edits to upstream's type and route, and the route's answer (`started: false`) is true.
- Spec: 0 findings.

Full suite at c28cd013: 7256 tests, 7227 pass, 25 fail, 4 skipped. Clean v0.9.3 on this host: 6933 tests, 6904 pass, 25 fail, 4 skipped. The two lists of failures are the same (`check-baseline.txt`). One run each. With each of the three new or moved guards removed in turn, its test fails.

### 2026-12-23, sub-orchestrator: interrogate round 1 on 8e7bb9e1

Act On: empty. The loop ends here. Counts: real-use 0, edge 2, doc 0, self-inflicted 0. Cuts 0. Dropped 0.

Seats not run: B. Its primary (opencode-go DeepSeek V4.1 Flash) is unavailable until 2026-12-25. Seat B ran on its fallback, Cursor DeepSeek V4.1 Flash.

- A, callers and routes (Cursor Grok 4.7): 0 findings.
- B, test oracle (fallback): 2 findings, both below the bar. The code is correct, but no test guarded it.
- C, guards against a model call (Claude Haiku 5.5): 0 findings. 170 bot-run cases started no engine. 31 control cases reached the engine. Its control for plugin job recovery was inconclusive. `bot-run-jobs` covers the bot-run side of that path.
- D, full lessons and older saved data (SWE-2.1): 0 findings. It ran a full lesson and the refusals through `lh`. It continued lessons that 0.5.0 and 0.6.1 had saved. It then opened the same data in 0.5.0 and 0.6.1. The results agree with the format table above.

Fixes:

- Fixed: a test now fails when a bot-run lesson needs an available model before it sends text (mechanism: untested-page-gate-model).
- Fixed: a test now fails when the toolbar on selected text offers a side question in a bot-run lesson (mechanism: untested-page-gate-side-action).

Both tests are in `tests/render-bot-run-gates.test.tsx`. Each has a control with an ordinary lesson. With each gate removed in turn, only its test fails.

Seat D's probes are in `.scratch/external-teacher/37/probes/`. Their root path was changed after the run, and they were not run again. They read a server port and data folders from `.seat-tmp` in the checkout. All seat worktrees and branches are gone, and the seat threads are archived. `seat-audit check` still lists the two code-review worktrees and the clean v0.9.3 worktree, which this thread removed, and build output from this thread's own runs.

### Shipped 2026-12-23

Completed:

- One merge of upstream v0.9.3 (80f0d287). The entries above give each conflict, each model-call path, each saved-format change and the npm audit list.
- LearnHarness makes no model call for a bot-run lesson. Three guards moved or are new: `startExtraction`, `recoverStaleJobs` and `listJobs`. Each has a test that fails without it.
- The two bot-run gates in the chat view that had no test now have one.
- D1, D2, D4 and D5 are kept. The Next.js `agentUpgrade` setting is unchanged.

Deferred:

- Ticket 40: the page for a damaged record, and the error banner.
- Ticket 41: the guide rewrite and the `lh` reply changes. Also for 41: when the learner sends only an image from the lesson page, the bot receives empty text.
- Ticket 42, the bench on the box:
  - Make a backup of the data folder before the update. 0.5.0 cannot read a lesson that 0.9.3 saved.
  - Look at the card and the lesson page in a real browser and on a phone. This host has no browser, so the text measurement on the card ran only with fake sizes.
  - `npm run typecheck` needs a 4 GB Node.js heap here. `npm run build` was not run. It can need a larger heap on a small box.
- The npm audit findings are listed and not fixed.
- No follow-up ticket is necessary. Numbers 43 to 45 are not used.

Verified on 8b7afedf (linuxdev, Node.js 22.23.4, one run each). Only this ticket file changed after that commit.

- `npm run typecheck` (4 GB heap) and `npm run lint`: exit 0.
- Full suite, `--test-concurrency=2`: 7260 tests, 7231 pass, 25 fail, 4 skipped. The failures are the same as on a clean v0.9.3 checkout (`check-baseline.txt`). The merge adds none. Most of them need a SQLite function that Node.js 22.23.4 does not have. Bot-run lessons do not use it.
- `phase-c-smoke.sh 3127`: PASS, 125 ok, 0 failures. It ran on `next dev` with a throwaway data folder and no sign-in.
- Not tested: a real Grok Bot, a real browser, Windows, and a production build.
