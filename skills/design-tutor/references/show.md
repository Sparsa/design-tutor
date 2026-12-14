# Show mode: running the design to settle a question

Show mode turns "I think it works like this" into "here is what the hardware did". It is worth the cost when an
explanation has a timing or ordering step that the user doubts, or when the source alone is not conclusive.

## Before running

- Read `[show]` in `.design-tutor.toml`. If the section is missing, show mode is off: say so, and offer to
  explain instead. Do not invent a simulator setup.
- **Ask the user before starting any simulator.** It uses licensed tools and compute. Do not run one because the
  answer would be nicer with a waveform.
- Show the resolved `setup` and `command` to the user, and run them only after they confirm. The config may have
  been written by someone else; the commands are code.
- **Never write inside any source tree**, whether or not it is marked `read_only`. `read_only` marks trees you
  must not build in either. Generated tests and all build outputs go under the configured `scratch` directory.
- Check that `scratch` lies outside every source root. If it does not, refuse and ask for a different path.
- **Never copy a live build directory.** Do not share `sim_build`, a simulator `work/` library, or any other build
  directory with a running regression. Give each run its own directory under `scratch`.
- Run the configured `busy_check` command. It exits 0 when it is safe to run; any non-zero exit or an error
  (including a timeout) means a regression may be running: stop and ask. Do not wait silently and do not copy the
  directory.
- Set a timeout (from `timeout_seconds`, or a sensible default) and stop the run when it expires.
- Run the `setup` command in the same shell as the simulator command; environment modules don't persist between
  shells.

## Writing the test

Keep it as small as possible:

- one scenario, with the fewest instructions or transactions that produce it;
- the signals of interest listed up front, so the output can be a compact table;
- a check in the test that states the expected outcome, so the run says PASS or FAIL as well as showing signals.

Put the test in a fresh run directory: `<scratch>/<area>-<short-scenario>-<timestamp>/`. Point the build and
results directories into that run folder, for example `SIM_BUILD=<run>/sim_build` and
`COCOTB_RESULTS_FILE=<run>/results.xml`. Run `make` only with `-C <run>`.

For cocotb benches, reuse the project's existing testbench top and helpers rather than building a new top: import
them, drive the scenario, and sample the listed signals each clock into a table. For a comparison or lockstep
bench, it is often simplest to write a short program (assembly or C) and run it through the existing flow, then
pull the relevant cycles from its trace.

## Proving the tree was not touched

Before the run, record `git status --porcelain` and `git rev-parse HEAD` for every source tree. After the run,
record them again. If anything changed, report the change and do not claim the tree was untouched. For a non-git
drop, record a manifest or hash instead.

## Presenting the result

- A table of the listed signals for the cycles around the event, with the answering cycle marked.
- The path of a waveform file (`.wlf`, `.vcd`, `.fst`) if one was written, and the signals to add in the viewer.
- One sentence connecting the result back to the question and to the map claim it confirms or corrects.
- The run directory and its size, and an offer to clean it up.
- If the run failed to build or start, show the first real error and stop; don't summarise a run that did not
  happen.

Delete nothing the user may want later; tell them where the run directory is.
