// Foreground IO uses only the20ns main-clock grid.
// A real local phase macro drives the existing comparator from cmp_enable.
module sar50_cal_io(input logic clk50,rst_n,start,input logic[3:0] log2_n,
 input logic sampled_comp,sampled_compb,
 output logic cmp_enable,cl,cll,convert,output logic[19:0] up,dn,cm,
 output logic done,output wire fail,output logic raw_valid,output wire[19:0] raw_word,
 output logic[1:0] observed_stage,output logic[3:0] observed_target,output logic observed_force,
 output logic signed[15:0] observed_trim,
 input wire[4:0] weight_addr,output wire signed[47:0] weight_data);
localparam IDLE=0,INIT=1,PREP=2,PREWAIT=3,RET_OFF=4,RET_CM=5,RET_SETTLE=6,
 FORCE_OFF=7,FORCE_ON=8,TARGET_WAIT=9,COMPARE=10,COMMIT=11,GAP=12,
 PUBLISH=13,CLL_WAIT=14,HOLD=15,TAIL_OFF=16,TAIL_CM=17,TAIL_SETTLE=18,FINISH=19,ERROR=20,PREP_ON=21;
logic[4:0] state,index,return_index;
logic[7:0] wait_count;
logic[19:0] word;
logic algorithm_start,algorithm_done,algorithm_fail,algorithm_busy,algorithm_force,algorithm_update;
logic[1:0] algorithm_stage;logic[3:0] algorithm_target,updated_target;
logic signed[15:0] algorithm_trim;
logic local_fail;
logic[19:0] dither_up,dither_dn;
integer rem,w;
assign fail=local_fail||algorithm_fail;assign raw_word=word;
shen_calibrator learner(clk50,rst_n,algorithm_start,log2_n,raw_valid,word,algorithm_stage,algorithm_target,
 algorithm_force,algorithm_trim,algorithm_done,algorithm_fail,algorithm_update,updated_target,weight_addr,weight_data,algorithm_busy);
always_comb begin
 dither_up=0;dither_dn=0;rem=algorithm_trim<0?-$signed(algorithm_trim):$signed(algorithm_trim);
 for(integer k=8;k<20;k++)begin
  case(k)
  8:w=1024;9:w=512;10:w=256;11,12:w=128;13:w=64;14:w=32;15:w=16;16:w=8;17:w=4;18:w=2;default:w=1;
  endcase
  if(rem>=w)begin rem-=w;if(algorithm_trim<0)dither_dn[k]=1;else dither_up[k]=1;end
 end
end
always_ff @(posedge clk50 or negedge rst_n)begin
 if(!rst_n)begin
  state<=IDLE;index<=0;return_index<=0;wait_count<=0;word<=0;algorithm_start<=0;raw_valid<=0;
  cmp_enable<=0;cl<=1;cll<=1;convert<=0;up<=0;dn<=0;cm<=20'hfffff;done<=0;local_fail<=0;
  observed_stage<=0;observed_target<=11;observed_force<=0;observed_trim<=0;
 end else begin
  algorithm_start<=0;raw_valid<=0;
  if(start)begin state<=INIT;algorithm_start<=1;done<=0;local_fail<=0;cmp_enable<=0;cl<=1;cll<=1;convert<=0;end
  else if(fail)begin state<=ERROR;cmp_enable<=0;end
  else case(state)
   IDLE:;
   INIT:state<=PREP;
   PREP:begin
    observed_stage<=algorithm_stage;observed_target<=algorithm_target;observed_force<=algorithm_force;observed_trim<=algorithm_trim;
    // Break CM before making the stored-charge dither owner. A same-edge
    // one-hot assignment does not guarantee physical break-before-make.
    up<=0;dn<=0;cm<=~(dither_up|dither_dn);cl<=1;cll<=1;cmp_enable<=0;word<=0;state<=PREP_ON;
   end
   PREP_ON:begin up<=dither_up;dn<=dither_dn;wait_count<=9;state<=PREWAIT;end
   PREWAIT:if(wait_count==0)begin cl<=0;cll<=0;return_index<=8;state<=RET_OFF;end else wait_count<=wait_count-1;
   RET_OFF:begin up[return_index]<=0;dn[return_index]<=0;cm[return_index]<=0;state<=RET_CM;end
   RET_CM:begin cm[return_index]<=1;state<=RET_SETTLE;end
   RET_SETTLE:begin
    if(return_index==19)begin
     if(observed_stage==2)state<=FORCE_OFF;
     else begin wait_count<=1;state<=TARGET_WAIT;end
    end else begin return_index<=return_index+1;state<=RET_OFF;end
   end
   FORCE_OFF:begin up[observed_target]<=0;dn[observed_target]<=0;cm[observed_target]<=0;state<=FORCE_ON;end
   FORCE_ON:begin up[observed_target]<=observed_force;dn[observed_target]<=!observed_force;wait_count<=1;state<=TARGET_WAIT;end
   TARGET_WAIT:if(wait_count==0)begin
    index<=observed_stage==0?0:(observed_stage==1?12:observed_target+1);cmp_enable<=1;convert<=1;state<=COMPARE;
   end else wait_count<=wait_count-1;
   COMPARE:begin cmp_enable<=0;cm[index]<=0;up[index]<=0;dn[index]<=0;state<=COMMIT;end
   COMMIT:begin
    if(sampled_comp===sampled_compb || (sampled_comp!==0 && sampled_comp!==1) || (sampled_compb!==0 && sampled_compb!==1))begin local_fail<=1;state<=ERROR;end
    else begin
     word[index]<=sampled_comp;up[index]<=sampled_comp;dn[index]<=!sampled_comp;
     if(index==19)state<=PUBLISH;else begin index<=index+1;state<=GAP;end
    end
   end
   GAP:begin cmp_enable<=1;state<=COMPARE;end
   PUBLISH:begin raw_valid<=1;cl<=1;wait_count<=1;state<=CLL_WAIT;end
   CLL_WAIT:if(wait_count==0)begin cll<=1;wait_count<=9;state<=HOLD;end else wait_count<=wait_count-1;
   HOLD:if(wait_count==0)begin return_index<=19;convert<=0;state<=TAIL_OFF;end else wait_count<=wait_count-1;
   TAIL_OFF:begin up[return_index]<=0;dn[return_index]<=0;cm[return_index]<=0;state<=TAIL_CM;end
   TAIL_CM:begin cm[return_index]<=1;state<=TAIL_SETTLE;end
   TAIL_SETTLE:if(return_index==0)state<=FINISH;
     else begin
      return_index<=return_index-1;up[return_index-1]<=0;dn[return_index-1]<=0;cm[return_index-1]<=0;state<=TAIL_CM;
     end
   FINISH:if(!algorithm_busy)begin
    if(algorithm_done)begin done<=1;state<=IDLE;end else state<=PREP;
   end
   ERROR:cmp_enable<=0;
  endcase
 end
end
endmodule
