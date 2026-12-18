`timescale 1ns/1ps
module tb_sar16_digital;
    reg clk=0;always #5 clk=~clk;
    reg rst_n=0;
    reg dec_valid=0,dec_flush=0;wire dec_ready,dec_out_valid,projected,recovered;
    reg [19:0] dec_word=0;reg [639:0] dec_weights=0;wire [15:0] code;
    sar16_reconstruct decoder(clk,rst_n,dec_flush,dec_valid,dec_ready,dec_word,dec_weights,dec_out_valid,code,projected,recovered);
    reg start=0,obs_valid=0;wire obs_ready;reg [19:0] obs_word=0;
    wire [1:0] mode;wire [3:0] target,updated_target;wire polarity;
    wire signed [11:0] trim_code;wire cal_done,cal_fail,weight_update;wire [2:0] reason;wire [639:0] weights;
    sar16_calibrator calibrator(clk,rst_n,start,obs_valid,obs_ready,obs_word,mode,target,polarity,trim_code,
        cal_done,cal_fail,reason,weight_update,updated_target,weights);
    reg [39:0] dec_vectors[0:1048575];reg [31:0] weight_file[0:19];
    reg [39:0] cal_vectors[0:104447];reg [31:0] expected_weights[0:19];
    integer dec_i,si,j,ci,waits,accepted;reg dec_complete=0,cal_complete=0;
    reg [18:0] expected_meta;
    string path;
    initial begin #23;rst_n=1;end
    initial begin
        wait(rst_n);@(negedge clk);
        for(si=1;si<=2;si=si+1) begin
            path=$sformatf("tb/vectors/decode_weights_%0d.hex",si);$readmemh(path,weight_file);
            for(j=0;j<20;j=j+1)dec_weights[j*32 +:32]=weight_file[j];
            // Restart calibration must discard an in-flight normal word.
            dec_word=20'hab123;dec_valid=1;@(negedge clk);dec_valid=0;
            repeat(5) @(negedge clk);dec_flush=1;@(negedge clk);dec_flush=0;
            repeat(24) begin @(negedge clk);if(dec_out_valid || !dec_ready)$fatal(1,"decoder flush failed");end
            path=$sformatf("tb/vectors/decode_%0d.hex",si);$readmemh(path,dec_vectors);
            for(dec_i=0;dec_i<1048576;dec_i=dec_i+1) begin
                while(!dec_ready) @(negedge clk);
                dec_valid=1;dec_word=dec_vectors[dec_i][37:18];
                @(negedge clk);dec_valid=0;waits=0;
                while(!dec_out_valid) begin @(negedge clk);waits=waits+1;if(waits>22)$fatal(1,"decoder timeout");end
                if({code,projected,recovered}!==dec_vectors[dec_i][17:0])
                    $fatal(1,"decoder set=%0d word=%05h got=%05h expected=%05h",si,dec_word,{code,projected,recovered},dec_vectors[dec_i][17:0]);
                @(negedge clk);
            end
            $display("DECODE_SET_PASS set=%0d words=1048576",si);
        end
        dec_complete=1;
    end
    task automatic run_cal(input string name,input integer count,input bit expect_done,input [2:0] expect_reason);
        integer k,n,timeout;reg [18:0] actual_meta;
        begin
            $readmemh({"tb/vectors/cal_",name,".hex"},cal_vectors,0,count-1);
            $readmemh({"tb/vectors/cal_",name,"_weights.hex"},expected_weights);
            @(negedge clk);start=1;@(negedge clk);start=0;n=0;
            for(k=0;k<count;k=k+1) begin
                timeout=0;
                while(!obs_ready && !cal_fail && !cal_done) begin @(negedge clk);timeout=timeout+1;if(timeout>256)$fatal(1,"cal ready timeout");end
                if(cal_fail || cal_done) break;
                actual_meta={mode,target,polarity,trim_code};
                if(actual_meta!==cal_vectors[k][38:20])
                    $fatal(1,"meta %s frame=%0d got=%05h expected=%05h",name,k,actual_meta,cal_vectors[k][38:20]);
                obs_word=cal_vectors[k][19:0];obs_valid=1;
                @(negedge clk);obs_valid=0;n=n+1;
            end
            timeout=0;
            while(!cal_done && !cal_fail)begin @(negedge clk);timeout=timeout+1;if(timeout>256)$fatal(1,"cal finish timeout");end
            if(cal_done!==expect_done || cal_fail===expect_done || reason!==expect_reason)
                $fatal(1,"cal status %s done=%b fail=%b reason=%d",name,cal_done,cal_fail,reason);
            for(k=0;k<20;k=k+1)if(weights[k*32 +:32]!==expected_weights[k])
                $fatal(1,"weight %s index=%0d got=%h expected=%h",name,k,weights[k*32 +:32],expected_weights[k]);
            $display("CAL_CASE_PASS name=%s accepted=%0d done=%b fail=%b reason=%0d",name,n,cal_done,cal_fail,reason);
        end
    endtask
    initial begin
        wait(rst_n);@(negedge clk);
        run_cal("sem_fail",14336,0,3);
        run_cal("rail_fail",14336,0,2);
        run_cal("pass",104448,1,0);
        cal_complete=1;
    end
    initial begin wait(dec_complete && cal_complete);$display("SAR16_RTL_PASS decoder_words=2097152 calibration_cases=3");$finish;end
    initial begin #1000000000;$fatal(1,"global timeout");end
endmodule
