// Foreground normalization followed by a 20-cycle 50MHz weighted decoder.
// Round-to-nearest, ties toward +infinity, then clip to16bits.
module sar_shen_decode #(parameter integer MIDPOINT=1)(input logic clk,rst_n,init,
 output logic[4:0] weight_addr,input logic signed[47:0] weight_data,
 output logic ready,input logic valid,input logic[19:0] word,
 output logic busy,out_valid,output logic[15:0] code,output logic fault);
logic[31:0] normalized[0:19];
logic[63:0] denom;
logic[79:0] numerator,quotient;
logic[80:0] remainder,trial;
logic[6:0] bits_left;
logic[4:0] index;
logic[2:0] state;
logic[19:0] held;
logic signed[47:0] sum,next_sum,rounded,lo,hi,bound,next_lo,next_hi;
integer i;
always_comb begin
 trial=(remainder<<1)|numerator[79];
 next_sum=sum+(held[index]?$signed({16'b0,normalized[index]}):-$signed({16'b0,normalized[index]}));
 bound=sum<lo?lo:(sum>hi?hi:sum);
 next_lo=held[index]?bound:lo;next_hi=held[index]?hi:bound;
 rounded=MIDPOINT?((lo+hi+48'sd4295032832)>>>17):((sum+48'sd2147516416)>>>16);
end
always_ff @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin
  weight_addr<=0;ready<=0;busy<=0;out_valid<=0;fault<=0;code<=0;state<=0;denom<=0;index<=0;
  numerator<=0;quotient<=0;remainder<=0;bits_left<=0;held<=0;sum<=0;lo<=0;hi<=0;
  for(i=0;i<20;i=i+1)normalized[i]<=0;
 end else begin
  out_valid<=0;
  if(init)begin state<=1;weight_addr<=0;denom<=0;ready<=0;busy<=1;fault<=0;index<=0;end
  else case(state)
   1:begin
    denom<=denom+weight_data;
    if(weight_data<=0)begin fault<=1;state<=0;busy<=0;end
    else if(weight_addr==10)begin state<=2;weight_addr<=0;end
    else weight_addr<=weight_addr+1;
   end
   2:begin
    numerator<=({32'b0,weight_data}<<31)+(denom>>1);remainder<=0;quotient<=0;bits_left<=80;state<=3;
   end
   3:begin
    numerator<=numerator<<1;remainder<=trial>=denom?trial-denom:trial;quotient<=(quotient<<1)|(trial>=denom);
    bits_left<=bits_left-1;if(bits_left==1)state<=4;
   end
   4:begin
    if(quotient[79:32]!=0 || denom==0)begin fault<=1;state<=0;busy<=0;end
    else begin
     normalized[weight_addr]<=quotient[31:0];
     if(weight_addr==19)begin ready<=1;busy<=0;state<=0;end
     else begin weight_addr<=weight_addr+1;state<=2;end
    end
   end
   0:if(valid && ready)begin held<=word;sum<=0;lo<=-48'sd2147483648;hi<=48'sd2147483648;index<=0;busy<=1;state<=5;end
   5:begin
    sum<=next_sum;lo<=next_lo;hi<=next_hi;
    if(index==19)state<=6;
    else index<=index+1;
   end
   6:begin code<=rounded<0?0:(rounded>65535?65535:rounded[15:0]);out_valid<=1;busy<=0;state<=0;end
  endcase
 end
end
endmodule
