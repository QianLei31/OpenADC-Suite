// 25-cycle, 50MHz sampling frame with an asynchronous SAR bit loop.
// Sampling edges use only the rising/falling edges of the external50MHz clock.
// Analog acceptance of this revised sampling schedule remains a separate gate.
module sar_async_normal50(
 input logic clk50,rst_n,start,run,
 input logic comp,compb,cmp_done,cmp_spacer,dac_commit,dac_commit_epoch,dac_ready_epoch,
 output wire cmp_req,dac_epoch,output logic cmp_bias,
 output wire acq,boot,cll,output logic cl,convert,
 output wire[19:0]up,dn,cm,
 output logic stopped,raw_valid,output logic[19:0]raw_word,output logic fault,
 output logic[4:0]cycle,output wire active,output wire dac_active);
localparam IDLE=0,RUN=1,DRAIN=2,ERROR=3;
logic[1:0]state;
logic loop_enable,loop_abort,high_allow,high_cm_allow,low_allow,low_force_cm;
logic acq_on,acq_off,boot_on,boot_off,cll_on,cll_off;
logic done_meta,done_sync,fail_meta,fail_sync;
logic pending_publish;
wire b_done,b_fault;wire[19:0]b_up,b_dn,b_cm,b_word;wire[4:0]b_count,b_index;
integer next_cycle;
assign active=state!=IDLE&&state!=ERROR;
assign acq=acq_on!=acq_off;assign boot=boot_on!=boot_off;assign cll=cll_on!=cll_off;
assign up=b_up&{{9{low_allow}},{11{high_allow}}};
assign dn=b_dn&{{9{low_allow}},{11{high_allow}}};
assign cm=(b_cm&{{9{low_allow}},{11{high_cm_allow}}})|{ {9{low_force_cm}},11'b0};
sar_async_bitloop bitloop(loop_enable,loop_abort,5'd0,20'b0,20'b0,20'hfffff,
 comp,compb,cmp_done,cmp_spacer,dac_commit,dac_commit_epoch,dac_ready_epoch,
 cmp_req,dac_epoch,b_up,b_dn,b_cm,b_word,b_done,b_fault,b_count,b_index,dac_active);
always_ff @(posedge clk50 or negedge rst_n)begin
 if(!rst_n)begin done_meta<=0;done_sync<=0;fail_meta<=0;fail_sync<=0;end
 else begin done_meta<=b_done;done_sync<=done_meta;fail_meta<=b_fault;fail_sync<=fail_meta;end
end
always_ff @(negedge clk50 or negedge rst_n)begin
 if(!rst_n)begin acq_off<=0;boot_off<=0;cll_on<=1;high_allow<=0;low_force_cm<=1;end
 else if(state!=IDLE&&state!=ERROR)begin
  if(cycle==1)cll_on<=~cll_off;
  if(cycle==2)low_force_cm<=1;
  if(cycle==4)begin
   acq_off<=acq_on;boot_off<=boot_on;
   if(state==RUN)high_allow<=1;
  end
  if(cycle==5&&state==RUN)low_force_cm<=0;
  if(cycle==24)high_allow<=0;
 end
end
always_ff @(posedge clk50 or negedge rst_n)begin
 if(!rst_n)begin
  state<=IDLE;cycle<=0;loop_enable<=0;loop_abort<=0;cmp_bias<=0;
  high_cm_allow<=0;low_allow<=0;acq_on<=0;boot_on<=0;cll_off<=0;cl<=1;convert<=0;
  stopped<=1;raw_valid<=0;raw_word<=0;fault<=0;pending_publish<=0;
 end else begin
  raw_valid<=0;
  // The previous frame's synchronized done can remain high while the loop is
  // held in reset. It must not cancel the next frame's prebias at cycle4.
  if(loop_enable&&done_sync)cmp_bias<=0;
  if(state==IDLE)begin
   if(start&&!fault)begin
    state<=RUN;cycle<=0;stopped<=0;cl<=1;acq_on<=~acq_off;high_cm_allow<=0;convert<=0;
   end
  end else if(state!=ERROR)begin
   next_cycle=cycle==24?0:cycle+1;cycle<=next_cycle;
   case(next_cycle)
    0:begin high_cm_allow<=0;convert<=0;if(state==RUN)acq_on<=~acq_off;end
    1:begin
     if(state==RUN)boot_on<=~boot_off;
     // Publish at T+520ns, while the previous async word remains held until
     // T+560ns. Two-stage done sampling now permits completion through T+480ns.
     if(pending_publish)begin
      pending_publish<=0;
      if(!done_sync||fail_sync)begin fault<=1;loop_abort<=1;state<=DRAIN;end
      else begin raw_word<=b_word;raw_valid<=1;end
     end
    end
    2:low_allow<=0;
    3:begin
     loop_enable<=0;
     // A late completion fault can be discovered after the next ACQ began.
     // Finish its physical turn-off before declaring a stopped/error state.
     if(state==DRAIN&&!acq&&!boot)begin state<=fault?ERROR:IDLE;stopped<=1;cmp_bias<=0;end
    end
    4:if(state==RUN)begin cl<=0;cll_off<=cll_on;cmp_bias<=1;end
    5:if(state==RUN)begin
     high_cm_allow<=1;low_allow<=1;convert<=1;loop_enable<=1;loop_abort<=0;
    end
    24:begin
     cl<=1;cmp_bias<=0;
     if(fail_sync)begin fault<=1;loop_abort<=1;state<=DRAIN;pending_publish<=0;end
     else if(loop_enable)pending_publish<=1;
     if(!run)state<=DRAIN;
    end
   endcase
  end
 end
end
endmodule
