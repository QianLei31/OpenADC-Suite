// Native RC delays supply both clock events. No behavioral delay in RTL.
module sar_async_dac_handshake(
 input logic rst_n,dac_active,dac_epoch,native_commit,native_settle,
 output logic delay_req,
 output wire dac_commit,dac_commit_epoch,
 output logic dac_ready_epoch);
// Wait for physical discharge before starting a transaction, including restart.
// Hold the request across COMMIT until SETTLE has acknowledged this epoch.
always_latch begin
 if(!rst_n||!dac_active||dac_epoch==dac_ready_epoch)delay_req<=0;
 else if(!native_commit&&!native_settle)delay_req<=1;
end
assign dac_commit=delay_req&&native_commit&&dac_active&&rst_n;
// Epoch cannot change again until ready enables a new comparator decision.
// It therefore supplies the bundled value for the delayed commit clock.
assign dac_commit_epoch=dac_epoch;
always_ff @(posedge native_settle or negedge dac_active or negedge rst_n)begin
 if(!rst_n||!dac_active)dac_ready_epoch<=0;
 else if(delay_req)dac_ready_epoch<=dac_epoch;
end
endmodule
