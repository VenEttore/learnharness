# 41: Make the bot's chat the main path

Status: resolved
Blocked by: 37
Risk: pre-release
Gate: none (ticket 42 benches it)
Host: ATHENA (Matt, 2026-12-23)
Touches: src/server/bot-run.ts, scripts/lh.mjs, docs/external-teacher.md, docs/external-teacher-reference.md (new), README.md (fork section), src/server/graph-findings.ts if the close needs it, phase-c-smoke.sh, tests for these

Matt uses a Grok Bot's own chat as the interface to LearnHarness (2026-12-22, item 23 option A). The lesson page is for diagrams, for looking back, and for a learner who asks for it. Today the page is the first path in the guide. For each question the bot runs a turn command, then `lh show` for the option order (which returns every message in the lesson), then `lh submit`, then `lh say`.

**What to build:** the bot needs two commands for each question in the normal loop: one turn that carries the feedback, the teaching text and the next question, and one `lh submit`.

- [x] The reply to a turn that opens a question (`ask`, `probe`, `recall`, `quiz`, `explain`) carries `openQuestion`, with the shape that `lh show` and `lh answer` return: the numbered `options` in the learner's order, `input` and `toolCallId`. A repeat reply carries it too while that question is open. Existing fields do not change.
- [x] `openQuestion.input` carries `correctAnswer` and the authored order. Keep it, because the bot grades with it. The guide's chat script uses only `options` for what the learner sees.
- [x] Check that a question's `text` field takes full feedback and teaching text (Markdown, math, several paragraphs), and that the lesson page, the card and `lh extract-view` show or read it the same as a `say`. If one does not, fix it or say in the guide when a separate `say` is needed.
- [x] Rewrite docs/external-teacher.md as a short chat script. Aim for 2,000 words or fewer. It covers: start or check the server; create or resume a lesson; the loop above with one worked example for each kind; what goes in the chat message (lead-in, question, options and widget together, math as `\( \)`, no hint before the confidence, "I don't know", reasoning, silent save); when to send a card screenshot or a plan; close the lesson; where to look when a command is refused. Chat is the default. The bot does not ask the learner to choose a mode. The page is offered when the learner asks for it or a diagram needs it.
- [x] Move the rest, with no fact lost, to docs/external-teacher-reference.md: the refusal tables, the Takeover path, recovery, shell quoting, the tool-name map, graph commands and findings format. The chat script links to the section it needs. `lh`'s unreachable reply still names docs/external-teacher.md.
- [x] Close order (from ticket 40): the learner line, sent after `remaining` is 0, is new teacher text, so `remaining` becomes 1. Fix the order or the instruction so that a close ends with nothing unread and no invented facts. Check it against the real route.
- [x] Wording (from ticket 40): `lh graph find` matches carry `propositionId`, not `id`. `probe-done` returns a cursor of the form `steer_probe_<id>`, not a message id.
- [x] From ticket 37: when the learner sends only an image from the lesson page, the bot receives empty text. Make the item say that an image was sent and that the bot must look at the page, or refuse the image in a bot-run lesson with a clear message. Choose the smaller change.
- [x] Update the README's fork section to say that chat is the main path.
- [x] Smoke: one scripted lesson that uses only the two-command loop, from probe to close, and never calls `lh show`.

Use writing-for-agents for the guide.

## Check

The command in docs/agents/check.md, and `bash .scratch/external-teacher/phase-c-smoke.sh <port>` PASS. Report the word count of the guide before and after, and the number of commands for each question in the smoke lesson.

## Comments

### 2026-12-23, sub-orchestrator: built, guide simulated

Built at da8a0c05, with guide fixes from the simulation after it.

- A reply to a turn that asks a question carries `openQuestion`. A repeat reply carries it while that question is open.
- A question's `text` needed no fix. The page, the card and `lh extract-view` treat it as they treat a `say`, and tests now hold that.
- Images: the item says how many images came, and that the bot must look at the lesson page. This was smaller than a refusal.
- Close order: closing `lh say`, `lh extract-view`, `lh graph find`, `lh findings` until `remaining` is 0, then the learner line in chat only. The learner line is not saved, because each `say` is new teacher text. No code changed for this. The smoke checks it on the real route, and also shows that a saved learner line leaves the lesson unread.
- Text changed or dropped from the old guide: see "Old guide text changed or dropped on purpose" in `.scratch/external-teacher/41/round-1-brief.md`.
- The simulation, what tripped the agent, and the answers: `.scratch/external-teacher/41/simulation.md`. It was a simulation, not a Grok Bot.
- Check at da8a0c05 plus guide edits: typecheck and lint exit 0. Tests: 7268, 7239 pass, 25 fail, 4 skipped. The 22 failing names are all in check-baseline.txt.

### 2026-12-23, sub-orchestrator: code-review round 1 pass 1 on 39236cef: failed

Standards (SWE-2.1): 5 findings, 3 hard. Spec (SWE-2.1): 0 findings. Its comparison of the old guide with the new guide and the reference found no lost fact. Change size: about 1,120 lines, most of it documentation that moved.

- Fixed: the guide made general statements that hold only for some commands. They were: every reply has a cursor, every answer has `correct` and `thinking`, `unread_input` is only typed text, LearnHarness shuffles all options. A read of the full guide against the reference found two more, and they are fixed too: a refusal saves nothing (a graph write can fail in part), and a repeat reply always has the open question. (mechanism: guide-general-statement)
- Fixed: the guide's section 5 gave port 3000 with no note for another port. (mechanism: guide-fixed-port)

### 2026-12-23, sub-orchestrator: code-review round 1 pass 2 on c13b9904: failed

Standards (SWE-2.1): 4 findings, all hard. Spec (SWE-2.1): 0 findings.

- Fixed: the guide and the reference said that `correctAnswer` and `correct` are in every question and every answer, and gave one recovery for `bad_after` and `no_open_question`. Each statement now names the kinds or the code that it holds for. (mechanism: guide-general-statement)

### Diagnosis 2026-12-23: guide statements that hold only for some kinds

(mechanism: guide-general-statement)

Shared premise: a sentence written for the main case, a `quiz` with a pick, is true for each kind. The pass 1 fix corrected the sentences that the reviewer named and compared the rest with the reference. The reference had the same error, because part of it came from the old guide with no change. So the comparison could not find it.

Test: `.scratch/external-teacher/41/kind-matrix.sh` runs each turn kind and each answer form on a live server and prints the fields of the reply. It is the source, not the reference. Results (1 run, all values are fixed by code):

| what | true for | not true for |
|---|---|---|
| reply has `openQuestion` | `ask`, `probe`, `recall`, `quiz`, `explain` | `say`, `probe-done`, `plan` |
| `openQuestion.input` has `correctAnswer` | `probe`, `recall`, `quiz`, `explain` | `ask` (a turn with it is `invalid`) |
| `options` is `[]` | `recall`, `explain`, `ask` without options | `probe`, `quiz`, `ask` with options |
| options are shuffled | `probe`, `quiz` | `ask` |
| answer item has `correct` | `probe`, `quiz` ("I don't know" gives `false`) | `ask`, `recall`, `explain`, a skip |
| answer item has `confidence` | `probe`, `quiz` with a pick | all other answers |
| answer item has `thinking` | an answer where the learner gave it | all other answers |
| the newest cursor cures the refusal | `bad_after` | `no_open_question` after a later turn |
| reply has `cursor` | replies from LearnHarness about this lesson | replies that `lh` makes, `not_found` |

Then each sentence with "every", "always", "never", "all", "any", "only", "nothing" or "no", and each sentence about a reply field, was compared with this table: all of the guide, and sections 2 to 5 of the reference. This found one more: the reference told the bot to set `C` after each reply. The new sentences of this fix were compared with the table too.

### 2026-12-23, sub-orchestrator: code-review round 1 pass 3 on 87ca6d26: failed

Standards (SWE-2.1): 2 findings, both hard. Spec (SWE-2.1): 0 findings.

- Fixed: the new sentence about `openQuestion.input` said that it has `explanation` and `correctAnswer`. An `ask` has none of them, and a `recall` or `explain` has no `explanation`. The guide now says that it can hold the answer. The refusal table for `lh submit` in the reference still had one recovery for `bad_after` and `no_open_question`. It now has a row for each. (mechanism: guide-general-statement)

The Diagnosis said that the new sentences were compared with the table. That comparison missed `explanation`, because the table had no row for it. `kind-matrix.sh` now prints all the fields of `openQuestion.input`: `probe` and `quiz` have `explanation` and `correctAnswer`, `recall` and `explain` have `correctAnswer` only, `ask` has none of them.

Three passes failed, so the interrogate round is next, with these findings in its brief.

### 2026-12-23, sub-orchestrator: moved to ATHENA (Windows), test tools changed before the seats

The integration tip 13c22d04 is merged. No product code changed.

- `phase-c-smoke.sh` on Git Bash. It stops the server's Windows process tree (`/proc/<pid>/winpid`, then `taskkill //T //F`), and a new last step fails when the port still has a listener. It reads listeners with `netstat` on Windows and `ss` on Linux. A list that it cannot read is a failure, not a free port. It stops before the server starts when a tool is missing. `jq` runs with `-b` on Windows. Three checks could pass or fail for the wrong reason and are corrected: `hostname -I` (not on Windows, so the loop over addresses was empty), port 9 as a closed port (a Windows service uses it here), and the "only loopback" check (an empty list passed).
- Smoke on ATHENA, port 3141, 1 run, 1 min 53 s: PASS, exit 0. 6 questions, 6 submits, 2 commands for each question. After it, no node process had this worktree in its command line and nothing listened on 3141. With a listener that the script did not start, the stop step fails and the script exits 1. Not run on Linux after the change.
- `kind-matrix.sh` had the `jq -r` fault only. Corrected, and run on a live server: the output matches the Diagnosis table.
- `tests/lh-edge-paths.test.ts`, "prints save_failed with no cursor...": the test made the folder read-only, and Windows ignores the mode bits of a folder. This is not a product fault. The test now fails the rename that puts the lesson file in place, on each system, and no longer skips for root.
- `tests/answer-authored-text.test.ts`, "a bot that also escapes backslashes for bash...": Node gave the command to `bash -c` as an argument, and Git Bash halves the backslash pairs of an argument from a Windows program. The command goes in on stdin now. This is not a product fault. Note for a bot on Windows: a harness that starts Git Bash with `bash -c <command>` from a Windows program can lose backslashes before the shell reads the command. The Grok Bot's computer is Linux.
- Both names are out of `check-baseline.txt` (98 names stay).
- `seat-check.sh`: 317 tests, 317 pass, exit 0, 2 min. No baseline failure is in its files.
- Reference section 4: the sentence about `confidence` is right before and after ticket 40.
- Seat A's finding from 8c7d0798 is ticket 46. It was reproduced here.

### 2026-12-23, sub-orchestrator: interrogate round 1 on 01df409e

Seats A and C reviewed 8c7d0798 on linuxdev. Seats B and D reviewed 01df409e on ATHENA. Between the two commits no product code changed: the changes are the smoke script, two tests, one sentence in the reference, and notes.

| Seat | Angle | Model | Findings |
|---|---|---|---|
| A | callers of the changed API | run on linuxdev; the notes given to this run do not name the model | 1, older than this ticket |
| B | test oracle | its fallback, Cursor DeepSeek V4.1 Flash 1017 (OpenCode Go is unavailable until 2026-12-25) | 2 |
| C | guide examples | run on linuxdev; the notes given to this run do not name the model | 0 |
| D | data and state edges | its primary, SWE-2.1 | 0 |

Seats not run: B (fallback).

Act On: none.

Below the bar (the product code is right, but no test went red when it was broken). Both were repeated in seat B's copy, and both have a test now, so they need no follow-up:

- Edge: `lh show` gives `images` on an answer's line, and no test read it. `tests/bot-run-answers.test.ts` reads it now. It fails when the field is removed. (mechanism: test-gap-show-answer-images)
- Edge: a repeat of a closed question while a different question is open must not carry that other question. No test had this state. `tests/bot-run-questions.test.ts` has it now. It fails when `questionOpenedBy` accepts any question of the turn. (mechanism: test-gap-repeat-other-open)

Text fixes: none. Cut: none. Needs hardware: none. Dropped: none.

Deferred: ticket 46 (seat A), a retried `lh submit` after a page answer with images. Seat D found it again, and the merge base has it too.

Counts: real-use 0, edge 3 (2 below the bar, 1 deferred), doc 0, self-inflicted 0, cuts 0.

Seat D reports that it followed the recovery rows for `unread_input` and `bad_after` word for word, and that they work, and that `no_open_question` refuses while a submit to the open question works. This covers fix 13 of code-review pass 3. Fix 12 (the sentence on `openQuestion.input`) agrees with the output of `kind-matrix.sh` on ATHENA.

Clean up: the worktrees, branches and links of B and D are removed, and their threads are archived. No process or lock was left. Other programs wrote to the shared Temp folder during the round. No repro was kept.

### Shipped 2026-12-23

Completed:
- The reply to a turn that asks a question carries `openQuestion`, and so does its repeat while that question is open. A bot needs 2 commands for each question.
- `docs/external-teacher.md` is a chat script of 1,976 words (8,125 before). The details are in `docs/external-teacher-reference.md`. The README's fork section names chat as the main path.
- An answer or a message with images says how many there are, and tells the bot to look at the lesson page.
- The close order ends with nothing unread. The guide and the smoke use it.
- `phase-c-smoke.sh` teaches a lesson with only the two-command loop, and runs on Windows.
- Two fork tests that failed on Windows pass there. `check-baseline.txt` has 98 names.

Deferred:
- Ticket 46: a retried `lh submit` after a page answer with images says `answered`, not `repeat`. The fault is older than this ticket.
- Ticket 42: the bench with the real Grok Bot and a phone.

Verified, on ATHENA (Windows) at e33bac61, which contains the integration tip f324bf71:
- `npm run typecheck` exit 0, `npm run lint` exit 0.
- Full suite, 1 run, 27 min 7 s: 7,268 tests, 7,154 pass, 98 fail, 16 skipped. No failing name is outside `check-baseline.txt`. The 3 `custom-provider-restart` names in the baseline passed in this run. They depend on timing, so they stay in the list.
- `bash .scratch/external-teacher/phase-c-smoke.sh 3143`: PASS, 1 run, 157 ok lines. 6 questions, 6 submits, 2 commands for each question. No process or listener was left.
- Blast radius skipped: pre-release.
- Not verified: the changed smoke script on Linux; the last two test assertions had no review; the changed guide was not simulated again.
