# 42: Bench: one real lesson in the bot's chat

Status: open
Blocked by: 40, 41, 46
Risk: pre-release
Gate: human (Ven runs one real lesson through the Watcher)
Host: laptop
Touches: none

This is the only box check for tickets 36, 37, 40, 41 and 46. The box runs ticket 35's build now. The saved-lesson format moves to version 2, which that build cannot read, so the data folder is backed up first.

- [ ] Data folder backed up. LearnHarness updated to the bench branch and started with no API keys.
- [ ] An old lesson still reads. The two old Bench 2 lessons (chat_mvzen211_0a859d0f, chat_mvzenc8e_74316c4b) open.
- [ ] One real lesson, taught in the Grok Bot's chat from probe to close, on a phone. The learner does not open the lesson page unless they want to.
- [ ] For each question, the bot runs two commands. The bot reports any place where it needed more.
- [ ] Option numbers in chat match what `lh submit` saves.
- [ ] No LearnHarness model call in the server log.
- [ ] The close adds facts and ends with nothing unread.
- [ ] The lesson page and the card open in a real browser and look right (ticket 37 rebuilt them on upstream's new page code and had no browser).
- [ ] The owner says whether the lesson felt better or worse than the Japanese lesson, and what was slow.

## Box steps

The Teacher Bot does these steps. Ven is the learner in step 5 and looks at the page in step 6. Branch: `external-teacher-bench-5`. Commit: `BENCH_SHA`.

1. Stop LearnHarness: stop the server process that you started. Then run `lh show no-such-lesson`. It must exit 3 (`unreachable`).

2. Back up the data. This build saves lessons in a format that the present build cannot read.

   ```bash
   test ! -e /workspace/lh-data.before-42 && cp -a /workspace/lh-data /workspace/lh-data.before-42
   diff -rq /workspace/lh-data /workspace/lh-data.before-42 && echo "backup is complete"
   ```

   Continue only if the last line is `backup is complete`.

3. Update LearnHarness:

   ```bash
   cd /workspace/learnharness
   git log --oneline -1        # write this down: it is the build to go back to
   git checkout -- AGENTS.md   # next dev rewrites this file
   git status --short
   ```

   If `git status --short` lists a changed file, stop and report it. If it does not:

   ```bash
   git fetch origin +refs/heads/external-teacher-bench-5:refs/remotes/origin/external-teacher-bench-5
   git checkout -B external-teacher-bench-5 origin/external-teacher-bench-5
   git log --oneline -1        # must be BENCH_SHA
   npm ci && npm run plugins:setup && npm run plugins:build-core
   ```

   Start the server with the start command in section 1 of `docs/external-teacher.md`. Use no API keys. Repeat `lh show no-such-lesson` until it prints `{"ok":false,"code":"not_found"}`.

4. Check the old lessons. For the last real lesson (`chat_mwxcy57c_6bf48c02`) and for the two old test lessons, the read must exit 0 and the page must answer 200:

   ```bash
   for id in chat_mwxcy57c_6bf48c02 chat_mvzen211_0a859d0f chat_mvzenc8e_74316c4b; do
     lh show "$id" > /dev/null; echo "$id read: exit $?"
     curl -s -o /dev/null -w "$id page: %{http_code}\n" "http://127.0.0.1:3000/chat/$id"
   done
   ```

5. Read `docs/external-teacher.md` again from the start. It is new, and it replaces the guide that you know. Then teach Ven one real lesson in your chat, from the probe to the close. Ven chooses the topic and uses a phone. Do not ask Ven to choose a mode. While you teach, write down:
   - each question that needed more than two `lh` commands, and why;
   - each refusal: the command and its `code`;
   - each place where the guide was not clear.

6. After the close, check the lesson. `L` is its id.

   ```bash
   lh extract-view "$L" | jq '.batches | length'     # must be 0
   grep -iE 'turn refused|models_not_configured|Error:' /workspace/lh-server.log || echo "no model turn, no error"
   ```

   - The last `lh findings` reply has `"merged":true`, `newFacts` above 0 and `"remaining":0`.
   - For one `quiz`, the number that Ven chose in chat and the saved answer are the same option.
   - Send Ven a screenshot of `http://127.0.0.1:3000/chat/<lesson id>` and one of `http://127.0.0.1:3000/chat/<lesson id>/card`. Ven says if they look right.

7. Report:
   - pass or fail for each step, with the output of each check that failed;
   - your notes from step 5;
   - Ven's answers: was the lesson better or worse than the Japanese lesson, and what was slow?

Leave this build and `/workspace/lh-data.before-42` in place.

### Go back to the old build

Do this only if Ven asks for it. The lessons made on the new build stay in `/workspace/lh-data.after-42`.

1. Stop the server.
2. `cd /workspace/learnharness && git checkout -- AGENTS.md && git checkout --detach <the commit from step 3> && npm ci`
3. `mv /workspace/lh-data /workspace/lh-data.after-42 && cp -a /workspace/lh-data.before-42 /workspace/lh-data`
4. Start the server as before.

## Comments
