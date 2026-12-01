module multiplier_Hif8(
    input wire [7:0] hif8_a,    // [1 bit (sign), 6 bit (exponent in 2scomplement), 3 bit (mantissa)]
    input wire [7:0] hif8_b,    // [1 bit (sign), 6 bit (exponent in 2scomplement), 3 bit (mantissa)]
    output wire [7:0] hif8_res  // [1 bit sign, 2-4 bit (dot), 0-4 bit (exponent), 1-3 bit (mantissa)]
);


              
wire [9:0] fp_a, fp_b;       
wire [9:0] fp_res;

HiFloat8_to_FP_converter hif8_a_to_fp_converter(
    .hif8_in(hif8_a),                  // In: HiFloat8 (8 bit)                               
    .fp_out(fp_a),                     // Out: FP [S (1 bit), Exp_2scomp (6 bit), M (3 bit)] 
    .zero_flag_out()                   // Flag zero                                          
);

HiFloat8_to_FP_converter hif8_b_to_fp_converter(
    .hif8_in(hif8_b),                  // In: HiFloat8 (8 bit)                               
    .fp_out(fp_b),                     // Out: FP [S (1 bit), Exp_2scomp (6 bit), M (3 bit)] 
    .zero_flag_out()                   // Flag zero                                          
);
/*==============================*/

wire sign_a = fp_a[9];
wire sign_b = fp_b[9];

wire [5:0] exp_a = fp_a[8:3];
wire [5:0] exp_b = fp_b[8:3];

wire [2:0] mant_a = fp_a[2:0];
wire [2:0] mant_b = fp_b[2:0];


// Extension of the mantissa: 1.xxx. (1bit Integer Part (IP), 3 bits Fractional Part (FP))
wire [3:0] full_mant_a = {1'b1, mant_a};
wire [3:0] full_mant_b = {1'b1, mant_b};

// multiplying fp_a * fp_b. Number of bits needed for storing the result is 2*IP + 2*FP =2*1 + 2*3 = 8bits
wire [7:0] full_mants_multiplied = full_mant_a * full_mant_b;

// check if there was an overflow over the integer part
wire mant_overflow = full_mants_multiplied[7];

// take the bits [5:3] of the results if there was not an overflow, else take the bits [6:4]
wire [2:0] mant_res = mant_overflow ? full_mants_multiplied[6:4] : full_mants_multiplied[5:3];


// exp_a, exp_b are in the range [-23, +15]. If:
// exp_a==exp_b = -23 -> exp_a(b)*2 = -46. Number of bits needed for rapresent -46 is 7bits in 2'scomplement.
// exp_a==exp_b = 15  -> exp_a(b)*2 = 30 . Number of bits needed for rapresent 30 is 5bits.
// We take the max(7bits, 5bits) = 7bits. 
wire [6:0] exp_sum = $signed(exp_a) + $signed(exp_b);
wire [6:0] exp_res_tmp = exp_sum + mant_overflow;


// exp_res_tmp[6]          exp_res_tmp[5]
//      0                       0           : (exp_res_tmp <= 31) ==> Take exp_res_tmp[5:0]
//      1                       1           : (exp_res_tmp >= -32) ==> Take exp_res_tmp[5:0]
//
//      0                       1           : This case can never happen because max positive exp_res_tmp=31 (exp_a + exp_b = 15 + 15 + mant_overflow(0 or 1) = 31 = 0011111)
//      1                       0           : (exp_res_tmp < -32) ==> UNDERFLOW of the exponent
wire exp_res_tmp_not_in_range = ~(exp_res_tmp[6] == exp_res_tmp[5]);
wire [5:0] exp_res = exp_res_tmp[5:0];
wire sign_res = ~(sign_a == sign_b);

assign fp_res = exp_res_tmp_not_in_range ? {sign_res, 6'b100000, 3'b000} : {sign_res, exp_res, mant_res};


/*==============================*/

FP_to_HiFloat8_converter fp_to_hif8_converter(
    .fp_in(fp_res),
    .hif_out(hif8_res),
    .zero_flag_out()
);


wire [9:0] fp_from_hif8_res;

HiFloat8_to_FP_converter hif8_to_fp_converter_last(
    .hif8_in(hif8_res),                  // In: HiFloat8 (8 bit)                               
    .fp_out(fp_from_hif8_res),           // Out: FP [S (1 bit), Exp_2scomp (6 bit), M (3 bit)] 
    .zero_flag_out()       // Flag zero                                          
);


endmodule