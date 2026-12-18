module sar16_digital_core (
    input wire clk, input wire rst_n, input wire cal_start,
    input wire word_valid, output wire word_ready, input wire [19:0] word,
    output wire [1:0] cal_mode, output wire [3:0] cal_target,
    output wire cal_polarity, output wire signed [11:0] trim_code,
    output wire cal_done, output wire cal_fail, output wire [2:0] fail_reason,
    output wire code_valid, output wire [15:0] code,
    output wire projected, output wire recovered
);
    // Asynchronous assertion, synchronized release for the datapath.
    (* ASYNC_REG="TRUE" *) reg [1:0] reset_release;
    always @(posedge clk or negedge rst_n)
        if(!rst_n)reset_release<=0;else reset_release<={reset_release[0],1'b1};
    wire core_rst_n=reset_release[1];
    wire [639:0] weights;
    wire cal_ready,decode_ready,weight_update;
    wire [3:0] updated_target;
    sar16_calibrator calibration(clk,core_rst_n,cal_start,
        word_valid && cal_mode<2,cal_ready,word,cal_mode,cal_target,cal_polarity,trim_code,
        cal_done,cal_fail,fail_reason,weight_update,updated_target,weights);
    sar16_reconstruct reconstruction(clk,core_rst_n,cal_start,
        word_valid && cal_done && !cal_start,decode_ready,word,weights,
        code_valid,code,projected,recovered);
    assign word_ready=core_rst_n && !cal_start && ((cal_mode<2) ? cal_ready : (cal_done && decode_ready));
endmodule
