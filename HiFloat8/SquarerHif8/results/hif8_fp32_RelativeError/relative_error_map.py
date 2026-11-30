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


# Estrae opzionalmente HIF8_IN (8 bit), FP_FROM_HIF8IN (10 bit) e FP_RES (10 bit)
pattern = re.compile(
    r"(?:\bHIF8_IN=([01]{8})\b.*?)?\bFP_FROM_HIF8IN=([01]{10})\b.*\bFP_FROM_HIF8RES=([01]{10})\b"
)
file_path = os.path.join("..", "squared_results.txt")

valori_fp_in = []
valori_quadrato_atteso = []
errori_relativi = []
bin_hif8_list = []
bin_fp_in_list = []
bin_fp_res_list = []

with open(file_path, 'r', encoding='utf-8') as f:
    for line in f:
        match = pattern.search(line)
        if match:
            hif8_str, fp_in_str, res_str = match.groups()

            val_fp_in = decode_fp(fp_in_str)
            val_res = decode_fp(res_str)



            squared_expected = np.float32(val_fp_in**2)

            if squared_expected < np.float32(2**(-22)):
                squared_expected = np.float32(2**(-23))

            if squared_expected > np.float32(2**(15) * 1.5):
                squared_expected = np.float32(2**(15) * 1.5)

                
            err_rel = abs(squared_expected - val_res) / abs(squared_expected)

            valori_fp_in.append(float(val_fp_in))
            valori_quadrato_atteso.append(float(squared_expected))
            errori_relativi.append(float(err_rel))
            bin_hif8_list.append(hif8_str if hif8_str else "N/A")
            bin_fp_in_list.append(fp_in_str)
            bin_fp_res_list.append(res_str)

fig, ax = plt.subplots(figsize=(10, 8))

scatter = ax.scatter(
    valori_fp_in,
    valori_quadrato_atteso,
    c=errori_relativi,
    cmap='viridis_r',      
    s=28,                  
    alpha=0.95,
    edgecolors='#333333',  
    linewidths=0.4
)

cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label('Relative Error (darker = more error)', fontsize=12)

ax.set_title("Squarer Relative Error Map (HiF8_res, FP32)", fontsize=14)
ax.set_xlabel("HiF8 in", fontsize=12)
ax.set_ylabel("Expected Square (FP32)", fontsize=12)

ax.set_xscale('symlog', base=2)
ax.set_yscale('symlog', base=2)
ax.grid(True, linestyle='--', alpha=0.4)

# Configurazione del cursore interattivo
cursor = mplcursors.cursor(scatter, hover=True)


@cursor.connect("add")
def on_add(sel):
    index = sel.index
    h_bin = bin_hif8_list[index]
    in_bin = bin_fp_in_list[index]
    res_bin = bin_fp_res_list[index]
    err = errori_relativi[index]

    sel.annotation.set_text(
        f"HIF8_IN (bin): {h_bin}\n"
        f"FP_IN (bin):   {in_bin}\n"
        f"FP_RES (bin):  {res_bin}\n"
        f"Rel. Error:    {err:.4e}"
    )
    sel.annotation.get_bbox_patch().set(facecolor='white', alpha=0.92, edgecolor='black')


plt.tight_layout()
plt.show()