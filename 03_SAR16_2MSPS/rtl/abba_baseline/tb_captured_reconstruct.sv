`timescale 1ns/1ps
// Replay transistor-generated words through the actual RTL decoder.
// The original-weight instance must reproduce every captured code and flag.
module tb_captured_reconstruct;
reg clk=0,rst_n=0,in_valid=0;
always #10 clk=~clk;
reg [19:0] word_in;
reg [37:0] vectors[0:8191];
reg [31:0] old_mem[0:19],new_mem[0:19];
wire [639:0] old_w,new_w;
wire old_ready,new_ready,old_valid,new_valid,old_p,old_r,new_p,new_r;
wire [15:0] old_code,new_code;
integer n,j,k=0,f;realtime previous=0;
string vector_file,old_file,new_file,out_file;
genvar g;generate for(g=0;g<20;g++)begin: weights
  assign old_w[32*g+:32]=old_mem[g];assign new_w[32*g+:32]=new_mem[g];
end endgenerate
sar16_reconstruct old_decoder(clk,rst_n,1'b0,in_valid,old_ready,word_in,old_w,old_valid,old_code,old_p,old_r);
sar16_reconstruct new_decoder(clk,rst_n,1'b0,in_valid,new_ready,word_in,new_w,new_valid,new_code,new_p,new_r);
always @(posedge new_valid)begin
  if(!old_valid || {old_code,old_p,old_r}!==vectors[k][17:0])
    $fatal(1,"Original capture mismatch at %0d",k);
  if((^new_code)===1'bx)$fatal(1,"Unknown replay code");
  if(k>0 && $realtime-previous!=500.0)$fatal(1,"Replay cadence");
  previous=$realtime;
  $fdisplay(f,"%0d,%04x,%b,%b",k,new_code,new_p,new_r);k++;
end
initial begin
  if(!$value$plusargs("N=%d",n) || n<1 || n>8192)$fatal(1,"Invalid N");
  if(!$value$plusargs("VECTORS=%s",vector_file))$fatal(1,"Missing vectors");
  if(!$value$plusargs("OLD=%s",old_file))$fatal(1,"Missing original weights");
  if(!$value$plusargs("NEW=%s",new_file))$fatal(1,"Missing new weights");
  if(!$value$plusargs("OUT=%s",out_file))$fatal(1,"Missing output");
  $readmemh(vector_file,vectors,0,n-1);$readmemh(old_file,old_mem);$readmemh(new_file,new_mem);
  f=$fopen(out_file,"w");$fdisplay(f,"index,word_or_code,projected,recovered");
  #23;rst_n=1;@(negedge clk);
  for(j=0;j<n;j++)begin
    if(!old_ready || !new_ready)$fatal(1,"Decoder cannot sustain 2 MSPS");
    word_in=vectors[j][37:18];in_valid=1;
    @(negedge clk);in_valid=0;
    repeat(24)@(negedge clk);
  end
  wait(k==n);$fclose(f);
  $display("CAPTURED_RECONSTRUCT_PASS N=%0d original_codes_and_flags_exact=1 cadence_ns=500",n);$finish;
end
initial begin #10000000;$fatal(1,"Replay timeout");end
endmodule
