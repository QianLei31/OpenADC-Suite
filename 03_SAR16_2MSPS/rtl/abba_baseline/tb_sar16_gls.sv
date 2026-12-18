`timescale 1ns/1ps
module tb_sar16_gls;
  reg clk=0;always #10 clk=~clk;
  reg rst_n=0,cal_start=0,word_valid=0;reg [19:0] word=0;
  wire word_ready,cal_polarity,cal_done,cal_fail,code_valid,projected,recovered;
  wire [1:0] cal_mode;wire [3:0] cal_target;wire signed [11:0] trim_code;
  wire [2:0] fail_reason;wire [15:0] code;
  sar16_digital_core dut(.*);
  reg [39:0] cal_vectors[0:104447],decode_vectors[0:4136];
  integer k,timeout;
  initial begin
    $readmemh("tb/vectors/cal_pass.hex",cal_vectors);
    $readmemh("tb/vectors/gls_decode.hex",decode_vectors);
    #23;rst_n=1;repeat(5)@(negedge clk);
    cal_start=1;@(negedge clk);cal_start=0;
    for(k=0;k<104448;k=k+1)begin
      timeout=0;
      while(!word_ready)begin @(negedge clk);timeout++;if(timeout>300)$fatal(1,"ready timeout frame=%0d",k);end
      if({cal_mode,cal_target,cal_polarity,trim_code}!==cal_vectors[k][38:20])$fatal(1,"meta frame=%0d",k);
      word=cal_vectors[k][19:0];word_valid=1;@(negedge clk);word_valid=0;
    end
    timeout=0;
    while(!cal_done && !cal_fail)begin @(negedge clk);timeout++;if(timeout>300)$fatal(1,"done timeout");end
    if(cal_fail || fail_reason!=0 || trim_code!=12'sd226)$fatal(1,"cal status done=%b fail=%b reason=%d trim=%d",cal_done,cal_fail,fail_reason,trim_code);
    $display("GLS_CAL_PASS frames=104448 trim=%0d",trim_code);
    for(k=0;k<4137;k=k+1)begin
      while(!word_ready)@(negedge clk);
      word=decode_vectors[k][37:18];word_valid=1;@(negedge clk);word_valid=0;
      timeout=0;while(!code_valid)begin @(negedge clk);timeout++;if(timeout>25)$fatal(1,"decode timeout");end
      if({code,projected,recovered}!==decode_vectors[k][17:0])$fatal(1,"decode word=%h got=%h expected=%h",word,{code,projected,recovered},decode_vectors[k][17:0]);
      @(negedge clk);
    end
    $display("SAR16_GLS_PASS calibration_frames=104448 decode_words=4137 clock_MHz=50");$finish;
  end
  initial begin #200000000;$fatal(1,"global timeout");end
endmodule
