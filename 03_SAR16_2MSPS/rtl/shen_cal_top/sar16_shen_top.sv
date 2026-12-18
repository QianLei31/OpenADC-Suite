module sar16_shen_top(
 input logic clk_fast,clk_core,rst_n,enable,ana_ready,cal_start,
 input logic[3:0] log2_n,input logic comp,compb,
 output wire acq,boot,cl,cll,convert,rst,enreq,lclk,
 output wire[19:0] up,dn,cm,
 output wire cal_done,output wire cal_fail,
 output wire code_valid,output wire[15:0] code,
 output wire raw_valid,output wire[19:0] raw_word,
 output wire[1:0] cal_stage,output wire[3:0] cal_target,
 output wire signed[15:0] trim_code,output wire[9:0] phase,
 output wire[1:0] operating_mode);
(* ASYNC_REG="TRUE" *)logic[1:0] reset_f,reset_c,request_sync,normal_sync,word_ack_sync;
(* ASYNC_REG="TRUE" *)logic[1:0] word_sync,request_ack_sync,idle_sync,mail_error_sync;
always_ff @(posedge clk_fast or negedge rst_n)if(!rst_n)reset_f<=0;else reset_f<={reset_f[0],1'b1};
always_ff @(posedge clk_core or negedge rst_n)if(!rst_n)reset_c<=0;else reset_c<={reset_c[0],1'b1};
logic req_toggle,run_req,word_ack;
wire req_ack,word_toggle,scheduler_idle,word_error,mailbox_error;
wire[19:0] held_word;
logic[1:0] req_stage;
logic[3:0] req_target;
logic req_force;
logic[19:0] req_up,req_dn;
always_ff @(posedge clk_fast or negedge reset_f[1])begin
 if(!reset_f[1])begin request_sync<=0;normal_sync<=0;word_ack_sync<=0;end
 else begin request_sync<={request_sync[0],req_toggle};normal_sync<={normal_sync[0],run_req};word_ack_sync<={word_ack_sync[0],word_ack};end
end
always_ff @(posedge clk_core or negedge reset_c[1])begin
 if(!reset_c[1])begin word_sync<=0;request_ack_sync<=0;idle_sync<=0;mail_error_sync<=0;end
 else begin word_sync<={word_sync[0],word_toggle};request_ack_sync<={request_ack_sync[0],req_ack};idle_sync<={idle_sync[0],scheduler_idle};mail_error_sync<={mail_error_sync[0],mailbox_error};end
end
sar_shen_scheduler scheduler(clk_fast,reset_f[1],normal_sync[1],request_sync[1],req_stage,req_target,req_force,req_up,req_dn,
 req_ack,comp,compb,word_toggle,held_word,word_error,word_ack_sync[1],mailbox_error,scheduler_idle,
 acq,boot,cl,cll,convert,rst,enreq,lclk,up,dn,cm,phase,operating_mode);
logic cstart,cvalid,ninit,nvalid;
logic[19:0] cword,nword;
wire cdone,cfail,cforce,cupdate,cbusy;
wire[3:0] ut;
wire[4:0] weight_addr;
wire signed[47:0] weight_data;
wire nready,nbusy,nfault;
logic fault;
logic[3:0] control_state;
shen_calibrator calibration(clk_core,reset_c[1],cstart,log2_n,cvalid,cword,cal_stage,cal_target,cforce,trim_code,
 cdone,cfail,cupdate,ut,weight_addr,weight_data,cbusy);
sar_shen_decode decoder(clk_core,reset_c[1],ninit,weight_addr,weight_data,nready,nvalid,nword,nbusy,code_valid,code,nfault);
assign cal_done=cdone && nready && (control_state==8 || control_state==9) && !cal_fail;
assign cal_fail=cfail||nfault||fault||mail_error_sync[1];
assign raw_valid=cvalid||nvalid;
assign raw_word=cvalid?cword:nword;
logic start_d,pending_start;
logic[19:0] dither_up,dither_dn;
integer rem,k,weight;
always_comb begin
 dither_up=0;dither_dn=0;rem=trim_code<0?-$signed(trim_code):$signed(trim_code);
 for(integer q=8;q<20;q=q+1)begin
  case(q)
   8:weight=1024;9:weight=512;10:weight=256;11,12:weight=128;13:weight=64;14:weight=32;
   15:weight=16;16:weight=8;17:weight=4;18:weight=2;default:weight=1;
  endcase
  if(rem>=weight)begin rem=rem-weight;if(trim_code<0)dither_dn[q]=1;else dither_up[q]=1;end
 end
end
always_ff @(posedge clk_core or negedge reset_c[1])begin
 if(!reset_c[1])begin
  req_toggle<=0;run_req<=0;word_ack<=0;req_stage<=0;req_target<=11;req_force<=0;req_up<=0;req_dn<=0;
  cstart<=0;cvalid<=0;cword<=0;ninit<=0;nvalid<=0;nword<=0;fault<=0;control_state<=0;start_d<=0;pending_start<=0;
 end else begin
  cstart<=0;cvalid<=0;ninit<=0;nvalid<=0;start_d<=cal_start;
  if(cal_start && !start_d)pending_start<=1;
  if(cal_fail)begin run_req<=0;control_state<=10;end
  else case(control_state)
   0:if(enable && ana_ready && idle_sync[1])begin cstart<=1;pending_start<=0;control_state<=1;end
   1:control_state<=2;
   2:if(cdone)begin ninit<=1;control_state<=6;end
     else begin req_stage<=cal_stage;req_target<=cal_target;req_force<=cforce;req_up<=dither_up;req_dn<=dither_dn;control_state<=3;end
   3:if(request_ack_sync[1]==req_toggle)begin req_toggle<=~req_toggle;control_state<=4;end
   4:if(word_sync[1]!=word_ack)begin
    if(word_error)fault<=1;
    else begin cword<=held_word;cvalid<=1;end
    word_ack<=word_sync[1];control_state<=5;
   end
   5:if(!cbusy && !cvalid)control_state<=2;
   6:control_state<=7;
   7:if(nready)control_state<=8;
   8,9:begin
    run_req<=control_state==8 && enable && ana_ready && !pending_start;
    if(word_sync[1]!=word_ack)begin
     if(word_error || nbusy)fault<=1;
     else begin nword<=held_word;nvalid<=1;end
     word_ack<=word_sync[1];
    end
    if(pending_start)control_state<=9;
    if(control_state==9 && idle_sync[1] && !nbusy && !nvalid && word_sync[1]==word_ack)begin
     pending_start<=0;cstart<=1;control_state<=1;
    end
   end
   10:run_req<=0;
  endcase
 end
end
endmodule
