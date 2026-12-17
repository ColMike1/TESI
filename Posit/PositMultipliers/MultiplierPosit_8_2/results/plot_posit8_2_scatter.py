import os
import re
import numpy as np
import matplotlib.pyplot as plt

# PIP INSTALL MPLCURSORS se l'interprete non riconosce l'import
import mplcursors

ES = 2
SCALE_PER_K = 1 << ES  # 2^es = 4 per Posit<8,2>

MINPOS_F32 = np.float32(2.0 ** (-6 * SCALE_PER_K))  # 2^-24 = 5.960464e-08
MAXPOS_F32 = np.float32(2.0 ** (6 * SCALE_PER_K))   # 2^24  = 16777216.0

LINE_PATTERN = re.compile(
    r"^\s*([01]{8})\s*\+\s*([01]{8})\s*=\s*([01]{8})\s*$"
)
FILE_PATH = "multiplier_results.txt"  # Aggiorna se il tuo file si chiama sum_results.txt


def decode_posit8_es2(bits_str: str) -> tuple[np.float32, str]:
    """
    Decodifica una stringa binaria a 8 bit in formato Posit<8,2> (es = 2) verso np.float32.
    Restituisce (valore_f32, stato) dove stato e' 'normal', 'zero' o 'nar'.
    """
    val = int(bits_str, 2)

    if val == 0x00:
        return np.float32(0.0), "zero"
    if val == 0x80:
        return np.float32(np.nan), "nar"

    sign = (val >> 7) & 1
    u = ((~val + 1) & 0xFF) if sign == 1 else val

    rem = u & 0x7F
    rc = (rem >> 6) & 1

    reg_len = 0
    for shift in range(6, -1, -1):
        if ((rem >> shift) & 1) == rc:
            reg_len += 1
        else:
            break

    k = (reg_len - 1) if rc == 1 else -reg_len
    pos = (6 - (reg_len + 1)) if reg_len < 7 else -1

    exp = 0
    for _ in range(ES):
        exp <<= 1
        if pos >= 0:
            exp |= (rem >> pos) & 1
            pos -= 1

    frac = 0.0
    weight = 0.5
    while pos >= 0:
        if (rem >> pos) & 1:
            frac += weight
        weight *= 0.5
        pos -= 1

    mag = (np.float32(2.0) ** ((SCALE_PER_K * k) + exp)) * np.float32(1.0 + frac)
    signed_val = -mag if sign == 1 else mag
    return np.float32(signed_val), "normal"


def saturate_expected_fp32(val: np.float32) -> np.float32:
    """Satura il valore np.float32 su [-2^24, -2^-24] U {0.0} U [2^-24, 2^24]."""
    if np.isnan(val) or np.isinf(val):
        return np.float32(np.nan)
    if val == np.float32(0.0):
        return np.float32(0.0)

    sign = np.float32(-1.0) if val < np.float32(0.0) else np.float32(1.0)
    mag = np.abs(val)

    if mag < MINPOS_F32:
        return np.float32(sign * MINPOS_F32)
    if mag > MAXPOS_F32:
        return np.float32(sign * MAXPOS_F32)
    return np.float32(val)


def compute_rel_err(expected_sat: np.float32, hw_val: np.float32) -> float | None:
    """Calcola |expected_sat - hw_val| / |expected_sat|, o None se NaN."""
    if np.isnan(expected_sat) or np.isnan(hw_val):
        return None

    denom = float(np.abs(expected_sat))
    num = float(np.abs(expected_sat - hw_val))

    if denom == 0.0:
        return 0.0 if num == 0.0 else 1.0
    return num / denom


def main() -> None:
    if not os.path.isfile(FILE_PATH):
        raise FileNotFoundError(f"File not found: {FILE_PATH}")

    lut = {f"{i:08b}": decode_posit8_es2(f"{i:08b}") for i in range(256)}

    valori_x = []
    valori_y = []
    valori_prodotto_atteso = []
    valori_hw = []
    errori_relativi = []
    bin_x_list = []
    bin_y_list = []
    bin_r_list = []
    skipped_nar = 0

    with open(FILE_PATH, "r", encoding="utf-8") as f:
        for line in f:
            match = LINE_PATTERN.match(line.strip())
            if not match:
                continue

            x_str, y_str, r_str = match.groups()
            val_x, state_x = lut[x_str]
            val_y, state_y = lut[y_str]
            val_r, state_r = lut[r_str]

            if "nar" in (state_x, state_y, state_r):
                skipped_nar += 1
                continue

            raw_expected = np.float32(val_x * val_y)
            exp_sat = saturate_expected_fp32(raw_expected)
            err_rel = compute_rel_err(exp_sat, val_r)

            if err_rel is None:
                skipped_nar += 1
                continue

            valori_x.append(float(val_x))
            valori_y.append(float(val_y))
            valori_prodotto_atteso.append(float(exp_sat))
            valori_hw.append(float(val_r))
            errori_relativi.append(float(err_rel))
            bin_x_list.append(x_str)
            bin_y_list.append(y_str)
            bin_r_list.append(r_str)

    print(f"Punti plottati: {len(errori_relativi)} | Righe NaR escluse: {skipped_nar}")

    fig, ax = plt.subplots(figsize=(10, 8))

    scatter = ax.scatter(
        valori_x,
        valori_y,
        c=errori_relativi,
        cmap="magma_r",
        s=12,
        alpha=0.8,
        edgecolors="#333333",
        linewidths=0.2,
    )

    cbar = plt.colorbar(scatter, ax=ax)
    cbar.set_label("Relative Error (darker = more error)", fontsize=12)

    ax.set_title("Multiplier Relative Error Map (Posit<8,2> HW vs FP32)", fontsize=14)
    ax.set_xlabel("Operand X (Posit 8,2)", fontsize=12)
    ax.set_ylabel("Operand Y (Posit 8,2)", fontsize=12)

   
    ax.set_xscale("symlog", base=2)
    ax.set_yscale("symlog", base=2)
    ax.grid(True, linestyle="--", alpha=0.4)

    cursor = mplcursors.cursor(scatter, hover=True)

    @cursor.connect("add")
    def on_add(sel):
        index = sel.index
        x_bin = bin_x_list[index]
        y_bin = bin_y_list[index]
        r_bin = bin_r_list[index]
        exp_val = valori_prodotto_atteso[index]
        hw_val = valori_hw[index]
        err = errori_relativi[index]

        sel.annotation.set_text(
            f"X (bin):        {x_bin} ({valori_x[index]:g})\n"
            f"Y (bin):        {y_bin} ({valori_y[index]:g})\n"
            f"R_HW (bin):     {r_bin} ({hw_val:g})\n"
            f"Expected (Sat): {exp_val:.6e}\n"
            f"Rel. Error:     {err:.4e}"
        )
        sel.annotation.get_bbox_patch().set(facecolor="white", alpha=0.92, edgecolor="black")

    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()