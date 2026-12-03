"""Gera firmware_telemetria/src/sim_voos.c com os voos reais reamostrados a 25 Hz (simulação HIL).

Uso: python gerar_voos_sim.py [pasta_dos_csv]

Cada amostra = pressão (Pa × 256, mesmo formato do driver do BMP280), aceleração (2048 LSB/g, ±16 g)
e giroscópio (16,4 LSB/(°/s), ±2000 °/s), exatamente como o firmware lê dos sensores reais.

Montagem de cada voo:
  - 5 s de rampa parada no início (o firmware calibra p0 com as 32 primeiras amostras);
  - o log inteiro, reamostrado por interpolação linear (pressão BRUTA do altímetro, com ruído e o
    pico da carga de ejeção);
  - se o log termina antes do chão (3056 e 3057 acabam a ~20 m), a descida continua com a última
    velocidade até 0 m (trecho SINTÉTICO, pressão pela atmosfera padrão);
  - 10 s parado no chão no fim (para o firmware detectar o pouso: < 2 m por 5 s).
"""
import glob, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voos

HZ = 25.0
DT = 1.0 / HZ
PASTA = sys.argv[1] if len(sys.argv) > 1 else voos.PASTA_PADRAO
SAIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware_telemetria", "src", "sim_voos.c")


def clamp16(v):
    return max(-32768, min(32767, int(round(v))))


def montar(caminho):
    _, a = voos.ler_voo(caminho)
    s = voos.reamostrar(a, HZ, antes_s=5.0)
    p_pad = sum(x["p_hpa"] for x in s[:25]) / 25.0
    # o altímetro grava aceleração 0,0,0 nos primeiros instantes (sensor ainda não lido):
    # na rampa usa a aceleração de repouso medida logo antes da decolagem
    repouso = [x for x in s if x["t_s"] < -0.5 and (x["ax"] or x["ay"] or x["az"])]
    r0 = repouso[-1] if repouso else dict(ax=-1.0, ay=0.0, az=0.0)
    for x in s:
        if x["t_s"] < 0 and not (x["ax"] or x["ay"] or x["az"]):
            x["ax"], x["ay"], x["az"] = r0["ax"], r0["ay"], r0["az"]
    sint = 0
    # descida sintética até o chão, se o log acabou no ar
    last = s[-1]
    if last["alt_m"] > 1.0:
        v = min(last["vel"], -2.0)                     # m/s (negativa)
        alt, t = last["alt_m"], last["t_s"]
        while alt > 0.0:
            alt = max(0.0, alt + v * DT); t += DT
            s.append(dict(last, t_s=t, alt_m=alt, vel=v, p_hpa=voos.pressao_de_altitude(alt, p_pad)))
            sint += 1
    # parado no chão (aceleração de repouso da rampa)
    rest = s[0]
    chao = s[-1]
    for k in range(int(10 * HZ)):
        s.append(dict(chao, t_s=chao["t_s"] + (k + 1) * DT, vel=0.0, ax=rest["ax"], ay=rest["ay"], az=rest["az"],
                      gx=0.0, gy=0.0, gz=0.0))
    return s, sint



def carregar(pasta=PASTA):
    """[(nome, amostras_25hz, n_sinteticas)] — usado também pela simulação em software."""
    out = []
    for f in sorted(glob.glob(os.path.join(pasta, "*.csv"))):
        s_, sint = montar(f)
        out.append((os.path.splitext(os.path.basename(f))[0], s_, sint))
    return out


def main():
    voos_lista = []
    for f in sorted(glob.glob(os.path.join(PASTA, "*.csv"))):
        nome = os.path.splitext(os.path.basename(f))[0]
        s, sint = montar(f)
        voos_lista.append((nome, s, sint))
        apo = max(s, key=lambda x: x["alt_m"])
        print(f"voo {nome}: {len(s)} amostras ({len(s) / HZ:.1f} s), apogeu {apo['alt_m']:.1f} m, "
              f"descida sintética {sint / HZ:.1f} s")

    with open(SAIDA, "w", encoding="utf-8", newline="\n") as out:
        out.write("/* GERADO por simulacao/gerar_voos_sim.py — não editar à mão.\n"
                  " * Voos reais (altímetro BECs Nano) reamostrados a 25 Hz para a simulação HIL. Data from AltimeterCloud.com (https://www.altimetercloud.com). */\n"
                  "#include \"sim.h\"\n\n")
        for nome, s, _ in voos_lista:
            out.write(f"static const sim_amostra_t s_voo_{nome}[{len(s)}] = {{\n")
            for x in s:
                pq8 = int(round(x["p_hpa"] * 100.0 * 256.0))
                acc = [clamp16(x[k] * 2048.0) for k in ("ax", "ay", "az")]
                gyr = [clamp16(x[k] * 16.4) for k in ("gx", "gy", "gz")]
                out.write(f"    {{{pq8}u,{{{acc[0]},{acc[1]},{acc[2]}}},{{{gyr[0]},{gyr[1]},{gyr[2]}}}}},\n")
            out.write("};\n\n")
        out.write(f"const sim_voo_t sim_voos[] = {{\n")
        for nome, s, sint in voos_lista:
            apo = max(s, key=lambda x: x["alt_m"])
            out.write(f"    {{ \"{nome}\", s_voo_{nome}, {len(s)}u, {int(round(apo['alt_m'] * 100))}, {len(s) - sint - int(10 * HZ)}u }},\n")
        out.write("};\n")
        out.write(f"const uint32_t sim_n_voos = {len(voos_lista)}u;\n")
    print("gerado:", os.path.normpath(SAIDA), f"({os.path.getsize(SAIDA) // 1024} KB de fonte)")


if __name__ == "__main__":
    main()
