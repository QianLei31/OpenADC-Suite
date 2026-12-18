module sar50_top(input logic clk50,clk_ref50,clk_aux50,rst_n,enable,ana_ready,phase_ready,cal_start,
 input logic[3:0] log2_n,input logic comp,compb,
 output wire cmp_enable,output wire[19:0] up,dn,cm,output wire acq,boot,cl,cll,convert,
 output wire cal_done,cal_fail,output wire code_valid,output wire[15:0] code,
 output wire raw_valid,output wire[19:0] raw_word,
 output wire[1:0] cal_stage,output wire[3:0] cal_target,output wire cal_force,output wire signed[15:0] trim,
 output wire normal_mode,output logic cmp_armed);
// One auxiliary-clock arming FF belongs to the digital controller. The physical
// phase macro consumes this port directly; it must not add another arming FF.
always_ff @(posedge clk_aux50 or negedge rst_n)
 if(!rst_n)cmp_armed<=0;else cmp_armed<=cmp_enable;
logic sampled_comp,sampled_compb;
always_ff @(posedge clk50 or negedge rst_n)if(!rst_n)begin sampled_comp<=0;sampled_compb<=1;end
 else begin sampled_comp<=comp;sampled_compb<=compb;end
logic cal_go,norm_init,normal_start,normal_run,normal_valid;
logic[19:0] normal_word;
logic[3:0] state;logic fault,seen,cal_start_d,recal_pending,fault_normal;
wire cal_io_done,cal_io_fail,cal_cmp,cal_cl,cal_cll,cal_conv,cal_valid;
wire[19:0] cal_up,cal_dn,cal_cm,cal_word;
wire[4:0] weight_addr;wire signed[47:0] weight_data;
wire norm_ready,norm_busy,norm_fault;
wire stopped,n_cmp,n_acq,n_boot,n_cl,n_cll,n_conv,n_toggle,n_error,n_active;
wire[19:0] n_up,n_dn,n_cm,n_word;wire[4:0] n_cycle;
// A normal-conversion fault must retain ownership of its reference bank while
// normalio performs the established drain. Switching immediately to the idle
// calibration bank would reconnect CM without a break-before-make interval.
assign normal_mode=state==5 || state==6 || state==7 || (state==15 && fault_normal);
assign cmp_enable=normal_mode?n_cmp:cal_cmp;
assign up=normal_mode?n_up:cal_up;assign dn=normal_mode?n_dn:cal_dn;assign cm=normal_mode?n_cm:cal_cm;
assign cl=normal_mode?n_cl:cal_cl;assign cll=normal_mode?n_cll:cal_cll;
assign acq=normal_mode?n_acq:0;assign boot=normal_mode?n_boot:0;assign convert=normal_mode?n_conv:cal_conv;
assign cal_done=normal_mode && norm_ready && !cal_fail;
assign cal_fail=cal_io_fail||norm_fault||fault;
assign raw_valid=cal_valid||normal_valid;assign raw_word=cal_valid?cal_word:normal_word;
sar50_cal_io calio(clk50,rst_n,cal_go,log2_n,sampled_comp,sampled_compb,cal_cmp,cal_cl,cal_cll,cal_conv,cal_up,cal_dn,cal_cm,
 cal_io_done,cal_io_fail,cal_valid,cal_word,cal_stage,cal_target,cal_force,trim,weight_addr,weight_data);
sar_shen_decode decoder(clk50,rst_n,norm_init,weight_addr,weight_data,norm_ready,normal_valid,normal_word,norm_busy,code_valid,code,norm_fault);
sar50_normal normalio(clk50,clk_ref50,clk_aux50,rst_n,normal_start,normal_run,sampled_comp,sampled_compb,
 stopped,n_cmp,n_acq,n_boot,n_cl,n_cll,n_conv,n_up,n_dn,n_cm,n_toggle,n_word,n_error,n_cycle,n_active);
always_ff @(posedge clk50 or negedge rst_n)begin
 if(!rst_n)begin state<=0;cal_go<=0;norm_init<=0;normal_start<=0;normal_run<=0;normal_valid<=0;normal_word<=0;fault<=0;seen<=0;cal_start_d<=0;recal_pending<=0;fault_normal<=0;end
 else begin
  cal_go<=0;norm_init<=0;normal_start<=0;normal_valid<=0;cal_start_d<=cal_start;
  if(cal_start && !cal_start_d)recal_pending<=1;
  if(cal_fail)begin
   if(state!=15)fault_normal<=normal_mode;
   state<=15;normal_run<=0;
  end
  else case(state)
   0:if(enable&&ana_ready&&phase_ready)begin cal_go<=1;state<=1;recal_pending<=0;end
   1:state<=2;
   2:if(cal_io_done)begin norm_init<=1;state<=3;end
   3:state<=4;
   4:if(norm_ready)begin state<=5;normal_start<=1;normal_run<=1;end
   5,6,7:begin
    if(n_toggle!=seen)begin
     if(n_error||norm_busy)fault<=1;
     else begin normal_word<=n_word;normal_valid<=1;end
     seen<=n_toggle;
    end
    if(state==5 && (!enable||!ana_ready||!phase_ready||recal_pending))begin normal_run<=0;state<=6;end
    if(state==6 && stopped && !norm_busy && !normal_valid && n_toggle==seen)state<=7;
    if(state==7)begin
     if(recal_pending&&enable&&ana_ready&&phase_ready)begin cal_go<=1;state<=1;recal_pending<=0;end
     else if(enable&&ana_ready&&phase_ready)begin normal_start<=1;normal_run<=1;state<=5;end
    end
   end
   15:normal_run<=0;
  endcase
 end
end
endmodule
