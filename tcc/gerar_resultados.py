"""
Gera as tabelas e figuras de resultados do TCC a partir dos registros brutos.

Entradas (pasta estacao_solo_robocore/):
  ensaios/resumo_ensaios.csv        uma linha por repetição (monitor.ps1 -Distancia ...)
  ensaios/<dist>m_rep<k>_*.csv      RSSI/SNR de cada pacote, uma por repetição
  ensaios/log_prototipo_bancada.txt log USB do protótipo (sensores e rádio)
  taxa_tx.json                      taxa calibrada do transmissor

Saídas (pasta tcc/):
  figuras/*.png (300 dpi)  e  tabelas/*.csv / *.md

Uso:  python tcc/gerar_resultados.py
Rodar de novo depois de cada ensaio de campo: a Tabela 3 e os gráficos por distância
passam a incluir as novas distâncias automaticamente.
"""
import csv, glob, json, math, os, re, shutil, statistics as st
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EST = os.path.join(RAIZ, "estacao_solo_robocore")
ENS = os.path.join(EST, "ensaios")
OUT = os.path.join(RAIZ, "tcc")
FIG = os.path.join(OUT, "figuras")
TAB = os.path.join(OUT, "tabelas")
os.makedirs(FIG, exist_ok=True)
os.makedirs(TAB, exist_ok=True)

# Estilo sóbrio, fonte com serifa como no corpo do TCC, vírgula decimal.
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 10, "axes.titlesize": 10, "axes.labelsize": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#dddddd", "grid.linewidth": 0.6,
    "savefig.dpi": 300, "savefig.bbox": "tight", "axes.formatter.use_locale": False,
})
CINZA, AZUL, VERM = "#8a8a8a", "#1f5fa8", "#b23b3b"


def br(x, nd=1):
    """Número com vírgula decimal."""
    if x is None:
        return ""
    return f"{x:.{nd}f}".replace(".", ",")


def fmt_eixo(nd):
    return FuncFormatter(lambda v, _: br(v, nd))


def salvar(fig, nome):
    p = os.path.join(FIG, nome)
    fig.savefig(p)
    plt.close(fig)
    print("figura:", os.path.relpath(p, RAIZ))


def escrever_tabela(nome, cab, linhas):
    with open(os.path.join(TAB, nome + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cab)
        w.writerows(linhas)
    with open(os.path.join(TAB, nome + ".md"), "w", encoding="utf-8") as f:
        f.write("| " + " | ".join(cab) + " |\n|" + "---|" * len(cab) + "\n")
        for l in linhas:
            f.write("| " + " | ".join(str(c) for c in l) + " |\n")
    print("tabela:", os.path.relpath(os.path.join(TAB, nome + ".md"), RAIZ))


# ---------------------------------------------------------------- tempo no ar
# Semtech AN1200.13 / Equações (1) e (3) do TCC.
def tempo_no_ar_ms(pl=57, sf=7, bw=125e3, cr=1, npre=8, crc=1, ih=0):
    tsym = (2 ** sf) / bw * 1e3
    de = 1 if tsym > 16 else 0
    a = 8 * pl - 4 * sf + 28 + 16 * crc - 20 * ih
    npay = 8 + max(math.ceil(a / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return tsym, (npre + 4.25) * tsym + npay * tsym


SENS = {7: -123, 8: -126, 9: -129, 10: -132, 11: -133, 12: -136}   # SX1276, 862–1020 MHz, BW 125 kHz


# ---------------------------------------------------------------- dados
def ler_resumo():
    p = os.path.join(ENS, "resumo_ensaios.csv")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f)]


def ler_pacotes(arq):
    with open(arq, encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f)]


def ler_log(arq):
    """Extrai do log USB do protótipo uma amostra por segundo."""
    amostras, cur = [], {}
    if not os.path.exists(arq):
        return amostras
    for ln in open(arq, encoding="utf-8", errors="replace"):
        m = re.match(r"t=([\d.]+)s seq=(\d+)", ln)
        if m:
            cur = {"t": float(m.group(1)), "seq": int(m.group(2))}
            continue
        m = re.search(r"P=([\d.]+) hPa T=(-?[\d.]+) C h=(-?[\d.]+) m", ln)
        if m and cur:
            cur.update(p=float(m.group(1)), temp=float(m.group(2)), h=float(m.group(3)))
        m = re.search(r"tx=(\d+) tempo_no_ar=(\d+) ms", ln)
        if m and cur:
            cur.update(tx=int(m.group(1)), toa=int(m.group(2)))
        m = re.search(r"i2c_erros=(\d+)", ln)
        if m and cur:
            cur["i2c"] = int(m.group(1))
            amostras.append(cur)
            cur = {}
    return amostras


resumo = ler_resumo()
taxa = json.load(open(os.path.join(EST, "taxa_tx.json"), encoding="utf-8-sig")) \
    if os.path.exists(os.path.join(EST, "taxa_tx.json")) else None
log = ler_log(os.path.join(ENS, "log_prototipo_bancada.txt"))

# ---------------------------------------------------------------- Tabela A: tempo no ar teórico x medido
linhas = []
toa_med = st.mean([a["toa"] for a in log if "toa" in a]) if log else None
for sf in range(7, 13):
    tsym, toa = tempo_no_ar_ms(sf=sf)
    linhas.append([f"SF{sf}", br(tsym, 3), br(toa, 1), br(1000 / toa, 2),
                   br(toa_med, 0) if (sf == 7 and toa_med) else "",
                   br(taxa["taxa_pacotes_por_s"], 2) if (sf == 7 and taxa) else ""])
escrever_tabela("tabela_A_tempo_no_ar_teorico_x_medido",
                ["SF", "Tsym (ms)", "Tempo no ar calculado (ms)", "Taxa máx. calculada (pacotes/s)",
                 "Tempo no ar medido (ms)", "Taxa medida (pacotes/s)"], linhas)

# ---------------------------------------------------------------- Tabela 3 (por distância)
# O módulo SMW-SX1276M0 informa a SNR em quartos de dB (valor bruto do registrador do SX1276):
# no limite de recepção (RSSI ~ -123 dBm, piso de ruído de ~-117 dBm em 125 kHz) ele marca ~-27,
# o que só é coerente como -6,75 dB (limite de demodulação em SF7: -7,5 dB). Convertido aqui.
SNR_ESCALA = 0.25
grupos = defaultdict(list)
for r in resumo:
    grupos[float(r["distancia_m"])].append(r)
t3 = []
for d in sorted(grupos):
    g = grupos[d]
    nenv = sum(int(r["Nenv"]) for r in g)
    nrec = sum(int(r["Nrec"]) for r in g)
    t3.append({
        "d": d, "reps": len(g), "nenv": nenv, "nrec": nrec, "err": sum(int(r["erros_crc"]) for r in g),
        "tr": st.mean(float(r["TR_pct"]) for r in g),
        "tr_min": min(float(r["TR_pct"]) for r in g), "tr_max": max(float(r["TR_pct"]) for r in g),
        "rssi": st.mean(float(r["rssi_med"]) for r in g if r["rssi_med"]) if any(r["rssi_med"] for r in g) else None,
        "snr": SNR_ESCALA * st.mean(float(r["snr_med"]) for r in g if r["snr_med"]) if any(r["snr_med"] for r in g) else None,
        "obs": g[0]["obs"],
    })
escrever_tabela("tabela_3_ensaio_enlace",
                ["Distância (m)", "SF", "Repetições", "Enviados", "Recebidos válidos", "TR (%)",
                 "RSSI médio (dBm)", "SNR médio (dB)", "Margem à sensibilidade (dB)", "Condição"],
                [[br(x["d"], 0), "7", x["reps"], x["nenv"], x["nrec"], br(x["tr"], 1),
                  br(x["rssi"], 1), br(x["snr"], 1),
                  br(x["rssi"] - SENS[7], 0) if x["rssi"] is not None else "", x["obs"]] for x in t3])

# ---------------------------------------------------------------- Figura: RSSI e SNR por pacote (bancada)
reps = sorted(glob.glob(os.path.join(ENS, "1m_rep*.csv")))
if reps:
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.3, 4.2), sharex=True)
    n0 = 0
    for k, arq in enumerate(reps, 1):
        pk = [r for r in ler_pacotes(arq) if r["evento"] == "RxDone"]
        xs = list(range(n0 + 1, n0 + len(pk) + 1))
        tom = 0.35 + 0.65 * k / len(reps)
        a1.plot(xs, [int(r["rssi_dBm"]) for r in pk], ".", ms=2.2, color=AZUL, alpha=tom)
        a2.plot(xs, [SNR_ESCALA * int(r["snr_dB"]) for r in pk], ".", ms=2.2, color=AZUL, alpha=tom)
        a1.text(n0 + len(pk) / 2, -24.5, f"repetição {k}", ha="center", fontsize=8, color=CINZA)
        n0 += len(pk)
        if k < len(reps):
            for a in (a1, a2):
                a.axvline(n0 + 0.5, color=CINZA, lw=0.6, ls=":")
    a1.set_ylabel("RSSI (dBm)")
    a2.set_ylabel("SNR (dB)")
    a2.set_xlabel("Pacote recebido (ordem de chegada)")
    a1.set_ylim(-45, -22)
    a2.axhline(-7.5, color=VERM, lw=0.8, ls="--")
    a2.text(3, -5.5, "limite de demodulação em SF7 (−7,5 dB)", fontsize=8, color=VERM)
    a2.set_ylim(-10, 12)
    salvar(fig, "fig_rssi_snr_por_pacote_bancada.png")

    # histograma RSSI e SNR
    todos = [r for arq in reps for r in ler_pacotes(arq) if r["evento"] == "RxDone"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.3, 2.6))
    rs = [int(r["rssi_dBm"]) for r in todos]
    sn = [SNR_ESCALA * int(r["snr_dB"]) for r in todos]
    a1.hist(rs, bins=range(min(rs), max(rs) + 2), color=AZUL, alpha=0.8, align="left", rwidth=0.85)
    a1.set_xlabel("RSSI (dBm)")
    a1.set_ylabel("Pacotes")
    a2.hist(sn, bins=[min(sn) + 0.25 * k - 0.125 for k in range(int((max(sn) - min(sn)) / 0.25) + 2)], color=AZUL, alpha=0.8, rwidth=0.85)
    a2.set_xlabel("SNR (dB)")
    for a in (a1, a2):
        a.grid(axis="x", visible=False)
        a.xaxis.set_major_formatter(fmt_eixo(0))
        a.xaxis.get_major_locator().set_params(integer=True)
    salvar(fig, "fig_histograma_rssi_snr_bancada.png")

# ---------------------------------------------------------------- Figuras por distância (só com 2+ distâncias)
if len(t3) >= 2:
    ds = [x["d"] for x in t3]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.3, 4.6), sharex=True)
    a1.errorbar(ds, [x["tr"] for x in t3],
                yerr=[[x["tr"] - x["tr_min"] for x in t3], [x["tr_max"] - x["tr"] for x in t3]],
                fmt="o-", color=AZUL, capsize=3, ms=4)
    a1.set_ylabel("TR (%)")
    a1.set_ylim(0, 105)
    a2.plot(ds, [x["rssi"] for x in t3], "o-", color=AZUL, ms=4)
    a2.axhline(SENS[7], color=VERM, lw=0.8, ls="--")
    a2.text(ds[0], SENS[7] + 2, "sensibilidade SF7 (−123 dBm)", fontsize=8, color=VERM)
    a2.set_ylabel("RSSI médio (dBm)")
    a2.set_xlabel("Distância (m)")
    a2.set_xscale("log")
    salvar(fig, "fig_tr_rssi_por_distancia.png")

# ---------------------------------------------------------------- Figura: sensores do protótipo em repouso
if log:
    t = [a["t"] - log[0]["t"] for a in log if "h" in a]
    h = [a["h"] for a in log if "h" in a]
    p = [a["p"] for a in log if "p" in a]
    temp = [a["temp"] for a in log if "temp" in a]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.3, 3.8), sharex=True)
    a1.plot(t, h, "-", color=AZUL, lw=1)
    a1.axhline(st.mean(h), color=CINZA, lw=0.7, ls="--")
    a1.set_ylabel("Altitude barométrica (m)")
    a1.yaxis.set_major_formatter(fmt_eixo(1))
    a2.plot(t, p, "-", color=CINZA, lw=1)
    a2.set_ylabel("Pressão (hPa)")
    a2.set_xlabel("Tempo (s)")
    a2.yaxis.set_major_formatter(fmt_eixo(2))
    salvar(fig, "fig_bmp280_repouso.png")
    escrever_tabela("tabela_B_sensores_repouso",
                    ["Grandeza", "Média", "Desvio-padrão", "Mínimo", "Máximo", "Amostras"],
                    [["Pressão (hPa)", br(st.mean(p), 2), br(st.pstdev(p), 3), br(min(p), 2), br(max(p), 2), len(p)],
                     ["Altitude barométrica (m)", br(st.mean(h), 2), br(st.pstdev(h), 3), br(min(h), 2), br(max(h), 2), len(h)],
                     ["Temperatura (°C)", br(st.mean(temp), 2), br(st.pstdev(temp), 3), br(min(temp), 2), br(max(temp), 2), len(temp)]])

# ---------------------------------------------------------------- Figura 2: imagens da PCB
pcb = os.path.join(RAIZ, "PCB_TELEMETRY_v2.0_Prometeu")
for nome in ("topo.png", "baixo.png", "vista_3D.png"):
    src = os.path.join(pcb, nome)
    if os.path.exists(src):
        shutil.copy(src, os.path.join(FIG, "fig2_pcb_" + nome))

# ---------------------------------------------------------------- números-chave
chave = {
    "distancias_ensaiadas_m": [x["d"] for x in t3],
    "tabela3": t3,
    "taxa_tx": taxa,
    "tempo_no_ar_medido_ms": toa_med,
    "tempo_no_ar_calculado_sf7_ms": tempo_no_ar_ms(sf=7)[1],
    "log_amostras": len(log),
}
json.dump(chave, open(os.path.join(TAB, "numeros_chave.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2, default=str)
print("números-chave: tcc/tabelas/numeros_chave.json")
