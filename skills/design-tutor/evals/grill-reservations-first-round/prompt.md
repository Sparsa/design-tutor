---
tags: [design-tutor]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Grill me on how LR/SC reservations work in this L1D. Two harts share the cache. I want to find out what I
actually understand, so don't go easy. The design is in `rtl/` and the project config is `.design-tutor.toml`.

Input files: .design-tutor.toml, rtl/store_buffer.sv, rtl/dcache.sv
