# Ticket 41, round 1 findings and dispositions

## Code-review pass 1 on 39236cef: failed

| # | Axis | Finding | Disposition |
|---|---|---|---|
| 1 | Standards, hard | Guide section 2: "Every reply gives you a new cursor." Replies made by `lh` itself have none. | fixed |
| 2 | Standards, hard | Guide section 3: the item "has `correct` and the learner's `thinking`". Only `probe` and `quiz` have `correct`, and `thinking` is optional. | fixed |
| 3 | Standards, hard | Guide section 7: `unread_input` is "typed something". It can also be an answer or a skip. | fixed |
| 4 | Standards, nit | Guide section 3: "LearnHarness shuffles them." `ask` options keep their order. | fixed |
| 5 | Standards, nit | Guide section 5 gives port 3000 only. | fixed |
| 6 | own sweep | Guide section 7: "A refusal saves nothing" and the repeat reply "still has the open question". | fixed |

Spec: 0 findings.

## Code-review pass 2 on c13b9904: failed

| # | Axis | Finding | Disposition |
|---|---|---|---|
| 7 | Standards, hard | Guide section 3 and reference section 2 say that `openQuestion.input` has the correct answer. For an `ask` it has none. | fixed |
| 8 | Standards, hard | Guide section 3 tells the bot to compare a typed `ask` answer with `correctAnswer`. | fixed |
| 9 | Standards, hard | Reference section 4: each `lh submit` answer item has `correct` and a grade. Only `probe` and `quiz` do. | fixed |
| 10 | Standards, hard | Guide section 7: the newest cursor cures `no_open_question`. After a later turn it does not. | fixed: `lh answer` shows what is open |
| 11 | own sweep | Reference section 2: "After each reply, set `C`". Some replies have no cursor. | fixed |

Spec: 0 findings. The class behind 1 to 4 and 7 to 11 has a Diagnosis entry in the ticket, with a table of what is true for each kind. `kind-matrix.sh` in this folder produces that table from a live server.

## Code-review pass 3 on 87ca6d26: failed

| # | Axis | Finding | Disposition |
|---|---|---|---|
| 12 | Standards, hard | Guide section 3: `openQuestion.input` has "the `explanation` and `correctAnswer` in it". Only `probe` and `quiz` have both. | fixed, not reviewed |
| 13 | Standards, hard | Reference section 4: one recovery for `no_open_question` and `bad_after`. With a later cursor, the answer can go to a newer question. | fixed, not reviewed |

Spec: 0 findings.
