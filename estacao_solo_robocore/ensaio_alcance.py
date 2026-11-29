"""Ensaio de alcance do enlace LoRa (protótipo no carro, DevKit + PC parados na estação).

O protótipo, no modo "alcance" (padrão ao ligar), transmite a cada 1 s:
  1 pacote DevKit (quadro de 57 B embalado em LoRaWAN: posição GNSS + contador FCnt) e
  3 pacotes LoRa puro de 57 B (o enlace do TCC), todos com SF7, 125 kHz, 4/5, 915,2 MHz, +17 dBm.
O receptor (receptor_devkit.ino, comando "alcance") imprime uma linha por pacote:
  P,ms,rssi,snr | D,ms,fcnt,rssi,snr,seq,lat_e7,lon_e7,gnss,alt_baro_cm,flags | E,... | F,... | X,...

Uso:
  python ensaio_alcance.py                       grava até Ctrl+C e analisa no fim
  python ensaio_alcance.py --estacao -24.3,-50.6 posição da estação (senão: mediana dos primeiros fixes)
  python ensaio_alcance.py --analisar ensaios/alcance_XXXX.csv   só refaz a análise

Contagem dos pacotes enviados: entre dois pacotes DevKit recebidos com contadores a < b saíram
3·(b − a) pacotes LoRa puro (o ciclo é fixo no firmware). TR = recebidos / enviados (Equação 9).
A posição de cada pacote LoRa puro é interpolada no tempo entre os pacotes DevKit vizinhos.
"""
import argparse, csv, math, os, statistics, sys, time

AQUI = os.path.dirname(os.path.abspath(__file__))
TCC_POR_DEVKIT = 3          # ALCANCE_CICLO − 1 no firmware
R_TERRA = 6371000.0
SENS_SF7 = -123.0           # dBm, SX1276 SF7/125 kHz (Semtech, 2020)
# O módulo SMW-SX1276M0 informa a SNR em quartos de dB (valor bruto do registrador do SX1276):
# no limite de recepção (RSSI ~ -123 dBm) ele marca ~-27, coerente só como -6,75 dB.
SNR_ESCALA = 0.25


def dist_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_TERRA * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def ler(arquivo):
    """Linhas do CSV bruto -> listas de pacotes (ms do receptor)."""
    P, D, outros = [], [], []
    with open(arquivo, encoding="utf-8") as f:
        for linha in f:
            c = linha.strip().split(",")
            if len(c) < 3 or c[1] not in "PDEFX" or not c[1]:
                continue
            tipo = c[1]
            try:
                if tipo == "P":
                    P.append(dict(ms=int(c[2]), rssi=int(c[3]), snr=SNR_ESCALA * int(c[4])))
                elif tipo == "D":
                    D.append(dict(ms=int(c[2]), fcnt=int(c[3]), rssi=int(c[4]), snr=SNR_ESCALA * int(c[5]), seq=int(c[6]),
                                  lat=int(c[7]) * 1e-7, lon=int(c[8]) * 1e-7, fix=int(c[9]) >> 6, sats=int(c[9]) & 63,
                                  alt_baro=int(c[10]) / 100.0))
                elif tipo == "E":
                    outros.append(dict(tipo="E", ms=int(c[2]), fcnt=int(c[3])))
                else:
                    outros.append(dict(tipo=tipo, ms=int(c[2])))
            except (ValueError, IndexError):
                pass
    return P, D, outros


def estacao_auto(D, n=30):
    ok = [d for d in D if d["fix"] > 0 and d["sats"] >= 4 and d["lat"] != 0]
    if len(ok) < 5:
        return None
    ok = ok[:n]
    return statistics.median(d["lat"] for d in ok), statistics.median(d["lon"] for d in ok)


def analisar(arquivo, estacao=None, faixa=250.0):
    P, D, outros = ler(arquivo)
    if not D:
        print("nenhum pacote DevKit no arquivo: sem posição nem contagem de enviados")
        return
    if estacao is None:
        estacao = estacao_auto(D)
    if estacao is None:
        print("sem fix GNSS suficiente para achar a posição da estação; use --estacao lat,lon")
        return
    lat0, lon0 = estacao
    # posição (distância) por pacote DevKit com fix
    pos = [(d["ms"], dist_m(lat0, lon0, d["lat"], d["lon"])) for d in D if d["fix"] > 0 and d["lat"] != 0]

    def dist_em(ms):
        if not pos:
            return None
        if ms <= pos[0][0]:
            return pos[0][1]
        if ms >= pos[-1][0]:
            return pos[-1][1]
        lo, hi = 0, len(pos) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if pos[mid][0] <= ms: lo = mid
            else: hi = mid
        (t1, d1), (t2, d2) = pos[lo], pos[hi]
        return d1 + (d2 - d1) * (ms - t1) / (t2 - t1) if t2 > t1 else d1

    # pacotes TCC esperados: entre DevKit consecutivos (mesmo segmento de contador)
    marcos = sorted([(d["ms"], d["fcnt"]) for d in D] + [(e["ms"], e["fcnt"]) for e in outros if e["tipo"] == "E"])
    esperados = []          # (ms_inicio, ms_fim, n_esperados)
    for (t1, f1), (t2, f2) in zip(marcos, marcos[1:]):
        if f2 > f1 and f2 - f1 < 600:          # contador que voltou = foguete reiniciou: novo segmento
            esperados.append((t1, t2, TCC_POR_DEVKIT * (f2 - f1)))
    # distribui os esperados nas faixas de distância, proporcional ao tempo
    nb = {}
    def faixa_de(dm): return int(dm // faixa)
    for t1, t2, n in esperados:
        passos = max(1, int((t2 - t1) / 250))
        for k in range(passos):
            tm = t1 + (k + 0.5) * (t2 - t1) / passos
            dm = dist_em(tm)
            if dm is None: continue
            b = nb.setdefault(faixa_de(dm), dict(env=0.0, rec=0, rssi=[], snr=[], ddev=0, ddevrssi=[]))
            b["env"] += n / passos
    t_ini, t_fim = (esperados[0][0], esperados[-1][1]) if esperados else (0, 0)
    for p in P:
        if not (t_ini <= p["ms"] <= t_fim):
            continue
        dm = dist_em(p["ms"])
        b = nb.setdefault(faixa_de(dm), dict(env=0.0, rec=0, rssi=[], snr=[], ddev=0, ddevrssi=[]))
        b["rec"] += 1; b["rssi"].append(p["rssi"]); b["snr"].append(p["snr"])
    for d in D:
        dm = dist_em(d["ms"])
        if dm is None: continue
        b = nb.setdefault(faixa_de(dm), dict(env=0.0, rec=0, rssi=[], snr=[], ddev=0, ddevrssi=[]))
        b["ddev"] += 1; b["ddevrssi"].append(d["rssi"])

    nome = os.path.splitext(arquivo)[0]
    linhas = []
    for k in sorted(nb):
        b = nb[k]
        env = round(b["env"])
        tr = 100.0 * b["rec"] / env if env else float("nan")
        linhas.append(dict(faixa=f"{k * faixa:.0f}–{(k + 1) * faixa:.0f}", d_med=(k + 0.5) * faixa, env=env, rec=b["rec"],
                           tr=tr, rssi=statistics.mean(b["rssi"]) if b["rssi"] else float("nan"),
                           rssi_min=min(b["rssi"]) if b["rssi"] else float("nan"),
                           snr=statistics.mean(b["snr"]) if b["snr"] else float("nan"), devkit=b["ddev"]))
    with open(nome + "_resumo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["faixa_m", "enviados_tcc", "recebidos_tcc", "TR_%", "RSSI_medio_dBm", "RSSI_min_dBm", "SNR_medio_dB", "pacotes_devkit"])
        for l in linhas:
            w.writerow([l["faixa"], l["env"], l["rec"], f"{l['tr']:.1f}".replace(".", ","), f"{l['rssi']:.1f}".replace(".", ","),
                        f"{l['rssi_min']:.0f}", f"{l['snr']:.1f}".replace(".", ","), l["devkit"]])
    with open(nome + "_resumo.md", "w", encoding="utf-8") as f:
        f.write("| Distância (m) | SF | Enviados | Recebidos válidos | TR (%) | RSSI médio (dBm) | SNR médio (dB) |\n|---|---|---|---|---|---|---|\n")
        for l in linhas:
            f.write(f"| {l['faixa']} | 7 | {l['env']} | {l['rec']} | {l['tr']:.1f} | {l['rssi']:.1f} | {l['snr']:.1f} |\n".replace(".", ","))

    alcance = max((dist_em(p["ms"]) for p in P if t_ini <= p["ms"] <= t_fim), default=0)
    print(f"\nestação em ({lat0:.6f}, {lon0:.6f}) | {len(P)} pacotes TCC e {len(D)} DevKit recebidos")
    print(f"maior distância com pacote TCC recebido: {alcance:.0f} m")
    print(f"{'faixa (m)':>12} {'env':>6} {'rec':>6} {'TR %':>6} {'RSSI':>7} {'mín':>5} {'SNR':>6}")
    for l in linhas:
        print(f"{l['faixa']:>12} {l['env']:>6} {l['rec']:>6} {l['tr']:>6.1f} {l['rssi']:>7.1f} {l['rssi_min']:>5.0f} {l['snr']:>6.1f}")
    print(f"resumo: {nome}_resumo.csv e _resumo.md")

    # paradas: trechos de >= 45 s com o protótipo a menos de 30 m do primeiro ponto do trecho
    fixos = [d for d in D if d["fix"] > 0 and d["lat"] != 0]
    grupos, g = [], []
    for d in fixos:
        if g and dist_m(g[0]["lat"], g[0]["lon"], d["lat"], d["lon"]) > 30:
            grupos.append(g); g = []
        g.append(d)
    if g: grupos.append(g)
    paradas = []
    for g in grupos:
        t1, t2 = g[0]["ms"], g[-1]["ms"]
        if t2 - t1 < 45000 or g[-1]["fcnt"] <= g[0]["fcnt"]:
            continue
        ev = [e for e in outros if e["tipo"] == "E" and t1 <= e["ms"] <= t2]
        env = TCC_POR_DEVKIT * (g[-1]["fcnt"] - g[0]["fcnt"])
        pk = [p for p in P if t1 <= p["ms"] <= t2]
        dm = statistics.median(dist_m(lat0, lon0, d["lat"], d["lon"]) for d in g)
        paradas.append(dict(d=dm, dur=(t2 - t1) / 1000, env=env, rec=len(pk), tr=100 * len(pk) / env,
                            rssi=statistics.mean(p["rssi"] for p in pk) if pk else float("nan"),
                            snr=statistics.mean(p["snr"] for p in pk) if pk else float("nan"),
                            t_min=(t1 - D[0]["ms"]) / 60000))
    with open(nome + "_paradas.md", "w", encoding="utf-8") as f:
        f.write("| Distância (m) | Duração (s) | Enviados | Recebidos válidos | TR (%) | RSSI médio (dBm) | SNR médio (dB) |\n|---|---|---|---|---|---|---|\n")
        for x in paradas:
            f.write(f"| {x['d']:.0f} | {x['dur']:.0f} | {x['env']} | {x['rec']} | {x['tr']:.1f} | {x['rssi']:.1f} | {x['snr']:.1f} |\n".replace(".", ","))
    print("\nparadas (>= 45 s no mesmo lugar):")
    print(f"{'t (min)':>8} {'dist':>6} {'dur s':>6} {'env':>5} {'rec':>5} {'TR %':>6} {'RSSI':>7} {'SNR':>6}")
    for x in paradas:
        print(f"{x['t_min']:8.1f} {x['d']:6.0f} {x['dur']:6.0f} {x['env']:5d} {x['rec']:5d} {x['tr']:6.1f} {x['rssi']:7.1f} {x['snr']:6.1f}")
    # períodos sem nenhum pacote (fora de alcance)
    todos = sorted([p["ms"] for p in P] + [d["ms"] for d in D])
    for a, b in zip(todos, todos[1:]):
        if b - a > 20000:
            print(f"sem recepção por {(b - a) / 1000:.0f} s a partir de t={(a - D[0]['ms']) / 60000:.1f} min (última distância conhecida {dist_em(a):.0f} m)")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, a1 = plt.subplots(figsize=(8, 4.2))
        x = [l["d_med"] for l in linhas]
        a1.plot(x, [l["tr"] for l in linhas], "o-", color="tab:blue", label="TR (%)")
        a1.set_xlabel("distância da estação (m)"); a1.set_ylabel("taxa de recepção TR (%)", color="tab:blue")
        a1.set_ylim(0, 105); a1.grid(alpha=.3)
        a2 = a1.twinx()
        a2.plot(x, [l["rssi"] for l in linhas], "s--", color="tab:red", label="RSSI médio")
        a2.axhline(SENS_SF7, color="tab:red", lw=.8, ls=":")
        a2.text(x[0] if x else 0, SENS_SF7 + 1, "sensibilidade SF7 (−123 dBm)", color="tab:red", fontsize=8)
        a2.set_ylabel("RSSI médio (dBm)", color="tab:red")
        a1.set_title("Enlace LoRa (SF7, 57 B): TR e RSSI por distância")
        fig.tight_layout(); fig.savefig(nome + "_tr_rssi.png", dpi=300); plt.close(fig)
        # RSSI de cada pacote x distância
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.scatter([dist_em(p["ms"]) for p in P], [p["rssi"] for p in P], s=3, alpha=.5)
        ax.axhline(SENS_SF7, color="tab:red", lw=.8, ls=":")
        ax.set_xlabel("distância da estação (m)"); ax.set_ylabel("RSSI (dBm)"); ax.grid(alpha=.3)
        ax.set_title("RSSI de cada pacote LoRa puro recebido")
        fig.tight_layout(); fig.savefig(nome + "_rssi_pacotes.png", dpi=300); plt.close(fig)
        # trajeto relativo (sem coordenadas absolutas)
        k = math.cos(math.radians(lat0))
        xs = [math.radians(d["lon"] - lon0) * R_TERRA * k for d in D if d["fix"] > 0 and d["lat"] != 0]
        ys = [math.radians(d["lat"] - lat0) * R_TERRA for d in D if d["fix"] > 0 and d["lat"] != 0]
        fig, ax = plt.subplots(figsize=(6, 6))
        ax.scatter(xs, ys, c=[d["rssi"] for d in D if d["fix"] > 0 and d["lat"] != 0], s=6, cmap="viridis")
        ax.plot(0, 0, "r^", ms=10, label="estação"); ax.legend()
        ax.set_aspect("equal"); ax.grid(alpha=.3); ax.set_xlabel("leste (m)"); ax.set_ylabel("norte (m)")
        ax.set_title("Pontos com pacote DevKit recebido (cor = RSSI)")
        fig.tight_layout(); fig.savefig(nome + "_trajeto.png", dpi=300); plt.close(fig)
        print(f"figuras: {nome}_tr_rssi.png, _rssi_pacotes.png, _trajeto.png")
    except ImportError:
        print("matplotlib ausente: sem figuras")


def gravar(porta, estacao, duracao):
    import serial
    os.makedirs(os.path.join(AQUI, "ensaios"), exist_ok=True)
    arq = os.path.join(AQUI, "ensaios", time.strftime("alcance_%Y%m%d_%H%M%S.csv"))
    s = serial.Serial(porta, 115200, timeout=0.2)
    s.dtr = False; s.rts = False                     # não reinicia o ESP32
    time.sleep(0.3); s.reset_input_buffer()
    s.write(b"alcance\r\n")
    print(f"gravando em {arq}\nCtrl+C para terminar. O protótipo deve sair de perto da estação já com fix GNSS.")
    buf = b""; t0 = time.time(); ult = 0
    P, D = [], []
    est = estacao
    with open(arq, "w", encoding="utf-8") as f:
        f.write("pc_ms,tipo,campos...\n")
        try:
            while duracao is None or time.time() - t0 < duracao:
                buf += s.read(4096)
                while b"\n" in buf:
                    l, buf = buf.split(b"\n", 1)
                    l = l.decode(errors="replace").strip()
                    if not l or l[0] not in "PDEFX#":
                        continue
                    f.write(f"{int(time.time() * 1000)},{l}\n")
                    c = l.split(",")
                    try:
                        if c[0] == "P": P.append((time.time(), int(c[2]), SNR_ESCALA * int(c[3])))
                        elif c[0] == "D":
                            g = int(c[8])
                            # D,ms,fcnt,rssi,snr,seq,lat_e7,lon_e7,gnss,...
                            D.append((time.time(), int(c[2]), int(c[6]) * 1e-7, int(c[7]) * 1e-7, g >> 6, g & 63, int(c[3])))
                    except (ValueError, IndexError):
                        pass
                f.flush()
                if time.time() - ult >= 5:
                    ult = time.time()
                    if est is None:
                        ok = [d for d in D if d[4] > 0 and d[5] >= 4 and d[2] != 0][:30]
                        if len(ok) >= 10:
                            est = (statistics.median(d[2] for d in ok), statistics.median(d[3] for d in ok))
                            print(f"  estação fixada pela mediana de {len(ok)} posições")
                    agora = time.time()
                    p30 = [p for p in P if agora - p[0] < 30]
                    d30 = [d for d in D if agora - d[0] < 30]
                    tr = ""
                    if len(d30) >= 2 and d30[-1][1] > d30[0][1]:
                        env = TCC_POR_DEVKIT * (d30[-1][1] - d30[0][1])
                        rec = len([p for p in P if d30[0][0] <= p[0] <= d30[-1][0]])
                        tr = f"TR(30s) {100 * rec / env:5.1f}%"
                    dist = ""
                    ultimo = next((d for d in reversed(D) if d[4] > 0 and d[2] != 0), None)
                    if est and ultimo:
                        dist = f"dist {dist_m(est[0], est[1], ultimo[2], ultimo[3]):6.0f} m"
                    rs = f"RSSI {statistics.mean(p[1] for p in p30):6.1f} SNR {statistics.mean(p[2] for p in p30):5.1f}" if p30 else "RSSI   --- (sem pacotes TCC nos últimos 30 s)"
                    sat = f"sats {D[-1][5]}" if D else "sem DevKit"
                    print(f"[{(agora - t0) / 60:5.1f} min] TCC {len(P):6d} DevKit {len(D):5d} | {dist} | {rs} | {tr} | {sat}", flush=True)
        except KeyboardInterrupt:
            pass
    s.write(b"bin\r\n"); s.close()
    print("\nfim da gravação.")
    analisar(arq, est)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", default="COM4")
    ap.add_argument("--estacao", help="lat,lon da estação (graus)")
    ap.add_argument("--duracao", type=float, help="segundos (padrão: até Ctrl+C)")
    ap.add_argument("--faixa", type=float, default=250.0, help="largura das faixas de distância (m)")
    ap.add_argument("--analisar", help="só analisa um CSV já gravado")
    a = ap.parse_args()
    est = tuple(float(x) for x in a.estacao.split(",")) if a.estacao else None
    if a.analisar:
        analisar(a.analisar, est, a.faixa)
    else:
        gravar(a.porta, est, a.duracao)
