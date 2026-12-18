module sar_async_shen_top(
 input logic clk50,rst_n,enable,ana_ready,cal_start,input logic[3:0]log2_n,
 input logic comp,compb,cmp_done,cmp_spacer,dac_commit,dac_commit_epoch,dac_ready_epoch,
 output wire cmp_req,dac_epoch,cmp_bias,output wire[19:0]up,dn,cm,
 output wire acq,boot,cl,cll,convert,cal_done,cal_fail,code_valid,output wire[15:0]code,
 output wire raw_valid,output wire[19:0]raw_word,
 output wire[1:0]cal_stage,output wire[3:0]cal_target,output wire cal_force,output wire signed[15:0]trim,
 output logic normal_mode,output wire dac_active);
localparam WAIT=0,CAL_BEGIN=1,CAL_WAIT=2,NORM_BEGIN=3,NORM_WAIT=4,ACTIVE=5,DRAIN=6,STOPPED=7,
 CAL_ISOLATE=8,CAL_SELECT=9,CAL_RETURN=10,CAL_SETTLE=11,FAULT=15;
logic[3:0]state;logic cal_go,norm_init,n_start,n_run,fault,cal_start_d,recal_pending;
logic[3:0]cal_logn;logic[10:0]cal_high_mask;logic[4:0]return_bit,settle_count;logic return_phase;
wire c_dac_active,n_dac_active;
wire c_req,c_epoch,c_bias,c_cl,c_cll,c_convert,c_done,c_fail,c_valid;
wire[19:0]c_up,c_dn,c_cm,c_word;
wire n_req,n_epoch,n_bias,n_acq,n_boot,n_cl,n_cll,n_convert,n_stopped,n_valid,n_fault,n_active;
wire[19:0]n_up,n_dn,n_cm,n_word;wire[4:0]n_cycle;
wire[4:0]weight_addr;wire signed[47:0]weight_data;wire norm_ready,norm_busy,norm_fault;
wire decode_valid=normal_mode&&n_valid&&!fault&&!n_fault;
assign dac_active=normal_mode?n_dac_active:c_dac_active;
assign cmp_req=normal_mode?n_req:c_req;assign dac_epoch=normal_mode?n_epoch:c_epoch;assign cmp_bias=normal_mode?n_bias:c_bias;
assign up=normal_mode?n_up:c_up;assign dn=normal_mode?n_dn:c_dn;
assign cm=normal_mode?n_cm:(c_cm&{9'h1ff,cal_high_mask});
assign acq=normal_mode?n_acq:0;assign boot=normal_mode?n_boot:0;
assign cl=normal_mode?n_cl:c_cl;assign cll=normal_mode?n_cll:c_cll;assign convert=normal_mode?n_convert:c_convert;
assign cal_fail=fault||c_fail||n_fault||norm_fault;
assign cal_done=normal_mode&&norm_ready&&!cal_fail;
assign raw_valid=normal_mode?decode_valid:c_valid;assign raw_word=normal_mode?n_word:c_word;
sar_async_cal_io calio(clk50,rst_n,cal_go,cal_logn,comp,compb,cmp_done,cmp_spacer,dac_commit,dac_commit_epoch,dac_ready_epoch,
 c_req,c_epoch,c_bias,c_cl,c_cll,c_convert,c_up,c_dn,c_cm,c_done,c_fail,c_valid,c_word,cal_stage,cal_target,cal_force,trim,weight_addr,weight_data,c_dac_active);
sar_async_normal50 normalio(clk50,rst_n,n_start,n_run,comp,compb,cmp_done,cmp_spacer,dac_commit,dac_commit_epoch,dac_ready_epoch,
 n_req,n_epoch,n_bias,n_acq,n_boot,n_cll,n_cl,n_convert,n_up,n_dn,n_cm,n_stopped,n_valid,n_word,n_fault,n_cycle,n_active,n_dac_active);
sar_shen_decode decoder(clk50,rst_n,norm_init,weight_addr,weight_data,norm_ready,decode_valid,n_word,norm_busy,code_valid,code,norm_fault);
always_ff @(posedge clk50 or negedge rst_n)begin
 if(!rst_n)begin
  state<=WAIT;cal_go<=0;norm_init<=0;n_start<=0;n_run<=0;fault<=0;cal_start_d<=0;recal_pending<=0;
  normal_mode<=0;cal_logn<=0;cal_high_mask<=11'h7ff;return_bit<=10;return_phase<=0;settle_count<=0;
 end else begin
  cal_go<=0;norm_init<=0;n_start<=0;cal_start_d<=cal_start;
  if(cal_start&&!cal_start_d)recal_pending<=1;
  if(cal_fail)begin state<=FAULT;n_run<=0;end
  else case(state)
   WAIT:if(enable&&ana_ready)begin cal_logn<=log2_n;cal_go<=1;state<=CAL_BEGIN;recal_pending<=0;end
   CAL_BEGIN:state<=CAL_WAIT;
   CAL_WAIT:if(c_done)begin norm_init<=1;state<=NORM_BEGIN;end
   NORM_BEGIN:state<=NORM_WAIT;
   NORM_WAIT:if(norm_ready)begin
    normal_mode<=1;
    if(enable&&ana_ready)begin n_start<=1;n_run<=1;state<=ACTIVE;end else state<=STOPPED;
   end
   ACTIVE:if(!enable||!ana_ready||recal_pending)begin n_run<=0;state<=DRAIN;end
   DRAIN:if(n_stopped&&!norm_busy&&!n_valid)state<=STOPPED;
   STOPPED:if(enable&&ana_ready)begin
    if(recal_pending)begin cal_high_mask<=0;state<=CAL_ISOLATE;end
    else begin n_start<=1;n_run<=1;state<=ACTIVE;end
   end
   // Match the parked normal bank before switching the mux. Reconnect HIGH
   // CM from the smallest HIGH bit upward,40ns/bit, while both clamps hold.
   CAL_ISOLATE:begin normal_mode<=0;state<=CAL_SELECT;end
   CAL_SELECT:begin return_bit<=10;return_phase<=0;state<=CAL_RETURN;end
   CAL_RETURN:begin
    return_phase<=~return_phase;
    if(!return_phase)cal_high_mask[return_bit]<=1;
    else if(return_bit==0)begin settle_count<=9;state<=CAL_SETTLE;end
    else return_bit<=return_bit-1;
   end
   CAL_SETTLE:if(settle_count==0)begin
    cal_logn<=log2_n;cal_go<=1;recal_pending<=0;state<=CAL_BEGIN;
   end else settle_count<=settle_count-1;
   FAULT:n_run<=0;
  endcase
 end
end
endmodule
