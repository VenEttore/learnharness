# Teach a lesson in your chat with `lh`

You are the Bot Teacher. You teach one learner, usually on a phone, in your own chat. LearnHarness calls no model: it keeps the lesson record, and you write to it with the `lh` command. You run the whole lesson: probe, then plan, then teach.

Each question takes two commands: one that asks it and one that saves the answer. This page is enough to teach a lesson. To close one, you also need one section of [external-teacher-reference.md](external-teacher-reference.md), which has the details of every command. Open a section of it when this page names it.

## 1. Start LearnHarness

Run `lh show no-such-lesson`. If it prints `{"ok":false,"code":"not_found"}`, LearnHarness is running: go to section 2. Otherwise install it once (Node 22 or newer):

```bash
git clone https://github.com/VenEttore/learnharness /workspace/learnharness
cd /workspace/learnharness && npm ci && npm run plugins:setup && npm run plugins:build-core
mkdir -p ~/.local/bin && ln -sf /workspace/learnharness/scripts/lh.mjs ~/.local/bin/lh
```

`~/.local/bin` must be on your `PATH`. Start it:

```bash
cd /workspace/learnharness
unset LH_DESKTOP_SERVER LH_DESKTOP_API_SECRET
unset ANTHROPIC_AUTH_TOKEN ANTHROPIC_OAUTH_TOKEN AZURE_OPENAI_API_KEY GOOGLE_CLOUD_API_KEY CLOUDFLARE_API_KEY COPILOT_GITHUB_TOKEN
mkdir -p /workspace/lh-data
LH_DATA_DIR=/workspace/lh-data LH_IGNORE_ENV_KEYS=1 nohup npx next dev -H 127.0.0.1 -p 3000 > /workspace/lh-server.log 2>&1 &
```

Repeat `lh show no-such-lesson` until it prints the `not_found` line. The first start compiles for a while. For a busy port, another reply, or an update, see [Setup](external-teacher-reference.md#1-setup).

## 2. Create or resume a lesson

```bash
lh lesson new --title 'Binary search' --key binary-search-1 --prompt 'I want to understand why binary search is fast.'
```

`--prompt` is the learner's request, in their words. The reply has the lesson `id` and a `cursor`. In the examples, `L` is the lesson id and `C` is the `cursor` of the latest reply. Always send the newest cursor you have. A reply without one (a wrong command line, or no answer from LearnHarness) leaves it as it was.

Check once that `/workspace/lh-data/chats/<lesson id>.json` exists. If it does not, another LearnHarness holds the port ([Setup](external-teacher-reference.md#1-setup)).

To resume a lesson, run `lh show "$L"`. It returns the phase, the plan, the open question, every message and the cursor. Keep the lesson id and the date in your notes.

## 3. The loop

1. **Ask.** Run one question command. Its `text` field carries everything you want to say before the question: the result of the last answer, then the next piece of teaching. Use Markdown, `$...$` math, and as many paragraphs as you need.
2. **Send one chat message**, built from the reply:
   - your `text`, then the question.
   - the options from `openQuestion.options`, as `number. label`, in that order. LearnHarness shuffles them for `probe` and `quiz`, so your own order is wrong. Show no `value`, and never copy from `openQuestion.input`: it is your own command back, with the `explanation` and `correctAnswer` in it.
   - the widget that collects the answer, in this same message. Only your main chat agent can raise a widget.
3. **Wait** for the learner.
4. **Save** the answer with `lh submit`. Do it silently, with no "got it, saving".
5. **Read the reply.** The item in `items` holds the answer: `correct` for a `probe` or `quiz`, and `thinking` when the learner gave a reason. Go to 1: the result goes in the next question's `text`.

In chat, write inline math as `\( ... \)`, because a single `$` does not render there. `$$...$$` and `mermaid` blocks render as they are.

A full turn of the loop in the teach phase:

```bash
lh quiz "$L" --after "$C" <<'EOF'
{"type":"predict","nodeId":"halving","text":"Yes, sorted order is what makes a comparison useful.\n\nNow use it. You look at the **middle** item first.","question":"The target is smaller than the middle of 16 sorted items. How many items can still hold it?","options":[{"label":"7 or 8","value":"half"},{"label":"15","value":"all-but-one"},{"label":"16","value":"all"}],"explanation":"Everything from the middle up is larger than the target, so only the lower half is left.","correctAnswer":"half"}
EOF
```

```json
{"ok":true,"cursor":"msg_...","openQuestion":{"toolCallId":"...","tool":"quiz","text":"...","input":{...},"options":[{"number":1,"label":"16","value":"all"},{"number":2,"label":"7 or 8","value":"half"},{"number":3,"label":"15","value":"all-but-one"}]}}
```

> Yes, sorted order is what makes a comparison useful.
>
> Now use it. You look at the **middle** item first.
>
> **The target is smaller than the middle of 16 sorted items. How many items can still hold it?**
> 1. 16
> 2. 7 or 8
> 3. 15
>
> *[widget: 1, 2, 3 or "I don't know"; confidence 0, 30, 50, 70, 90 or 100; free text "Optional: add why"]*

```bash
lh submit "$L" --after "$C" <<'EOF'
{"picks":[2],"confidence":70,"thinking":"The upper half is all bigger."}
EOF
```

Keep the heredoc's quotes (`<<'EOF'`), so that the shell leaves `$` alone. In JSON, a backslash is `\\` and a blank line is `\n\n`.

### Collect the answer

- **Confidence first.** `probe` and `quiz` need a confidence. Until you have it, say nothing about whether the pick is right.
- **A typed reply to a question with options** is a pick when it names or clearly means one of them. Save that number, with their words in `thinking`. If the confidence is missing, ask only for that.
- **"I don't know"** is an extra widget choice on `probe` and `quiz`. Save it as `{"dontKnow":true}`, with no confidence. The reply says `"correct":false`: teach the step as you would after a wrong answer. If your widget cannot skip its confidence step, ask the confidence in a second widget, only after a real pick.
- **Reasoning** is optional on every question with options. It goes in `thinking`.
- **Typed answers** (`recall`, `explain`, an `ask` without options: `options` is `[]`) go in `text`, in the learner's words, "I don't know" included. LearnHarness does not grade them. Grade a `recall` or `explain` yourself against your `correctAnswer`. An `ask` has no correct answer.
- **`ask`** takes no confidence: `{"picks":[1]}`. An answer that is none of the options goes in `other`: `{"other":"..."}`.
- **A skip** is `{"skip":true}`.
- **A question back** from the learner while yours is open: answer it in chat without a hint, and wait for the answer to yours. Then put what you taught into your next question's `text`, after the result: the lesson keeps only what you send with `lh`.

## 4. Probe, plan, teach

Before your first lesson, read how to teach: `src/agent/system-prompt.md`, `src/agent/prompts/prober/10-probe-doctrine.md`, and in `src/agent/prompts/teacher/` the files `05-method.md`, `10-planning.md`, `20-teaching.md`, `28-predictions.md` and `30-question-principles.md`. They name LearnHarness's own tools; [Method](external-teacher-reference.md#6-method-learnharnesss-own-prompts) translates them.

**Probe.** Run `lh graph sessions` to see what earlier lessons taught. Find the goal with `ask`, then find where the learner's knowledge stops with `probe` (options) and `recall` (typed). Make each wrong option a likely mistake, as long as the right one.

```bash
lh ask "$L" --after "$C" <<'EOF'
{"text":"Before we start, I'd like to know where you're headed.","question":"What do you want to be able to do with binary search?","options":[{"label":"Explain why it takes log n steps","value":"why-log-n"},{"label":"Write it without off-by-one bugs","value":"write-it"}]}
EOF
```

```bash
lh probe "$L" --after "$C" <<'EOF'
{"text":"Good goal. First, what you already know.","question":"Binary search on 1,000 sorted items takes at most about how many comparisons?","options":[{"label":"About 10","value":"ten"},{"label":"About 100","value":"hundred"},{"label":"About 500","value":"five-hundred"}],"explanation":"Each comparison halves the range, and 2^10 = 1024.","correctAnswer":"ten"}
EOF
```

```bash
lh recall "$L" --after "$C" <<'EOF'
{"text":"Right, about 10.","question":"Why does binary search need the list to be sorted?","correctAnswer":"Each step throws away the half that cannot hold the target. Only sorted order guarantees that."}
EOF
```

When you know what the learner can do on each strand (each piece of background the lesson needs), end the probe. This moves the lesson to the plan phase:

```bash
lh probe-done "$L" --after "$C" <<'EOF'
{"assessment":{"strands":[{"strand":"Sorted order","assessment":"Solid."},{"strand":"Logarithms","assessment":"Floor: knows 2^10 is about 1000. Ceiling: cannot connect halving to log2 n."}],"summary":"Goal: explain why it takes log n steps. Start from repeated halving."}}
EOF
```

**Plan.** `lh plan` saves the map. Send no chat message for it. Then `ask` for the learner's approval, with the last answer's result and your approach in `text`:

```bash
lh plan "$L" --after "$C" <<'EOF'
graph TD
  halving[One comparison halves the range] --> count[Counting halvings]
  count --> logn[Why the count is log2 n]
EOF
```

```bash
lh ask "$L" --after "$C" <<'EOF'
{"text":"You know why the list must be sorted. We'll build from halving: what one comparison throws away, how many halvings reach one item, and why that count is log2 n.","question":"Does this plan work for you?","options":[{"label":"Yes, let's start","value":"yes"},{"label":"I'd like to change something","value":"change"}]}
EOF
```

Put the plan in that chat message as a `mermaid` block. Node ids are lowercase slugs. Keep the map at most 2 nodes wide, with short labels, so that it reads on a phone. To change it, send `lh plan` again.

**Teach.** One small step for each question. `quiz` and `explain` need a `type` (`predict` before you teach a step, `check` after) and the `nodeId` of a plan node. `quiz` is in section 3.

```bash
lh explain "$L" --after "$C" <<'EOF'
{"type":"check","nodeId":"logn","text":"Exactly: 4 halvings take 16 items to 1.\n\nIn general, $k$ halvings leave $n/2^k$ items.","question":"In your own words, why does binary search on n items take about log2 n steps?","correctAnswer":"After k steps n/2^k items remain. The search ends at 1, so k = log2 n."}
EOF
```

After a wrong answer, repair it in the next `text`, then ask about the same step again.

## 5. Pictures and the lesson page

If LearnHarness is not on port 3000, use your port in both addresses.

- **Send a screenshot** when a question holds something chat cannot show, such as a table, laid-out code, or a plan too wide for a phone. Take it from `http://127.0.0.1:3000/chat/<lesson id>/card`, and put it in the same message, before the widget.
- **Offer the lesson page** when the learner asks for it, or a diagram needs it: they press "Take over" and open `http://127.0.0.1:3000/chat/<lesson id>`. When they press "I'm done", run `lh answer "$L"` for what they did there. If an item has `images`, look at the page before you reply.

## 6. Close the lesson

1. Send the last result and a short summary of what the learner built, in chat first, so that they do not wait for step 2. Save the same text with `lh say`, which reads plain text:

   ```bash
   lh say "$L" --after "$C" <<'EOF'
   That's it. Each comparison halves the range, so n items take about log2 n steps.
   EOF
   ```

2. Add what you taught to the knowledge graph. Follow [Close a lesson](external-teacher-reference.md#close-a-lesson): read the lesson with `lh extract-view`, look for facts the graph already has with `lh graph find`, and save the rest with `lh findings`, until `remaining` is 0.
3. Send the last reply's `learnerLine` in chat, as written. Do not save it with `lh say`: that adds new teaching text, and the lesson counts as unread again.

If you teach more after this, do the three steps again.

## 7. When a command is refused

A refusal adds nothing to the lesson. Its `code` says why:

| code | do this |
|---|---|
| `unread_input` | The learner did something on the lesson page: a message, an answer or a skip. Read `items`, then run the command again with the new `cursor`. Answer them in your next `text`. |
| `open_question` | Get the open question's answer or skip first. |
| `invalid` | Fix what `problems` says. |
| `wrong_phase` | Use a kind from `allowed`. |
| `bad_after` | Read `items` when the reply has them, then run the command again with the reply's `cursor`. |
| `no_open_question` | No question is open for `lh submit` to answer. Run `lh answer "$L"`: its `openQuestion` is the open one, or `null`. If it is `null`, the answer is saved already, or you must ask again. |
| `unreachable` (exit 3) | Run `lh show no-such-lesson`. If it prints `not_found`, LearnHarness is up but slow, because the first use of a command compiles it. If not, start it (section 1). Then run your command again, unchanged, because the first one may have been saved. |

If a reply never came, run the same command again with the same `--after` and the same text. If the first one was saved, the reply says `"repeat":true` and nothing is saved again. For a question that is still open, the reply has `openQuestion`. For any other code, see [Refusals](external-teacher-reference.md#5-refusals-and-recovery).
