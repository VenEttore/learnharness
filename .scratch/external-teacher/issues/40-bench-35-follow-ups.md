# 40: Follow-ups from ticket 35's bench

Status: resolved
Blocked by: 37
Risk: pre-release
Gate: none
Host: ATHENA (Matt, 2026-12-23)
Touches: components/session-core.ts (error banner), the page's answer display (answer-presentation.ts or its caller), the boundary that stored the bad answer record, tests

From Ven's bench of ticket 35 (2026-11-26, via the Watcher). Blocked by 37 so the page edits land on the 0.9.3 code. On 2026-12-22 the two guide items moved to ticket 41, which rewrites the guide.

- [x] Two old lessons (chat_mvzen211_0a859d0f, chat_mvzenc8e_74316c4b, Bench 2 tests) return 500: `TypeError: saved.map is not a function` at answer-presentation.ts:38, because a stored probe answer has `options` as the string "oops". Find how that record was written and whether any current path (`lh submit`, the page, the bot routes) can still write it; if one can, refuse it at that boundary. Then make the page show a lesson with one bad answer record instead of failing the whole page (a narrow guard where the stored answer is read). Test with a fixture like those records.
- [x] From ticket 39: when the page gets 422 `bot_run_lesson` (for `continue`, `retry` or `retry-question`), the banner shows the raw JSON body, because components/session-core.ts unwraps the error text only for a 400. Show the plain error text for this 422 (option (a) in 39's comments; parent's pick, Matt can override). Test it.

## Check

The command in docs/agents/check.md, compared with check-baseline.txt, and the smoke PASS.

## Comments

### 2026-12-23, child: built at ccfd50c3

- v0.9.3 fixes neither item. `answerForPresentation` still calls `saved.map` on the string, and components/session-core.ts still unwraps the error text only for a 400.
- How the bad record was written: `POST /api/chat` with an `answer` input stored the answer object as sent. `parseChatInput` checked only that it is an object. `POST /api/chats/:id/dismiss` did the same for a skip. Both could still write it on 0.9.3, on any lesson. `lh submit` cannot write it: it builds the answer with the page's own `buildAnswer`. The `/api/external` routes take no answers.
- Refusal: src/core/answer-shape.ts (new) lists what each field must be. Both parsers return 400 with the field name and save nothing. An absent or null field and a string pick stay accepted.
- Reading: components/chat.tsx and src/core/side-chat.ts read a stored answer through `readableAnswer`, which leaves out a wrong field or row. The Markdown export and the session evidence already skipped such rows.
- What the page shows for the record: the question, the verdict, the explanation and the rest of the lesson. The option rows are missing, because the record does not hold them.
- Banner: a 422 with the code `bot_run_lesson` shows its error text. Any other 422 body stays as it is, because the page parses it.
- Check at ccfd50c3: typecheck and lint pass; tests 7255/7284, 25 fail, 4 skipped, no failed id outside check-baseline.txt. `40/bad-answer-page.sh` on a real `next dev`: the page of the bad record is 200, the same answer on an open question is 400, and the page with the old chat.tsx is 500.
- Correction: commit 35a7ac96 said "Smoke PASS" before the result was read. That run failed (99 checks): Turbopack aborted `next dev` with "task is missing in memory or persistent storage". It ran directly after `40/bad-answer-page.sh`, which swaps chat.tsx and stops its server, so a stale `.next/dev` cache is the likely cause (not proven). After `.next/dev` was deleted, the smoke on the same code gave PASS, 125 ok. One run each.

### 2026-12-23, child: code-review round 1 pass 1 on 6898d992: failed

Seats: Standards and Spec, both acpRegistry_devin swe-2-1-medium. Standards: 4 findings (2 hard, 1 nit, 1 judgement). Spec: 2 findings (both partial).

- Fixed: a skip with a malformed `images` field reached `nativeAnswerContent` and gave 500, or was stored. `parseDismissInput` now runs the same image validator as the answer parser. The new test failed without that line. (mechanism: unlisted-answer-field)
- Fixed: the field list now fails to compile when `QuestionAnswerData` gets a field that the list does not name. (mechanism: field-list-drift)
- Fixed: `optionOrder` values and a pick's `value` are now checked too. No reader failed on them; the check now matches the declared type. (mechanism: shallow-field-check)
- Corrected: the comment on `readableAnswer` said "absent" where the code gives undefined, and did not say that a record without `answers` is copied. (mechanism: comment-wording)
- For ticket 41, not edited here: docs/external-teacher.md:291 says that the server stores any `confidence` as sent (`null`, `150`, `"high"`). `"high"` is now 400. `null` and `150` are still stored.
- Declined: a check of the `questionType` words. The page reads any other string as a check question (`normalizeQuizType`).

### 2026-12-23, child: code-review round 1 pass 2 on e51a9d74: failed

Seats: Standards and Spec, both acpRegistry_devin swe-2-1-medium. Standards: 4 findings (2 hard, 1 nit, 1 on the record). Spec: 2 findings (1 partial, 1 wrong).

- Fixed: a stored record with a malformed `images` field still broke the page, because `readableAnswer` did not look at `images`. The field list now names it. (mechanism: unlisted-answer-field)
- Fixed: a list passed as `optionOrder`. (mechanism: shallow-field-check)
- Corrected: the refusal text for picks and for `optionOrder` now says what the check accepts. (mechanism: refusal-text-wording)
- Corrected: "stored as sent" now excepts the question's own text, which `withAuthoredText` restores. (mechanism: comment-wording)
- Declined: checks for the range of an index and for the letters in `optionOrder`. The check is about shape. No reader fails on such a value: a row or letter that matches nothing is not marked.
- Declined: leaving out an empty image list from a skip. The page never sends one, no reader shows it, and it would add lines to an upstream file.
- Checks at this fix: typecheck and lint pass; 554/554 in the answer, bot-run, lesson-page, session-core, side-chat, chat-flow, lh and plugin-submission test files. The full suite runs again before the ship.

### Diagnosis 2026-12-23

(mechanism: unlisted-answer-field) (mechanism: shallow-field-check) (mechanism: comment-wording)

- Symptom: two passes each found one more answer field that the refusal or the page guard did not cover, or covered too loosely.
- Shared premise: "the fields worth checking are the ones I saw a reader fail on, and `images` is safe because it has its own validator". That validator runs only when a request arrives. A stored record never meets it.
- Class, from the readers' own source: the fields of `QuestionAnswerData` (21). The answered card, the skipped card, the thinking rows and the side-chat document are the readers that trust the type.
- Test: tests/answer-shape.test.tsx puts 14 wrong values and null in each of the 21 fields, for a quiz, an ask, an explain and a skip, and renders the card, the thinking row and the document. It also checks that both parsers either refuse a value or pass one that the readers return unchanged. Before the fix it failed on `images`, and on no other field.
- Second test: each field in turn was removed from the list. 9 removals turn the test red (`other`, `text`, `thinking`, `note`, `readingThinking`, `confidence`, `options`, `answers`, `correctIndices`) and so does `images`. The other 11 fields do not break a reader in a static render. They stay in the list so that it matches the type.
- The field list and the test's field list are typed over every key, so a new answer field fails the typecheck until both name it.
- Limit: a static render does not open the "Why" and "Answer" rows. `explanation` and `committed` are covered by the list, not by the test.
- The comments that the fixes added were read again against the code.

### 2026-12-23, child: code-review round 1 pass 3 on a7f70136: passed

Seats: Standards and Spec, both acpRegistry_devin swe-2-1-medium. Standards: 0 hard, 2 nits, 3 judgement calls. Spec: 0 findings.

- Corrected: the comment on `assertAnswerShape` said "a field the page could not read back". The check is the declared shape. (mechanism: comment-wording)
- Corrected: the comment in answer-authored-text.ts named the wrong file for the refusal. (mechanism: comment-wording)
- For ticket 41 or later, not edited here: `answerItem` (src/server/bot-run.ts:212) throws on a stored `answers: [null]`. No path could store that record: `compactAnswerForModel` throws on it before the save, and the parser now refuses it.
- Declined: refusing an empty answer object. Absent fields are accepted (settled), and the card renders for `{}` (checked with a static render).
- Declined: sharing the fixtures of the two test files. Test files here are self-contained.

### 2026-12-23, sub-orchestrator: interrogate round 1 on 778dfa86

Seats on linuxdev: A callers (cursor grok-4.7), C test oracle (opencode anthropic/claude-haiku-5-5), D live server (acpRegistry_devin swe-2-1-medium). Seat B, stored records, stopped twice with no report and runs again on the fixed commit. A: 0 findings. C: 7 findings, all missing test power. D: 1 finding.

Act On (D), real-use:

- Fixed: a JSON list as the `answer` passed the object check. The server answered 200, closed the question and lost the pick. It is now 400, and nothing is saved. The test failed with 200 before the fix. A skip that is a list was already 400, because a list from JSON cannot carry `dismissed: true`. (mechanism: list-passes-object-check)

Below the bar (C). C1 to C4 have one cause: the test built its expectation from the field list that it checks.

- Fixed: C1 to C4. The test now names the wrong values that each of the 21 fields may hold. (mechanism: test-expects-from-code-under-test)
- Fixed: C5. A pick whose value is null is now in the test of accepted records. (mechanism: missing-accepted-case)
- Fixed: C7. A text send now shows that the banner goes by the code, not by the input type. (mechanism: missing-accepted-case)
- Declined: C6. tests/native-input-images.test.ts already catches it.
- Cut, as C proved: the Markdown-export test, the explain and skip copies of the matrix test, and the skipped question whose call cannot be read.

Proof at fd125a7b, one run each: 27 changes to the code, each alone. They loosen each of the 21 fields, the row label, the row index and the correctIndices items, refuse a null pick value, accept a list, and limit the banner to the three types. Each one turned a test red. The unchanged code was green.

Also:

- A stored flag with the wrong type (`correct: "true"`) is left out when a stored answer is read. This is intended. The Markdown export and the session evidence also read flags strictly.
- `40/bad-answer-page.sh` stops its server on Windows with the functions of phase-c-smoke.sh. Run at fd125a7b on ATHENA: PASS, 5 checks and the 500 control. No listener was left.
- The slow red run on linuxdev did not come back on ATHENA. The same red test took 10 s, of which the test itself was 0.12 s. The cause on linuxdev was not found.
- docs/external-teacher.md and docs/external-teacher-reference.md agree with the refusals. The page still stores `confidence` `null` and `150` as sent, and `lh submit` still answers `refused` with the page's error text.
- Checks: typecheck and lint pass; 158 of 158 tests in the four test files of this ticket.

### Diagnosis 2026-12-23, accepted cases

(mechanism: missing-accepted-case)

- Symptom: two rules of the change had a test for one side only (a null pick value, and the banner for a fourth input type).
- Shared premise: "a rule is tested when the examples that the ticket names are tested".
- Class: each condition in the diff that accepts or refuses. They are: a null field, an absent field, a string pick, a pick with an absent or null value, a missing `answers` list, the good rows of a list with a bad row, the two checks on a skip, a 422 with the code, a 422 with another code, and a 400 for a retry.
- Test: each condition was changed alone, 11 changes, one run each on ATHENA. 9 turned a test red. The pick with an absent value turned none red. It is now in the test of accepted records, and that change turns the test red. The 400 for a retry is caught by tests/retry-failed-turn.test.ts, which was not in the first run.
- No condition is left without a test on each side. No product code changed.

### 2026-12-23, sub-orchestrator: interrogate round 1, seat B, on a8f7201c

Seat B, stored records, ran on ATHENA on its fallback (cursor deepseek-v41-flash-1017), because opencode-go is unavailable until 2026-12-25. It read the whole ticket diff, the list refusal included. Its check passed. 1 finding, reproduced in its worktree.

It also reports these results:

- 35 outputs from good records are the same at 017be562 and at a8f7201c.
- 36 normal answers and skips are all saved as sent.
- Each of 463 wrong records that the old server could store is read by every reader without an error.
- A wrong record on disk does not change when the page opens and a new turn is saved.

Act On: none.

Below the bar (B), edge:

- Not fixed here, moved to ticket 43: a stored quiz answer with `correct: "true"` (a string) shows "incorrect" on the page. At 017be562 the page showed "correct". `readableAnswer` leaves the flag out, and the card (components/answered-card.tsx) has no state for an absent verdict. `dontKnow: "true"` and `dismissed: "true"` also show "incorrect". The side model's document and the Markdown export show no verdict for `correct: "true"`.
- The seat called this Act On. It is below the bar here because no normal run writes such a record: the page and `lh submit` write booleans, the two bench records have a wrong `options` and no wrong flag, and the parsers now refuse the value. The stored record does not change. Each fix changes a decision: that a wrong flag is left out, or how an upstream card shows an old record with no verdict.
- This adds a fact to the note above, "a stored flag with the wrong type is left out ... This is intended". The page does not say nothing for such a record, as the export does. It says "incorrect".

Found while the finding was checked:

- Fixed: two tests looked for the verdict with `/correct/`, which also matches "incorrect". They now accept only the right verdict. With the verdict changed to false in `readableAnswer`, 8 tests fail. (mechanism: pattern-matches-opposite)
- Corrected: the brief told seats to set `LH_IGNORE_ENV_KEYS=1` for every script. The check fails with it, because some of its tests read that gate. The brief now excepts the check. (mechanism: brief-env-breaks-check)

Not changed: `answerItem` (src/server/bot-run.ts) throws on a result whose `details` is null. No path stores such a result, and this diff does not touch it.

Counts for round 1: real-use 1, edge 1, doc 0, self-inflicted 0, below the bar from C 6 (test power), cuts 4. Seats not run: B (its primary; the fallback ran).

No product code changed after a8f7201c. Act On is empty, so round 1 closes the review.

### Shipped 2026-12-23
Completed:
- The server refuses an answer or a skip with a wrongly shaped field, or a list in place of the answer: 400, nothing is saved, and the question stays open.
- A lesson with one wrong stored answer opens. The page and the side model's document leave out only what cannot be read.
- The banner shows the plain error text for a 422 `bot_run_lesson`.
- `40/bad-answer-page.sh` runs on Windows and stops its server.

Deferred: a stored flag with the wrong type shows "incorrect" on the page: ticket 43. Follow-up numbers 44 and 45 are not used.

Verified, on ATHENA, one run each:
- Full suite at 6ce5d1af, with 017be562 merged: 7299 tests, 7185 pass, 98 fail, 16 skipped, in 34 min. Each of the 98 failing rows has a name in check-baseline.txt. 3 names of that list passed: the timing tests of custom-provider-restart.test.ts.
- Typecheck and lint pass on the code of 6ce5d1af.
- phase-c-smoke.sh at a8f7201c: PASS, 157 checks. After it, only tests and .scratch files changed.
- `40/bad-answer-page.sh` at fd125a7b: PASS. The control with the old chat.tsx is 500.
- Blast radius: skipped, because the risk is pre-release.
- No clean clone and no CI runner repeated these runs.
