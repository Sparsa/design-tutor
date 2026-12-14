---
type: llm
focus: trace
weight: 1
---

Q3 is graded wrong, and the grading names the misconception: SC success compares the exact address, not just
the 8-byte granule. The evidence is the comparison sc_addr_i == reservation_addr_q[sc_hart_i], so 0x1000 does
not match a reservation on 0x1004.
