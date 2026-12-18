// True digital loop: fast SAR sequencer + slow observable-only calibration.
// The one-word CDC mailbox holds data stable until its toggle is acknowledged.
module sar16_adc_core #(
    parameter integer LOG2_M=12, TRIM_LOG2_N=9, TRIM_STAGES=12, ENABLE_DITHER=1
) (
    input wire clk_fast, input wire clk_core, input wire rst_n,
    input wire enable, input wire cal_start, input wire bypass_cal,
    input wire comp, input wire compb,
    output wire samp,output wire clamp,output wire integrate,output wire latch,
    output wire [19:0] cm,output wire [19:0] pos,output wire [19:0] neg,
    output wire signed [11:0] trim_code,
    output wire signed [11:0] trim_drive,
    output wire [1:0] cal_mode,output wire [3:0] cal_target,output wire cal_polarity,
    output wire cal_done,output wire cal_fail,output wire [2:0] fail_reason,
    output wire code_valid,output wire [15:0] code,output wire projected,output wire recovered,
    output wire raw_valid,output wire [19:0] raw_word,output reg mailbox_error,
    output wire decision_error,output wire [6:0] phase_count
);
    wire [639:0] weights;wire cal_ready,dec_ready,weight_update;wire [3:0] updated_target;
    wire normal_mode=bypass_cal || cal_done;
    // Eight symmetric physical trim levels, constant within each ABBA quartet.
    // The estimator cancels this common term; no capacitor truth is supplied.
    reg [1:0] dither_frame;
    reg [2:0] dither_group;
    wire signed [11:0] dither_delta=$signed({8'd0,dither_group,1'b0})-12'sd7;
    assign trim_drive=trim_code+((ENABLE_DITHER && cal_mode==1 && !normal_mode) ? dither_delta : 12'sd0);
    wire consume_ready=normal_mode ? dec_ready : cal_ready;
    reg request,ack;reg [19:0] held_word;
    (* ASYNC_REG="TRUE" *) reg [1:0] request_sync,ack_sync,ready_sync;
    (* ASYNC_REG="TRUE" *) reg [1:0] fast_release,core_release;
    (* ASYNC_REG="TRUE" *) reg [1:0] calibration_release;
    always @(posedge clk_core or negedge rst_n)
        if(!rst_n)calibration_release<=0;else calibration_release<={calibration_release[0],1'b1};
    wire mail_reset_n=rst_n && !cal_start;
    always @(posedge clk_fast or negedge mail_reset_n)
        if(!mail_reset_n)fast_release<=0;else fast_release<={fast_release[0],1'b1};
    always @(posedge clk_core or negedge mail_reset_n)
        if(!mail_reset_n)core_release<=0;else core_release<={core_release[0],1'b1};
    wire seq_busy;
    wire seq_start=enable && fast_release[1] && !cal_fail &&
        (normal_mode || (!raw_valid && ready_sync[1] && request==ack_sync[1]));
    sar16_sequencer seq(clk_fast,fast_release[1],seq_start,
        normal_mode ? 2'd2 : cal_mode,cal_target,cal_polarity,comp,compb,
        seq_busy,raw_valid,raw_word,decision_error,samp,clamp,integrate,latch,cm,pos,neg,phase_count);
    always @(posedge clk_fast or negedge mail_reset_n)begin
        if(!mail_reset_n)begin request<=0;held_word<=0;ack_sync<=0;ready_sync<=0;mailbox_error<=0;dither_frame<=0;dither_group<=0;end
        else begin
            ack_sync<={ack_sync[0],ack};ready_sync<={ready_sync[0],consume_ready};
            if(raw_valid)begin
                if(request!=ack_sync[1])mailbox_error<=1;
                else begin held_word<=raw_word;request<=!request;end
                if(cal_mode==1 && !normal_mode)begin
                    dither_frame<=dither_frame+1'b1;
                    if(dither_frame==3)dither_group<=dither_group+1'b1;
                end
            end
        end
    end
    wire pending=core_release[1] && request_sync[1]!=ack;
    always @(posedge clk_core or negedge mail_reset_n)begin
        if(!mail_reset_n)begin request_sync<=0;ack<=0;end
        else begin
            request_sync<={request_sync[0],request};
            if(pending && consume_ready)ack<=request_sync[1];
        end
    end
    sar16_calibrator #(.LOG2_M(LOG2_M),.TRIM_LOG2_N(TRIM_LOG2_N),.TRIM_STAGES(TRIM_STAGES)) calibration(
        clk_core,calibration_release[1],cal_start,pending && !normal_mode,cal_ready,held_word,
        cal_mode,cal_target,cal_polarity,trim_code,cal_done,cal_fail,fail_reason,
        weight_update,updated_target,weights);
    sar16_reconstruct reconstruction(clk_core,calibration_release[1],cal_start,
        pending && normal_mode,dec_ready,held_word,weights,code_valid,code,projected,recovered);
endmodule
