`timescale 1ns / 1ps
//////////////////////////////////////////////////////////////////////////////////
// Company: 
// Engineer: 
// 
// Create Date: 17.10.2026 17:49:58
// Design Name: 
// Module Name: FP_to_HiFloat8_converter
// Project Name: 
// Target Devices: 
// Tool Versions: 
// Description: 
// 
// Dependencies: 
// 
// Revision:
// Revision 0.01 - File Created
// Additional Comments:
// 
//////////////////////////////////////////////////////////////////////////////////
/*
Target: determine [Sign, Dot, Exp_mod&sign, Mantissa] from FP10

Input: [sign, exp_2scomp, mantissa]
        1 bit    6 bit      3 bit

Output: [sign,      Dot,       sign_exp,       mod_exp,      Mantissa]
        1 bit     [2,4]bit      [0,1]bit       [0,4]bit         [1,3]bit
    
*/

module FP_to_HiFloat8_converter(
    input  wire [9:0] fp_in,             // In: FP (10 bit)
    output reg  [7:0] hif_out,           // Out: HiFloat8 (8 bit)  
    output wire zero_flag_out );
    
    wire [5:0]  exp_in;                  // exp_in is in 2's complement format in the range [-32, 31].
    wire [5:0]  exp_mod_in;              // exp_mod_in is the absolute value of exponent exp_in    
    wire [2:0]  mant_in;      			 // FP10 mantissa on 3 bits. 
    wire        sign_out;				 // sign of the output HiFloat8 number
    
    wire [4:0]  exp_mod_out;   // exp_mod_out has been clipped to [0,23] hence does not need the 6th bit
    wire        exp_sign_out;
    reg  [3:0]  dot_out;
    reg  [2:0]  mant_out;


    localparam add_001 = 3'b00_1; 
    localparam add_010 = 3'b0_10;  
    localparam add_100 = 3'b100; 
   
    reg [5:0] exp_mod_adjusted;
    reg [3:0] dot_adjusted;
    wire [3:0] mant_round_sum;

    // Estrazione campi dall'Input
    assign sign_out = fp_in[9];          // sign
    assign exp_in   = fp_in[8:3];        // exponent
    assign mant_in  = fp_in[2:0];        // mantissa

// ---------------------------------------------------------
// Block 1: determine:
//    - temptative dot value (4 bits)
//    - sign exponent (1 bit)
//    - temptative exponent modulus (5 bits)
// ---------------------------------------------------------
assign exp_sign_out = exp_in[5];                                       
assign exp_mod_in   = (exp_sign_out) ? (~exp_in + 1'b1) : exp_in; 		// [0, 32] 
assign exp_mod_out  = (exp_mod_in > 6'd23) ? 5'd23 : exp_mod_in[4:0];    	// [0, 23]
    
/* CHECK IF exp_mod_in can be used  */
// Determine dot field (temptative since round away can change its value)
always @(exp_sign_out,exp_mod_out) 
begin
    casex ({exp_sign_out,exp_mod_out})   // this is the exponent in sign_modulus representation
		6'b11xxxx: dot_out <= 4'b0000;	 // if the exponent is in [-16,-23] dot is 4'b0000. DML numbers. The mantissa is not present but there is an exponent bias.  [s,d3,d2,d1,d0,b2,b1,b0]  Exp ={b2,b1,b0}-23
		6'b01xxxx: dot_out <= {2'b11, 2'b00};	 // if the exponent is in [+16,+31] dot is 2'b11   (note that exp_mod_out has yet been clipped at +23). Exp is 4 bits.  Mantissa is 1 bit. [s,d1,d0,e3,e2,e1,e0,m0]            
        6'bx01xxx: dot_out <= {2'b11, 2'b00}; // exponent is {[-15,-8],[+8,+15]} dot is 2'b11. Exp is 4 bits. Mantissa is 1 bits   [s,d1,d0,e3,e2,e1,e0,m0]             
        6'bx001xx: dot_out <= {2'b10, 2'b00}; // exponent is {[-7,-4],[+4,+7]} dot is 2'b10.  Exp is 3 bits. Mantissa is 2 bits.   [s,d1,d0,e2,e1,e0,m1,m0]                    
        6'bx0001x: dot_out <= {2'b01, 2'b00}; // exponent is {-3,-2,+2,+3} dot is 2'b01. Exp is 2 bits. Mantissa is 3 bits.   [s,d1,d0,e1,e0,m2,m1,m0]                
        6'bx00001: dot_out <= {3'b001, 1'b0}; // exponent is {-1,+1} dot is 3'b001. Exp is one bit (sign only). Mantissa is 3 bits  [s,d2,d1,d0,e0,m2,m1,m0]
        6'bx00000: dot_out <= 4'b0001;  // exponent is 0 dot is 4'b0001. No boits for Exp. Mantissa is 3 bits [s,d3,d2,d1,d0,m2,m1,m0]
        default:   dot_out <= 4'bxxxx;  // all cases have been checked  
	endcase
end
  
// ---------------------------------------------------------
// Block 2: mant_round_sum calculation
// ---------------------------------------------------------
reg [2:0] round_const;
always @(dot_out) begin
    casex (dot_out)   
        4'b0000: round_const <=  add_100;   // Round Away for DML numbers 
        4'b10xx: round_const <=  add_001;	// Round Away the 3 bit mantissa to 2 bits 
        4'b11xx: round_const <=  add_010;   // Round Away the 3 bit mantissa to 1 bit
        default: round_const <= 3'bxxx; // for dot 01, 001, and 0001 mantissa is 3 bits and does not need Round Away.
    endcase
end
assign mant_round_sum ={1'b0, mant_in} + {1'b0, round_const};

// ---------------------------------------------------------
// Block 3: EXP_MOD_ADJUSTED calculation
// Due to Round Away the mantissa can overflow and changes the modulus of the exponent
// ---------------------------------------------------------
wire exp_mod_incr;   // flag to increase exp_mod_out value
wire exp_mod_decr;   // flag to decrease exp_mod_out value
wire exp_mod_sat;    // flag to clip exp_mod_out value to 15

assign exp_mod_incr = (dot_out[3]==1'b1)&(mant_round_sum[3]==1'b1) & (exp_sign_out == 1'b0); 
//assign exp_mod_incr = 1'b1; 
assign exp_mod_decr = ((dot_out[3]==1'b1)&(mant_round_sum[3]==1'b1) & (exp_sign_out == 1'b1)) | ((dot_out==4'b0000)&(mant_round_sum[3]==1'b1) & (exp_mod_out <= 6'd22)); 
// Not DML and exp is either >15 or =15 and mant rounding caused overflow to bit 3.
assign exp_mod_sat  = (dot_out[3]==1'b1) & ( (exp_mod_out>6'd15) | ((exp_mod_out==6'd15)& (mant_round_sum[3]==1'b1)  & (exp_sign_out == 1'b0)    ) );


always@(exp_mod_out,exp_mod_incr,exp_mod_decr,exp_mod_sat)
begin
	if (exp_mod_sat==1'b1)  exp_mod_adjusted<=6'd15;
	else if (exp_mod_decr==1'b1)  exp_mod_adjusted<=exp_mod_out-1'b1;
	else if (exp_mod_incr==1'b1)  exp_mod_adjusted<=exp_mod_out+1'b1;
	else exp_mod_adjusted<=exp_mod_out;
end 

// ---------------------------------------------------------
// Block 4: DOT_ADJUSTED calculation
// Once the exponent has been changed this can trigger a change of the DOT value
// ---------------------------------------------------------
always @(dot_out or exp_mod_adjusted) begin
    casex ({dot_out, exp_mod_adjusted})
        {4'b0000, 6'd15} : dot_adjusted <= 4'b1100;
        {4'b10xx, 6'd8}  : dot_adjusted <= 4'b1100;
        {4'b10xx, 6'd3}  : dot_adjusted <= 4'b0100;
        {4'b11xx, 6'd7}  : dot_adjusted <= 4'b1000;
        default : dot_adjusted <= dot_out;
    endcase
end

assign zero_flag_out = ((dot_adjusted == 4'b0000) & (mant_out == 3'b000));

// ---------------------------------------------------------
// Block 5: MANT_OUT calculation
// ---------------------------------------------------------
always @(mant_in,exp_mod_adjusted,exp_mod_sat,mant_round_sum[2:1]) begin
    casex (dot_out)
        4'b0000: mant_out <= 6'd23 - exp_mod_adjusted;
        4'b0001,
        4'b001x,
        4'b01xx: mant_out <= mant_in;   // Input mantissa is unchanged since it is 3 bits.
        4'b10xx: mant_out <= {mant_round_sum[2:1], 1'b0};
        4'b11xx: mant_out <= exp_mod_sat ? 3'b111 : {mant_round_sum[2], 2'b00};
        default: mant_out <= 3'bxxx;
    endcase
end

// ---------------------------------------------------------
// Block 6: Assemble  bit pattern for the final output: hif_out
// ---------------------------------------------------------
always @(dot_adjusted, sign_out, exp_sign_out, exp_mod_adjusted, mant_out) begin
   casex(dot_adjusted)
        4'b11xx: hif_out = {sign_out,2'b11, exp_sign_out, exp_mod_adjusted[2:0], mant_out[2]};  
        4'b10xx: hif_out = {sign_out,2'b10, exp_sign_out, exp_mod_adjusted[1:0], mant_out[2:1]};
        4'b01xx: hif_out = {sign_out,2'b01, exp_sign_out, exp_mod_adjusted[0], mant_out};
        4'b001x: hif_out = {sign_out,3'b001, exp_sign_out, mant_out};
		4'b0001: hif_out = {sign_out,4'b0001, mant_out};
        4'b0000: hif_out = {sign_out,4'b0000, mant_out};
        default: hif_out = 8'bxxxx_xxxx;
    endcase
end
	
endmodule