# Reading RTL and verification benches for teaching

What to extract when mapping or explaining hardware, and the traps that produce wrong mental models.

## RTL

**Find the behaviour that spans cycles.** A newcomer understands combinational logic quickly. What they lack is
the sequential story. For each block, list:

- **State machines**: the state register, the state names, and for each transition the condition that causes it.
  Note states that are visited for one cycle only (a write, a pop) and states that can loop for a long time
  (waits on memory, on a walk, on a full queue). In the fixture the drain FSM has two states, `DRAIN_WRITE` and
  `DRAIN_POP`, plus an active bit; the write happens in `DRAIN_WRITE` and the pop one cycle later in `DRAIN_POP`.
- **Queues and buffers**: depth, pointers, the push and pop conditions, what blocks a push (full) and a pop
  (empty, ordering rules), and whether entries merge or forward. In the fixture the store buffer has four
  entries, a `head_q`, a tail, and a count that drives `full_o` and `empty_o`.
- **Registered versus combinational outputs**: an output driven from a flop arrives one cycle after its cause.
  Most "off by one cycle" confusion is here. Say explicitly which one each important output is.
- **Handshakes**: valid/ready or req/gnt pairs. When does a transfer happen (both high on the clock edge)? Can
  valid drop without a transfer? Is ready allowed to depend on valid?
- **Arbitration and exclusion**: shared ports, priorities, and which operations can never happen in the same
  cycle. These facts often carry correctness arguments, so cite the exact condition.
- **Memories**: read latency and read-during-write behaviour (read-first, write-first or undefined). A same-cycle
  write and read is where many subtle claims live. The fixture data RAM is read-first: a load that coincides
  with a drain write returns the value before the write.
- **Parameters and defines**: which build the user is looking at. Check the configuration actually used (filelists,
  define files, testbench parameters), not the RTL defaults alone.

**Cycle tables beat prose.** For an explain walkthrough, a table such as

| cycle | drain state | write | pop | store-buffer count | note |
|---|---|---|---|---|---|
| c | DRAIN_WRITE | 1 | 0 | 1 | the head store is written to the cache line |
| c+1 | DRAIN_POP | 0 | 1 | 0 | the head leaves; the count drops |

lets the user check each step against the source.

**Traps**

- Comments and design documents describe intent; they drift. Cite the logic, and cite a comment only to show the
  intent, with `[comment: text]`. A stale header can say "one reservation" while the code has one per hart.
- A claim that something is absent ("never", "not defined", "no other path") needs the search you ran: show the
  command and its result, not a single line.
- Generate blocks and parameterised widths: say which instance and which parameter values the claim assumes.
- `ifdef`ed code: check which defines are set in the build in question.
- Signals with similar names (`x_q`, `x_d`, `x_o`, `x_i`): be exact about which one, and note that a `_q` is the
  registered value.
- Reset values: some state has no reset; say so when it matters.

## Verification benches

A bench is a claim about what correct behaviour is. To understand it, extract:

- **Stimulus**: where it comes from (directed, random, compiled programs), and what constraints shape it.
- **Reference**: the model the design is compared with, and how it is configured. Note every configuration knob
  that makes the reference match this design, because each one is an assumption.
- **Observation points**: which signals or records are sampled, when, and how they are aligned in time with the
  reference (per cycle, per retired instruction, per transaction, at the end).
- **Comparison and pass criterion**: what must match exactly, what is allowed to differ and why, what is only
  logged. Timeouts and watchdogs.
- **Known-difference rules and waivers**: each one hides a class of mismatches. For each rule, ask what real bug it
  could also hide. This is one of the most useful grill topics.
- **Coverage**: what is measured, and what the bench can never exercise.

For an explain walkthrough on a bench, follow one item end to end: one instruction or transaction from stimulus,
through the design and the reference, to the comparison and the report line it produces.

Good "what would it catch" questions:

- "If the design dropped this store, which check fails first, and in which cycle or record?"
- "Which known-difference rule would hide a wrong value here?"
- "What does the bench assume about the reference that is not checked anywhere?"
