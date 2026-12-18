// 200 MHz sequencer: 100 clock cycles per normal conversion = 500 ns.
// Analog ports require characterized 5 V drivers; digital outputs are logic.
// A half-clock break-before-make window precedes each updated reference.
module sar16_sequencer (
    input wire clk, input wire rst_n, input wire start,
    input wire [1:0] requested_mode, input wire [3:0] requested_target,
    input wire requested_polarity, input wire comp, input wire compb,
    output reg busy, output reg word_valid, output reg [19:0] word,
    output reg decision_error,
    output wire samp, output wire clamp, output wire integrate, output wire latch,
    output wire [19:0] cm, output wire [19:0] pos, output wire [19:0] neg,
    output wire [6:0] phase_count
);
    reg [6:0] count;
    reg [1:0] mode;
    reg [3:0] target;
    reg polarity;
    reg [4:0] bit_index;
    reg [19:0] cm_state,pos_state,neg_state;
    reg [19:0] blank;
    reg [19:0] blank_plan;
    reg [19:0] word_work;
    assign phase_count=count;
    assign samp=busy && mode==2 && count>=1 && count<16;
    assign clamp=busy && count<14;
    assign integrate=busy && count>=20 && count[1:0]!=0;
    assign latch=busy && count>=20 && count[1:0]==3;
    // Blank is registered on the falling edge. It stays asserted across the
    // rising-edge decision/update, avoiding clock-decode glitches at the TGs.
    // Decode one rising edge ahead. Only a register-to-register transfer
    // remains on the half-cycle path to the falling-edge blank register.
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)blank_plan<=0;
        else if(busy && mode==1 && count==15)blank_plan<=20'b1<<(target-1'b1);
        else if(busy && mode!=0 && count>=22 && count[1:0]==2 && bit_index<20)blank_plan<=20'b1<<bit_index;
        else blank_plan<=0;
    end
    always @(negedge clk or negedge rst_n)
        if(!rst_n)blank<=0;else blank<=blank_plan;
    assign cm=cm_state & ~blank;
    assign pos=pos_state & ~blank;
    assign neg=neg_state & ~blank;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            count<=0;mode<=2;target<=0;polarity<=0;bit_index<=0;
            cm_state<=0;pos_state<=0;neg_state<=0;
            busy<=0;word_valid<=0;word<=0;word_work<=0;decision_error<=0;
        end else begin
            word_valid<=0;
            if(!busy)begin
                if(start)begin
                    busy<=1;count<=0;mode<=requested_mode;target<=requested_target;
                    polarity<=requested_polarity;bit_index<=requested_mode==1 ? {1'b0,requested_target} : 5'd0;
                    word_work<=0;decision_error<=0;pos_state<=0;neg_state<=0;cm_state<=0;
                end
            end else begin
                count<=count+1'b1;
                if(count==1 && mode!=2)cm_state<=20'hfffff;
                if(count==16)begin
                    cm_state<=20'hfffff;
                    if(mode==1)begin
                        cm_state[ target-1'b1 ]<=0;
                        pos_state[ target-1'b1 ]<=polarity;
                        neg_state[ target-1'b1 ]<=!polarity;
                    end
                end
                if(count>=23 && count[1:0]==3)begin
                    if(mode==0 || bit_index<20)begin
                        if(comp===compb)decision_error<=1;
                        if(mode==0)word_work[19]<=comp;
                        else begin
                            word_work[bit_index]<=comp;
                            cm_state[bit_index]<=0;pos_state[bit_index]<=comp;neg_state[bit_index]<=!comp;
                            bit_index<=bit_index+1'b1;
                        end
                    end
                end
                if(count==99 || (count>=23 && count[1:0]==3 && (mode==0 || (mode==1 && bit_index==19))))begin
                    busy<=0;word_valid<=1;count<=0;word<=word_work;
                    if(mode==0)word[19]<=comp;
                    else if(bit_index<20)word[bit_index]<=comp;
                    if(start && requested_mode==2)begin
                        busy<=1;mode<=2;bit_index<=0;word_work<=0;
                        cm_state<=0;pos_state<=0;neg_state<=0;
                    end
                end
            end
        end
    end
endmodule
