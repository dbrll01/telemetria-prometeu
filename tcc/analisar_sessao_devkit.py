"""Análise de uma sessão do supervisório gravada pelo DevKit (modo DevKit, rádio).

Uso: python analisar_sessao_devkit.py <sessao> [saida_dir]
Gera: trajeto GNSS (metros em relação ao primeiro fix), distância e taxa de quadros recebidos
ao longo do tempo, e CSV com os quadros. A posição é dada em metros relativos ao ponto
inicial (não expõe as coordenadas absolutas nas figuras).
"""
import csv, math, os, sqlite3, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SESSAO = int(sys.argv[1]) if len(sys.argv) > 1 else 13
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "ensaio_devkit", f"sessao_{SESSAO}")
os.makedirs(OUT, exist_ok=True)
DB = os.path.join(os.environ["USERPROFILE"], "Documents", "Supervisorio", "telemetria.db")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
rows = c.execute("select seq, t_ms, t_pc_utc, press_cpa, temp_c100, alt_baro_cm, lat_e7, lon_e7, alt_gnss_cm, gnss, flags "
                 "from voo_quadro where sessao_id=? order by rowid", (SESSAO,)).fetchall()
if not rows:
    raise SystemExit("sessão vazia")

t_pc0 = rows[0][2]
tp = [(r[2] - t_pc0) / 1000.0 for r in rows]            # tempo do PC (s) — contínuo mesmo com reinício do foguete

# quadros recebidos por janela de 5 s
W = 5.0
nwin = int(tp[-1] // W) + 1
cnt = [0] * nwin
for x in tp: cnt[int(x // W)] += 1
rate = [n / W for n in cnt]

# GNSS relativo ao primeiro fix (fix>0 e >= 4 satélites)
fix = [(tp[i], r) for i, r in enumerate(rows) if (r[9] >> 6) > 0 and (r[9] & 63) >= 4]
R = 6371000.0
if fix:
    lat0, lon0 = fix[0][1][6] * 1e-7, fix[0][1][7] * 1e-7
    k = math.cos(math.radians(lat0))
    xy = [(t, math.radians(r[7] * 1e-7 - lon0) * R * k, math.radians(r[6] * 1e-7 - lat0) * R, r[9] & 63) for t, r in fix]
    dist = [(t, math.hypot(x, y)) for t, x, y, _ in xy]
else:
    xy, dist = [], []

# taxa de recepção x distância (janela de 5 s)
dwin = [[] for _ in range(nwin)]
for t, d in dist: dwin[int(t // W)].append(d)
pares = [(sum(v) / len(v), rate[i]) for i, v in enumerate(dwin) if v]

# figuras
fig, ax = plt.subplots(figsize=(6.5, 6))
if xy:
    sc = ax.scatter([p[1] for p in xy], [p[2] for p in xy], c=[p[0] / 60 for p in xy], s=4, cmap="viridis")
    fig.colorbar(sc, ax=ax, label="tempo (min)")
    ax.plot(0, 0, "r^", ms=10, label="primeiro fix")
    ax.legend()
ax.set_xlabel("leste (m)"); ax.set_ylabel("norte (m)"); ax.set_aspect("equal"); ax.grid(alpha=.3)
ax.set_title(f"Trajeto GNSS — sessão {SESSAO}")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "trajeto.png"), dpi=150); plt.close(fig)

fig, a1 = plt.subplots(figsize=(9, 4))
a1.step([i * W / 60 for i in range(nwin)], rate, where="post", color="tab:blue", label="quadros recebidos/s")
a1.set_xlabel("tempo (min)"); a1.set_ylabel("quadros/s", color="tab:blue"); a1.grid(alpha=.3)
a2 = a1.twinx()
if dist: a2.plot([d[0] / 60 for d in dist], [d[1] for d in dist], color="tab:red", lw=1, label="distância")
a2.set_ylabel("distância do ponto inicial (m)", color="tab:red")
a1.set_title(f"Recepção pelo DevKit e distância — sessão {SESSAO}")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "recepcao_distancia.png"), dpi=150); plt.close(fig)

if pares:
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.scatter([p[0] for p in pares], [p[1] for p in pares], s=12)
    ax.set_xlabel("distância média na janela (m)"); ax.set_ylabel("quadros recebidos/s (janela de 5 s)")
    ax.grid(alpha=.3); ax.set_title("Taxa de recepção x distância")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "taxa_x_distancia.png"), dpi=150); plt.close(fig)

with open(os.path.join(OUT, "quadros.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["t_pc_s", "seq", "t_ms", "pressao_hpa", "temp_c", "alt_baro_m", "fix", "sats", "leste_m", "norte_m", "dist_m"])
    xyd = {round(t, 3): (x, y) for t, x, y, _ in xy}
    for i, r in enumerate(rows):
        p = xyd.get(round(tp[i], 3))
        w.writerow([f"{tp[i]:.3f}", r[0], r[1], r[3] / 1e4, r[4] / 100, r[5] / 100, r[9] >> 6, r[9] & 63,
                    f"{p[0]:.2f}" if p else "", f"{p[1]:.2f}" if p else "", f"{math.hypot(*p):.2f}" if p else ""])

# resumo
gaps = [tp[i + 1] - tp[i] for i in range(len(tp) - 1)]
print(f"sessão {SESSAO}: {len(rows)} quadros em {tp[-1] / 60:.1f} min ({len(rows) / tp[-1]:.2f}/s em média)")
print(f"maior intervalo sem receber: {max(gaps):.1f} s; intervalos > 2 s: {sum(g > 2 for g in gaps)}")
print(f"janelas de 5 s sem nenhum quadro: {sum(n == 0 for n in cnt)} de {nwin}")
if dist:
    dm = max(dist, key=lambda d: d[1])
    print(f"GNSS: {len(fix)} quadros com fix; distância máxima {dm[1]:.1f} m em t={dm[0] / 60:.1f} min; satélites {min(p[3] for p in xy)}..{max(p[3] for p in xy)}")
    longe = [rate[i] for i, v in enumerate(dwin) if v and sum(v) / len(v) > 50]
    perto = [rate[i] for i, v in enumerate(dwin) if v and sum(v) / len(v) < 20]
    if longe: print(f"taxa média com distância > 50 m: {sum(longe) / len(longe):.2f}/s ({len(longe)} janelas)")
    if perto: print(f"taxa média com distância < 20 m: {sum(perto) / len(perto):.2f}/s ({len(perto)} janelas)")
print(f"saída: {OUT}")
