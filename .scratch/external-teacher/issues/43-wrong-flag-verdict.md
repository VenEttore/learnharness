# 43: A stored answer with a wrong flag shows "incorrect"

Status: resolved
Blocked by: 40
Risk: pre-release
Gate: none
Host: ATHENA
Touches: src/core/answer-shape.ts or components/answered-card.tsx, tests for it

From interrogate round 1 of ticket 40 (seat B, 2026-12-23). Label: edge. No known lesson has such a record.

A quiz answer stored with `correct: "true"` (a string, not a boolean) shows "incorrect" on the lesson page. Before ticket 40 it showed "correct". `readableAnswer` leaves out a flag with the wrong type, and the answered card shows "incorrect" when `correct` is absent. `dontKnow: "true"` and `dismissed: "true"` also show "incorrect". Since ticket 40, the server refuses such a value, so only an older hand-built request can have stored one.

To see it: `NODE_ENV=test node node_modules/tsx/dist/cli.mjs .scratch/external-teacher/40/probes/wrong-flag.ts`

## Options

1. (pick) The card shows no verdict when `correct` is absent. This agrees with the Markdown export and the side model's document. It is a small edit of an upstream file, and it changes how an old record with no `correct` shows. `dontKnow: "true"` with `correct: false` still shows "incorrect".
2. `readableAnswer` leaves a wrong flag as it is stored. The page then shows what it showed before ticket 40. The parsers still refuse the value. This changes the ticket 40 decision that a wrong flag is left out, and `"false"` then shows "correct".
3. Do nothing.

## Check

A test that renders the card for the record, red before the fix. Then the command in docs/agents/check.md, compared with check-baseline.txt.

## Comments

### Dropped 2026-12-23, parent

Option 3. No code changed. No known lesson has such a record, no page or `lh` path writes one, and the server refuses the value since ticket 40. The other options change an upstream file or a ticket 40 decision for a record that nobody has. Open this ticket again if a real lesson shows it.
