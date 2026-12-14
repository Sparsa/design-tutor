---
tags: [design-tutor]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I keep getting lost in the cache drain. Walk me through, cycle by cycle, what happens when hart 0's oldest
store-buffer entry drains into the L1D: in which cycle is the data written, and when does the entry
actually leave the store buffer? The design is in `rtl/` and the project config is `.design-tutor.toml`. I need to
trust the answer, so show me where in the RTL each step comes from.

Input files: .design-tutor.toml, rtl/store_buffer.sv, rtl/dcache.sv
