---
tags: [design-tutor]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Map the LR/SC reservations area from the design in `rtl/` (project config `.design-tutor.toml`) and write the
map where the config says. I have heard that the cache keeps a single shared reservation; confirm or correct
that in the map.

Input files: .design-tutor.toml, rtl/store_buffer.sv, rtl/dcache.sv
