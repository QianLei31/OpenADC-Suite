// All three input clocks have20ns period. Their physical phase source is external.
module sar50_normal(
 input logic clk50,clk_ref50,clk_aux50,rst_n,start,run,
 input logic sampled_comp,sampled_compb,
 output logic stopped,cmp_enable,
 output wire acq,boot,cl,cll,convert,
 output wire[19:0] up,dn,cm,
 output logic raw_toggle,output logic[19:0] raw_hold,output logic raw_error,
 output logic[4:0] cycle,
 output wire active);
localparam IDLE=0,RUN=1,DRAIN=2;
logic[1:0] state;
logic primed;
logic[19:0] bank_up,bank_dn,bank_cm,word;
logic[19:0] plan_mask,plan_cm,plan_dec;
logic plan_clear_word;
logic[19:0] cmd_mask,cmd_cm,cmd_dec;
logic cmd_clear_word;
logic epoch,ack_epoch;
logic[19:0] desired_up,desired_dn,desired_cm;
logic high_allow,bad;
logic cl_on,cl_off,cll_on,cll_off,acq_on,acq_off,boot_on,boot_off,convert_q;
logic publish,frame_error;
integer next_cycle;
wire window_open=epoch!=ack_epoch;
assign active=state!=IDLE;
assign acq=acq_on!=acq_off;assign boot=boot_on!=boot_off;
assign cl=cl_on!=cl_off;assign cll=cll_on!=cll_off;assign convert=convert_q;
assign up=(bank_up & desired_up)&{9'h1ff,{11{high_allow}}};
assign dn=(bank_dn & desired_dn)&{9'h1ff,{11{high_allow}}};
assign cm=(bank_cm & desired_cm)&{9'h1ff,{11{convert_q}}};
always_comb begin
 desired_up=bank_up;desired_dn=bank_dn;desired_cm=bank_cm;
 if(window_open)begin
  desired_up=(bank_up & ~cmd_mask)|(cmd_dec & {20{sampled_comp}});
  desired_dn=(bank_dn & ~cmd_mask)|(cmd_dec & {20{!sampled_comp}});
  desired_cm=(bank_cm & ~cmd_mask)|cmd_cm;
 end
end
// Commands for the NEXT main edge are staged15ns later while override is shut.
always_ff @(negedge clk_aux50 or negedge rst_n)begin
 if(!rst_n)begin cmd_mask<=0;cmd_cm<=0;cmd_dec<=0;cmd_clear_word<=0;cll_on<=1;acq_off<=0;boot_off<=0;end
 else begin
  cmd_mask<=plan_mask;cmd_cm<=plan_cm;cmd_dec<=plan_dec;cmd_clear_word<=plan_clear_word;
  if(state!=IDLE && cycle==1)cll_on<=~cll_off;
  if(state!=IDLE && cycle==4)begin acq_off<=acq_on;boot_off<=boot_on;end
 end
end
always_ff @(posedge clk_aux50 or negedge rst_n)begin
 if(!rst_n)begin ack_epoch<=0;cl_off<=0;cll_off<=0;acq_on<=0;convert_q<=0;raw_toggle<=0;raw_hold<=0;raw_error<=0;end
 else begin
  ack_epoch<=epoch;
  if(state==RUN && cycle==0)acq_on<=~acq_off;
  if(state==RUN && cycle==4)begin cl_off<=cl_on;cll_off<=cll_on;end
  if(state!=IDLE)begin
   if(cycle==0)convert_q<=0;
   if(cycle==5 && state==RUN)convert_q<=1;
  end
  if(publish)begin raw_hold<=word;raw_error<=frame_error;raw_toggle<=~raw_toggle;end
 end
end
always_ff @(posedge clk_ref50 or negedge rst_n)begin
 if(!rst_n)begin bank_up<=0;bank_dn<=0;bank_cm<=20'hff800;word<=0;high_allow<=0;boot_on<=0;bad<=0;frame_error<=0;end
 else begin
  bank_up<=desired_up;bank_dn<=desired_dn;bank_cm<=desired_cm;
  if(window_open && cmd_clear_word)begin word<=0;bad<=0;end
  if(window_open && |cmd_dec)begin
   for(integer k=0;k<20;k++)if(cmd_dec[k])word[k]<=sampled_comp;
   if(sampled_comp===sampled_compb || (sampled_comp!==1'b0 && sampled_comp!==1'b1) || (sampled_compb!==1'b0 && sampled_compb!==1'b1))bad<=1;
   if(cmd_dec[19])frame_error<=bad||(sampled_comp===sampled_compb)||(sampled_comp!==1'b0 && sampled_comp!==1'b1)||(sampled_compb!==1'b0 && sampled_compb!==1'b1);
  end
  if(state!=IDLE && cycle==0)high_allow<=0;
  if(state==RUN && cycle==5)high_allow<=1;
  if(state==RUN && cycle==1)boot_on<=~boot_off;
 end
end
always_ff @(posedge clk50 or negedge rst_n)begin
 if(!rst_n)begin
  state<=IDLE;cycle<=0;stopped<=1;primed<=0;cmp_enable<=0;epoch<=0;publish<=0;
  plan_mask<=0;plan_cm<=0;plan_dec<=0;plan_clear_word<=0;cl_on<=1;
 end else begin
  epoch<=~epoch;publish<=0;
  plan_mask<=0;plan_cm<=0;plan_dec<=0;plan_clear_word<=0;
  if(state==IDLE)begin
   cmp_enable<=0;
   if(start)begin state<=RUN;cycle<=0;stopped<=0;primed<=0;cl_on<=~cl_off;end
  end else begin
   next_cycle=cycle==24?0:cycle+1;
   cycle<=next_cycle;
   if(next_cycle==0)begin
    publish<=primed;cmp_enable<=0;cl_on<=~cl_off;
    if(!run)state<=DRAIN;
   end
   if(next_cycle==5 && state==RUN)begin cmp_enable<=1;primed<=1;end
   if(state==DRAIN && next_cycle==3)begin state<=IDLE;stopped<=1;cmp_enable<=0;end
   // The pre-staged packet belongs to next_cycle and is used on this edge;
   // plan the following edge, consumed by the next auxiliary falling edge.
   next_cycle=next_cycle==24?0:next_cycle+1;
   if(state==RUN)begin
    if(next_cycle==2)begin plan_mask<=20'hff800;plan_cm<=20'hff800;end
    if(next_cycle==5)begin plan_mask<=20'hfffff;plan_cm<=20'hfffff;plan_clear_word<=1;end
    if(next_cycle>=6)begin plan_mask<=20'b1<<(next_cycle-6);plan_dec<=20'b1<<(next_cycle-6);end
    if(next_cycle==0 && primed)begin plan_mask<=20'h80000;plan_dec<=20'h80000;end
   end else if(state==DRAIN && next_cycle==2)begin plan_mask<=20'hff800;plan_cm<=20'hff800;end
  end
 end
end
endmodule
