import os
import re
import numpy as np
import matplotlib.pyplot as plt

# PIP INSTALL MPLCURSORS se l'interprete non riconosce l'import
import mplcursors


def parse_twos_complement_6bit(bits_str):
    val = int(bits_str, 2)
    if bits_str[0] == '1':
        val -= (1 << 6)
    return val


def decode_fp(fp_str):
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


pattern = re.compile(
    r"\bFP_FROM_HIF8_A=([01]{10})\b.*\bFP_FROM_HIF8_B=([01]{10})\b.*\bFP_FROM_HIF8RES=([01]{10})\b"
)
file_path = os.path.join("..", "multiplier_results.txt")

valori_fp_a = []
valori_fp_b = []
valori_prodotto_atteso = []
errori_relativi = []
bin_fp_a_list = []
bin_fp_b_list = []
bin_fp_res_list = []

with open(file_path, 'r', encoding='utf-8') as f:
    for line in f:
        match = pattern.search(line)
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

            valori_fp_a.append(float(val_fp_a))
            valori_fp_b.append(float(val_fp_b))
            valori_prodotto_atteso.append(float(mul_expected))
            errori_relativi.append(float(err_rel))
            bin_fp_a_list.append(fp_a_str)
            bin_fp_b_list.append(fp_b_str)
            bin_fp_res_list.append(fp_res_str)

fig, ax = plt.subplots(figsize=(10, 8))

scatter = ax.scatter(
    valori_fp_a,
    valori_fp_b,
    c=errori_relativi,
    cmap='magma_r',
    s=12,
    alpha=0.8,
    edgecolors='#333333',
    linewidths=0.2,
)

cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label('Relative Error (darker = more error)', fontsize=12)

ax.set_title("Multiplier Relative Error Map (HiF8_res, FP32)", fontsize=14)
ax.set_xlabel("Operand A (FP10)", fontsize=12)
ax.set_ylabel("Operand B (FP10)", fontsize=12)

ax.set_xscale('symlog', base=2)
ax.set_yscale('symlog', base=2)
ax.grid(True, linestyle='--', alpha=0.4)

# Configurazione del cursore interattivo
cursor = mplcursors.cursor(scatter, hover=True)


@cursor.connect("add")
def on_add(sel):
    index = sel.index
    a_bin = bin_fp_a_list[index]
    b_bin = bin_fp_b_list[index]
    res_bin = bin_fp_res_list[index]
    exp_val = valori_prodotto_atteso[index]
    err = errori_relativi[index]

    sel.annotation.set_text(
        f"FP_A (bin):     {a_bin} ({valori_fp_a[index]:g})\n"
        f"FP_B (bin):     {b_bin} ({valori_fp_b[index]:g})\n"
        f"FP_RES (bin):   {res_bin}\n"
        f"Expected FP32:  {exp_val:.6e}\n"
        f"Rel. Error:     {err:.4e}"
    )
    sel.annotation.get_bbox_patch().set(facecolor='white', alpha=0.92, edgecolor='black')


plt.tight_layout()
plt.show()