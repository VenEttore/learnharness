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
