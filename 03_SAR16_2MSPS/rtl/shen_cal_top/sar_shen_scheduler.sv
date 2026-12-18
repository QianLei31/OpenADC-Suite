// 400MHz event grid. Native driver delays remain an AMS/STA obligation.
// Calibration event offsets mirror the verified Shen VA within each frame.
module sar_shen_scheduler(
 input logic clk,rst_n,normal_run,
 input logic req_toggle,input logic[1:0] req_stage,input logic[3:0] req_target,
 input logic req_force,input logic[19:0] req_up,req_dn,
 output logic req_ack,input logic comp,compb,
 output logic word_toggle,output logic[19:0] word_hold,output logic word_error,
 input logic word_ack,output logic mailbox_error,output logic idle,
 output logic acq,boot,cl,cll,convert,rst,enreq,lclk,
 output wire[19:0] up,dn,cm,
 output logic[9:0] phase,output logic[1:0] operating_mode);
localparam IDLE=0,CAL=1,NORMAL=2,DRAIN=3;
logic[1:0] mode;
logic[19:0] want_up,want_dn,want_cm,old_up,old_dn,old_cm,word;
logic bad,normal_d;
logic captured_comp,captured_compb,check_pending;
logic[4:0] firstbit,k;
logic[9:0] last_tick;
integer delta,index;
assign up=want_up & old_up;assign dn=want_dn & old_dn;assign cm=want_cm & old_cm;
assign idle=mode==IDLE;
assign operating_mode=mode;
always_ff @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin
  mode<=IDLE;phase<=0;req_ack<=0;word_toggle<=0;word_hold<=0;word_error<=0;mailbox_error<=0;
  acq<=0;boot<=0;cl<=1;cll<=1;convert<=0;rst<=1;enreq<=0;lclk<=0;
  want_up<=0;want_dn<=0;want_cm<=20'hfffff;old_up<=0;old_dn<=0;old_cm<=20'hfffff;
  word<=0;bad<=0;firstbit<=0;k<=0;last_tick<=0;normal_d<=0;captured_comp<=0;captured_compb<=1;check_pending<=0;
 end else begin
  old_up<=want_up;old_dn<=want_dn;old_cm<=want_cm;
  captured_comp<=comp;captured_compb<=compb;check_pending<=0;
  if(check_pending && (captured_comp===captured_compb || (captured_comp!==1'b0 && captured_comp!==1'b1)))bad<=1;
  normal_d<=normal_run;
  if(mode==IDLE)begin
   phase<=0;
   if(req_toggle!=req_ack)begin
    mode<=CAL;phase<=1;req_ack<=req_toggle;acq<=0;boot<=0;cl<=1;cll<=1;convert<=0;
    want_up<=req_up;want_dn<=req_dn;want_cm<=~(req_up|req_dn);word<=0;bad<=0;
    firstbit<=req_stage==0?0:(req_stage==1?12:req_target+1);
    last_tick<=110+(19-(req_stage==0?0:(req_stage==1?12:req_target+1)))*16;
   end else if(normal_run)begin
    mode<=NORMAL;phase<=1;acq<=1;boot<=0;cl<=1;cll<=1;convert<=0;
    want_up[10:0]<=0;want_dn[10:0]<=0;want_cm[10:0]<=0;word<=0;bad<=0;
   end
  end else if(mode==CAL)begin
   phase<=phase+1;
   if(phase==32)begin cl<=0;cll<=0;end
   if(phase>=40 && phase<=84 && phase[1:0]==0)begin
    index=8+(phase-40)/4;want_up[index]<=0;want_dn[index]<=0;want_cm[index]<=1;
   end
   if(phase==96)begin
    convert<=1;
    if(req_stage==2)begin want_cm[req_target]<=0;want_up[req_target]<=req_force;want_dn[req_target]<=!req_force;end
   end
   if(phase>=104 && phase<=last_tick+2)begin
    delta=(phase-104)%16;index=firstbit+(phase-104)/16;
    if(index<20)case(delta)
     0:enreq<=1;2:rst<=0;5:lclk<=1;
     6:begin
      enreq<=0;word[index]<=comp;want_cm[index]<=0;want_up[index]<=comp;want_dn[index]<=!comp;
      check_pending<=1;
     end
     7:rst<=1;8:lclk<=0;
    endcase
   end
   if(phase==last_tick+4)begin
    if(word_toggle!=word_ack)mailbox_error<=1;
    word_hold<=word;word_error<=bad;word_toggle<=~word_toggle;
   end
   if(phase==last_tick+12)cl<=1;
   if(phase==last_tick+24)cll<=1;
   if(phase==last_tick+26)begin want_up<=0;want_dn<=0;want_cm<=20'hfffff;convert<=0;rst<=1;enreq<=0;lclk<=0;end
   if(phase==last_tick+48)begin mode<=IDLE;phase<=0;end
  end else begin
   phase<=phase+1;
   if(phase==7 && mode==NORMAL)boot<=1;
   if(phase==12)cll<=1;
   if(phase==14)begin want_up[19:11]<=0;want_dn[19:11]<=0;want_cm[19:11]<=9'h1ff;end
   if(mode==DRAIN)begin
    if(phase==16)begin mode<=IDLE;phase<=0;end
   end else begin
    if(phase==32)begin cl<=0;cll<=0;end
    if(phase==36)begin acq<=0;boot<=0;end
    if(phase==40)begin convert<=1;want_up<=0;want_dn<=0;want_cm<=20'hfffff;end
    if(phase>=40 && phase<=198)begin
     delta=(phase-40)%8;index=(phase-40)/8;
     if(index<20)case(delta)
      0:begin enreq<=1;lclk<=0;end
      2:rst<=0;5:lclk<=1;
      6:begin
       enreq<=0;word[index]<=comp;want_cm[index]<=0;want_up[index]<=comp;want_dn[index]<=!comp;
       check_pending<=1;
      end
      7:rst<=1;
     endcase
    end
    if(phase==198)cl<=1;
    if(phase==199)begin
     want_up[10:0]<=0;want_dn[10:0]<=0;want_cm[10:0]<=0;rst<=1;enreq<=0;lclk<=0;
     if(word_toggle!=word_ack)mailbox_error<=1;
     word_hold<=word;word_error<=bad||(captured_comp===captured_compb)||(captured_comp!==1'b0 && captured_comp!==1'b1);word_toggle<=~word_toggle;
    end
    if(phase==200)begin
     phase<=1;convert<=0;word<=0;bad<=0;boot<=0;
     if(normal_run)acq<=1;
     else begin acq<=0;mode<=DRAIN;end
    end
   end
  end
 end
end
endmodule
