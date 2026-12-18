// Observable-only V2 decoder. One weight addition per cycle; no multipliers.
// words[j] == 1 is a positive comparison at MATLAB index j+1.
module sar16_reconstruct (
    input wire clk, input wire rst_n, input wire flush,
    input wire in_valid, output wire in_ready,
    input wire [19:0] in_word, input wire [639:0] weights_q16,
    output reg out_valid, output reg [15:0] out_code,
    output reg projected, output reg recovered
);
    reg busy;
    reg [4:0] index;
    reg [19:0] word_reg;
    reg signed [39:0] prefix, lo, hi;
    wire signed [31:0] selected_weight = weights_q16[index*32 +: 32];
    wire signed [39:0] weight_ext = {{8{selected_weight[31]}},selected_weight};
    wire signed [39:0] bound = (prefix<lo) ? lo : (prefix>hi) ? hi : prefix;
    wire signed [39:0] next_prefix = word_reg[index] ? prefix+weight_ext : prefix-weight_ext;
    wire signed [39:0] next_lo = word_reg[index] ? bound : lo;
    wire signed [39:0] next_hi = word_reg[index] ? hi : bound;
    wire signed [40:0] weighted_q = $signed({next_prefix[39],next_prefix})+41'sd2147483648;
    wire signed [40:0] midpoint_q = $signed({next_lo[39],next_lo})+$signed({next_hi[39],next_hi})+41'sd4294967296;
    function [15:0] saturate16;
        input signed [40:0] x;
        begin
            if(x<0) saturate16=0;
            else if(x>65535) saturate16=65535;
            else saturate16=x[15:0];
        end
    endfunction
    wire [15:0] weighted_code = saturate16(weighted_q >>> 16);
    wire [15:0] clipped_code = saturate16(midpoint_q >>> 17);
    // Exact simplification of V2's clipped half-LSB interval guard.
    wire admissible = (clipped_code==weighted_code) ||
         ((weighted_code==0) && (clipped_code==1)) ||
         ((weighted_code==65535) && (clipped_code==65534)) ||
         ((weighted_code!=0) && (weighted_code!=65535) &&
          (weighted_q[15] ? ({1'b0,clipped_code}=={1'b0,weighted_code}+17'd1)
                          : ({1'b0,clipped_code}+17'd1=={1'b0,weighted_code})));
    assign in_ready=~busy;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            busy<=0;index<=0;word_reg<=0;prefix<=0;lo<=0;hi<=0;
            out_valid<=0;out_code<=0;projected<=0;recovered<=0;
        end else if(flush) begin
            busy<=0;out_valid<=0;projected<=0;recovered<=0;
        end else begin
            out_valid<=0;
            if(!busy) begin
                if(in_valid) begin
                    busy<=1;word_reg<=in_word;index<=0;prefix<=0;
                    lo<=-40'sd2147483648;hi<=40'sd2147483648;
                end
            end else begin
                prefix<=next_prefix;lo<=next_lo;hi<=next_hi;
                if(index==19) begin
                    busy<=0;out_valid<=1;
                    out_code<=admissible ? clipped_code : weighted_code;
                    projected<=admissible && clipped_code!=weighted_code;
                    recovered<=!admissible && clipped_code!=weighted_code;
                end else index<=index+1'b1;
            end
        end
    end
endmodule
