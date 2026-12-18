`timescale 1ns/1ps
// Logic/CDC test only: this comparator is deliberately an ideal testbench model.
module tb_sar16_adc_rtl;
reg clk_fast=0,clk_core=0,rst_n=0,cal_start=0;
always #2.5 clk_fast=~clk_fast;always #10 clk_core=~clk_core;
reg comp=0,compb=1;wire samp,clamp,integrate,latch;wire [19:0] cm,pos,neg;
wire signed [11:0] trim_code,trim_drive;wire [1:0] cal_mode;wire [3:0] cal_target;wire cal_polarity,cal_done,cal_fail;
wire [2:0] fail_reason;wire code_valid,projected,recovered,raw_valid,mailbox_error,decision_error;
wire [15:0] code;wire [19:0] raw_word;wire [6:0] phase_count;
sar16_adc_core #(.LOG2_M(6),.TRIM_LOG2_N(1)) dut(.clk_fast(clk_fast),.clk_core(clk_core),.rst_n(rst_n),.enable(1'b1),.cal_start(cal_start),.bypass_cal(1'b0),
 .comp(comp),.compb(compb),.samp(samp),.clamp(clamp),.integrate(integrate),.latch(latch),.cm(cm),.pos(pos),.neg(neg),.trim_code(trim_code),.trim_drive(trim_drive),
 .cal_mode(cal_mode),.cal_target(cal_target),.cal_polarity(cal_polarity),.cal_done(cal_done),.cal_fail(cal_fail),.fail_reason(fail_reason),
 .code_valid(code_valid),.code(code),.projected(projected),.recovered(recovered),.raw_valid(raw_valid),.raw_word(raw_word),.mailbox_error(mailbox_error),.decision_error(decision_error),.phase_count(phase_count));
`include "sar16_nominal.vh"
real residue,input_lsb=1000,offset_lsb=5.24288;integer j,n=0,raws=0,rounds=0;realtime last_code=0;
always @(posedge latch)begin
    residue=(cal_done ? input_lsb : 0)+offset_lsb-$itor(trim_drive)*0.032768;
    for(j=0;j<20;j++)residue=residue-($itor(pos[j])-$itor(neg[j]))*$itor(nominal_weight(j))/65536.0;
    #1;comp=(residue>=0);compb=!comp;
end
always @(posedge raw_valid)begin
    raws++;
    if(mailbox_error || decision_error || (^raw_word===1'bx))$fatal(1,"invalid raw");
end
always @(posedge cal_fail)$fatal(1,"cal fail reason=%0d target=%0d",fail_reason,cal_target);
always @(posedge code_valid)begin
    if(!cal_done)$fatal(1,"stale output during calibration");
    if(n>0 && $realtime-last_code!=500.0)$fatal(1,"code cadence %f",$realtime-last_code);
    if(code<33766 || code>33770)$fatal(1,"unexpected code %0d trim=%0d",code,trim_code);
    last_code=$realtime;n++;
end
initial begin
    #23;rst_n=1;repeat(5)@(negedge clk_core);cal_start=1;@(negedge clk_core);cal_start=0;
    wait(n==32);$display("ADC_RTL_ROUND_PASS raw=%0d trim=%0d codes=%0d",raws,trim_code,n);
    @(negedge clk_core);cal_start=1;n=0;last_code=0;@(negedge clk_core);cal_start=0;
    wait(n==32);$display("SAR16_ADC_RTL_CDC_RESTART_PASS raw=%0d trim=%0d",raws,trim_code);$finish;
end
initial begin #10000000;$fatal(1,"timeout");end
endmodule
