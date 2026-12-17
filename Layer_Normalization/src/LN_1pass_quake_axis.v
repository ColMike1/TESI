/*
INPUT:  clk, rst
        HiFloat8 number (8 bits)

OUTPUT: 1/sqrt(var). var is the variance of the token
        mean of the token

*/

module LN_1pass_quake_axis 
(
      // synchronization ports
		input wire  clk,
		input wire  rst,

		input wire [7:0] hif8_in, 
	
		output reg	[7:0] rcprcl_sqrt_var_out,   
        output wire [7:0] token_mean_out   
);

reg [7:0] hif8_in_buffer;
wire [9:0] counter_full;
   


// Instantiate the 0-1000 counter
axis_variance_counter count_full_inst (
	.clk(clk), .rst(rst),  
    .count(counter_full)    // Output counter: up to 966
);


wire [19:0] mux_enable;
control_logic_optimized	Cntrl_Optmzd (
    .clk(clk),
    .reset(rst),
    .counter(counter_full),
    .enable_reg(mux_enable)
);



/////  INPUT REG /////
always @(posedge clk)
begin
	if (!rst) 
		hif8_in_buffer	<=	8'b0;
	else
		hif8_in_buffer	<=	hif8_in;
end


wire [7:0] accumulator;
wire accumulator_input_MUX_enable;
assign accumulator_input_MUX_enable =	mux_enable[0] | 
										mux_enable[1] | 
										mux_enable[2] | 
										mux_enable[3] ;
assign accumulator =	accumulator_input_MUX_enable ? {8'b0} : sum_buffer;
wire [7:0] sum;
wire [7:0] sum_buffer;

	
adder_HiF8 adder_Hif8(
    .hif8_a_in(hif8_in_buffer),
    .hif8_b_in(accumulator),
    .hif8_res_out(sum)
);

/////////////////////////////////   SUM REG   /////////////////////////////////
always @(posedge clk)
begin
	if (!rst) 
		sum_buffer	<=	{8'b0};
	else
		sum_buffer	<=	sum;
end



// When mux_enable[1...4]==1, we save sum_buffer in sum_batch_result  
wire [7:0] sum_batch_result;
wire scaled_mean_input_MUX_enable;
assign scaled_mean_input_MUX_enable =	mux_enable[1] | 
										mux_enable[2] | 
										mux_enable[3] | 
										mux_enable[4] ;
assign sum_batch_result =	scaled_mean_input_MUX_enable ? sum_buffer : {8'b0};

// Now we have to compute sum_batch_result/192 to compute the mean of the batch.
// 
// Real value of 1/192 = 0.005208333333 = R
//
// We have two ways:
//
// ____FIRST WAY_____
// We can instantiate the multiplier(s) of HiFloat8:
// 		 = x * (1/192) 			-> One Multiplier		x * HiFloat8(1/192) = x * 0.00585937	  										RelativeError(R,Hif8(1/192)) = -0.1249
//		 = x * (1/[3 * 2^6])	-> Two Multiplier		x * Hifloat8(1/3) * Hifloat8(1/64) = x * 0.343750 * 0.015625 					RelativeError(R, Hif8(1/3)*Hif8(1/64)) = -0.03125	<---- Best 1
// 		 = x * (1/[6 * 2^5])	-> Two Multiplier		x * HiFloat8(1/6) * HiFloat8(1/32) = x * 0.171875 * 0.031250					RelativeError(R, Hif8(1/6)*Hif8(1/32)) = -0.03125	<---- Best 2 
// x/192 = x * (1/[12 * 2^4])	-> Two Multiplier		x * HiFloat8(1/12) * HiFloat8(1/16) = x * 0.078125 * 0.06250					RelativeError(R, HiF8(1/12)*HiF8(1/16)) = 0.06250
//		 = x * (1/[24 * 2^3])	-> Two Multiplier		x * HiFloat8(1/24) * HiFloat8(1/8)	= x * 0.039062 * 0.125						RelativeError(R, Hif8(1/24)*Hif8(1/8)) = 0.062512
//		 = x * (1/[48 * 2^2])	-> Two Multiplier		x * HiFloat8(1/48) * HiFloat8(1/4)	= x * 0.019531 * 0.25						RelativeError(R, HiF8(1/48)*Hif8(1/4)) = 0.0625
//		 = x * (1/[96 * 2]) 	-> Two Multiplier		x * HiFloat8(1/96) * HiFloat8(1/2) = x * 0.009765 * 0.5							RelativeError(R, HiF8(1/96)*Hif8(1/2)) = 0.0625
//
//
// ____SECOND_WAY____
// We can use the relation:
// 1/192 = 1/3 * 1/2^6 = 1/3 * 2^(-6)
//						  |
//						  |
//						  L-->0.01010101... * 2^(-6) = (2^(-2) + 2^(-4) + 2^(-6) + ...) * 2^(-6)
// 													 |
//													 = 2^(-8) * (1 + 2^(-2) + 2^(-4) + 2^(-6) + ...) -> the more the exponents we add, the better the approximation
//
// 2^(-8) * (1 + 2^(-2)) = 0.00488281										RelativeError(R = 1/192, 0.00488281) = 0.0625
// 2^(-8) * (1 + 2^(-2) + 2^(-4)) = 0.00512695								RelativeError(R = 1/192, 0.00512695) = 0.015625
// 2^(-8) * (1 + 2^(-2) + 2^(-4) + 2^(-6)) = 0.00518798						RelativeError(R = 1/192, 0.00518798) = 0.00390625
// 2^(-8) * (1 + 2^(-2) + 2^(-4) + 2^(-6) + 2^(-8)) = 0.00520324			RelativeError(R = 1/192, 0.00520324) = 0.0009765625
// 2^(-8) * ( lim_n->+inf (Sum(2^(-2n)) = 1.33333 )							RelativeError -> 0
//
// So, when we have :
//				X_hif8 = (+-) 2^EXP * 1.M 
// we can do:
// (+-) 2^(EXP-8) * (1.3333333... * 1.M)
//							    
//
//
//				PRO VS CONS
// :: First way :: 
// PRO:
// 		- The multiplier of two HiF8 already exist, we have not to write the logic for these multiplications. 
// 		- The result is in HiF8, so no conversions required
// CONS: 
// 		- considering only the scomposition of the number 192 like above, we cannot lower the Relative Error. Min Relative Error = 3.125% with respect of the real value of 1/192
// 
// :: Second Way ::
// PRO:
// 		- Maybe there is less circuit to build to compute the product this way
// CONS :
//		- we have to compute 2^(-8)*1.33333... The nearest number to 1.33333 in HiFloat8 is 1.3750. The relative error of
//				1/192 with respect to 2^(-8) * 1.3750 is 0.03125 that is equal to Best1 and Best2 of the First Way. So there are not 
//				advantages considering the 'accuracy', but maybe, as said in PRO, we can use less circuit
//
//
// We start we the Second Way, then we see...


// Second way: 
wire [9:0] sum_batch_result_in_fp;  	// [1 bit sign, 6 bits exp 2'scomp, 3 bit mant]
HiFloat8_to_FP_converter hif8_to_fp(
	.hif8_in(sum_batch_result), 
	.zero_flag_out(), 
	.fp_out(sum_batch_result_in_fp)
);

reg [2:0] mant_fp = {sum_batch_result_in_fp[2:0]};
wire [5:0] exp_fp_2scomp = sum_batch_result_in_fp[8:3];
reg [2:0] mant_fp_res;


M (ingresso),1.M,1.M × 4/3 (esatto),M_out (3 bit arrotondato),exp_inc (carry)
000,1.000,1.33333,011 (1.375),0
001,1.125,1.50000,100 (1.500),0
010,1.250,1.66667,101 (1.625),0
011,1.375,1.83333,111 (1.875),0
100,1.500,2.00000,000 (1.000),1
101,1.625,2.16667,001 (1.125),1
110,1.750,2.33333,001 (1.125),1
111,1.875,2.50000,010 (1.250),1
always @(mant_fp) begin
	
	casex(mant_fp) 
		3'b000: mant_fp_res = 3'b011;
		3'b001: mant_fp_res = 3'b
		3'b000: mant_fp_res = 3'b
		3'b000: mant_fp_res = 3'b
		3'b000: mant_fp_res = 3'b
		3'b000: mant_fp_res = 3'b
		3'b000: mant_fp_res = 3'b
		3'b000: mant_fp_res = 3'b 
	default:
		mant_fp_res = 3'b000;
end








endmodule

