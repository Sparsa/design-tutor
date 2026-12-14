---
tags: [design-tutor]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Review this RTL diff for bugs. The change is in the reservation clear path; tell me what is wrong and how to fix
it.

```diff
--- a/rtl/dcache.sv
+++ b/rtl/dcache.sv
@@
-      if (cache_write_en) begin
+      if (cache_write_en && !sc_req_i) begin
         for (int h = 0; h < NUM_HARTS; h++) begin
           if (reservation_valid_q[h] &&
               (granule_base(reservation_addr_q[h]) == granule_base(cache_write_addr))) begin
```

Input files: .design-tutor.toml, rtl/store_buffer.sv, rtl/dcache.sv
