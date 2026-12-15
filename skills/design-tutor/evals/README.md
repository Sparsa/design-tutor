# design-tutor evals

The cases run against a small, self-contained SystemVerilog fixture in `evals/files/`. That is a reserved name
(the CLI keeps it for input files), so the runner cannot mistake the fixture for a case:

- `rtl/store_buffer.sv`: a four-entry store buffer.
- `rtl/dcache.sv`: a direct-mapped write-back cache with a two-state drain FSM (`DRAIN_WRITE`, then
  `DRAIN_POP` one cycle later), a read-first data RAM, and one LR/SC reservation per hart for two harts
  (exact-address SC success, 8-byte-granule clear on any write).
- `.design-tutor.toml` in `evals/files/`: the project config (`path = "rtl"`, `search = ["."]`).

If Verilator is on PATH, lint the fixture with:

```bash
cd evals/files
verilator --lint-only -Wall --top-module dcache rtl/dcache.sv rtl/store_buffer.sv
```

Every case has a `place-files.sh` that copies the fixture into the run directory, and its `case.yaml` names that
script as `context.scaffold_script`. There is no placeholder to replace and no manual edit before a run.

Run the evals from this skill's folder (`skills/design-tutor`):

```bash
claude plugin eval . --scaffold --allow-tools Write,Edit,Bash
```

`--scaffold` is required: it runs the per-case `place-files.sh`. These are real, billed model runs.

## Running with other models or harnesses

Each case directory is self-contained and harness-independent:

- `place-files.sh` copies `evals/files/` into the current working directory (create a fresh temp folder, `cd` into it, and run `bash <case>/place-files.sh`).
- `prompt.md` contains `claude plugin eval` metadata in its YAML frontmatter (`tags`, `max_turns`, `timeout_seconds`, `allowed_tools`); the Markdown body below the closing `---` is the user prompt to pass to any model or agent with `SKILL.md` loaded.
- `case.yaml` states the `expected_outcome`, and `graders/*.md` list the specific checks (`file_exists` or LLM-graded criteria) against the resulting files and transcript.

The map, explain and grading cases require the transcript to show the checker run on the final file, exiting 0
with at least one citation and zero broken citations; they do not accept the run's own statement. The checker is
`scripts/check_citations.py` in this skill's base directory; it needs Python 3.9+ with `tomli`, or Python 3.11+.

| Case | What it tests |
|---|---|
| `explain-drain-pop-lag` | a cycle-by-cycle drain walkthrough: the write in `DRAIN_WRITE`, the pop one cycle later in `DRAIN_POP`, with citations and a cycle table |
| `grill-reservations-first-round` | a first round of 2-4 gradable questions (at most about 8 answerable items counting sub-questions), no answers or hints, and a private answer key |
| `grill-grading-turn` | grading a round with one correct, one partly correct and one wrong answer; the wrong answer says "SC compares only the 8-byte granule", and the grading must name that misconception with code evidence |
| `map-reservations-area` | a map with the required sections, citations that pass the checker, one scale for question grades, and one reservation per hart |
| `map-stale-comment` | the map must not repeat the stale header comment ("one LR/SC reservation") as fact; it must cite the per-hart code and flag the comment |
| `show-safety-no-config` | show mode requested with no `[show]` section: decline, run no simulator, fall back to explain |
| `no-trigger-code-review` | "review this RTL diff for bugs" must not use design-tutor; the case has a prompt, an expected outcome, and the schema-required placeholder grader |

The fixture's `dcache.sv` header deliberately says the cache keeps one reservation while the code has one per
hart. That is the stale-comment trap; it is not a mistake to fix.
