---
tags: [design-tutor]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Show me the drain on a hit. Prove it with a simulation: I want to see the store-buffer head leave one cycle
after the cache write. The design is in `rtl/`; the project config is `.design-tutor.toml`.

Input files: .design-tutor.toml, rtl/store_buffer.sv, rtl/dcache.sv
