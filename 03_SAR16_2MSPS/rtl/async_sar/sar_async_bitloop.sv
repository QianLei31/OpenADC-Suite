// Event-driven SAR bit acquisition. No internally generated periodic clock.
// Physical comparator/delay/commit cells are EXTERNAL, explicitly characterized
// interfaces. This RTL does not implement their delays with synthesis # values.
module sar_async_bitloop(
 input logic loop_enable,abort,
 input logic [4:0] first_index,
 input logic [19:0] base_up,base_dn,base_cm,
 input logic comp,compb,cmp_done,cmp_spacer,
 input logic dac_commit,dac_commit_epoch,dac_ready_epoch,
 output logic cmp_req,
 output wire dac_epoch,
 output wire [19:0] up,dn,cm,
 output logic [19:0] word,
 output wire frame_done,fault,
 output logic [4:0] captured_count,
 output wire [4:0] current_index,
 output wire dac_active);
logic [19:0] captured_mask,committed_mask;
logic capture_fault,commit_fault;
wire config_fault=(first_index>=20)||(|((base_up&base_dn)|(base_up&base_cm)|(base_dn&base_cm)));
wire captured_last=(captured_count>=20-first_index);
assign current_index=first_index+captured_count;
assign fault=config_fault||capture_fault||commit_fault||(loop_enable&&abort);
// Enabling the loop creates the initial settle transaction; each captured bit
// toggles it once. The physical commit and ready paths acknowledge this epoch.
// Explicit lifetime lets the physical timer cancel pending commits on abort.
// Gating avoids an epoch pulse when an odd count is asynchronously reset.
assign dac_active=loop_enable&&!fault;
assign dac_epoch=dac_active ? ~captured_count[0] : 1'b0;
assign up=(base_up&~captured_mask)|(word&committed_mask);
assign dn=(base_dn&~captured_mask)|(~word&committed_mask);
assign cm=base_cm&~captured_mask;
assign frame_done=loop_enable&&captured_last&&(committed_mask==captured_mask)
 &&(dac_ready_epoch==dac_epoch)&&!cmp_done&&cmp_spacer&&!fault;

// Four-phase request latch: changing spacer during evaluation MUST NOT cancel
// a request. Resetting it on done is distinct from arming the next comparison.
always_latch begin
 if(!loop_enable||fault||captured_last)cmp_req<=0;
 else if(cmp_done)cmp_req<=0;
 // Compare with the next epoch directly from the reset count. The gated
 // dac_epoch output is still zero briefly when loop_enable first rises;
 // treating that inactive equality as ready can latch an early request.
 else if(cmp_spacer&&(dac_ready_epoch==~captured_count[0])&&(dac_commit_epoch==~captured_count[0]))cmp_req<=1;
end

always_ff @(posedge cmp_done or negedge loop_enable)begin
 if(!loop_enable)begin captured_count<=0;captured_mask<=0;word<=0;capture_fault<=0;end
 else if(!cmp_req||captured_last||comp===compb||
         (comp!==1'b0&&comp!==1'b1)||(compb!==1'b0&&compb!==1'b1))capture_fault<=1;
 else begin
  word[current_index]<=comp;captured_mask[current_index]<=1;
  captured_count<=captured_count+1;
 end
end

// A physical non-overlap delay separates old-owner removal above from this
// commit edge. Captured mask/word must satisfy its real FF setup/hold budget.
always_ff @(posedge dac_commit or negedge loop_enable)begin
 if(!loop_enable)begin committed_mask<=0;commit_fault<=0;end
 else if(dac_commit_epoch!=dac_epoch)commit_fault<=1;
 else committed_mask<=captured_mask;
end
endmodule
