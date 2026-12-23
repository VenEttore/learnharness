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

The parent writes the exact box commands when 40, 41 and 46 are merged.

## Comments
