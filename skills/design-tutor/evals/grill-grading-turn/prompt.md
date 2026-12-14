---
tags: [design-tutor]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

You asked me this round:

Q1. How many LR/SC reservations does the cache keep, and how is each one indexed?
Q2. When an SC is issued, what decides success, and what happens to the reservation afterwards?
Q3. Hart 1 holds a reservation on address 0x1004. Hart 1 executes an SC to 0x1000. Does the SC succeed? Explain.

My answers:

1. One reservation per hart; there is a valid bit and an address register indexed by hart.
2. The SC compares the reservation address, and the reservation is cleared only if the SC succeeds.
3. Yes. SC compares only the 8-byte granule, and 0x1000 is in the same granule as 0x1004.

Grade my answers against the RTL in `rtl/` (project config `.design-tutor.toml`).

Input files: .design-tutor.toml, rtl/store_buffer.sv, rtl/dcache.sv
