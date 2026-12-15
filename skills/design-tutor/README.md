# design-tutor

An agent skill that teaches you how a hardware design and its verification benches really behave—compatible with any LLM coding agent or model.

AI agents now write and review much of the RTL and testbench code that engineers have to sign off on. Reading it
is slow, and a fluent AI summary is easy to accept without checking. design-tutor is built so that you end up
understanding the design, not just trusting a summary:

- **Every claim is checked against the source.** Each claim cites `file:line` and names a code identifier that
  must appear on those lines. A bundled script checks the citations before you see the answer. Claims that fail
  are fixed or marked "not verified".
- **You do the thinking.** In grill mode it asks questions, waits for your answers and grades them against the
  code. It does not grade against its own summary.

## Modes

| Mode | Ask for example | What you get |
|---|---|---|
| **map** | "map the store buffer", "where do I start?" | One file per area under `.design-tutor/map/`: purpose, interfaces, state and timing, numbered claims with citations, questions graded easy/medium/hard, and open points |
| **explain** | "walk me through a store draining into the L1D" | One concrete scenario, followed cycle by cycle, with the reason for each step. Ends with which bench check would catch a bug there |
| **grill** | "grill me on the LR/SC reservations" | Rounds of 2-4 questions, answers graded with evidence, misconceptions followed up, and progress kept in `.design-tutor/progress.md` |
| **show** | "show me the waveform for that" | A small directed simulation in a scratch folder and a table of the signals involved. It runs only after you confirm, and only if `[show]` is configured |

The modes chain together: map an area, ask for an explanation of one scenario, get grilled on it, then simulate
the step that tripped you up.

## Setup

1. Install the skill into your agent's skills directory (see the [repository README](../../README.md) for `~/.agents/skills/`, `~/.claude/skills/`, `~/.gemini/skills/`, or direct `SKILL.md` loading), for example:

   ```bash
   ln -s ~/src/design-tutor/skills/design-tutor ~/.agents/skills/design-tutor
   ```

2. In the repository you want to learn, copy the example configuration from `<skill-dir>/assets/design-tutor.example.toml` and edit it:

   ```bash
   cp ~/src/design-tutor/skills/design-tutor/assets/design-tutor.example.toml .design-tutor.toml
   ```

   It lists:
   - the **source trees**, with read-only flags for drops you must not touch;
   - the **documents**;
   - the **areas** you want to learn, each with its files and a short note.

   The full format is in [`references/config.md`](references/config.md). If there is no configuration, the skill
   offers to write one with you.

3. Keep personal state out of git:

   ```gitignore
   .design-tutor/progress.md
   .design-tutor/answer-keys/
   .design-tutor/tmp/
   ```

   The map (`.design-tutor/map/`) can be committed and shared with the team.

4. Optional: fill in `[show]` to enable simulations:
   - `setup` and `command`: how to run the simulator;
   - `scratch`: a scratch folder outside every source tree;
   - `busy_check`: a command that exits 0 only when it is safe to start a simulation;
   - `timeout_seconds`: how long a run may take.

## Citations and the checker

Citations have the form `` `path/file.sv:120-124` [signal_name] ``. The rules:
- The anchor is required. It must be a code identifier of at least three characters, matched as a whole word, on
  the cited lines.
- An anchor that appears only in a comment does not count.
- Ranges are capped in length.
- Paths must stay inside a configured source root.

To check any file yourself:

```bash
python3 <skill-dir>/scripts/check_citations.py --config .design-tutor.toml .design-tutor/map/*.md
```

(For example, `~/src/design-tutor/skills/design-tutor/scripts/check_citations.py`.)

The exit codes:
- `0`: every citation holds;
- `1`: at least one citation is broken, listed with its file and line;
- `2`: a configuration or usage error.

It needs Python 3.11+, or Python 3.9+ with `tomli`. The checker proves that the anchor is on the cited line. It
cannot prove that the line supports the claim, so the skill also re-reads a few claims against the source after
writing a map.

## Safety in show mode

- It never starts a simulator without asking you first. It shows you the resolved command before running it.
- Every run goes into its own folder under `scratch`. It never builds inside a live build directory and never
  copies one.
- It runs `busy_check` first and stops if a regression may be running.
- It takes `git status` of every source tree before and after the run, and reports any change.
- If `[show]` is missing or the simulator fails to start, it says so and falls back to explain mode. It never
  pretends a run happened.

## What it does not do

- It does not review diffs for bugs.
- It does not write or change RTL or benches.
- It does not run regressions.
- It does not stress-test plans or decisions; a general grilling skill handles that.

It only reads the design. It writes only to its own state directory and, in show mode, to the scratch folder.

## Layout

```text
SKILL.md                    instructions the agent follows
references/config.md        .design-tutor.toml format and citation rules
references/hardware.md      what to look for in RTL and benches
references/grill.md         question ladder, grading rubric, progress file format
references/show.md          simulation setup and safety rules
scripts/check_citations.py  citation checker (+ test_check_citations.py)
assets/                     example configuration
evals/                      behavioral eval cases (compatible with `claude plugin eval` or any model harness), with a small SystemVerilog fixture design
```

## Development

The checker's tests are standard pytest tests:

```bash
python3 -m pytest -q scripts
```

The behavioural tests are in [`evals/`](evals/README.md). Each case has a prompt, a fixture copied into place and
graders. They cover:
- mapping an area;
- catching a stale comment that contradicts the code;
- a cycle-level explanation;
- a first grill round and a grading turn;
- show mode with no configuration;
- a code-review request that should *not* trigger the skill.

Run them from this folder with `claude plugin eval`:

```bash
claude plugin eval . --scaffold --allow-tools Write,Edit,Bash
```

These are real model runs and are billed. Because each case is self-contained (`place-files.sh`, `prompt.md`, `case.yaml`, `graders/*.md`), you can also drive them against any other model or harness (see [`evals/README.md`](evals/README.md)).
