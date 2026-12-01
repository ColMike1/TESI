import os
import re
import numpy as np
import matplotlib.pyplot as plt

INPUT_FILE = os.path.join("..", "multiplier_results.txt")
OUTPUT_DIR = "."
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "hif8fp32_relativeError.txt")

PATTERN = re.compile(r"\bFP_FROM_HIF8_A=([01]{10})\b.*\bFP_FROM_HIF8_B=([01]{10})\b.*\bFP_FROM_HIF8RES=([01]{10})\b")


def parse_twos_complement_6bit(bits_str):
    """Convert a 6-bit two's complement string into its signed integer value."""
    val = int(bits_str, 2)
    if bits_str[0] == '1':
        val -= (1 << 6)
    return val


def decode_fp(fp_str):
    """
    Decode FP1/FP2/RES:
- 1 sign bit (index 0)
- 6 exponent bits in two's complement
- 3 mantissa bits
    Converted to np.float32 for 32-bit precision.
    """
    sign_bit = fp_str[0]
    exp_bits = fp_str[1:7]
    mant_bits = fp_str[7:10]

    sign = -1 if sign_bit == '1' else 1
    exp = parse_twos_complement_6bit(exp_bits)

    m0 = int(mant_bits[0])
    m1 = int(mant_bits[1])
    m2 = int(mant_bits[2])

    mantissa_val = np.float32(1.0 + (m0 * 0.5) + (m1 * 0.25) + (m2 * 0.125))

    return np.float32(sign * (np.float32(2.0) ** exp) * mantissa_val)


def main():
    if not os.path.isfile(INPUT_FILE):
        raise FileNotFoundError(f"File not found: {INPUT_FILE}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    line_indices = []
    relative_errors = []
    row_details = []

    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            match = PATTERN.search(line)
            if match:
                fp_a_str, fp_b_str, fp_res_str = match.groups()

                val_fp_a = decode_fp(fp_a_str)
                val_fp_b = decode_fp(fp_b_str)
                val_res = decode_fp(fp_res_str)

                mul_expected = np.float32(val_fp_a * val_fp_b)
                sign_mul = np.float32(-1.0) if mul_expected < 0 else np.float32(1.0)

                if abs(mul_expected) < np.float32(2**(-22)):
                    mul_expected = sign_mul * np.float32(2**(-23))

                if abs(mul_expected) > np.float32(2**(15) * 1.5):
                    mul_expected = sign_mul * np.float32(2**(15) * 1.5)

                err_rel = abs(mul_expected - val_res) / abs(mul_expected)

                err_rel_float = float(err_rel)
                line_indices.append(line_num)
                relative_errors.append(err_rel_float)
                row_details.append((line_num, val_fp_a, val_fp_b, mul_expected, val_res, err_rel_float))

    if relative_errors:
        max_err = max(relative_errors)
        max_line_num = line_indices[relative_errors.index(max_err)]
        mean_err = float(np.mean(relative_errors))
        print(
            f"Max rel err: {max_err:.6e} (line {max_line_num}) | "
            f"Mean rel err: {mean_err:.6e} | Valid rows: {len(relative_errors)}"
        )
    else:
        max_err = None
        max_line_num = None
        mean_err = None
        print(f"No valid lines found in {INPUT_FILE}.")

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as out_file:
        out_file.write("=" * 60 + "\n")
        out_file.write("   MULTIPLIER FORMAT COMPARISON ANALYSIS (FP10 vs FLOAT32)\n")
        out_file.write("=" * 60 + "\n\n")

        out_file.write("[ DATA TYPES ]\n")
        out_file.write("  - Multiplier operands & result in FP10 / HiFloat8 (8 bits):\n")
        out_file.write("      * sign: 1 bit\n")
        out_file.write("      * dot: [2,4] bit\n")
        out_file.write("      * Exponent: [0,4] bit\n")
        out_file.write("      * Mantissa: [1,3] bit\n")
        out_file.write("  - Expected result in float32:\n")
        out_file.write("      * Sign: 1 bit\n")
        out_file.write("      * Exponent: 8 bits\n")
        out_file.write("      * Mantissa: 23 bits\n")
        out_file.write("-" * 60 + "\n\n")

        if max_err is not None and mean_err is not None:
            out_file.write(f"MAXIMUM RELATIVE ERROR: {max_err:.6e} (Line {max_line_num})\n")
            out_file.write(f"MEAN RELATIVE ERROR:    {mean_err:.6e}\n")
            out_file.write("-" * 60 + "\n\n")

        for line_num, val_fp_a, val_fp_b, mul_expected, val_res, err_rel_float in row_details:
            out_file.write(f"--- Line {line_num} of {os.path.basename(INPUT_FILE)} ---\n")
            out_file.write(f"Operand A:        {val_fp_a}\n")
            out_file.write(f"Operand B:        {val_fp_b}\n")
            out_file.write(f"Expected (FP32):  {mul_expected}\n")
            out_file.write(f"Output (HiF8):    {val_res}\n")
            out_file.write(f"relative_error:   {err_rel_float:.6e}\n\n")

    if relative_errors:
        plt.figure(figsize=(12, 6))
        plt.plot(line_indices, relative_errors, linewidth=0.5, color='#1f77b4', alpha=0.8)
        plt.axhline(max_err, color='red', linestyle='--', linewidth=1, label=f'Max: {max_err:.2e}')
        plt.axhline(mean_err, color='orange', linestyle='-.', linewidth=1, label=f'Mean: {mean_err:.2e}')
        plt.legend()

        plt.title(f"Relative Error ({os.path.basename(INPUT_FILE)})", fontsize=14)
        plt.xlabel(f"Line index in {os.path.basename(INPUT_FILE)}", fontsize=12)
        plt.ylabel("Relative error", fontsize=12)
        plt.grid(True, linestyle='--', alpha=0.6)
        plt.tight_layout()
        plt.savefig(os.path.join(OUTPUT_DIR, "Image_fp10_fp32_RelativeError.png"), dpi=300)
        plt.show()


if __name__ == "__main__":
    main()