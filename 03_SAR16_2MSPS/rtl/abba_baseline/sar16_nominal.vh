function [31:0] nominal_weight;
input [4:0] index;
begin
case(index)
5'd0: nominal_weight=32'd1082075836;
5'd1: nominal_weight=32'd541037918;
5'd2: nominal_weight=32'd270518959;
5'd3: nominal_weight=32'd135259479;
5'd4: nominal_weight=32'd67629740;
5'd5: nominal_weight=32'd33814870;
5'd6: nominal_weight=32'd33814870;
5'd7: nominal_weight=32'd16907435;
5'd8: nominal_weight=32'd8453717;
5'd9: nominal_weight=32'd4226859;
5'd10: nominal_weight=32'd2113429;
5'd11: nominal_weight=32'd1056715;
5'd12: nominal_weight=32'd1056715;
5'd13: nominal_weight=32'd528357;
5'd14: nominal_weight=32'd264179;
5'd15: nominal_weight=32'd132089;
5'd16: nominal_weight=32'd66045;
5'd17: nominal_weight=32'd33022;
5'd18: nominal_weight=32'd16511;
5'd19: nominal_weight=32'd8256;
default: nominal_weight=32'd0;
endcase
end
endfunction
