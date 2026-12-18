// 50MHz foreground preparation/return plus event-driven comparisons.
// Shen numeric recurrence and fixed-charge dither mapping are unchanged.
module sar_async_cal_io(
 input logic clk50,rst_n,start,input logic[3:0]log2_n,
 input logic comp,compb,cmp_done,cmp_spacer,dac_commit,dac_commit_epoch,dac_ready_epoch,
 output wire cmp_req,dac_epoch,output wire cmp_bias,
 output logic cl,cll,convert,output wire[19:0]up,dn,cm,
 output logic done,output wire fail,output logic raw_valid,output wire[19:0]raw_word,
 output logic[1:0]observed_stage,output logic[3:0]observed_target,output logic observed_force,
 output logic signed[15:0]observed_trim,
 input wire[4:0]weight_addr,output wire signed[47:0]weight_data,output wire dac_active);
localparam IDLE=0,INIT=1,PREP_OFF=2,PREP_ON=3,PREWAIT=4,RET_OFF=5,RET_CM=6,RET_SETTLE=7,
 FORCE_OFF=8,FORCE_ON=9,TARGET_WAIT=10,WAIT_LOOP=11,HANDOFF=12,PUBLISH=13,CLL_WAIT=14,
 HOLD=15,TAIL_OFF=16,TAIL_CM=17,TAIL_SETTLE=18,FINISH=19,ERROR=20;
logic[4:0]state,return_index,first_index;
logic[7:0]wait_count,watchdog;
logic[19:0]hold_up,hold_dn,hold_cm,word;
logic algorithm_start,algorithm_done,algorithm_fail,algorithm_busy,algorithm_force,algorithm_update;
logic[1:0]algorithm_stage;logic[3:0]algorithm_target,updated_target;
logic signed[15:0]algorithm_trim;
logic local_fail,loop_enable,loop_route,loop_abort;
logic done_meta,done_sync,fault_meta,fault_sync;
wire b_done,b_fault;wire[19:0]b_up,b_dn,b_cm,b_word;wire[4:0]b_count,b_index;
logic[19:0]dither_up,dither_dn;integer rem,w;
assign fail=local_fail||algorithm_fail;assign raw_word=word;
assign cmp_bias=(state==TARGET_WAIT||loop_enable)&&!fail;
assign up=loop_route?b_up:hold_up;assign dn=loop_route?b_dn:hold_dn;assign cm=loop_route?b_cm:hold_cm;
sar_async_bitloop bitloop(loop_enable,loop_abort,first_index,hold_up,hold_dn,hold_cm,
 comp,compb,cmp_done,cmp_spacer,dac_commit,dac_commit_epoch,dac_ready_epoch,
 cmp_req,dac_epoch,b_up,b_dn,b_cm,b_word,b_done,b_fault,b_count,b_index,dac_active);
shen_calibrator learner(clk50,rst_n,algorithm_start,log2_n,raw_valid,word,algorithm_stage,algorithm_target,
 algorithm_force,algorithm_trim,algorithm_done,algorithm_fail,algorithm_update,updated_target,weight_addr,weight_data,algorithm_busy);
always_ff @(posedge clk50 or negedge rst_n)begin
 if(!rst_n)begin done_meta<=0;done_sync<=0;fault_meta<=0;fault_sync<=0;end
 else begin done_meta<=b_done;done_sync<=done_meta;fault_meta<=b_fault;fault_sync<=fault_meta;end
end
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
  state<=IDLE;return_index<=0;wait_count<=0;word<=0;algorithm_start<=0;raw_valid<=0;
  cl<=1;cll<=1;convert<=0;hold_up<=0;hold_dn<=0;hold_cm<=20'hfffff;done<=0;local_fail<=0;
  observed_stage<=0;observed_target<=11;observed_force<=0;observed_trim<=0;
  loop_enable<=0;loop_route<=0;loop_abort<=0;first_index<=0;watchdog<=0;
 end else begin
  algorithm_start<=0;raw_valid<=0;
  if(start&&state==IDLE)begin state<=INIT;algorithm_start<=1;done<=0;local_fail<=0;loop_abort<=0;end
  else if(fail)begin state<=ERROR;loop_abort<=1;end
  else case(state)
   IDLE:;
   INIT:state<=PREP_OFF;
   PREP_OFF:begin
    observed_stage<=algorithm_stage;observed_target<=algorithm_target;observed_force<=algorithm_force;observed_trim<=algorithm_trim;
    hold_up<=0;hold_dn<=0;hold_cm<=~(dither_up|dither_dn);cl<=1;cll<=1;word<=0;state<=PREP_ON;
   end
   PREP_ON:begin hold_up<=dither_up;hold_dn<=dither_dn;wait_count<=9;state<=PREWAIT;end
   PREWAIT:if(wait_count==0)begin cl<=0;cll<=0;return_index<=8;state<=RET_OFF;end else wait_count<=wait_count-1;
   RET_OFF:begin hold_up[return_index]<=0;hold_dn[return_index]<=0;hold_cm[return_index]<=0;state<=RET_CM;end
   RET_CM:begin hold_cm[return_index]<=1;state<=RET_SETTLE;end
   RET_SETTLE:begin
    if(return_index==19)begin
     if(observed_stage==2)state<=FORCE_OFF;else begin wait_count<=1;state<=TARGET_WAIT;end
    end else begin return_index<=return_index+1;state<=RET_OFF;end
   end
   FORCE_OFF:begin hold_up[observed_target]<=0;hold_dn[observed_target]<=0;hold_cm[observed_target]<=0;state<=FORCE_ON;end
   FORCE_ON:begin hold_up[observed_target]<=observed_force;hold_dn[observed_target]<=!observed_force;wait_count<=1;state<=TARGET_WAIT;end
   TARGET_WAIT:if(wait_count==0)begin
    first_index<=observed_stage==0?0:(observed_stage==1?12:observed_target+1);
    loop_enable<=1;loop_route<=1;convert<=1;watchdog<=0;state<=WAIT_LOOP;
   end else wait_count<=wait_count-1;
   WAIT_LOOP:begin
    watchdog<=watchdog+1;
    if(fault_sync||watchdog==63)begin local_fail<=1;loop_abort<=1;state<=ERROR;end
    else if(done_sync)begin
     // The async word/reference packet has been stable through two sync FFs.
     word<=b_word;hold_up<=b_up;hold_dn<=b_dn;hold_cm<=b_cm;loop_route<=0;state<=HANDOFF;
    end
   end
   HANDOFF:begin loop_enable<=0;state<=PUBLISH;end
   PUBLISH:begin raw_valid<=1;cl<=1;wait_count<=1;state<=CLL_WAIT;end
   CLL_WAIT:if(wait_count==0)begin cll<=1;wait_count<=9;state<=HOLD;end else wait_count<=wait_count-1;
   HOLD:if(wait_count==0)begin return_index<=19;convert<=0;state<=TAIL_OFF;end else wait_count<=wait_count-1;
   TAIL_OFF:begin hold_up[return_index]<=0;hold_dn[return_index]<=0;hold_cm[return_index]<=0;state<=TAIL_CM;end
   TAIL_CM:begin hold_cm[return_index]<=1;state<=TAIL_SETTLE;end
   TAIL_SETTLE:if(return_index==0)state<=FINISH;
     else begin return_index<=return_index-1;hold_up[return_index-1]<=0;hold_dn[return_index-1]<=0;hold_cm[return_index-1]<=0;state<=TAIL_CM;end
   FINISH:if(!algorithm_busy)begin if(algorithm_done)begin done<=1;state<=IDLE;end else state<=PREP_OFF;end
   // Preserve reference ownership on a fault; do not suddenly switch to CM.
   // Physical emergency reset/clamp recovery is a separate unclosed boundary.
   ERROR:loop_abort<=1;
  endcase
 end
end
endmodule
