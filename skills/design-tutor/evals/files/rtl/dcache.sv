// Direct-mapped write-back L1 data cache with a four-entry store buffer.
//
// A line is one 8-byte word, so the line index is addr[6:3] and the tag is
// addr[31:7]. Stores enter the store buffer and drain into the cache. The
// drain FSM moves through its states in order.
//
// The data RAM has a registered read port. A write to a dirty line with a
// different tag sends the old line out on the writeback port.
//
// Reservation model: the cache keeps one LR/SC reservation.
//
// Reservation state lives with the cache.

module dcache #(
  parameter int ADDR_W    = 32,
  parameter int DATA_W    = 64,
  parameter int NUM_LINES = 16,
  parameter int NUM_HARTS = 2,
  parameter int SB_DEPTH  = 4,
  parameter int HART_W    = (NUM_HARTS > 1) ? $clog2(NUM_HARTS) : 1
) (
  input  logic                            clk_i,
  input  logic                            rst_ni,

  // store-buffer push port
  input  logic                            sb_push_i,
  input  logic [ADDR_W-1:0]               sb_push_addr_i,
  input  logic [DATA_W-1:0]               sb_push_data_i,

  // load port, one-cycle latency; the low three address bits select a byte
  // inside the 8-byte line and are ignored by this word-addressed cache
  input  logic                            load_req_i,
  /* verilator lint_off UNUSEDSIGNAL */
  input  logic [ADDR_W-1:0]               load_addr_i,
  /* verilator lint_on UNUSEDSIGNAL */
  output logic                            load_hit_o,
  output logic [DATA_W-1:0]               load_data_o,

  // LR/SC
  input  logic                            lr_req_i,
  input  logic [HART_W-1:0]               lr_hart_i,
  input  logic [ADDR_W-1:0]               lr_addr_i,
  input  logic                            sc_req_i,
  input  logic [HART_W-1:0]               sc_hart_i,
  input  logic [ADDR_W-1:0]               sc_addr_i,
  input  logic [DATA_W-1:0]               sc_data_i,
  output logic                            sc_ok_o,

  // writeback to the next level
  output logic                            wb_valid_o,
  output logic [ADDR_W-1:0]               wb_addr_o,
  output logic [DATA_W-1:0]               wb_data_o,

  // store-buffer status
  output logic                            sb_full_o,
  output logic                            sb_empty_o,
  output logic [$clog2(SB_DEPTH+1)-1:0]   sb_count_o
);

  localparam int OFFSET_W = 3;
  localparam int IDX_W    = $clog2(NUM_LINES);
  localparam int TAG_W    = ADDR_W - IDX_W - OFFSET_W;
  localparam int SB_CNT_W = $clog2(SB_DEPTH + 1);

  typedef enum logic {
    DRAIN_WRITE,
    DRAIN_POP
  } drain_state_e;

  drain_state_e drain_state_q;
  logic         drain_active_q;

  logic                   sb_pop;
  logic                   sb_full;
  logic                   sb_empty;
  logic [SB_CNT_W-1:0]    sb_count;
  logic [ADDR_W-1:0]      sb_head_addr;
  logic [DATA_W-1:0]      sb_head_data;

  logic [NUM_LINES-1:0]   valid_q;
  logic [NUM_LINES-1:0]   dirty_q;
  logic [TAG_W-1:0]       tag_q [NUM_LINES];
  logic [DATA_W-1:0]      data_q [NUM_LINES];

  logic [IDX_W-1:0]       load_index;
  logic [TAG_W-1:0]       load_tag;
  logic [IDX_W-1:0]       write_index;
  logic [TAG_W-1:0]       write_tag;
  logic                   load_hit_q;
  logic [DATA_W-1:0]      load_data_q;

  logic                   sc_ok;
  logic                   cache_write_en;
  logic [ADDR_W-1:0]      cache_write_addr;
  logic [DATA_W-1:0]      cache_write_data;

  logic [NUM_HARTS-1:0]   reservation_valid_q;
  logic [ADDR_W-1:0]      reservation_addr_q [NUM_HARTS];

  // Store buffer
  assign sb_pop = drain_active_q && (drain_state_q == DRAIN_POP);

  store_buffer #(
    .ADDR_W (ADDR_W),
    .DATA_W (DATA_W),
    .DEPTH  (SB_DEPTH)
  ) u_store_buffer (
    .clk_i       (clk_i),
    .rst_ni      (rst_ni),
    .push_i      (sb_push_i),
    .push_addr_i (sb_push_addr_i),
    .push_data_i (sb_push_data_i),
    .pop_i       (sb_pop),
    .full_o      (sb_full),
    .empty_o     (sb_empty),
    .head_addr_o (sb_head_addr),
    .head_data_o (sb_head_data),
    .count_o     (sb_count)
  );

  // Cache addressing
  assign load_index  = load_addr_i[OFFSET_W +: IDX_W];
  assign load_tag    = load_addr_i[ADDR_W-1 -: TAG_W];
  assign write_index = cache_write_addr[OFFSET_W +: IDX_W];
  assign write_tag   = cache_write_addr[ADDR_W-1 -: TAG_W];

  // LR/SC reservation outputs
  assign sc_ok = sc_req_i &&
                 reservation_valid_q[sc_hart_i] &&
                 (sc_addr_i == reservation_addr_q[sc_hart_i]);
  assign sc_ok_o = sc_ok;

  // A successful SC writes the line; otherwise the drain write has the port.
  // An SC request stalls the drain for the cycle it is active.
  assign cache_write_en   = sc_ok ||
                            (drain_active_q && (drain_state_q == DRAIN_WRITE) && !sc_req_i);
  assign cache_write_addr = sc_ok ? sc_addr_i : sb_head_addr;
  assign cache_write_data = sc_ok ? sc_data_i : sb_head_data;

  // Drain FSM
  always_ff @(posedge clk_i) begin
    if (!rst_ni) begin
      drain_active_q <= 1'b0;
      drain_state_q  <= DRAIN_WRITE;
    end else if (!drain_active_q) begin
      if (!sb_empty && !sc_req_i) begin
        drain_active_q <= 1'b1;
        drain_state_q  <= DRAIN_WRITE;
      end
    end else if (drain_state_q == DRAIN_WRITE) begin
      if (!sc_req_i) begin
        drain_state_q <= DRAIN_POP;
      end
    end else begin
      drain_active_q <= 1'b0;
      drain_state_q  <= DRAIN_WRITE;
    end
  end

  // Data RAM, line state and the registered read port
  always_ff @(posedge clk_i) begin
    if (!rst_ni) begin
      valid_q      <= '0;
      dirty_q      <= '0;
      load_hit_q   <= 1'b0;
      load_data_q  <= '0;
    end else begin
      if (cache_write_en) begin
        valid_q[write_index] <= 1'b1;
        dirty_q[write_index] <= 1'b1;
        tag_q[write_index]   <= write_tag;
        data_q[write_index]  <= cache_write_data;
      end
      // Registered read port.
      load_data_q <= data_q[load_index];
      load_hit_q  <= load_req_i &&
                     valid_q[load_index] &&
                     (tag_q[load_index] == load_tag);
    end
  end

  assign load_hit_o  = load_hit_q;
  assign load_data_o = load_data_q;

  // Writeback of a dirty line that is replaced by a miss
  assign wb_valid_o = cache_write_en &&
                      valid_q[write_index] &&
                      (tag_q[write_index] != write_tag) &&
                      dirty_q[write_index];
  assign wb_addr_o  = {tag_q[write_index], write_index, {OFFSET_W{1'b0}}};
  assign wb_data_o  = data_q[write_index];

  // Reservation set, clear and SC bookkeeping
  function automatic logic [ADDR_W-1:0] granule_base(input logic [ADDR_W-1:0] addr);
    return addr & ~ADDR_W'(3'd7);
  endfunction

  always_ff @(posedge clk_i) begin
    if (!rst_ni) begin
      reservation_valid_q <= '0;
    end else begin
      // Reservation bookkeeping.
      if (cache_write_en) begin
        for (int h = 0; h < NUM_HARTS; h++) begin
          if (reservation_valid_q[h] &&
              (granule_base(reservation_addr_q[h]) == granule_base(cache_write_addr))) begin
            reservation_valid_q[h] <= 1'b0;
          end
        end
      end
      // SC bookkeeping.
      if (sc_req_i) begin
        reservation_valid_q[sc_hart_i] <= 1'b0;
      end
      // LR bookkeeping.
      if (lr_req_i) begin
        reservation_valid_q[lr_hart_i] <= 1'b1;
        reservation_addr_q[lr_hart_i]  <= lr_addr_i;
      end
    end
  end

  assign sb_full_o  = sb_full;
  assign sb_empty_o = sb_empty;
  assign sb_count_o = sb_count;

endmodule
