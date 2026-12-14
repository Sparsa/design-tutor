# Grill mode: questions, grading, progress

## Question ladder

| Level | Kind | Example |
|---|---|---|
| 1, recall | name or locate | "Which drain state follows `DRAIN_WRITE` on a hit?" |
| 2, mechanism | explain one step | "Why does the store-buffer head leave one cycle after the cache write?" |
| 3, scenario | predict a sequence | "Hart 0 stores to an address in hart 1's reserved 8-byte granule. Does hart 1's reservation survive, and why?" |
| 4, counterfactual | what if | "What would break if the drain popped in the same cycle as the write?" |
| 5, verification | what would catch it | "If the core forwarded a stale value here, which check reports it, and could a known-difference rule hide it?" |

Draw questions from the area's question list in the map, and write new ones from claims the user has not been
tested on. Mix levels within a round. Ask at least one level 3 or higher question per round once the warm-up is
done: reasoning questions show understanding; recall questions only show memory.

The map grades newcomer questions easy / medium / hard. Use one scale everywhere:

| Map grade | Grill level |
|---|---|
| easy | 1-2 |
| medium | 3 |
| hard | 4-5 |

Phrase questions so that the answer can be graded against the source. "What do you think about the store buffer?"
cannot be graded; "how many entries can be waiting to drain, and what stops a new push?" can.

## Round format

```
**Round 3 — store buffer (levels 2-4)**

**Q1.** <question>

**Q2.** <question>

**Q3.** <question>

Answer in any order; "skip" is fine.
```

Two to four numbered questions, and at most about eight answerable items in total when you count lettered or
numbered sub-questions. A four-part question counts as four items, not one.

Do not include hints or recommended answers in the round. A question must not state a fact that answers another
question in the round, name the signal or state to look at, or say where to look. Scenario facts that the user is
handed (addresses, hart numbers, a sequence of events) are allowed; conclusions are not. For example, do not
write "as Q1 shows, clearing is coarser than SC matching" or "justify your answer with the drain FSM"; both give
the mechanism away.

If the user asks for a hint, give the smallest one (for example, which file or signal to look at), and note in
the progress file that a hint was used.

## Answer key

Before showing a round, write the answer key to `<state>/answer-keys/round-N.md` (for example
`.design-tutor/answer-keys/round-3.md`). For each question it states the expected answer, the citation
(`path:line` [anchor]) and the misconception a wrong answer is likely to reveal. Run the checker on the key
before using it.

Keep the key out of the reply. Recommend git-ignoring `.design-tutor/answer-keys/`: the key is for you and the
user, not the repository. Grade against the key and a fresh read of the source, not against the user's answer.

## Grading

For each answer:

- **Verdict**: correct / partly correct / wrong / skipped.
- **Evidence**: the citation (`path:line` [anchor]) that decides it. Re-read the source while grading; don't grade
  from memory of the map.
- **Why**: one or two sentences. For partly correct or wrong answers, name the misconception ("assumed the pop is
  combinational", "mixed up the granule that clears a reservation with the exact address an SC must match"),
  because that is what the next questions should target.
- If the user's answer is right and the map is wrong, say so, fix the map, and thank them: this happens with
  AI-written maps, and it is valuable.
- If the question itself was ambiguous, say so, accept a reasonable reading, and rephrase it for next time.

Then a short scoreboard for the round and a one-line suggestion of what to do next. Write the grading to
`<state>/tmp/last-grade.md` and run the checker on it before showing it.

If a verdict depends on something being absent ("the cache never clears the other hart's reservation"), show the
search command and its result, not a single line.

## `progress.md`

One file per state directory, human-readable. Keep the session log append-only; update the areas table in place:

```markdown
# Progress

## Areas
| area | level reached | last session | weak topics |
|---|---|---|---|
| store-buffer | 3 | 2026-12-14 | push/pop lag, forwarding at the drain cycle |

## Sessions
### 2026-12-14, store-buffer
- Q: when does the head leave the buffer? — partly correct (said same cycle as write). Misconception: pop is
  combinational. Evidence `dcache.sv:101` [`sb_pop`] and `dcache.sv:150-152` [DRAIN_POP].
- Q: ... — correct.
Next: one more level-3 round on forwarding, then the show-mode run "store drains while a load reads".
```

Raise "level reached" for an area when the user answers two questions at that level correctly in a row without
hints. Keep weak topics until they have been answered correctly twice.

Progress files record the user's weak topics, wrong answers and misconceptions. They are personal by default:
recommend adding `.design-tutor/progress.md` to `.gitignore`. The map itself may be shared with the team.
