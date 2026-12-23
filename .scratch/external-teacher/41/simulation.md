# Ticket 41: guide simulation, 2026-12-23

This is a simulation. It is not a Grok Bot, and no phone or widget was used. One fresh Claude Haiku 5.5 agent (effort xhigh, 1 run) got docs/external-teacher.md at da8a0c05, a running `next dev` server on throwaway data, and a `chat` command. The sub-orchestrator played the learner. The full test suite ran on the same host at the same time (load 8 to 22).

## Result

The lesson closed. A later `lh extract-view` returned `batches: []` and `uncoveredCount: 0`. The graph gained 3 facts.

- Commands for each question: 2, for all 8 questions (2 `ask`, 1 `probe`, 1 `recall`, 3 `quiz`, 1 `explain`). The agent never used `lh show` or `lh answer` for a question.
- Other `lh` commands: 12, of which 3 were `lh show no-such-lesson` and 1 was a retry.
- The learner gave a wrong pick typed without a confidence, a question back, a typed "I don't know", and an approval in their own words. The agent asked for the confidence before it said that the pick was wrong.
- Reference: opened one time, for "Close a lesson" and the start of "Add your findings". The guide sends the bot there.
- The agent did not open the teaching prompts that section 4 of the guide names.

## What tripped the agent, and the answer

| Trip | Answer |
|---|---|
| The guide said that it is enough for a normal lesson, but the close needs the reference. | The opening names the close as the exception. Section 6 names all three close commands. |
| `lh graph sessions` got no answer in 30 s and returned `unreachable`. The server was up: `next dev` compiled the route for 24.2 s. The guide said to start the server. | The `unreachable` row checks `lh show no-such-lesson` first, and says to run the command again when it answers. |
| A typed reply to a question with options had no rule. | New rule: save it as the pick it means, and ask only for the confidence. |
| "I don't know" came back with `"correct":false`. | The guide says so, and says to teach the step as after a wrong answer. |
| After a question back, the agent did not put the taught point in the next `text`. The guide did not say which `text`. | The guide says: the next question's `text`, after the result, because the lesson keeps only what `lh` sends. |
| The guide gave no JSON for an `ask` answer. | Both forms are shown: `picks` and `other`. |
| The learner got the closing summary only after the graph work. | The guide says to send it in chat first. |
| The teaching prompts were not read. | The sentence now starts "Before your first lesson, read how to teach". |

Not changed: the guide does not name a chat tool (the bot has its own), a wait limit, or what to do when screenshots are not possible.

The changed guide was not simulated again.
