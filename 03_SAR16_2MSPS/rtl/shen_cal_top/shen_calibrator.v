// Shen III-C word-interface controller. Signed Q16 weights, no analog truth.
// Serial suffix MAC plus separate accumulator and commit cycles; input is held by the handshake.
// Same Q16/rounding equations as the checked parallel reference.
module shen_calibrator(input wire clk,input wire rst_n,input wire start,
 input wire [3:0] log2_n,input wire valid,input wire [19:0] word,
 output reg [1:0] stage,output reg [3:0] target,output wire forcebit,
 output reg signed [15:0] trim,output reg done,output reg fail,
 output reg update,output reg [3:0] updated_target,
 input wire [4:0] read_addr,output wire signed [47:0] read_weight,output wire busy);
reg signed [47:0] weights[0:19];
reg signed [63:0] acc;
reg [3:0] logn;
integer count,refinements,i,first;
reg [1:0] micro;
reg [4:0] scan;
reg [19:0] held_word;
reg signed [63:0] word_sum,total_reg,selected;
assign busy=(micro!=0);
reg signed [63:0] decoded,total,newtrim,newweight;
reg [19:0] mask;
assign forcebit=stage==2 ? count[0] : 1'b0;
assign read_weight=weights[read_addr];
function signed [63:0] nominal;
 input integer k;
 begin
 case(k)
 0:nominal=131072;1:nominal=65536;2:nominal=32768;3:nominal=16384;
 4:nominal=8192;5,6:nominal=4096;7:nominal=2048;8:nominal=1024;
 9:nominal=512;10:nominal=256;11,12:nominal=128;13:nominal=64;
 14:nominal=32;15:nominal=16;16:nominal=8;17:nominal=4;18:nominal=2;19:nominal=1;
 default:nominal=0;
 endcase
 nominal=nominal <<< 16;
 end
endfunction
function signed [63:0] rounded_shift;
 input signed [63:0] value;
 input integer shift;
 begin rounded_shift=(value+(64'sd1 <<< (shift-1))) >>> shift;end
endfunction
always @* begin
 first=(stage==0)?0:((stage==1)?12:target+1);
 mask=(20'hfffff >> first)<<first;
 selected=(stage==0)?nominal(scan):$signed(weights[scan]);
 decoded=word_sum+(held_word[scan]?selected:-selected);
 total=total_reg;
 newtrim=trim;
 if(stage==0)newtrim=rounded_shift(-total,18);
 else if(stage==1)newtrim=$signed(trim)-rounded_shift(total,17);
 newweight=rounded_shift(total,logn+1);
end
always @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin
  stage<=3;target<=11;trim<=0;done<=0;fail<=0;update<=0;updated_target<=0;
  count<=0;refinements<=0;acc<=0;logn<=0;micro<=0;scan<=0;held_word<=0;word_sum<=0;total_reg<=0;
  for(i=0;i<20;i=i+1)weights[i]<=i<12?0:nominal(i);
 end else begin
  update<=0;
  if(start)begin
   stage<=log2_n>8?3:0;target<=11;trim<=0;done<=0;fail<=log2_n>8;
   count<=0;refinements<=0;acc<=0;logn<=log2_n;micro<=0;scan<=0;word_sum<=0;
   for(i=0;i<20;i=i+1)weights[i]<=i<12?0:nominal(i);
  end else if(micro==1)begin
   word_sum<=decoded;
   if(scan==19)micro<=2;else scan<=scan+1;
  end else if(micro==2)begin
   total_reg<=acc+((stage==2 && forcebit)?-word_sum:word_sum);micro<=3;
  end else if(micro==3)begin
   micro<=0;
   if(stage==0)begin
    if(count==3)begin
     count<=0;acc<=0;
     if(newtrim>2175 || newtrim < -2175)begin fail<=1;stage<=3;end
     else begin trim<=newtrim;stage<=1;end
    end else begin count<=count+1;acc<=total;end
   end else if(stage==1)begin
    if(count==1)begin
     count<=0;acc<=0;
     if(total<=64'sd1572864 && total>=-64'sd1572864)stage<=2;
     else if(refinements>=2 || newtrim>2175 || newtrim < -2175)begin fail<=1;stage<=3;end
     else begin trim<=newtrim;refinements<=refinements+1;end
    end else begin count<=count+1;acc<=total;end
   end else begin
    if(count==(1 << (logn+1))-1)begin
     count<=0;acc<=0;
     if(newweight<=0 || newweight>64'sh00007fffffffffff)begin fail<=1;stage<=3;end
     else begin
      weights[target]<=newweight;update<=1;updated_target<=target;
      if(target==0)begin stage<=3;done<=1;end else target<=target-1;
     end
    end else begin count<=count+1;acc<=total;end
   end
  end else if(valid && stage!=3)begin
   if((word & ~mask)!=0 || (stage!=0 && (word==0 || word==mask)))begin fail<=1;stage<=3;end
   else begin held_word<=word;scan<=first;word_sum<=0;micro<=1;end
  end
 end
end
endmodule
