# `lh` reference

The details behind [external-teacher.md](external-teacher.md), the guide a Bot Teacher follows to teach a lesson in its chat. Start there. Open a section here when the guide names it, or when a command does something the guide does not explain.

In the examples, `L` is the lesson id and `C` is the cursor (section 2).

- [1. Setup](#1-setup): Node versions, a busy port, why the start line looks as it does, updating.
- [2. How `lh` replies](#2-how-lh-replies): exit codes, the cursor, items, the open question, quoting.
- [3. Turns](#3-turns): which command fits which phase, plans, question fields.
- [4. Learner input](#4-learner-input): item fields, `lh submit` fields, the lesson page and Takeover.
- [5. Refusals and recovery](#5-refusals-and-recovery): every code, lost replies, resuming.
- [6. Method](#6-method-learnharnesss-own-prompts): the teaching prompts, and which command replaces which tool.
- [7. The knowledge graph](#7-the-knowledge-graph): reading it, closing a lesson, the findings format.

## 1. Setup

The guide has the install and start commands. The examples assume the repo is at `/workspace/learnharness`. Use your own path if it is elsewhere.

- **Node.** `node -v` must print `v22.x` or newer. On Node 14.13.1 to 21, `lh` refuses every command with `"code":"node_version"`. Older Node crashes before `lh` can check and prints no JSON line: tested, Node 12.22.12 and 14.7.0 stop with a `SyntaxError`, and 14.8.0 and 14.13.0 with `ERR_UNSUPPORTED_ESM_URL_SCHEME`.
- **Install.** `plugins:setup` installs the dependencies of the plugins under `plugins/`, and `plugins:build-core` builds the core plugins that `next dev` loads from the repo. `npm run dev` would run the build (and the plugin authoring files) on each start, but it binds `localhost`, so the guide starts `next dev` directly.
- **`lh` on your PATH.** The guide links it into `~/.local/bin`. Without the link, run `node /workspace/learnharness/scripts/lh.mjs` wherever the guide says `lh`.
- **Start once.** If `lh show no-such-lesson` prints the `not_found` line and the log has its `Local:` line (below), a LearnHarness is already running, so do not run the start line. The lesson file, below, confirms it is yours. Rerunning the start line empties the log, and the second server fails on the busy port. To restart, stop the old process first.
- **Production build.** For a production build, run `npm run build` once, then use `npx next start -H 127.0.0.1 -p 3000` in place of `npx next dev -H 127.0.0.1 -p 3000`.

The parts of the start line:

- `-p 3000` makes a busy port fail the start (`EADDRINUSE` in the log). Without it, `next dev` moves to the next free port, and `lh` would talk to whatever else holds 3000. If 3000 is busy, start on another port as described below.
- `-H 127.0.0.1` is required. Next listens on every interface by default, and the `lh` routes have no login. LearnHarness checks the Host header, but a machine on the network can forge it. Only the bind keeps other machines out.
- Browser mode: `LH_DESKTOP_SERVER` and `LH_DESKTOP_API_SECRET` stay unset. They belong to the desktop app.
- `LH_DATA_DIR` under `/workspace` keeps lessons across restarts of the computer.
- No API keys. `LH_IGNORE_ENV_KEYS=1` removes LearnHarness's key variables (`XAI_API_KEY`, `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY` and the rest) from the server's environment. It leaves some provider tokens in place, and the second `unset` line clears those. It does not touch cloud credentials (`AWS_*`, `GOOGLE_APPLICATION_CREDENTIALS` or a gcloud login in `~/.config/gcloud`, `ANTHROPIC_FEDERATION_RULE_ID`), so start from a shell and an account that hold none. Keep no `.env*` file in the repo. Next loads those files after the shell `unset`. Add no key in Settings either. A bot-run lesson needs none.

**Is it up, and is it yours?** Run `lh show no-such-lesson`. A LearnHarness in browser mode prints exactly `{"ok":false,"code":"not_found"}` and exits 1. Any other reply on exit 1 is not a pass: it comes from another program on the port or from a LearnHarness in desktop mode (section 2). Exit 3 means it is not reachable yet. The first start compiles for a while, so read `/workspace/lh-server.log` and try again. While it compiles, the lesson page's sidebar can show "Loading..." or "Compiling...". That is normal; do not restart the server for it. Then run `grep -E 'Local: +http://127\.0\.0\.1:3000' /workspace/lh-server.log`. It should find a line, a first sign the server is yours. Use your port in the pattern if you changed it. The proof is the lesson file: once you create a lesson, `/workspace/lh-data/chats/<lesson id>.json` exists. A log line can be left over from an old server. If the file is missing, another LearnHarness holds the port. Start your own on another port and create the lesson again.

**Updating.** To take a newer LearnHarness, stop the server (the process you started), then:

```bash
cd /workspace/learnharness
git fetch origin && git checkout main && git reset --hard origin/main
npm ci && npm run plugins:setup && npm run plugins:build-core
```

On a production build, run `npm run build` again before `npx next start`; without it, `next start` keeps serving the old build. Then start the server again with the guide's start line. `git reset --hard` drops any change you made in the repo; lessons in `LH_DATA_DIR` are outside it and stay. Back up the data folder before you update (`cp -a /workspace/lh-data /workspace/lh-data.before-update`, with the server stopped). A newer build can save lessons in a newer format, and an older build then reads those lessons as missing. LearnHarness 0.6.0 moved lessons to format 2, so going back to an older build needs the backup. A clone made with `--single-branch` or `--depth` fetches only one branch, so `git checkout main` can fail or stay old. `git remote set-branches origin '*'`, then the fetch again, fixes it.

**Another port.** `lh` talks to `LH_URL`, default `http://127.0.0.1:3000`. Use the IP, not `localhost`, which can resolve to the IPv6 address while the server listens on 127.0.0.1 only. To use another port, change `-p` and set `LH_URL` to match, for example `-p 3001` and `LH_URL=http://127.0.0.1:3001`.

## 2. How `lh` replies

Every command prints one JSON line and exits with a code:

| exit | meaning |
|---|---|
| 0 | ok: `{"ok":true,...}` |
| 1 | not ok: a refusal (`{"ok":false,"code":"...",...}`), a `bad_reply`, or other JSON (below) |
| 2 | `lh answer --wait` timed out: `{"ok":false,"error":"timeout"}` |
| 3 | LearnHarness unreachable, or no answer within 30 s: `{"ok":false,"code":"unreachable","error":"...","guide":"docs/external-teacher.md"}`. This is not a refusal. If `error` says "is not reachable", start it as in section 1 of the guide. If it says "did not answer", the server may be busy compiling. After a turn command, the turn may have landed, so follow "A lost reply" in section 5. After `lh lesson new`, rerun it with the same `--key`. After `lh show` or `lh answer`, rerun it. After `lh findings`, rerun it: if the first send landed, the rerun returns `alreadyRead` and writes nothing. |

A reply with `"code":"bad_reply"` means the server on `LH_URL` answered with something other than JSON: a LearnHarness error page, or another program holding the port. Any other JSON on exit 1, not shaped like a refusal, comes from another program on the port, or from a LearnHarness in desktop mode, which replies `{"error":"Desktop API access requires the trusted LearnHarness window."}`. If you started that LearnHarness yourself with `LH_DESKTOP_SERVER` or `LH_DESKTOP_API_SECRET` set, stop it and start it again as in section 1 of the guide. Otherwise read `/workspace/lh-server.log`. If your server is running on another port (its `Local:` line names the port), set `LH_URL` to that port instead of starting a second one. If your server is not running, start it on another port (section 1).

**The cursor.** Every reply from LearnHarness about a lesson you can write to carries `cursor`, the id of the newest message in the lesson, except the `forbidden_*` refusals. Replies made by `lh` itself (`usage`, `node_version`, `unreachable`, `bad_reply`, a `--wait` timeout) carry none. A new lesson created without `--prompt` is empty, and its cursor is the lesson id. Pass the lesson id only when a reply gave it to you as the cursor. As `--after`, the lesson id means "from the start". On a lesson created with a prompt, a turn sent with the lesson id as `--after` is refused as `unread_input` until a Bot Teacher turn is saved. After that, such a turn counts as a repeat if it matches any saved Bot Teacher turn, and saves nothing. Every turn command needs `--after <cursor>`. After each reply that has a `cursor`, set `C` to it. A cursor does not always start with `msg_`. `probe-done` returns `steer_probe_<lesson id>`, and `plan` returns an id that starts with `pb_`: each is the id of the marker that the command leaves. Use them like any other cursor.

**Items.** Learner input comes back as `items`. `lh answer` always has them. A create, a repeat, `lh show`, `lh extract-view`, and an `unread_input` or `bad_after` refusal carry `items` when there is learner input you have not responded to. That is everything after the last saved Bot Teacher turn, whether you or an earlier Bot Teacher took it. With no saved turn, it is everything since the lesson began. In an `unread_input` refusal, the items start after your `--after` instead when that message is newer than the last saved Bot Teacher turn. A create with `--prompt` returns the prompt this way. Read the items in every reply that has them, and respond to all of them in your next turn.

**The open question.** The reply to a turn that asks a question (`ask`, `probe`, `recall`, `quiz`, `explain`) carries `openQuestion`, and so does a repeat of that turn while the question is open. `lh show` and `lh answer` return the same object, or `null` when no question is open. Its fields:

- `toolCallId` names the question, and `tool` is the LearnHarness tool it was saved as (section 6).
- `text` is the saved lead-in, `""` when there is none.
- `options` is what the learner sees: the options as the lesson page and the question card number them, each with `number`, `label` and `value` (and an `ask` option's `description`). It is `[]` for a question without options (`recall`, `explain`, an `ask` without options). You need neither the card nor `lh show` to learn the order.
- `input` is the question as you sent it, in your authored order. For every kind but `ask`, it includes `correctAnswer`: grade a `recall` or `explain` with it (LearnHarness grades a `probe` or `quiz`). Never number options from it, and never show it to the learner.

**Input.** `say` and `plan` read plain text. `ask`, `probe`, `recall`, `probe-done`, `quiz`, `explain` and `submit` read one JSON object. Both come from `--file <path>` or stdin; the examples use a quoted heredoc (`<<'EOF'`), which keeps `$` and backticks literal. Never pass text or JSON in a double-quoted string (`<<<"..."`, `echo "..."`): bash expands `$name` and runs `$(...)` before `lh` sees it, so `$n$` arrives as `$`. On the command line, put text values (`--title`, `--prompt`) in single quotes; for a `'` inside, write `'\''`. The JSON never carries `kind` or `after`. Those come from the command line.

## 3. Turns

### Create a lesson

```json
{"ok":true,"id":"<lesson id>","title":"Binary search","existing":false,"items":[{"type":"message","id":"<message id>","text":"I want to understand why binary search is fast."}],"cursor":"<message id>"}
```

Rerunning with the same key returns the same lesson with `"existing":true` and saves nothing, so a retried create never makes a duplicate. `--prompt` is the learner's request, saved as the first message. The lesson page is `http://127.0.0.1:3000/chat/<lesson id>`, with your port if you changed it.

### Which kinds each phase takes

`lh show` reports the phase. A turn that does not fit is refused with `wrong_phase`, the current `phase`, and the kinds `allowed` now (section 5). A repeat is accepted in any phase.

| kind | phases | what it posts |
|---|---|---|
| `say` | any | teaching text, Markdown |
| `ask` | any | a question answered in the learner's own words, or a choice of options |
| `probe` | probe | a multiple-choice probe question |
| `recall` | probe | a free-recall probe question |
| `probe-done` | probe | the assessment that ends the probe |
| `plan` | plan, teach | the plan map, as Mermaid |
| `quiz` | plan, teach | a multiple-choice teaching question tagged with a plan node |
| `explain` | plan, teach | a free-recall teaching question tagged with a plan node |

One question is open at a time. After a question, wait for the learner's answer or skip (section 4). Until then, turns are refused with `open_question`. `ask`, `probe`, `recall`, `quiz` and `explain` take an optional `text` field, lead-in text shown above the question in the same message. `probe-done` refuses it.

**The lead-in carries your teaching.** `text` takes the same Markdown, math and paragraphs as `say`. The lesson page, the question card and `lh extract-view` show and read it as they do a `say`, so a question needs no separate `say` before it. Use `say` when no question follows: at the close, or to answer something without asking. A repeat ignores `text`: a resend whose question is the same but whose `text` differs returns `"repeat":true` and keeps the first `text`, which `openQuestion.text` shows.

### Probe

Before the first question, see what earlier lessons covered. `lh graph sessions` lists every lesson and notes file that added facts to the knowledge graph, newest first. For any that look related to this lesson, `lh graph propositions <session id>` lists the facts first learned in it (section 7). A fact an earlier lesson already held is listed under that earlier lesson, not again under a later one that repeated it. The prober prompt (section 6) says how to use them: a strand the learner already holds needs no re-probing. The graph records what earlier lessons taught, not how the learner did on their questions, so a fact there is a lead to check with one quick question, not proof. A lesson whose facts were all already in the graph adds no new facts, so it is not listed at all. An empty `sessions` list means no lesson has added facts yet; just probe.

Leave out `options` in an `ask` for a typed answer.

An `ask` with options always gets an "Other" choice, where the learner types their own answer. LearnHarness adds it, so never write an option like "Something else" or "I'll type my own".

Write each wrong option as a near-miss: the answer a learner with one specific misconception would pick, close to the right one in length and form, so the right answer does not stand out. In a `probe` or `quiz`, `correctAnswer` is an option's `value`, and LearnHarness adds "I don't know" itself. In a `recall` or `explain`, commit the full answer in `correctAnswer` before you ask.

A strand is one piece of background the lesson depends on. End the probe when you know, for every strand, what the learner can already do and where they stop. `probe-done` moves the phase to `plan`. It takes no lead-in, so the result of the last probe answer goes in the `text` of your next question. LearnHarness starts no model and hands nothing over, so you stay the teacher in the same lesson.

### Plan

`lh plan` reads a Mermaid graph. Node ids are permanent slugs: lowercase letters and digits, with single `-` or `_` between parts (`chain-rule`), and no leading, trailing or doubled separator. `a --> b` means a must be understood before b.

A plan that does not parse, or has a cycle, is refused with `invalid` and the problems. If a node id appears twice, the nodes merge and keep the first title given. A node written only as a bare id takes its id as its title. Send `plan` again whenever the map is wrong, in the plan or teach phase, while no question is open (an open question refuses it with `open_question`). The new map replaces the old one.

After a replace, tell the learner in chat that the plan changed. The lesson page shows the new map below the old one within a few seconds. Nothing marks the old map, so say that the lowest map is the current one. An open card redraws itself when the lesson changes, but reload it (or open it fresh) before you read or screenshot it, so you know it shows the new plan. Don't use the plan's `version` to spot a change: it stays 1 on every replace, as LearnHarness's own `plan_init` does. Compare the nodes in `lh show`'s `plan` instead.

**Plans on a phone.** Keep the plan at most 2 nodes side by side, with short labels (a few words each). A long chain of nodes reads well on a phone; a wide plan does not. On a bench run, a 14-node plan 4 nodes wide was dropped from the card (only "Now: ..." showed) and its labels were about 5 px in chat. If a plan has to be wide, send the card's plan view as a screenshot instead of the `mermaid` text, and check that it is readable.

### Teach

The phase moves to `teach` when the first tagged question (`quiz` or `explain`) is posted; there is no separate step. Every teaching question carries `type` (`predict` before you teach a step, `check` after) and `nodeId`, which must be a node in the current plan.

The node check reads the latest plan that `lh plan` accepted, the one the page draws and `lh show` returns as `plan`. A `nodeId` that is not in it is refused with `invalid`, and `problems` lists some of the plan's ids. With no plan yet, `problems` says "call plan_init". That means send `lh plan` first. Sometimes a question lands, its reply is lost, and then a plan rewrite drops its node. Resending that question still returns `"repeat":true`, so the lost-reply recovery in section 5 works after a rewrite too.

The lesson is done when the learner can do what their goal asked for, which is the last node of the plan.

## 4. Learner input

### Items

```json
{"ok":true,"items":[{"type":"answer","id":"...","toolCallId":"...","kind":"quiz","question":"...","answers":[{"index":1,"label":"About 10"}],"dontKnow":false,"confidence":70,"correct":true}],"openQuestion":null,"cursor":"..."}
```

- `{"type":"message","id","text"}` is something the learner typed on the lesson page.
- `{"type":"answer",...}` is an answer.
  - `kind` is `quiz` for a `probe` or `quiz`, `explain` for a `recall` or `explain`, or `ask`. `toolCallId` names the question.
  - It always carries `question`, `dontKnow`, and the picked `answers` as `index` and `label`, with no `value`.
  - LearnHarness shuffles `probe` and `quiz` options, so `index`, counted from 1, is the order the learner saw, not your array's order. Match picks by `label`, so give every option a distinct label.
  - It carries whichever of these the page recorded. `text` is a typed answer, to free recall or to an `ask` without options. `other` is the "Other" text. `thinking` and `readingThinking` are the learner's reasoning.
  - A `probe` or `quiz` answer that picked an option has `correct` and `confidence`, one of 0, 30, 50, 70, 90, 100.
  - With `dontKnow` true, `correct` is false and `confidence` is absent. The learner declined, which is not a wrong pick.
- `{"type":"skip","id","toolCallId","kind"}` is a skip. Re-ask or move on. To re-ask, send the question again with the cursor from the reply that carried the skip. With the question's old `--after`, it counts as a repeat (section 2) and saves nothing.
- `images` on a message or an answer is how many images the learner sent with it from the lesson page, and `imagesNote` says so in words. `lh` cannot show an image, and a message that is only an image has an empty `text`. Open the lesson page and look before you reply. In `lh show`, the line in `messages` keeps the count.

LearnHarness never grades free recall. For an answer of kind `explain`, compare `text` with the `correctAnswer` you committed (`openQuestion.input` in the reply that asked it, or the question's call in `lh show`), and give your grade in your next turn. Grade against the committed answer as written.

`lh answer` only reads, so running it twice returns the same items, in order.

### The lesson page and Takeover

The learner is the owner of this computer. Chat is the default way to teach them. They can reach the lesson page through the "Take over" button in the Cursor app, which gives them your desktop. That works well at a computer and is slow from a phone. Offer it when they ask for it, or when a diagram needs it, and go back to chat when they want.

While the learner has taken over your browser, you are paused. They answer, skip, or type on the page, then click "I'm done", and you resume. On resume, run `lh answer "$L"` once and act on its items. A question they answered there is closed, so do not submit it again. Empty items mean they did nothing. Ask them in the Cursor app's chat what they want.

Use `--wait` only when the learner answers on the page outside a takeover, while you keep running:

```bash
lh answer "$L" --wait --timeout 300
```

`--wait` takes no value. It checks every 2 s until there is at least one item, for 600 s unless `--timeout <seconds>` says otherwise. A timeout (exit 2) means the learner has not answered. Wait again, or ask them in the Cursor app's chat.

### Save an answer: `lh submit`

The guide has the loop and what goes in the chat message. These are the exact rules.

Picks are option numbers, read and sent by number, not by label: the number the learner saw, which is `number` in `openQuestion.options`. The lesson page letters the options of a single-select question in the same order, so a learner who reads the page and says A means 1, B means 2. `probe` and `quiz` options are shuffled, and `openQuestion.input` and the question's call in `messages` keep your authored order, so never number options from those. `ask` options keep your order.

| field | for | meaning |
|---|---|---|
| `picks` | `probe`, `quiz`, `ask` with options | option numbers from `openQuestion.options` (the card's numbers), counted from 1; one pick unless the question is multi-select |
| `confidence` | `probe`, `quiz` | required with a pick: 0, 30, 50, 70, 90 or 100 |
| `dontKnow` | `probe`, `quiz` | `true` for "I don't know"; no picks and no confidence |
| `thinking` | any question with options | the learner's reasoning, optional |
| `other` | `ask` with options | the learner's own answer in place of a pick, or beside picks on a multi-select question |
| `text` | `recall`, `explain`, `ask` without options | the typed answer |

A skip is `{"skip":true}`, alone.

- A question with options is multi-select when `openQuestion.input.multiSelect` is `true`. For a question without options, the typed answer goes in `text`, whatever `multiSelect` says.
- On an `ask`, the learner's own answer goes in `other`: text typed in place of a pick, or, on a multi-select `ask`, an extra answer typed beside picks. A reason for their pick goes in `thinking`. A single-select `ask` takes a pick or `other`, never both: if the learner picks and also types an answer of their own, ask which one they mean.
- In the widget, list only the numbered options and, for a `probe` or `quiz`, "I don't know". Add no typed-answer option of your own: for an `ask`, the widget's free-text input (`allowCustom`) stands in for the card's "Other". The learner can type their pick and their reasoning there, or send the reasoning as a chat message.
- Collect the confidence before you say or hint whether the pick is right. The learner wants it that way, and the confidence counts only when it comes first.
- Send the question and the widget in one message, so that nothing arrives after the question.
- Only your main chat agent can raise a widget. Workers and routine runs cannot.
- Leave the card closed for a question that chat text and the widget can show.

`lh submit` reads the lesson, checks the answer against the question that was open at `--after`, and saves it through the lesson page's own routes, so the stored answer, with the grade for a `probe` or `quiz`, is the one the page would store. The reply is what `lh answer` returns right after the save, plus `"repeat"` and the question's `toolCallId`. For a `probe` or `quiz`, its answer item has `correct`: tell the learner the result from that. Other kinds have no grade. `--after` must be the current cursor. A refusal saves nothing:

| code | what to do |
|---|---|
| `usage` | The JSON does not parse, has an unknown field, or a pick that is not a whole number (`null` included). |
| `invalid` | The answer does not fit the question: a pick without a confidence, a pick out of range, a field the question does not take. `problems` says what; `options` lists the card's numbers and labels. |
| `unread_input` | The learner typed something after `--after`. Read `items`, then submit again with the new `cursor`. A message typed in the instant between `lh submit`'s read and its save is not caught: the answer is saved, and the message comes back in the reply's `items`, so read them before you grade. |
| `answered` | The question already has a different answer or skip, saved on the page or by an earlier submit. `saved` shows it as the stored answer reads, with `index` and `label` per pick. |
| `bad_after` | `--after` is not a message in this lesson. Use the reply's `cursor`, after reading its `items`. |
| `no_open_question` | No question was open at `--after`, or you posted a turn after the question. Run `lh answer "$L"` and look at `openQuestion` before you submit again: with a later cursor, the answer is saved to the question that is open now, which can be a newer one. |
| `refused` | The page route refused the save; `error` says why. |

A retry is safe. Rerun the same `lh submit` with the same `--after`, or with a cursor `lh show` gave you since, before you reply to the answer: when the first one landed, the reply has `"repeat":true` and nothing is saved again. The rerun must send the same body, `thinking` included. A different body gets `answered`, even with the answer's own `--after`.

**Math in chat.** Grok Bot chat does not treat a single `$` as math. When you copy a question, teaching text or a plan into chat, write `$...$` as `\( ... \)`. Display math (`$$...$$`) and fenced `mermaid` blocks render as they are. The card screenshot already shows math as the page renders it.

**Never build the request by hand.** `lh submit` sends picks by number and never handles the question text. If you must still hand-build a request body (for `curl`), pass it through `--file`, a single-quoted heredoc (`<<'EOF'`) or `curl --data-binary @file`, never a double-quoted string. In a double-quoted string, bash expands `$name` (an unset `$n` becomes nothing, so `$n$` arrives as `$`) and runs any `$(...)` in the lesson text while it builds the body. A bench run found those three paths clean in every case. When an answer is saved, LearnHarness restores the question text, option labels and explanation from the stored question, but not in every case:

- An option whose text has a backslash right before a newline can arrive, through bash, in another option's form, and the pick can then take that option's label.
- A shell variable that is set can turn one option's text into another option's: with `m=2` set, `$m$` arrives as `2$` and can take the label of an option `2$n$`. LearnHarness cannot see your shell.
- Leftovers of `$?`, `$$` and `$(...)` stay as they were sent.

The page's answer route also does not check that `confidence` is one of the page's values (it stores `null` or `150` as sent), and takes `correct` from the request instead of grading it. `lh submit` sends only the page's confidence values and grades with the page's own code.

## 5. Refusals and recovery

LearnHarness runs its checks before it saves anything, so a refused turn adds nothing to the lesson's transcript. Fix it and resend. Refusals about a lesson carry the `cursor`; `not_found`, `not_bot_run`, `key_required`, `bad_find`, `usage`, the `forbidden_*` codes, and a create's `save_failed` do not.

| code | what to do |
|---|---|
| `unread_input` | The learner added input after your cursor and after the last saved Bot Teacher turn. Read `items`, take the new `cursor`, and respond to that input. |
| `open_question` | Wait for the open question's answer or skip. |
| `wrong_phase` | Use one of the kinds in `allowed`. |
| `invalid` | The payload failed the tool's checks. `problems` says what to fix, one line per field, such as `type must be "predict" or "check", not "foo"`. |
| `bad_after` | `--after` is not a message in this lesson. Use the reply's `cursor`, after reading its `items`. |
| `not_found` | No lesson with that id. |
| `not_bot_run` | The lesson belongs to LearnHarness's own model. Create your own with `lh lesson new`. |
| `key_required` | `lh lesson new` needs `--key`, which makes a rerun return the same lesson. |
| `bad_find` | The `lh graph find` input is not `{"propositions":[...]}` as section 7 describes. `problems` says what to fix. |
| `bad_findings` | The `lh findings` input failed the extractor's or auditor's checks (section 7). `problems` says what to fix. Nothing was written. |
| `chains_not_accepted` | The `lh findings` input had a chain. LearnHarness does not take chains from a Bot Teacher. Nothing was written. Resend the same findings with `"chains": []`. |
| `stale_batch` | The `messageIds` you sent are not the lesson's first unread batch now, usually because new teacher text joined it. `batch` holds the current ids. Run `lh extract-view` again and redo the findings for that batch. |
| `graph_disabled` | The learner turned the knowledge graph off in LearnHarness's settings, so `lh findings` writes nothing. Skip findings while it is off. The batch stays unread, so once the graph is back on, send it again. |
| `settings_unreadable` | LearnHarness's settings file exists but cannot be read, or its graph switch is not `true` or `false`, so `lh findings` cannot tell whether the learner has the graph on, and writes nothing. Skip findings and tell the learner: the file is `settings.json` in `LH_DATA_DIR` (`/workspace/lh-data/settings.json` with the start command in the guide). Do not edit it yourself. The batch stays unread, so once the file is fixed, send it again. |
| `graph_busy` | Something else held the graph for over 20 seconds, usually LearnHarness's own extraction of another lesson. Nothing was written. Wait a minute and resend the same findings. |
| `usage` | `lh` refused the command line before sending it: a missing flag, a misspelled flag, JSON that does not parse. |
| `save_failed` | The disk write failed. Rerun the same command; for `lh findings`, read section 7 first. |
| `internal_error` | LearnHarness failed on its own bug and saved nothing. Read `/workspace/lh-server.log`. Resending the same turn fails the same way. |
| `forbidden_origin`, `forbidden_host` | The request came from a browser, or through a non-loopback host name. Call through `lh` on this computer. A host name that is neither `localhost` nor an IP address gets `{"error":"This host name is not allowed. ..."}` with no `code` instead; the fix is the same: keep `LH_URL` at `http://127.0.0.1:<port>`. |

**A lost reply.** If a turn's reply never arrives (a timeout, a crash), resend the same turn with the same `--after`. When the first send did land, the resend returns `{"ok":true,"repeat":true,...}` and saves nothing, and for a question that is still open it carries `openQuestion`. Resend the exact same content, because a reworded `say` counts as a new turn. If you no longer have the content, run `lh show "$L"`: when your turn is in `messages`, take the cursor from that reply and carry on.

**Resuming a lesson.** The lesson's state lives in LearnHarness, not in your notes. `lh show "$L"` returns `phase`, `plan`, `openQuestion` (section 2), every message (questions keep their `toolCallId`), any unread `items`, and the `cursor`. That is enough to pick up after losing your memory, or to continue a lesson that an earlier Bot Teacher started and then stopped. To resume, run `lh show` with the lesson id; to start fresh, create a new lesson. Any notes you keep name the lesson id and the date, so an old notes file never looks like a lesson to resume.

**Only you write.** You are the only one who creates the lesson and sends turns. If you start workers, they research or draft and report back to you, and you send the turns. A worker may run `lh show` and `lh answer`, which only read. Two writers would interleave turns.

## 6. Method: LearnHarness's own prompts

The cursor rules above are mechanics. For how to probe, plan and teach, read LearnHarness's prompts. They are written for its model's tools, so translate the tool names with the table below.

- `src/agent/system-prompt.md`: the shared base, voice and philosophy.
- `src/agent/prompts/prober/10-probe-doctrine.md`: the probe.
- `src/agent/prompts/teacher/`: `05-method.md`, `10-planning.md`, `20-teaching.md`, `28-predictions.md`, `30-question-principles.md`. Skip `40-jobs.md` and `50-demos.md`, which cover tools you lack. `20-teaching.md` says `ask_user_question` arrives behind the "Check your understanding" button. On the page it arrives open; only a teach-phase `quiz` or `explain` of type `check` sits behind the button.
- `src/agent/prompts/shared/`: `10-voice.md`, `15-accuracy.md`, `16-mental-model.md`, `17-learning-evidence.md`, `20-question-tools.md`, `25-confidence.md`, `40-formatting.md`. `18-saved-session-evidence.md` (`grep_sessions`, `query_sessions`) and `30-learner-files.md` cover tools you lack.
- `src/agent/subagents/extraction.ts`: the extractor's and the auditor's instructions (`EXTRACTOR_INSTRUCTIONS`, `AUDITOR_INSTRUCTIONS`) and their tools' schemas (`sessionFindingsSchema` for `submit_findings`, `auditSchema` for `submit_review`), for lesson close. The file builds the extractor's text from pieces, so read the assembled copy that `lh extract-view` returns in `method` (section 7).

| LearnHarness tool | `lh` command |
|---|---|
| plain text, or `send_to_user` | `lh say` |
| `ask_user_question` | `lh ask` |
| `probe` (the probe prompt calls it `quiz`) | `lh probe` |
| `recall` (the probe prompt calls it `explain`) | `lh recall` |
| `probe_done` | `lh probe-done` |
| `plan_init` | `lh plan`, with the `mermaid` text as input |
| `quiz` (teacher prompts) | `lh quiz` |
| `explain` (teacher prompts) | `lh explain` |
| `list_sessions`, `list_propositions` (prober and auditor) | `lh graph sessions`, `lh graph propositions` (section 7) |
| `find_candidates` (auditor) | `lh graph find --file`. To continue a search where the tool takes `cursor`, resend the same entry, `hints` included, with `offset` set to its `nextOffset` (section 7) |
| `submit_findings` (extractor) and `submit_review` (auditor) | `lh findings` (section 7) |

The input fields match the tools' fields. The prompts call the `readingThinking` field `thinkingWhileReading`. Where a prompt says "end your turn" after a question, wait for the learner's input.

`lh` has no equivalent for these tools. Where a prompt relies on one, use your own tool and put what you learn into a `say`:

| LearnHarness tool | your stand-in |
|---|---|
| `research` | web search and fetch, or workers |
| `visual` | Mermaid in chat, or a screenshot of HTML or SVG you render for anything exact; generated images are illustrations, not exact diagrams |
| `pdf` | poppler-utils on this computer |
| `find`, `ls`, `grep`, `read` | your shell on this computer; copy the learner's notes here first |
| `demo` | screenshots plus a widget on a phone; interactive only through Take over |

Workers can research and draft, but they cannot raise widgets or talk to the learner.

## 7. The knowledge graph

LearnHarness keeps one knowledge graph across all lessons: the facts (`propositions`) each lesson taught, grouped by the session, the lesson or imported notes file, they were first learned in. The commands in the table only read it; `lh findings` adds to it. None of them calls a model.

| command | reply |
|---|---|
| `lh graph sessions` | `sessions`: every lesson or notes file that added facts, newest first, with its `id`, `name`, `kind` (`chat` or `file`), `propositions` (how many facts it added) and dates. `proberText` and `auditorText` are LearnHarness's own `list_sessions` output for its prober and its auditor. |
| `lh graph propositions <session>` | `propositions`: the facts first learned in that session, each with `nodeId`, `name`, `statement` and `aliases`. `proberText` and `auditorText` as above. An unknown id gives `[]`. |
| `lh graph find "<query>" [--offset <n>]` | Facts already in the graph that look like the query, five per page, best first: `matches` has one entry for each query, with the query's id as `propositionId` (`"query"` here, there is no `id` field), and `matches[0].candidateIds` points into `candidates` (each with `statement`, the `matchedAliases` that matched, and the `sessions` it came from). `nextOffset` is the `--offset` for the next page, or `null`. Word overlap only, so a miss does not prove the fact is new. |
| `lh graph find --file <path>` | The same for several draft facts at once. The file (or stdin) is `{"propositions":[{"id":"p1","name":"Chain rule","statement":"...","aliases":[],"hints":["composition"],"offset":0}]}`; only `id` and `name` are required, and each `id` once. Each entry of `matches` names its fact in `propositionId`. This is LearnHarness's auditor's `find_candidates`. |
| `lh extract-view <lesson>` | Your lesson's teacher text that has not been read for the graph yet, as LearnHarness's extractor reads it. A passage counts as read once its findings are merged, even if it added no facts. `batches` holds it oldest first, each with a `view` (`TEACHER [message id] text` passages) and its `messageIds`. `digest` lists what this lesson already added to the graph, including existing facts it linked to, and `prompt` is the extractor's input for the first batch: the digest, then that batch's view. `method` holds the instructions LearnHarness's extractor and auditor models receive as their system prompt, and the tool each one submits with: `method.extractor` and `method.auditor`, each with `instructions`, the `tool` name, and `parameters`, that tool's JSON schema, whose field descriptions carry details the instructions leave to them. The extractor's part adds one rule of LearnHarness's for a Bot Teacher, at the head of its `instructions` and on the `chains` field of its `parameters`: send `"chains": []`. The auditor's lookup tools are `lh` commands instead ("Close a lesson", step 3). Like `lh show`, it carries the lesson's `cursor` and any unread `items`. Bot-run lessons only. |

A bad `find` body is refused with `bad_find` and `problems` (section 5).

### Close a lesson

After the lesson's closing `say`, and before the count line for the learner, add what it taught to the graph. You do the work of LearnHarness's extractor and auditor, its two graph models; LearnHarness checks your result and writes it. Do it once, at the end, not during the lesson. Read the instructions from `method` once per close, from an `lh extract-view` reply, not from memory: they change when LearnHarness updates. The reply is long (tens of kilobytes for a long lesson) and `method` comes last, so read `view.json` (step 1) with `jq` rather than printing the whole file:

```bash
jq -r '"== EXTRACTOR ==", .method.extractor.instructions, "", "== AUDITOR ==", .method.auditor.instructions' view.json   # once per close
jq '.method.extractor.parameters, .method.auditor.parameters' view.json          # once per close
jq -r '.prompt' view.json                                                         # each batch
jq -c '.batches[0].messageIds' view.json                                          # each batch
```

1. `lh extract-view "$L" > view.json`. If `batches` is `[]`, everything is read: you are done.
2. **Extractor.** Follow `method.extractor.instructions` over `prompt`: what this lesson already added (the digest), then the first batch's teacher text. Draft `{"propositions":[...],"chains":[]}` as `method.extractor.parameters` describes. Each fact's `messageId` is the id in the label of the `TEACHER [id]` passage it came from. Draft no chains and always send `"chains": []`: LearnHarness refuses any chain from a Bot Teacher with `chains_not_accepted`. The instructions in `method` open with the same rule; skip the parts of them that ask for chains.
3. **Auditor.** Put your drafted facts in a file as `{"propositions":[{"id":"p1","name":"...","statement":"...","aliases":[]}]}`, each without its `messageId` and with no `chains` (`lh graph find` refuses unknown fields), and run `lh graph find --file drafts.json`. Its `matches` and `candidates` are the auditor's input, the five ranked candidates per finding its instructions describe. Follow `method.auditor.instructions` to decide which facts are already in the graph. Its tools are `lh` commands: `find_candidates` is `lh graph find` (add `hints` for other wording; to continue a search where the tool says `nextCursor`, resend that fact's same entry, `hints` included, with `offset` set to its match's `nextOffset`, because a different `hints` list is a different search), and `list_sessions` and `list_propositions` are `lh graph sessions` and `lh graph propositions`. Write the result as `{"links":[{"id":"p1","linkTo":"n_..."}]}`, or `{"links":[]}` when nothing matches.
4. Send both, with the batch's `messageIds` from `view.json`, as `lh findings "$L" --file findings.json` (format below).
5. If the reply's `remaining` is above 0, go back to step 1. The digest now holds what you just added, and the next batch builds on it.
6. When `remaining` is 0, send the learner the reply's `learnerLine` in your chat, as written. Do not save it with `say` or in a question's `text`. It would be new teacher text: `lh extract-view` would list it as unread, and it holds no fact to add.

`learnerLine` counts the whole lesson, not just the last batch, so it stays right after a lost reply or a close run in more than one go; resending the last findings returns it again (`alreadyRead`). The counts are read from the graph each time a reply is built, so if the learner deleted facts or lessons in between, a resend's line follows the graph as it is now, as `lh graph sessions` does: a deleted fact drops out, and a fact this lesson linked to counts as new once the lesson that created it is deleted. On the lesson page, the coverage ring next to the phase chip empties within a few seconds, and the facts appear in the graph on LearnHarness's home page, `http://127.0.0.1:3000/` (your port if you changed it).

If you teach more after the close, the new text is unread. Run the steps again when you finish.

Chains that bots wrote before LearnHarness stopped taking them stay in the graph. To remove one, delete one of its facts in the graph view, which removes every chain that names that fact; that deletes the fact for every lesson, so leaving the chain is also fine.

If a lesson closed without this, because the session ended or a reply was lost, run the same steps later, from step 1, at any time. `lh extract-view` lists only what is still unread, and findings resent for a batch that is already read return `"alreadyRead": true` (with the graph on) and write nothing, so running the steps twice is safe. Your notes name each lesson's id (section 5); run `lh extract-view` on any lesson whose close you are not sure of. A `graph_disabled` or `settings_unreadable` refusal means skip this step for now (section 5). Nothing before `lh findings` tells you the graph is off, so you may meet that refusal only after the extractor and auditor work; keep your findings file and send it again once the graph is back on, after `lh extract-view` shows the same batch.

### Add your findings

`lh findings <lesson> --file <path>` (or the JSON on stdin) merges what you found in the first batch of `lh extract-view` into the graph. LearnHarness checks it and writes it the way it writes its own extractor's and auditor's output. The input is:

```json
{
  "messageIds": ["<the batch's messageIds from extract-view, in any order>"],
  "findings": {
    "propositions": [
      { "id": "p1", "name": "Chain rule", "statement": "...", "aliases": [], "messageId": "<one of messageIds>" },
      { "id": "p2", "name": "Derivative", "statement": "...", "messageId": "<one of messageIds>" }
    ],
    "chains": []
  },
  "verdicts": { "links": [{ "id": "p2", "linkTo": "<an n_ id from lh graph find>" }] }
}
```

- `messageIds` names the batch. It must be the first unread batch's ids, all of them; order does not matter. LearnHarness rebuilds that batch itself and refuses a mismatch with `stale_batch`.
- `findings` is the extractor's `submit_findings` input: new facts only, each with its own id (`p1`, `p2`, ...; not the id of a fact already in the graph), a non-blank `name` and `statement`, and the `messageId` of the passage that states it. `chains` is always `[]`; a request with any chain is refused with `chains_not_accepted` and writes nothing. A batch with nothing new takes `"propositions": []`: it is marked read with nothing added, so send that only after reading the batch.
- `verdicts` is the auditor's `submit_review` input: a link says your fact is that existing fact (an id from `lh graph find`). Leave a fact out of `links` to add it as new.
- The reply has `merged`, the `nodes` added, `chains` (0, since you send none), `droppedChains` when the merge's simplification pass removed chains that a leaner chain makes redundant (other lessons' chains), `read` (the messages now read) and `remaining` (unread batches left). It also carries the whole lesson's totals so far: `newFacts` (the lesson's `propositions` in `lh graph sessions`), `linkedFacts` (every `links` entry the lesson's merges wrote, a `save_failed` send's included, less any the learner has since deleted) and `learnerLine`, the sentence for the learner built from those two. Run `lh extract-view` again before the next batch: the digest changed.
- Resending findings for a batch that is already read returns `"merged": false, "alreadyRead": true`, the lesson's totals and `learnerLine`, and writes nothing. Before that, a resend can still get `graph_disabled` while the graph is off, `chains_not_accepted` when it has a chain, `bad_findings` when its JSON fails the shape check or a `messageIds` entry is not a teacher passage of this lesson, or `graph_busy` (section 5). Its facts and links are not checked against the graph.
- Every field takes real JSON values: an array, not a string holding one (LearnHarness repairs that for its own model, not for `lh`). Leave an optional field out rather than sending `null`. Unknown fields are refused.
- Facts you add are tagged `"source": "external"` on their lines in `graph/nodes.jsonl` in `LH_DATA_DIR` (`/workspace/lh-data/graph/` with the start command in the guide). A linked fact adds a tagged line too, with the existing fact's id and your wording: the graph keeps the existing name and statement and shows the statement you sent as an alias.
- A `save_failed` reply means a disk write failed partway: some facts, and some of the batch's messages, may already be recorded, so resending the same findings can add facts twice or get `stale_batch`. Run `lh extract-view` first: facts that landed are in its `digest`, and its first batch lists the messages still unread. Send findings for that batch, leaving out facts already in the digest.
