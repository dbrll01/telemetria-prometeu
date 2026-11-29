"""Simulação em SOFTWARE (SIL) dos voos reais, gravada no banco do supervisório.

Uso: python sil_supervisorio.py [--db caminho] [--voos 3041,3056,3057]

Roda no PC o mesmo algoritmo do firmware (acquire() + flight_update() de main.c, constantes de
config.h) sobre as mesmas amostras de 25 Hz que o comando "sim N" toca no protótipo
(gerar_voos_sim.montar), e grava cada voo como uma sessão de VOO na tabela voo_quadro — os
mesmos campos brutos do quadro de 57 B. A aba Replay e o "Exportar sessão de voo (CSV)" do
supervisório funcionam com elas como com uma sessão real.

Diferenças em relação ao HIL no protótipo (deixadas explícitas na descrição da sessão):
  - temperatura constante (TEMP_C100), porque não há BMP280 lendo; GNSS ausente (sem fix);
  - quadros marcados como simulados: mag = (0x7FFF, número do voo, amostra), FLG_MAG_OK = 0.
"""
import argparse, os, sqlite3, sys, time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gerar_voos_sim as G

# config.h / frame.h / icm20948.h
ACQ_PERIOD_MS = 40
P0_CAL_SAMPLES = 32
LIFTOFF_ALT_CM, LIFTOFF_ACC_G, LIFTOFF_ACC_SAMPLES = 2000, 3, 3
APOGEE_DROP_CM, APOGEE_SAMPLES = 500, 3
LANDED_WINDOW_MS, LANDED_BAND_CM = 5000, 200
ICM_ACC_LSB_PER_G = 2048
SYSTEM_ID = 0xA5
FLG_BARO_OK, FLG_IMU_OK = 0x04, 0x08
ST_PAD, ST_ASCENT, ST_DESCENT, ST_LANDED = 0, 1, 2, 3
NOMES = ["SOLO", "SUBIDA", "DESCIDA", "POUSADO"]
SIM_MAG_MARCA = 0x7FFF
TEMP_C100 = 2360            # 23,60 °C: temperatura de bancada medida pelo BMP280 em 26/11
T0_MS = 10_000              # t_ms do primeiro quadro (como se o protótipo estivesse ligado há 10 s)


def clamp16(v):
    return max(-32768, min(32767, int(round(v))))


def simular(numero, amostras):
    """Gera os quadros (dicts com as colunas de voo_quadro) e as transições de fase."""
    st, maxalt, lift, apo = ST_PAD, 0, 0, 0
    land_ref = land_t0 = 0
    p0 = None; p0_acc = 0.0; p0_n = 0
    g_lim = LIFTOFF_ACC_G * ICM_ACC_LSB_PER_G
    quadros, fases = [], []
    for i, x in enumerate(amostras):
        now = T0_MS + i * ACQ_PERIOD_MS
        q8 = int(round(x["p_hpa"] * 100.0 * 256.0))
        acc = [clamp16(x[k] * 2048.0) for k in ("ax", "ay", "az")]
        gyr = [clamp16(x[k] * 16.4) for k in ("gx", "gy", "gz")]
        p = q8 / 256.0
        if p0 is None:                              # calibração do solo (32 amostras)
            p0_acc += p; p0_n += 1
            if p0_n >= P0_CAL_SAMPLES:
                p0 = p0_acc / p0_n
            alt = 0
        else:
            alt = int(4433000.0 * (1.0 - (p / p0) ** 0.190295))
        # flight_update()
        prev = st
        a2 = acc[0] ** 2 + acc[1] ** 2 + acc[2] ** 2
        if st == ST_PAD:
            lift = lift + 1 if a2 > g_lim * g_lim else 0
            if (p0 is not None and alt > LIFTOFF_ALT_CM) or lift >= LIFTOFF_ACC_SAMPLES:
                st, maxalt = ST_ASCENT, alt
        elif st == ST_ASCENT:
            if alt > maxalt:
                maxalt, apo = alt, 0
            elif alt < maxalt - APOGEE_DROP_CM:
                apo += 1
                if apo >= APOGEE_SAMPLES:
                    st, land_ref, land_t0 = ST_DESCENT, alt, now
        elif st == ST_DESCENT:
            if abs(alt - land_ref) > LANDED_BAND_CM:
                land_ref, land_t0 = alt, now
            elif now - land_t0 >= LANDED_WINDOW_MS:
                st = ST_LANDED
        if st != prev:
            fases.append((now, NOMES[st], alt, maxalt, x["t_s"]))
        flags = st | (FLG_BARO_OK if p0 is not None else 0) | FLG_IMU_OK
        quadros.append(dict(seq=i, t_ms=now, acc_x=acc[0], acc_y=acc[1], acc_z=acc[2],
                            gyr_x=gyr[0], gyr_y=gyr[1], gyr_z=gyr[2],
                            mag_x=SIM_MAG_MARCA, mag_y=numero, mag_z=min(i + 1, 32767),
                            press_cpa=(q8 * 25) >> 6, temp_c100=TEMP_C100, alt_baro_cm=alt,
                            lat_e7=0, lon_e7=0, alt_gnss_cm=0, gnss=0, dist_h_cm=0, flags=flags))
    return quadros, fases, maxalt


def iso(ms):
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.path.join(os.environ["USERPROFILE"], "Documents", "Supervisorio", "telemetria.db"))
    ap.add_argument("--voos", default="")
    args = ap.parse_args()
    quero = set(filter(None, args.voos.split(",")))
    voos = [v for v in G.carregar() if not quero or v[0] in quero]

    con = sqlite3.connect(args.db)
    con.execute("PRAGMA journal_mode = WAL")
    cols = ["seq", "t_ms", "t_pc_utc", "acc_x", "acc_y", "acc_z", "gyr_x", "gyr_y", "gyr_z", "mag_x", "mag_y", "mag_z",
            "press_cpa", "temp_c100", "alt_baro_cm", "lat_e7", "lon_e7", "alt_gnss_cm", "gnss", "dist_h_cm", "flags"]
    t_pc = int(time.time() * 1000)
    for k, (nome, amostras, sint) in enumerate(voos, start=1):
        numero = [v[0] for v in G.carregar()].index(nome) + 1
        quadros, fases, maxalt = simular(numero, amostras)
        apo_log = max(x["alt_m"] for x in amostras)
        desc = (f"Simulação SIL do voo {nome} (log real BECs Nano, 25 Hz; algoritmo do firmware no PC; "
                f"temperatura fixa 23,6 °C, sem GNSS"
                + (f"; últimos {sint / 25:.1f} s da descida sintéticos" if sint else "") + ")")
        ini = t_pc
        cur = con.execute("INSERT INTO sessao (inicio_utc, fim_utc, descricao, baud, porta) VALUES (?,?,?,?,?)",
                          (iso(ini), iso(ini + len(quadros) * ACQ_PERIOD_MS), desc, None, "SIL"))
        sid = cur.lastrowid
        rows = []
        for q in quadros:
            q["t_pc_utc"] = ini + (q["t_ms"] - T0_MS)
            rows.append([sid] + [q[c] for c in cols])
        con.executemany(f"INSERT INTO voo_quadro (sessao_id, {', '.join(cols)}) VALUES ({', '.join('?' * (len(cols) + 1))})", rows)
        con.commit()
        t_pc = ini + len(quadros) * ACQ_PERIOD_MS + 60_000      # sessões separadas por 1 min
        print(f"sessão #{sid}: voo {nome}, {len(quadros)} quadros ({len(quadros) / 25:.1f} s) | apogeu do log {apo_log:.1f} m, "
              f"detectado {maxalt / 100:.1f} m")
        for now, fase, alt, mx, tlog in fases:
            print(f"    {fase:8s} em t={(now - T0_MS) / 1000:6.2f} s da sessão (t do log {tlog:6.2f} s): altitude {alt / 100:7.2f} m")
    con.close()


if __name__ == "__main__":
    main()
