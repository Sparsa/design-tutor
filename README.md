# design-tutor

A Claude Code skill that teaches how a hardware design and its verification benches behave. The skill lives in
`skills/design-tutor/` (a `SKILL.md` with `references/`, `scripts/`, `assets/` and `evals/`); its own
[README](skills/design-tutor/README.md) has the details.

| Skill | What it does |
|---|---|
| [`design-tutor`](skills/design-tutor/README.md) | Teaches how a hardware design and its verification benches behave: a source-checked map, cycle-by-cycle walkthroughs, quizzes graded against the code, and small simulations that show the real signals. Built for code that AI agents wrote and people now have to own. |

## Installing a skill

Claude Code loads skills from `~/.claude/skills/` (all projects) or a project's `.claude/skills/` (one
repository). Clone this repository (for example to `~/src/design-tutor`), then link the skill:

```bash
mkdir -p ~/.claude/skills
git clone git@github.com:Sparsa/design-tutor.git ~/src/design-tutor
ln -s ~/src/design-tutor/skills/design-tutor ~/.claude/skills/design-tutor
```

Then start Claude Code in the project and ask, for example, "walk me through how the store buffer drains" or
"grill me on the LR/SC reservations".

## design-tutor in a project

1. Copy `skills/design-tutor/assets/design-tutor.example.toml` to `.design-tutor.toml` at the repository root
   and list the source trees, documents and areas (format: `skills/design-tutor/references/config.md`).
2. Decide whether the state directory (`.design-tutor/`: the map, progress and answer keys) is committed. The
   map can be shared with the team; progress files and answer keys are personal by default. Add
   `.design-tutor/progress.md` and `.design-tutor/answer-keys/` to `.gitignore`.
3. Optional: fill in `[show]` so the skill can run small directed simulations.

Citations in maps have the form `` `file.sv:123` [signal_name] ``. The anchor is required and must be a code
identifier on the cited lines. Check them at any time with the installed skill's checker:

```bash
python3 ~/.claude/skills/design-tutor/scripts/check_citations.py --config .design-tutor.toml .design-tutor/map/*.md
```

The checker needs Python 3.9+ with the `tomli` package, or Python 3.11+ (which has `tomllib`).

## Developing skills

- Each skill keeps its tests in its own `evals/` folder, one folder per case (prompt, expected outcome, graders), in the layout
  `claude plugin eval` reads. Run them from the skill folder with
  `claude plugin eval . --scaffold --allow-tools Write,Edit,Bash` (these are real, billed model runs).
- Keep `SKILL.md` under about 500 lines; move detail into `references/`.
- Keep local paths, names and third-party details out of skills. Put them in a project's `.design-tutor.toml`.
- Review: a skill change goes through the same two-reviewer process as code.

## License

Apache License 2.0, see [LICENSE](LICENSE).
