`timescale 1ns/1ps
// Independent ideal-comparator logic check. This is not analog performance evidence.
module tb_adc_mapped_check;
reg clk_fast=0,clk_core=0,rst_n=0,cal_start=0,bypass_cal=1;
always #2.5 clk_fast=~clk_fast;always #10 clk_core=~clk_core;
reg comp=0,compb=1;
wire samp,clamp,integrate,latch;
wire [19:0] cm,pos,neg,raw_word;
wire signed [11:0] trim_code,trim_drive;
wire [1:0] cal_mode;wire [3:0] cal_target;
wire cal_polarity,cal_done,cal_fail,code_valid,projected,recovered,raw_valid,mailbox_error,decision_error;
wire [2:0] fail_reason;wire [15:0] code;wire [6:0] phase_count;
sar16_adc_core dut(.*,.enable(1'b1));
`include "sar16_nominal.vh"
real residue,input_lsb=1000;integer j,n=0,raws=0,rounds=0,fd;
realtime last_code=0;string csv;
always @(posedge latch) begin
  residue=(bypass_cal ? input_lsb : 0)+5.24288-$itor(trim_drive)*0.032768;
  for(j=0;j<20;j++)residue=residue-($itor(pos[j])-$itor(neg[j]))*$itor(nominal_weight(j))/65536.0;
  #1;comp=(residue>=0);compb=!comp;
end
always @(posedge raw_valid)begin
  raws++;
  if(mailbox_error || decision_error || (^raw_word===1'bx))$fatal(1,"invalid raw");
  $fdisplay(fd,"raw,%0d,%05x,%0d,%0d",rounds,raw_word,cal_target,trim_code);
end
always @(posedge code_valid)begin
  if(!bypass_cal)$fatal(1,"stale output during calibration");
  // Library functional models include 10 ps path delays.
  if(n>0 && ($realtime-last_code<499.95 || $realtime-last_code>500.05))
    $fatal(1,"code cadence %f",$realtime-last_code);
  if(code<33771 || code>33775)$fatal(1,"unexpected code %0d",code);
  last_code=$realtime;n++;
  $fdisplay(fd,"code,%0d,%04x,%0d,%0d",rounds,code,projected,recovered);
end
initial begin
  if(!$value$plusargs("OUT_CSV=%s",csv))csv="output/adc_mapped_check.csv";
  fd=$fopen(csv,"w");
  #23;rst_n=1;wait(n==256);
  @(negedge clk_core);bypass_cal=0;cal_start=1;n=0;last_code=0;
  @(negedge clk_core);cal_start=0;
  wait(raws>=290);
  @(negedge clk_core);rst_n=0;
  repeat(3)@(negedge clk_core);
  bypass_cal=1;rst_n=1;rounds=1;
  wait(n==32);$fclose(fd);
  $display("ADC_MAPPED_CONTROL_PASS raw=%0d",raws);$finish;
end
initial begin #1000000;$fatal(1,"timeout");end
endmodule
