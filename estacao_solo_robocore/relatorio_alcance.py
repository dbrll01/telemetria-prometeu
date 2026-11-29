"""Relatório do ensaio de alcance: banco SQLite, figuras de rota/linha do tempo e estimativa da distância no trecho sem sinal.

Uso: python relatorio_alcance.py ensaios/alcance_XXXX.csv [--estacao lat,lon]
Banco: ensaios/ensaios_alcance.db (tabelas ensaio, pacote, parada; um ensaio por arquivo, reimportar substitui).
"""
import argparse, math, os, sqlite3, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ensaio_alcance as ea

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("arquivo")
ap.add_argument("--estacao")
a = ap.parse_args()
arq = a.arquivo if os.path.isabs(a.arquivo) else os.path.join(AQUI, a.arquivo)
nome = os.path.splitext(arq)[0]
P, D, outros = ea.ler(arq)
est = tuple(float(x) for x in a.estacao.split(",")) if a.estacao else ea.estacao_auto(D)
lat0, lon0 = est
k = math.cos(math.radians(lat0))
t0 = D[0]["ms"]


def xy(d):
    return math.radians(d["lon"] - lon0) * ea.R_TERRA * k, math.radians(d["lat"] - lat0) * ea.R_TERRA


fixos = [d for d in D if d["fix"] > 0 and d["lat"] != 0]
for d in fixos:
    d["x"], d["y"] = xy(d)
    d["dist"] = math.hypot(d["x"], d["y"])
    d["tmin"] = (d["ms"] - t0) / 60000


def dist_em(ms):
    ant = [d for d in fixos if d["ms"] <= ms]
    dep = [d for d in fixos if d["ms"] >= ms]
    if not ant: return dep[0]["dist"]
    if not dep: return ant[-1]["dist"]
    a_, b_ = ant[-1], dep[0]
    if b_["ms"] == a_["ms"]: return a_["dist"]
    return a_["dist"] + (b_["dist"] - a_["dist"]) * (ms - a_["ms"]) / (b_["ms"] - a_["ms"])


# ---- trechos sem recepção e estimativa da distância máxima possível
todos = sorted([p["ms"] for p in P] + [d["ms"] for d in D])
lacunas = [(x, y) for x, y in zip(todos, todos[1:]) if y - x > 20000]


def velocidade(ms_ref, antes=True, janela=20000):
    pts = [d for d in fixos if (ms_ref - janela <= d["ms"] <= ms_ref) if antes] if antes else \
          [d for d in fixos if ms_ref <= d["ms"] <= ms_ref + janela]
    if len(pts) < 2: return None
    dd = sum(math.hypot(b["x"] - a_["x"], b["y"] - a_["y"]) for a_, b in zip(pts, pts[1:]))
    return dd / ((pts[-1]["ms"] - pts[0]["ms"]) / 1000)


print(f"estação ({lat0:.6f}, {lon0:.6f}); {len(P)} pacotes TCC, {len(D)} DevKit, {len(fixos)} com posição")
print(f"maior distância com posição recebida: {max(d['dist'] for d in fixos):.0f} m")
info_lac = []
for x, y in lacunas:
    ult = max((d for d in fixos if d["ms"] <= x), key=lambda d: d["ms"])
    prox = min((d for d in fixos if d["ms"] >= y), key=lambda d: d["ms"])
    v1, v2 = velocidade(x, True), velocidade(y, False)
    dur = (y - x) / 1000
    vmax = max(v for v in (v1, v2) if v) if (v1 or v2) else None
    # ida e volta no intervalo: no máximo metade do tempo indo, à maior velocidade observada
    dmax = max(ult["dist"], prox["dist"]) + (vmax * dur / 2 if vmax else 0)
    info_lac.append(dict(t1=(x - t0) / 60000, t2=(y - t0) / 60000, dur=dur, d1=ult["dist"], d2=prox["dist"],
                         v1=v1, v2=v2, dmax=dmax, x1=ult["x"], y1=ult["y"], x2=prox["x"], y2=prox["y"]))
    print(f"sem recepção {dur:.0f} s (t={info_lac[-1]['t1']:.1f}–{info_lac[-1]['t2']:.1f} min): saiu a {ult['dist']:.0f} m "
          f"({(v1 or 0) * 3.6:.0f} km/h), voltou a {prox['dist']:.0f} m ({(v2 or 0) * 3.6:.0f} km/h); "
          f"distância máxima possível ~{dmax:.0f} m")

# ---- paradas (mesmo critério do ensaio_alcance.py)
grupos, g = [], []
for d in fixos:
    if g and ea.dist_m(g[0]["lat"], g[0]["lon"], d["lat"], d["lon"]) > 30:
        grupos.append(g); g = []
    g.append(d)
if g: grupos.append(g)
paradas = []
for g in grupos:
    t1, t2 = g[0]["ms"], g[-1]["ms"]
    if t2 - t1 < 45000 or g[-1]["fcnt"] <= g[0]["fcnt"]: continue
    env = ea.TCC_POR_DEVKIT * (g[-1]["fcnt"] - g[0]["fcnt"])
    pk = [p for p in P if t1 <= p["ms"] <= t2]
    paradas.append(dict(tmin=(t1 - t0) / 60000, dur=(t2 - t1) / 1000, dist=statistics.median(d["dist"] for d in g),
                        x=statistics.median(d["x"] for d in g), y=statistics.median(d["y"] for d in g),
                        env=env, rec=len(pk), tr=100 * len(pk) / env,
                        rssi=statistics.mean(p["rssi"] for p in pk), snr=statistics.mean(p["snr"] for p in pk)))

# ---- banco SQLite
db = os.path.join(AQUI, "ensaios", "ensaios_alcance.db")
c = sqlite3.connect(db)
c.executescript("""
CREATE TABLE IF NOT EXISTS ensaio (id INTEGER PRIMARY KEY, arquivo TEXT UNIQUE, inicio_pc_ms INTEGER, estacao_lat REAL,
  estacao_lon REAL, freq_hz INTEGER, sf INTEGER, bw_khz REAL, cr TEXT, potencia_dbm REAL, carga_tcc_b INTEGER, obs TEXT);
CREATE TABLE IF NOT EXISTS pacote (ensaio_id INTEGER, tipo TEXT, ms INTEGER, fcnt INTEGER, rssi_dbm INTEGER, snr_db REAL,
  seq INTEGER, lat REAL, lon REAL, fix INTEGER, sats INTEGER, alt_baro_m REAL, x_m REAL, y_m REAL, dist_m REAL);
CREATE TABLE IF NOT EXISTS parada (ensaio_id INTEGER, t_min REAL, dist_m REAL, dur_s REAL, enviados INTEGER,
  recebidos INTEGER, tr_pct REAL, rssi_dbm REAL, snr_db REAL);
CREATE TABLE IF NOT EXISTS lacuna (ensaio_id INTEGER, t_ini_min REAL, t_fim_min REAL, dur_s REAL, dist_saida_m REAL,
  dist_volta_m REAL, vel_saida_kmh REAL, vel_volta_kmh REAL, dist_max_possivel_m REAL);
CREATE INDEX IF NOT EXISTS pacote_ensaio ON pacote(ensaio_id, ms);
""")
base = os.path.basename(arq)
old = c.execute("SELECT id FROM ensaio WHERE arquivo=?", (base,)).fetchone()
if old:
    for t in ("pacote", "parada", "lacuna"):
        c.execute(f"DELETE FROM {t} WHERE ensaio_id=?", (old[0],))
    c.execute("DELETE FROM ensaio WHERE id=?", (old[0],))
pc0 = int(open(arq, encoding="utf-8").readlines()[1].split(",")[0])
cur = c.execute("INSERT INTO ensaio (arquivo, inicio_pc_ms, estacao_lat, estacao_lon, freq_hz, sf, bw_khz, cr, potencia_dbm, carga_tcc_b, obs) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (base, pc0, lat0, lon0, 915200000, 7, 125, "4/5", 17, 57,
                "modo alcance: 1 pacote DevKit (GNSS+FCnt) + 3 LoRa puro de 57 B por segundo; protótipo no carro, DevKit em casa; SNR convertida de quartos de dB"))
eid = cur.lastrowid
rows = [(eid, "P", p["ms"], None, p["rssi"], p["snr"], None, None, None, None, None, None, None, None, dist_em(p["ms"])) for p in P]
for d in D:
    tem = d["fix"] > 0 and d["lat"] != 0
    rows.append((eid, "D", d["ms"], d["fcnt"], d["rssi"], d["snr"], d["seq"], d["lat"] if tem else None, d["lon"] if tem else None,
                 d["fix"], d["sats"], d["alt_baro"], d.get("x"), d.get("y"), d.get("dist")))
c.executemany("INSERT INTO pacote VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
c.executemany("INSERT INTO parada VALUES (?,?,?,?,?,?,?,?,?)",
              [(eid, x["tmin"], x["dist"], x["dur"], x["env"], x["rec"], x["tr"], x["rssi"], x["snr"]) for x in paradas])
c.executemany("INSERT INTO lacuna VALUES (?,?,?,?,?,?,?,?,?)",
              [(eid, l["t1"], l["t2"], l["dur"], l["d1"], l["d2"], (l["v1"] or 0) * 3.6, (l["v2"] or 0) * 3.6, l["dmax"]) for l in info_lac])
c.commit(); c.close()
print(f"banco: {db} (ensaio {eid}: {len(rows)} pacotes, {len(paradas)} paradas, {len(info_lac)} trechos sem sinal)")

# ---- figuras
plt.rcParams.update({"font.family": "Arial", "font.size": 9})
# rota com paradas e trecho sem sinal
fig, ax = plt.subplots(figsize=(6.4, 6.4))
sc = ax.scatter([d["x"] for d in fixos], [d["y"] for d in fixos], c=[d["rssi"] for d in fixos], s=7, cmap="viridis", vmin=-130, vmax=-60)
fig.colorbar(sc, ax=ax, label="RSSI do pacote DevKit (dBm)", shrink=0.8)
for r in (250, 500, 750, 1000):
    ax.add_patch(plt.Circle((0, 0), r, fill=False, ls=":", lw=0.7, color="#999999"))
    ax.text(r * 0.707, r * 0.707, f"{r} m", fontsize=7, color="#777777")
for i, x in enumerate(paradas, 1):
    if x["dist"] < 50:
        continue                                   # paradas junto à estação: só na tabela
    ax.plot(x["x"], x["y"], "s", ms=9, mfc="none", mec="#d62728", mew=1.4)
    ax.annotate(f"P{i}: {x['dist']:.0f} m\nTR {x['tr']:.0f} %", (x["x"], x["y"]), xytext=(8, 6), textcoords="offset points",
                fontsize=7.5, color="#d62728")
for l in info_lac:
    ax.plot([l["x1"], l["x2"]], [l["y1"], l["y2"]], "--", color="#ff7f0e", lw=1.2)
    ax.plot(l["x1"], l["y1"], "x", color="#ff7f0e", ms=8, mew=1.6)
ax.plot(0, 0, "r^", ms=11, label="estação (DevKit)")
ax.plot([], [], "x", color="#ff7f0e", label="último ponto antes da perda")
ax.legend(loc="lower left", fontsize=7.5)
lim = max(800, max(d["dist"] for d in fixos) * 1.15)
ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_aspect("equal")
ax.set_xlabel("leste (m)"); ax.set_ylabel("norte (m)"); ax.grid(alpha=.25)
ax.set_title("Rota do ensaio de alcance (pontos com pacote recebido)")
fig.tight_layout(); fig.savefig(nome + "_rota.png", dpi=200); plt.close(fig)

# linha do tempo: distância + taxa de recepção TCC em janelas de 10 s
fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
a1.plot([d["tmin"] for d in fixos], [d["dist"] for d in fixos], ".", ms=2.5, color="#1f77b4")
for l in info_lac:
    for ax_ in (a1, a2):
        ax_.axvspan(l["t1"], l["t2"], color="#ff7f0e", alpha=.25, lw=0)
    a1.plot([l["t1"], (l["t1"] + l["t2"]) / 2, l["t2"]], [l["d1"], l["dmax"], l["d2"]], ":", color="#ff7f0e")
    a1.text((l["t1"] + l["t2"]) / 2, l["dmax"], f"até ~{l['dmax']:.0f} m?", ha="center", va="bottom", fontsize=7.5, color="#c25b00")
for i, x in enumerate(paradas, 1):
    a1.axvspan(x["tmin"], x["tmin"] + x["dur"] / 60, color="#d62728", alpha=.08, lw=0)
    a1.text(x["tmin"] + x["dur"] / 120, x["dist"] + 25, f"P{i}", ha="center", fontsize=7.5, color="#d62728")
a1.set_ylabel("distância da estação (m)"); a1.grid(alpha=.25)
a1.set_title("Distância (GNSS) e recepção ao longo do ensaio; faixa laranja = sem nenhum pacote")
W = 10000
tmax = max(todos)
xs, trs = [], []
marcos = sorted([(d["ms"], d["fcnt"]) for d in D])
for w0 in range(t0, tmax, W):
    m = [f for t, f in marcos if w0 <= t < w0 + W]
    pk = [p for p in P if w0 <= p["ms"] < w0 + W]
    env = ea.TCC_POR_DEVKIT * (max(m) - min(m) + 1) if m else None
    xs.append((w0 + W / 2 - t0) / 60000)
    trs.append(min(100, 100 * len(pk) / env) if env else 0)
a2.step(xs, trs, where="mid", color="#2ca02c")
a2.set_ylabel("TR em 10 s (%)"); a2.set_xlabel("tempo desde o início da gravação (min)"); a2.set_ylim(0, 105); a2.grid(alpha=.25)
fig.tight_layout(); fig.savefig(nome + "_linha_tempo.png", dpi=200); plt.close(fig)
print("figuras:", nome + "_rota.png", nome + "_linha_tempo.png")
for i, x in enumerate(paradas, 1):
    print(f"P{i}: t={x['tmin']:.1f} min, {x['dist']:.0f} m, {x['dur']:.0f} s, TR {x['tr']:.1f} %, RSSI {x['rssi']:.1f}, SNR {x['snr']:.1f}")
