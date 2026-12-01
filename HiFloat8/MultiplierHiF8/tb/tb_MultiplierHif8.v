`timescale 1ns/1ps

module tb_multiplier_Hif8();

    // Ingressi del modulo sotto test (UUT)
    reg [7:0] hif8_a;
    reg [7:0] hif8_b;
    wire [7:0] hif8_res;


    // Istanziazione dell'Addizionatore HiFloat8
    multiplier_Hif8 uut (
        .hif8_a(hif8_a),
        .hif8_b(hif8_b),
        .hif8_res(hif8_res)
    );

    integer file_handle;
    integer i, j;

    initial begin
        // Apertura del file in modalità scrittura
        file_handle = $fopen("results/multiplier_results.txt", "w");
        if (file_handle == 0) begin
            $display("Error: can't open the file in write mode!");
            $finish;
        end

        $display("Simulating all 256*256 combinations...");

        // Cicli  (256)
        for (i = 0; i < 256; i = i + 1) 
            for (j=0; j < 256; j = j + 1) begin 
            
                hif8_a = i[7:0];
                hif8_b = j[7:0];
                
                // Breve ritardo 
                #10;

                // da finire
                $fdisplay(file_handle, "| HIF8_A=%b | HIF8_B=%b | FP_FROM_HIF8_A=%b | FP_FROM_HIF8_B=%b | FULL_MANT_A=%b | FULL_MANT_B=%b | FULL_MANTS_MULTIPLIED=%b | MANT_RES=%b | EXP_SUM=%b | EXP_RES_TMP=%b | EXP_RES_TMP_NOTinRANGE=%b | EXP_RES=%b | FP_RES=%b | HIF8_FROM_FP_RES=%b | FP_FROM_HIF8RES=%b",
                                        hif8_a,
                                        hif8_b,
                                        uut.fp_a,
                                        uut.fp_b,
                                        uut.full_mant_a,
                                        uut.full_mant_b,
                                        uut.full_mants_multiplied,
                                        uut.mant_res,
                                        uut.exp_sum,
                                        uut.exp_res_tmp,
                                        uut.exp_res_tmp_not_in_range,
                                        uut.exp_res,
                                        uut.fp_res,
                                        hif8_res,
                                        uut.fp_from_hif8_res);
            end
        
        
        $fclose(file_handle);
        
       
    end

endmodule