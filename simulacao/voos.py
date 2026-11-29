"""Leitura dos logs de voo reais (altímetro BECs Nano) e reamostragem a 25 Hz para a simulação HIL.

Cada CSV tem um cabeçalho de resumo e depois as colunas:
Time(ms),Altitude(m),Velocity(m/s),acceleration_x/y/z/total(mG),gyro_x/y/z,Board temp(C),
pitch,roll,yaw,tilt,Pressure(hPa),Raw altitude(m)
"""
import csv, math, os

PASTA_PADRAO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dados", "voos_altimeter_cloud")


def ler_voo(caminho):
    """Devolve (resumo: dict, amostras: lista de dicts com t_s, alt_m, vel, ax, ay, az (g), gx..gz, p_hpa)."""
    with open(caminho, encoding="utf-8", errors="replace") as f:
        linhas = f.read().splitlines()
    resumo, ini = {}, None
    for i, l in enumerate(linhas):
        if l.startswith("Time(ms)"):
            ini = i
            break
        c = l.split(",")
        for k in range(0, len(c) - 1, 1):
            if c[k] and k + 1 < len(c) and c[k + 1] and not c[k].replace(".", "").replace("-", "").isdigit():
                resumo.setdefault(c[k].strip(), c[k + 1].strip())
    if ini is None:
        raise ValueError(f"{caminho}: cabeçalho Time(ms) não encontrado")
    amostras = []
    for row in csv.reader(linhas[ini + 1:]):
        if len(row) < 16 or not row[0]:
            continue
        try:
            v = [float(x) if x else 0.0 for x in row[:17]]
        except ValueError:
            continue
        amostras.append(dict(t_s=v[0] / 1000.0, alt_m=v[1], vel=v[2],
                             ax=v[3] / 1000.0, ay=v[4] / 1000.0, az=v[5] / 1000.0, atot=v[6] / 1000.0,
                             gx=v[7], gy=v[8], gz=v[9], p_hpa=v[15]))
    return resumo, amostras


def reamostrar(amostras, hz=25.0, antes_s=5.0, depois_s=None):
    """Interpolação linear em grade de 1/hz, de (t0 - antes_s) até o fim (ou t_fim + depois_s parado)."""
    t0, t1 = amostras[0]["t_s"], amostras[-1]["t_s"]
    dt = 1.0 / hz
    out, j = [], 0
    n = int((t1 - t0) / dt) + 1
    for i in range(n):
        t = t0 + i * dt
        while j + 1 < len(amostras) - 1 and amostras[j + 1]["t_s"] < t:
            j += 1
        a, b = amostras[j], amostras[min(j + 1, len(amostras) - 1)]
        u = 0.0 if b["t_s"] == a["t_s"] else min(1.0, max(0.0, (t - a["t_s"]) / (b["t_s"] - a["t_s"])))
        out.append({k: (a[k] + (b[k] - a[k]) * u) for k in a})
        out[-1]["t_s"] = t
    # trecho parado antes (rampa) para o firmware calibrar p0 com o foguete em repouso
    pad = [dict(out[0], t_s=out[0]["t_s"] - (k + 1) * dt) for k in range(int(antes_s * hz))][::-1]
    tail = []
    if depois_s:
        last = out[-1]
        tail = [dict(last, t_s=last["t_s"] + (k + 1) * dt, vel=0.0) for k in range(int(depois_s * hz))]
    return pad + out + tail


def pressao_de_altitude(alt_m, p0_hpa):
    """Atmosfera padrão (mesma equação barométrica do firmware, invertida)."""
    return p0_hpa * (1.0 - alt_m / 44330.0) ** 5.255


if __name__ == "__main__":
    import glob, sys
    pasta = sys.argv[1] if len(sys.argv) > 1 else PASTA_PADRAO
    for f in sorted(glob.glob(os.path.join(pasta, "*.csv"))):
        r, a = ler_voo(f)
        ts = [x["t_s"] for x in a]
        dts = sorted(ts[i + 1] - ts[i] for i in range(len(ts) - 1))
        amax = max(a, key=lambda x: x["alt_m"])
        print(f"{os.path.basename(f)}: {len(a)} amostras, t {ts[0]:.1f}..{ts[-1]:.1f} s, "
              f"dt mediano {dts[len(dts) // 2] * 1000:.1f} ms | apogeu {amax['alt_m']:.1f} m em {amax['t_s']:.2f} s | "
              f"alt final {a[-1]['alt_m']:.1f} m | |a| máx {max(math.sqrt(x['ax']**2 + x['ay']**2 + x['az']**2) for x in a):.1f} g | "
              f"p {a[0]['p_hpa']:.2f} hPa | resumo: apogeu {r.get('Apogee meters')} m, pouso {r.get('Landing time')} s")
