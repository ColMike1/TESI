module axis_variance_counter 
(
    input  wire                    clk,
    input  wire                    rst,
    output reg  [9:0]              count   
);


localparam integer	hidden_size = 768; // 768 = 4 * 192
localparam integer	Batch_Size = 192;
localparam integer	count_limit = hidden_size + Batch_Size + 6;  // Still don't know why is 4*192 + 192 + 6 = 966 

    always @(posedge clk) begin
        if (!rst)
            count <= 10'd0;
        else
		begin
            if (count == count_limit)
                count <= 10'd0;
            else
                count <= count + 1'b1;
        end
    end

endmodule
