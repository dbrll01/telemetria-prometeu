"""Figura 1 do TCC: diagrama de blocos da unidade embarcada (placa v2.0, STM32F411CEU6)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

SAIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figuras", "fig1_diagrama_blocos.png")
plt.rcParams["font.family"] = "Arial"
fig, ax = plt.subplots(figsize=(11.5, 5.2))
ax.set_xlim(0, 2320); ax.set_ylim(1030, 0); ax.axis("off")

def caixa(cx, cy, w, h, txt, cor="#f2f2f2"):
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle="round,pad=0,rounding_size=38",
                                fc=cor, ec="#555555", lw=1.4))
    ax.text(cx, cy, txt, ha="center", va="center", fontsize=10.5)
    return cx, cy, w, h

def seta(a, b, rot="", tracejada=False, dx=0, dy=0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=16, color="#444444", lw=1.5,
                                 linestyle="--" if tracejada else "-"))
    if rot:
        ax.text((a[0] + b[0]) / 2 + dx, (a[1] + b[1]) / 2 + dy, rot, ha="center", va="center", fontsize=10.5)

ax.add_patch(plt.Rectangle((38, 38), 1660, 960, fill=False, ls=(0, (6, 5)), ec="#888888", lw=1.4))
ax.text(868, 64, "Unidade embarcada (PCB de 2 camadas, 50 × 40 mm)", ha="center", va="center", fontsize=13)

caixa(190, 175, 280, 110, "Bateria LiPo 1S\n850 mAh")
caixa(585, 175, 300, 110, "TPS63020\nbuck-boost 3,3 V")
caixa(585, 360, 215, 110, "ICM-20948\nIMU 9 eixos")
caixa(585, 547, 165, 110, "BMP388\npressão")
caixa(585, 733, 210, 110, "TMP117\ntemperatura")
caixa(585, 920, 190, 110, "NEO-M8N\nGNSS")
caixa(1093, 547, 350, 110, "STM32F411CEU6\nCortex-M4F, 96 MHz", cor="#dce6f2")
caixa(1547, 455, 290, 110, "SX1276 (RFM95W)\nLoRa 915 MHz")
caixa(1547, 641, 225, 110, "W25Q64JV\nflash 64 Mbit")
caixa(2120, 455, 380, 110, "Estação de solo\nreceptor LoRa + registro", cor="white")

seta((320, 175), (445, 175))
seta((673, 230), (1020, 492), "3,3 V", dx=0, dy=-45)
seta((692, 400), (945, 490), "I²C", dy=-22)
seta((667, 547), (928, 547), "I²C", dy=-17)
seta((690, 693), (928, 602), "I²C", dy=-22)
seta((673, 863), (1020, 602), "UART", dx=-20, dy=55)
seta((1260, 513), (1420, 482), "SPI", dy=-17)
seta((1260, 581), (1435, 618), "SPI", dy=-17)
seta((1675, 455), (1935, 455), "enlace P2P\nunidirecional", tracejada=True, dy=-32)
fig.tight_layout(pad=0.2)
fig.savefig(SAIDA, dpi=200)
print("figura:", SAIDA)
