// Foreground ABBA estimator. All inputs are observable comparator decisions.
// Q16 weights, checked 48-bit sum, one 48x48 serial squarer for SEM checking.
// No real-valued arithmetic, dividers, square roots, or physical truth ports.
module sar16_calibrator #(
    parameter integer LOG2_M=12,
    parameter integer TRIM_LOG2_N=9,
    parameter integer TRIM_STAGES=12
) (
    input wire clk, input wire rst_n, input wire start,
    input wire obs_valid, output wire obs_ready, input wire [19:0] obs_word,
    output reg [1:0] mode, output wire [3:0] target,
    output wire polarity, output reg signed [11:0] trim_code,
    output reg cal_done, output reg cal_fail, output reg [2:0] fail_reason,
    output reg weight_update, output reg [3:0] updated_target,
    output wire [639:0] weights_q16
);
    localparam integer SHIFT=LOG2_M+1;
    localparam integer LOG2_K=LOG2_M-2;
    localparam integer K=1<<LOG2_K;
    localparam integer TOTAL=1<<SHIFT;
    // SEM <= 0.01 LSB. x is a sum of eight signed Q16 observations:
    // K*sum((x-x0)^2)-sum(x-x0)^2 <= .01^2*64*2^32*K^2*(K-1).
    localparam [95:0] SEM_LIMIT=((96'd64<<32)*K*K*(K-1))/10000;
    localparam [3:0] WAIT=0,SUM=1,COMMIT=2,BLOCK=3,SQUARE=4,FINAL=5,CHECK=6,STOP=7,PREP=8,SQUARE_HI=9,SIGN=10;
    reg [3:0] state;
    reg [31:0] weights[0:19];
    `include "sar16_nominal.vh"
    genvar g;
    generate for(g=0;g<20;g=g+1) begin: weight_bus
        assign weights_q16[g*32 +: 32]=weights[g];
    end endgenerate
    reg [3:0] target_index;
    reg [19:0] word_reg;
    reg [4:0] index, positives;
    reg signed [39:0] z;
    reg signed [47:0] acc, block_acc, block_total, origin, delta, sum_delta;
    reg signed [47:0] contribution;
    reg [79:0] sum_delta2;
    reg [15:0] frames,blocks;
    reg [95:0] mul_a,mul_acc;
    reg [47:0] mul_b;
    reg [5:0] mul_count;
    reg mul_final;
    reg mul_carry;
    reg [95:0] final_square;
    reg signed [11:0] trim_lo,trim_hi;
    reg [15:0] trim_count,trim_positive;
    reg [3:0] trim_stage;
    integer i;
    wire signed [39:0] wext=$signed({8'd0,weights[index]});
    wire signed [47:0] zext={{8{z[39]}},z};
    wire signed [47:0] signed_contribution=polarity ? -zext : zext;
    wire signed [48:0] acc_next=$signed({acc[47],acc})+$signed({contribution[47],contribution});
    wire signed [47:0] block_next=block_acc+contribution;
    wire signed [47:0] centered=(blocks==0) ? 48'sd0 : block_total-origin;
    wire [47:0] delta_abs=delta<0 ? -delta : delta;
    wire [47:0] sum_abs=sum_delta<0 ? -sum_delta : sum_delta;
    wire [48:0] mul_lo_step={1'b0,mul_acc[47:0]}+(mul_b[0] ? {1'b0,mul_a[47:0]} : 49'd0);
    wire [48:0] mul_hi_step={1'b0,mul_acc[95:48]}+(mul_b[0] ? {1'b0,mul_a[95:48]} : 49'd0)+mul_carry;
    wire [95:0] mul_step={mul_hi_step[47:0],mul_acc[47:0]};
    wire [95:0] scaled_sum2={16'd0,sum_delta2} << LOG2_K;
    wire [95:0] variance_numerator=scaled_sum2-final_square;
    wire signed [47:0] rounded_weight=acc>=0 ?
        (acc+(48'sd1<<(SHIFT-1))) >>> SHIFT :
        -((-acc+(48'sd1<<(SHIFT-1))) >>> SHIFT);
    wire trim_positive_majority=({1'b0,trim_positive}+obs_word[19])*2 >= (1<<TRIM_LOG2_N);
    wire signed [11:0] next_trim_lo=trim_positive_majority ? trim_code : trim_lo;
    wire signed [11:0] next_trim_hi=trim_positive_majority ? trim_hi : trim_code;
    wire signed [12:0] trim_sum=$signed({next_trim_lo[11],next_trim_lo})+$signed({next_trim_hi[11],next_trim_hi});
    wire signed [12:0] trim_mid=trim_sum>=0 ? (trim_sum+13'sd1) >>> 1 : -((-trim_sum+13'sd1) >>> 1);
    assign obs_ready=(state==WAIT) && (mode<2);
    assign target=target_index+1'b1;
    assign polarity=(frames[1:0]==0 || frames[1:0]==3);

    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            state<=STOP;mode<=2;target_index<=11;word_reg<=0;index<=0;positives<=0;z<=0;
            acc<=0;block_acc<=0;block_total<=0;origin<=0;delta<=0;sum_delta<=0;sum_delta2<=0;contribution<=0;
            frames<=0;blocks<=0;mul_a<=0;mul_b<=0;mul_acc<=0;mul_count<=0;mul_final<=0;mul_carry<=0;final_square<=0;
            trim_code<=0;trim_lo<=-12'sd2000;trim_hi<=12'sd2000;trim_count<=0;trim_positive<=0;trim_stage<=0;
            cal_done<=0;cal_fail<=0;fail_reason<=0;weight_update<=0;updated_target<=0;
            for(i=0;i<20;i=i+1) weights[i]<=nominal_weight(i);
        end else begin
            weight_update<=0;
            if(start) begin
                state<=WAIT;mode<=0;target_index<=11;acc<=0;block_acc<=0;frames<=0;blocks<=0;
                origin<=0;sum_delta<=0;sum_delta2<=0;trim_code<=0;trim_lo<=-12'sd2000;trim_hi<=12'sd2000;
                trim_count<=0;trim_positive<=0;trim_stage<=0;cal_done<=0;cal_fail<=0;fail_reason<=0;
                for(i=0;i<20;i=i+1) weights[i]<=nominal_weight(i);
            end else case(state)
                WAIT: if(obs_valid && obs_ready) begin
                    if(mode==0) begin
                        if(trim_count==(1<<TRIM_LOG2_N)-1) begin
                            trim_lo<=next_trim_lo;trim_hi<=next_trim_hi;trim_code<=trim_mid[11:0];
                            trim_count<=0;trim_positive<=0;trim_stage<=trim_stage+1'b1;
                            if(trim_stage==TRIM_STAGES-1) mode<=1;
                        end else begin
                            trim_count<=trim_count+1'b1;trim_positive<=trim_positive+obs_word[19];
                        end
                    end else begin
                        word_reg<=obs_word;index<=target_index+1'b1;z<=0;positives<=0;state<=SUM;
                    end
                end
                SUM: begin
                    z<=word_reg[index] ? z+wext : z-wext;
                    positives<=positives+word_reg[index];
                    if(index==19) state<=SIGN;else index<=index+1'b1;
                end
                SIGN: begin contribution<=signed_contribution;state<=COMMIT;end
                COMMIT: begin
                    if(positives==0 || positives==19-target_index) begin
                        cal_fail<=1;fail_reason<=2;mode<=3;state<=STOP;
                    end else if(acc_next>=49'sd140737488355328 || acc_next<=-49'sd140737488355328) begin
                        cal_fail<=1;fail_reason<=1;mode<=3;state<=STOP;
                    end else begin
                        acc<=acc_next[47:0];block_acc<=block_next;frames<=frames+1'b1;
                        if(frames[2:0]==7) begin
                            block_total<=block_next;block_acc<=0;state<=BLOCK;
                        end else state<=WAIT;
                    end
                end
                BLOCK: begin
                    if(centered>48'sd2147483647 || centered< -48'sd2147483648) begin
                        cal_fail<=1;fail_reason<=4;mode<=3;state<=STOP;
                    end else begin
                        if(blocks==0) origin<=block_total;
                        delta<=centered;state<=PREP;
                    end
                end
                PREP: begin
                    mul_a<={48'd0,delta_abs};mul_b<=delta_abs;
                    mul_acc<=0;mul_count<=0;mul_final<=0;state<=SQUARE;
                end
                SQUARE: begin
                    mul_acc[47:0]<=mul_lo_step[47:0];mul_carry<=mul_lo_step[48];state<=SQUARE_HI;
                end
                SQUARE_HI: begin
                    mul_acc[95:48]<=mul_hi_step[47:0];mul_a<=mul_a<<1;mul_b<=mul_b>>1;
                    if(mul_count==47) begin
                        if(mul_final) begin final_square<=mul_step;state<=CHECK;end
                        else begin
                            sum_delta<=sum_delta+delta;sum_delta2<=sum_delta2+mul_step[79:0];blocks<=blocks+1'b1;
                            if(frames==TOTAL) state<=FINAL;else state<=WAIT;
                        end
                    end else begin mul_count<=mul_count+1'b1;state<=SQUARE;end
                end
                FINAL: begin
                    mul_a<={48'd0,sum_abs};mul_b<=sum_abs;mul_acc<=0;mul_count<=0;mul_final<=1;state<=SQUARE;
                end
                CHECK: begin
                    if(rounded_weight<=0 || rounded_weight>48'sd2147483647) begin
                        cal_fail<=1;fail_reason<=2;mode<=3;state<=STOP;
                    end else if(blocks!=K || final_square>scaled_sum2 || variance_numerator>SEM_LIMIT) begin
                        cal_fail<=1;fail_reason<=3;mode<=3;state<=STOP;
                    end else begin
                        weights[target_index]<=rounded_weight[31:0];weight_update<=1;updated_target<=target;
                        if(target_index==0) begin cal_done<=1;mode<=2;state<=STOP;end
                        else begin
                            target_index<=target_index-1'b1;acc<=0;block_acc<=0;frames<=0;blocks<=0;
                            origin<=0;sum_delta<=0;sum_delta2<=0;state<=WAIT;
                        end
                    end
                end
                default: state<=STOP;
            endcase
        end
    end
endmodule
