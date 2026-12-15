# Project configuration and citation format

## `.design-tutor.toml`

The file sits at the root of the repository the user works in. Paths are relative to the file's directory unless
they are absolute. A full example is in `assets/design-tutor.example.toml`.

```toml
[project]
name = "my-core"                 # free text, shown in map headers

[state]
dir = ".design-tutor"            # map/, progress.md and answer-keys/ live here

[[sources]]                      # one entry per source tree that citations may point into
name = "rtl"                     # short name, usable as a citation prefix: `rtl:dcache.sv:66` [DRAIN_WRITE]
path = "rtl"                     # root of the tree
read_only = true                 # source drop: never edit, never build inside it
search = ["."]                   # sub-directories to search for a bare file name
exclude = [".git", "sim_build", "work", "build", "__pycache__", "*_snapshot"]

[[docs]]                         # documents that explain intent; leads, not evidence
path = "docs/ARCHITECTURE.md"
title = "Architecture document"

[[areas]]                        # the map is one file per area
name = "store-buffer"
title = "Store buffer and L1D drain"
files = ["rtl:store_buffer.sv", "rtl:dcache.sv"]
docs = ["docs/ARCHITECTURE.md#memory"]
notes = "four entries; the cache writes the head and pops it one cycle later"

[show]                           # optional; without it, show mode is disabled
scratch = "~/scratch/design-tutor"
setup = "module load simulator"  # run in the same shell before every command
build_dir_lock = "sim_build"     # a regression build directory show mode must not share
# exit 0 = safe to run; any non-zero exit or error (including a timeout) = busy
busy_check = '! pgrep -u "$USER" -f "[s]imv|[v]sim|[v]erilator|[x]run" > /dev/null'
timeout_seconds = 900
runner = "cocotb"                # free-text label for the report; the skill does not branch on it
command = "make -C {run_dir} SIM=simulator TOPLEVEL={top} SIM_BUILD={run_dir}/sim_build"
```

Keys not listed here are ignored, so a project can add its own notes.

### Source keys

- `name` is the citation prefix. Keep it short and unique.
- `path` is the source root. Relative paths are resolved against the config file's directory. A source root that
  does not exist produces a warning; citations into it will fail with "file not found".
- `read_only = true` marks a tree that must never be edited or built in.
- `search` lists the directories, relative to `path`, that a bare file name is searched in. Set it to the
  directories that hold real sources; this avoids snapshot copies and generated trees. The default is `["."]`.
- `exclude` lists directory or file names to skip. It supports shell globs (`*_snapshot`). The default is
  `.git`, `sim_build`, `work`, `build` and `__pycache__`. Directories whose names start with `.` are always
  skipped.
- Each source has its own file index. A citation that uses a `<source>:` prefix is resolved only against that
  source. A bare name that matches files in more than one source is reported as ambiguous, with a suggested
  prefix or the shortest unique path suffix.

### Show keys

- `scratch` is the root for generated tests and run directories. It must lie outside every source root; the
  skill refuses to run otherwise.
- `setup` runs in the same shell as `command` before each run. `command` is the simulator command.
- `{run_dir}` is the per-run directory under `scratch`; `{test_dir}` is accepted as a synonym. `{top}` is the top
  module name for the generated test. `{scratch}` is the scratch root.
- `build_dir_lock` names a build directory that a regression may be using.
- `busy_check` is a command that exits 0 when it is safe to run and non-zero when a regression is running. Any
  non-zero exit or an error (including a timeout) means busy: the skill stops and asks; it never waits silently
  and never copies the live directory. Example:
  `! pgrep -u "$USER" -f "[s]imv|[v]sim|[v]erilator|[x]run" > /dev/null`. The brackets keep `pgrep -f`
  from matching the shell that runs this command, so the example does not report itself as busy.
- `timeout_seconds` bounds the run.
- `runner` is a free-text label (`cocotb`, `verilator`, `custom`, or the project's own name). The skill does not
  branch on it; it uses `setup` and `command`.

## Citation format

A citation names a file, a line or a line range, and an **anchor**: a code identifier that must appear on those
lines. The anchor is what makes a citation checkable after the code moves.

```
`dcache.sv:66` [DRAIN_WRITE]
`rtl:store_buffer.sv:27` [head_q]
`dcache.sv:130` [reservation_addr_q[sc_hart_i]]
`dcache.sv:194` [granule_base]
`dcache.sv:10` [comment: Reservation model]
```

- The location is in backticks. The path may be a full relative path (relative to the source root, or to the
  config file's folder when it still lands inside a source root), a file name that is unique within a source's
  `search` directories, or `<source name>:<path>`. After a path with a file extension (or a known extensionless
  name such as `Makefile`), `:12`, `:12-15`, `:12,40-42`, `:12:5` (column), `:L12`, `:L12-L15`, `#L12`, `#L12-L15`, and `: 12` are
  accepted. A backticked token is only a citation when its path has a file extension or is a known
  extensionless name such as `Makefile` or `Dockerfile`; a ternary or a time such as `a ? b:1`, `cnt:4` or
  `12:30` is left alone.
- The anchor goes in square brackets right after the backticked location. It is **required** unless the checker is
  run with `--allow-bare` for incidental line references. Use a code identifier: a signal, state, parameter,
  function or port. At least three characters, matched as a whole word outside comments.
- An anchor that contains `]` works: `[reservation_addr_q[sc_hart_i]]`. A backticked anchor works:
  `` [`sb_pop`] ``. A short code fragment is allowed only when backticked.
- A comment is not evidence. To cite intent from a comment deliberately, write `[comment: text]`; the checker
  looks for the text in the comment part of the cited lines. A normal anchor that appears only in a comment is
  reported as "anchor only in a comment" and fails. Comment stripping follows the file type: `//` and `/* */`
  for SystemVerilog and C/C++; `//`, `/* */` and `#` for assembly and `.f` filelists; `#` for Python, shell,
  TOML, YAML (`.yaml`/`.yml`), `Makefile`, and `Dockerfile`; `--` for VHDL.
- A range is at most 40 lines wide by default (`--max-span`), and one citation may have at most five ranges
  (`--max-ranges`). The anchor must be on the cited lines; the default slack is 0 (`--slack N` relaxes it for
  re-checking an old map, up to 10).
- Write claims so that the citation supports exactly the claim: "the drain writes the head in `DRAIN_WRITE` and
  pops it one cycle later in `DRAIN_POP` (`dcache.sv:101` [`sb_pop`], `dcache.sv:150-152` [DRAIN_POP])", not a
  paragraph followed by a pile of citations.
- Table cells and bold anchors work:

  | `dcache.sv:66` | [DRAIN_WRITE] |

  and `dcache.sv:66` **[DRAIN_WRITE]**.

`scripts/check_citations.py` in this skill's base directory checks every citation in a markdown file. Run it on
every map, answer and grading file you write and before relying on an existing map:

```bash
python3 <skill-dir>/scripts/check_citations.py --config .design-tutor.toml .design-tutor/map/*.md
```

(For example, `~/src/design-tutor/skills/design-tutor/scripts/check_citations.py`.)

It checks that the file exists under a source root, the lines exist, the range is not too wide, and the anchor
occurs as a whole word on the cited lines outside comments. It reports citation-like text that it could not parse
(for example a location without backticks, or an extensionless file name) as a warning. It skips
fenced code blocks unless `--include-code` is given. A file with zero citations fails unless `--allow-empty` is
given.

Exit status: `0` all citations hold; `1` at least one citation is broken (or `--strict` and a warning exists);
`2` a usage or configuration error (missing or invalid config, a source without `path`, no TOML reader, a missing
markdown file). The checker never prints a traceback for a configuration problem.

The checker needs Python 3.9+ with the `tomli` package for `--config`, or Python 3.11+ (which has `tomllib`).
Without `--config`, `--root DIR` works on any supported Python and is resolved against the current directory.

Useful options:

| Option | Meaning |
|---|---|
| `--allow-bare` | allow a location without an anchor (incidental line references only) |
| `--allow-empty` | do not fail a file that has no citations |
| `--include-code` | also check citations inside fenced code blocks |
| `--max-span N` | maximum width of one range (default 40) |
| `--max-ranges N` | maximum ranges in one citation (default 5) |
| `--slack N` | lines of tolerance around the cited range (default 0, max 10) |
| `--strict` | treat warnings as failures |
| `--root DIR` | a source root, repeatable; resolved against the current directory |
