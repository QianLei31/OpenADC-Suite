`timescale 1ns/1ps
module tb_seq_equivalence;
reg clk=0,rst_n=0,start=0,pol=0,comp=0;
reg [1:0] mode=2;reg [3:0] target=1;
wire [112:0] a,b;integer k,t,p;integer frames=0;
always #2.5 clk=~clk;
always @(negedge clk)comp<=!comp;
sar16_sequencer dut(clk,rst_n,start,mode,target,pol,comp,~comp,
    a[112],a[111],a[110:91],a[90],a[89],a[88],a[87],a[86],a[85:66],a[65:46],a[45:26],a[25:19]);
sar16_sequencer_reference ref_dut(clk,rst_n,start,mode,target,pol,comp,~comp,
    b[112],b[111],b[110:91],b[90],b[89],b[88],b[87],b[86],b[85:66],b[65:46],b[45:26],b[25:19]);
always @(clk or rst_n)begin
    #0.001;
    if(rst_n && a[112:19]!==b[112:19])$fatal(1,"control mismatch at %f",$realtime);
end
task run_frames(input integer num);
  begin
    for(k=0;k<num;k++)begin
      @(posedge a[111]);frames++;
      @(negedge clk);
    end
  end
endtask
initial begin
  #23;rst_n=1;start=1;run_frames(32);
  start=0;wait(!a[112]);@(negedge clk);
  for(t=1;t<=12;t++)begin
    for(p=0;p<2;p++)begin
      mode=1;target=t;pol=p;start=1;run_frames(3);
      start=0;wait(!a[112]);@(negedge clk);
    end
  end
  mode=0;start=1;run_frames(16);
  rst_n=0;#13;rst_n=1;mode=2;run_frames(32);
  $display("SEQUENCER_CONTROL_EQUIVALENCE_PASS frames=%0d",frames);$finish;
end
initial begin #200000;$fatal(1,"timeout");end
endmodule
