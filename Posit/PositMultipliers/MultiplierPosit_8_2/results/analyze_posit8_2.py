import os
import re
import numpy as np
import matplotlib.pyplot as plt

INPUT_FILE = "multiplier_results.txt"
OUTPUT_DIR = "."
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "posit8_2_fp32_relativeError.txt")
PLOT_FILE = os.path.join(OUTPUT_DIR, "Image_posit8_2_fp32_RelativeError.png")

ES = 2
SCALE_PER_K = 1 << ES  # 2^es = 4 per Posit<8,2>

MINPOS_F32 = np.float32(2.0 ** (-6 * SCALE_PER_K))  # 2^-24 = 5.960464e-08
MAXPOS_F32 = np.float32(2.0 ** (6 * SCALE_PER_K))   # 2^24  = 16777216.0

LINE_PATTERN = re.compile(
    r"^\s*([01]{8})\s*\+\s*([01]{8})\s*=\s*([01]{8})\s*$"
)


def decode_posit8_es2(bits_str: str) -> tuple[np.float32, str]:
    """
    Decodifica una stringa binaria a 8 bit in formato Posit<8,2> (es = 2) verso np.float32.
    Restituisce (valore_f32, tag_speciale) dove tag_speciale e' 'normal', 'zero' o 'nar'.
    """
    val = int(bits_str, 2)

    if val == 0x00:
        return np.float32(0.0), "zero"
    if val == 0x80:
        return np.float32(np.nan), "nar"

    sign = (val >> 7) & 1
    # In Posit, i numeri negativi (sign = 1) usano il complemento a 2 sull'intera parola a 8 bit
    u = ((~val + 1) & 0xFF) if sign == 1 else val

    # 7 bit rimanenti dopo il bit di segno: bit 6 (MSB) .. bit 0 (LSB)
    rem = u & 0x7F
    rc = (rem >> 6) & 1  # Primo bit del regime

    # Conta i bit consecutivi uguali a rc partendo dal bit 6
    reg_len = 0
    for shift in range(6, -1, -1):
        if ((rem >> shift) & 1) == rc:
            reg_len += 1
        else:
            break

    k = (reg_len - 1) if rc == 1 else -reg_len

    # Se reg_len < 7, il bit alla posizione (6 - reg_len) e' il terminatore opposto del regime;
    # l'esponente inizia dal bit immediatamente successivo. Se reg_len == 7, non restano bit.
    if reg_len < 7:
        pos = 6 - (reg_len + 1)
    else:
        pos = -1

    # Estrai fino a ES (= 2) bit di esponente (MSB-first)
    exp = 0
    for _ in range(ES):
        exp <<= 1
        if pos >= 0:
            exp |= (rem >> pos) & 1
            pos -= 1

    # Estrai i bit di frazione rimanenti
    frac = 0.0
    weight = 0.5
    while pos >= 0:
        if (rem >> pos) & 1:
            frac += weight
        weight *= 0.5
        pos -= 1

    total_exp = (SCALE_PER_K * k) + exp
    mag = (np.float32(2.0) ** total_exp) * np.float32(1.0 + frac)
    signed_val = -mag if sign == 1 else mag
    return np.float32(signed_val), "normal"


def saturate_expected_fp32(val: np.float32) -> tuple[np.float32, str]:
    """
    Satura il prodotto atteso in fp32 al dominio di Posit<8,2>:
    [-2^20, -2^-24] U {0.0} U [2^-24, 2^20].
    """
    if np.isnan(val):
        return np.float32(np.nan), "NaN/NaR"
    if np.isinf(val):
        return np.float32(np.nan), "Inf/NaR"
    if val == np.float32(0.0):
        return np.float32(0.0), "Zero"

    sign = np.float32(-1.0) if val < np.float32(0.0) else np.float32(1.0)
    mag = np.abs(val)

    if mag < MINPOS_F32:
        return np.float32(sign * MINPOS_F32), "Underflow_Saturated"
    if mag > MAXPOS_F32:
        return np.float32(sign * MAXPOS_F32), "Overflow_Saturated"
    return np.float32(val), "In_Range"


def compute_rel_err(expected_sat: np.float32, hw_val: np.float32) -> float | None:
    """Calcola l'errore relativo |expected_sat - hw_val| / |expected_sat|, o None se NaN."""
    if np.isnan(expected_sat) or np.isnan(hw_val):
        return None

    denom = float(np.abs(expected_sat))
    num = float(np.abs(expected_sat - hw_val))

    if denom == 0.0:
        return 0.0 if num == 0.0 else 1.0
    return num / denom


def main() -> None:
    if not os.path.isfile(INPUT_FILE):
        raise FileNotFoundError(f"File not found: {INPUT_FILE}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    lut = {f"{i:08b}": decode_posit8_es2(f"{i:08b}") for i in range(256)}

    plot_indices = []
    plot_rel_errors = []
    row_details = []
    nar_rows_count = 0

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        for line_num, raw_line in enumerate(f, 1):
            line = raw_line.strip()
            if not line:
                continue

            match = LINE_PATTERN.match(line)
            if not match:
                continue

            x_str, y_str, r_str = match.groups()
            val_x, _ = lut[x_str]
            val_y, _ = lut[y_str]
            val_r, _ = lut[r_str]

            raw_expected = np.float32(val_x * val_y)
            exp_sat, range_status = saturate_expected_fp32(raw_expected)
            err_rel = compute_rel_err(exp_sat, val_r)

            if err_rel is None:
                nar_rows_count += 1
                err_str_for_plot = None
            else:
                plot_indices.append(line_num)
                plot_rel_errors.append(err_rel)
                err_str_for_plot = err_rel

            row_details.append(
                (
                    line_num,
                    x_str,
                    val_x,
                    y_str,
                    val_y,
                    raw_expected,
                    exp_sat,
                    range_status,
                    r_str,
                    val_r,
                    err_str_for_plot,
                )
            )

    if plot_rel_errors:
        max_err = max(plot_rel_errors)
        max_line_num = plot_indices[plot_rel_errors.index(max_err)]
        mean_err = float(np.mean(plot_rel_errors))
        print(
            f"Max rel err: {max_err:.6e} (line {max_line_num}) | "
            f"Mean rel err: {mean_err:.6e} | "
            f"Valid numeric rows: {len(plot_rel_errors)} | NaR rows: {nar_rows_count}"
        )
    else:
        max_err = None
        max_line_num = None
        mean_err = None
        print(f"No valid numeric rows found in {INPUT_FILE}.")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as out_file:
        out_file.write("=" * 64 + "\n")
        out_file.write("   POSIT<8,2> MULTIPLIER COMPARISON ANALYSIS (SATURATED FP32)\n")
        out_file.write("=" * 64 + "\n\n")

        out_file.write("[ DATA TYPES & SATURATION RULES ]\n")
        out_file.write("  - Posit<8,2> operands & result (8 bits, es = 2):\n")
        out_file.write("      * 00000000 = 0.0, 10000000 = NaR\n")
        out_file.write(f"      * Dynamic range: [2^-24, 2^20] = [{float(MINPOS_F32):.6e}, {float(MAXPOS_F32):.6e}]\n")
        out_file.write("  - Reference product in np.float32:\n")
        out_file.write("      * Clamped to +-2^-24 on underflow, +-2^20 on overflow\n")
        out_file.write("-" * 64 + "\n\n")

        if max_err is not None and mean_err is not None:
            out_file.write(f"MAXIMUM RELATIVE ERROR: {max_err:.6e} (Line {max_line_num})\n")
            out_file.write(f"MEAN RELATIVE ERROR:    {mean_err:.6e}\n")
            out_file.write(f"VALID NUMERIC ROWS:     {len(plot_rel_errors)}\n")
            out_file.write(f"NaR / NON-NUMERIC ROWS: {nar_rows_count}\n")
            out_file.write("-" * 64 + "\n\n")

        for (
            line_num,
            x_str,
            val_x,
            y_str,
            val_y,
            raw_expected,
            exp_sat,
            range_status,
            r_str,
            val_r,
            err_val,
        ) in row_details:
            out_file.write(f"--- Line {line_num} of {os.path.basename(INPUT_FILE)} ---\n")
            out_file.write(f"X (Posit 8,2):      {x_str} ({val_x})\n")
            out_file.write(f"Y (Posit 8,2):      {y_str} ({val_y})\n")
            out_file.write(f"Expected (FP32):    {exp_sat}\n")
            out_file.write(f"Output (Posit 8,2): {r_str} ({val_r})\n")
            if err_val is not None:
                out_file.write(f"relative_error:     {err_val:.6e}\n\n")
            else:
                out_file.write("relative_error:     NaN (NaR involved)\n\n")

    if plot_rel_errors:
        plt.figure(figsize=(12, 6))
        plt.plot(plot_indices, plot_rel_errors, linewidth=0.5, color="#1f77b4", alpha=0.8)
        plt.axhline(max_err, color="red", linestyle="--", linewidth=1, label=f"Max: {max_err:.2e}")
        plt.axhline(mean_err, color="orange", linestyle="-.", linewidth=1, label=f"Mean: {mean_err:.2e}")
        plt.legend()

        plt.title(f"Relative Error - Posit<8,2> ({os.path.basename(INPUT_FILE)})", fontsize=14)
        plt.xlabel(f"Line index in {os.path.basename(INPUT_FILE)}", fontsize=12)
        plt.ylabel("Relative error", fontsize=12)
        plt.grid(True, linestyle="--", alpha=0.6)
        plt.tight_layout()
        plt.savefig(PLOT_FILE, dpi=300)
        plt.show()


if __name__ == "__main__":
    main()