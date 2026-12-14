// Four-entry store buffer.
//
// Stores enter at the tail and leave at the head. The cache drain FSM reads
// the head entry from this buffer.
//

module store_buffer #(
  parameter int ADDR_W  = 32,
  parameter int DATA_W  = 64,
  parameter int DEPTH   = 4,
  parameter int PTR_W   = (DEPTH > 1) ? $clog2(DEPTH) : 1,
  parameter int COUNT_W = $clog2(DEPTH + 1)
) (
  input  logic                   clk_i,
  input  logic                   rst_ni,
  input  logic                   push_i,
  input  logic [ADDR_W-1:0]      push_addr_i,
  input  logic [DATA_W-1:0]      push_data_i,
  input  logic                   pop_i,
  output logic                   full_o,
  output logic                   empty_o,
  output logic [ADDR_W-1:0]      head_addr_o,
  output logic [DATA_W-1:0]      head_data_o,
  output logic [COUNT_W-1:0]     count_o
);

  logic [PTR_W-1:0]   head_q;
  logic [PTR_W-1:0]   tail_q;
  logic [COUNT_W-1:0] count_q;
  logic [ADDR_W-1:0]  addr_q [DEPTH];
  logic [DATA_W-1:0]  data_q [DEPTH];

  logic do_push;
  logic do_pop;

  assign full_o      = (count_q == COUNT_W'(DEPTH));
  assign empty_o     = (count_q == '0);
  assign do_push     = push_i && (!full_o || pop_i);
  assign do_pop      = pop_i && !empty_o;
  assign head_addr_o = addr_q[head_q];
  assign head_data_o = data_q[head_q];
  assign count_o     = count_q;

  always_ff @(posedge clk_i) begin
    if (!rst_ni) begin
      head_q  <= '0;
      tail_q  <= '0;
      count_q <= '0;
    end else begin
      if (do_push) begin
        addr_q[tail_q] <= push_addr_i;
        data_q[tail_q] <= push_data_i;
        tail_q <= (tail_q == PTR_W'(DEPTH - 1)) ? '0 : tail_q + PTR_W'(1);
      end
      if (do_pop) begin
        head_q <= (head_q == PTR_W'(DEPTH - 1)) ? '0 : head_q + PTR_W'(1);
      end
      if (do_push && !do_pop) begin
        count_q <= count_q + COUNT_W'(1);
      end else if (do_pop && !do_push) begin
        count_q <= count_q - COUNT_W'(1);
      end
    end
  end

endmodule
