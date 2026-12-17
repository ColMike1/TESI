module control_logic_optimized(
    input wire clk,
    input wire reset,
    input wire [9:0] counter,
    output wire [19:0] enable_reg
);

    localparam [9:0] BS = 10'd192;
	
    wire [5:0] base_tick; 
	assign	base_tick[0]	=	(counter == 0 * BS);
	assign	base_tick[1]	=	(counter == 1 * BS);
	assign	base_tick[2]	=	(counter == 2 * BS);
	assign	base_tick[3]	=	(counter == 3 * BS);
	assign	base_tick[4]	=	(counter == 4 * BS);
	assign	base_tick[5]	=	(counter == 5 * BS);
    
	reg [5:0] d1, d2, d3, d4, d5, d6;

    always @(posedge clk) 
	begin
		if (!reset==1'b1)
			d1		<=	6'd0;
		else
		begin
			d1[0]	<= base_tick[0];        // Delay 1
			d1[1]	<= base_tick[1];        // Delay 1
			d1[2]	<= base_tick[2];        // Delay 1
			d1[3]	<= base_tick[3];        // Delay 1
			d1[4]	<= base_tick[4];        // Delay 1
			d1[5]	<= base_tick[5];        // Delay 1
		end
    end

    // 2. Create Delay Lines (Shift Registers)
    // We need up to 6 cycles of delay based on your "Offset +6" logic.

    always @(posedge clk) begin
        if (!reset) begin
            {d2, d3, d4, d5, d6} <= 0;
        end else begin
            d2 <= d1;        // Delay 2
            d3 <= d2;        // Delay 3
            d4 <= d3;        // Delay 4
            d5 <= d4;        // Delay 5
            d6 <= d5;        // Delay 6
        end
    end

// Offset +1
assign enable_reg[0]  = d1[0];
assign enable_reg[1]  = d1[1];
assign enable_reg[2]  = d1[2];
assign enable_reg[3]  = d1[3];
assign enable_reg[4]  = d1[4];

// Offset +4
assign enable_reg[5]  = d4[0];
assign enable_reg[6]  = d4[1];
assign enable_reg[7]  = d4[2];
assign enable_reg[8]  = d4[3];
assign enable_reg[9]  = d4[4];
assign enable_reg[10] = d4[5];

// Offset +2
assign enable_reg[11] = d2[2];
assign enable_reg[12] = d2[4];

// Offset +3
assign enable_reg[13] = d3[4];
assign enable_reg[14] = d3[2];

// Offset +5
assign enable_reg[15] = d5[2];
assign enable_reg[16] = d5[3];
assign enable_reg[17] = d5[4];
assign enable_reg[18] = d5[5];

// Offset +6
assign enable_reg[19] = d6[4];

endmodule

