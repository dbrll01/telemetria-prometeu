"""Desloca as coordenadas GPS dos ensaios para um referencial fictício, preservando as distâncias.

Uso: python ferramentas/anonimizar_coordenadas.py <pasta da cópia a publicar>

A estação de solo passa a ficar em (0°, 0°). Cada ponto é convertido em metros a leste e ao norte da estação
(projeção equiretangular local) e reconvertido em graus no equador, onde 1e-7 grau vale o mesmo nos dois eixos.
As distâncias à estação mudam menos de 0,1 % no raio do ensaio, e os scripts de análise continuam funcionando.
A posição real da estação é lida do próprio banco do ensaio e não fica gravada em lugar nenhum.

Arquivos tratados:
  estacao_solo_robocore/ensaios/alcance_*.csv   linhas D (lat_e7, lon_e7)
  estacao_solo_robocore/ensaios/ensaios_alcance.db   ensaio.estacao_lat/lon, pacote.lat/lon
  dados/supervisorio/telemetria.db   voo_quadro.lat_e7/lon_e7
"""
import glob, math, os, sqlite3, sys

PASTA = sys.argv[1]
DB_ALC = os.path.join(PASTA, "estacao_solo_robocore", "ensaios", "ensaios_alcance.db")
DB_SUP = os.path.join(PASTA, "dados", "supervisorio", "telemetria.db")

c = sqlite3.connect(DB_ALC)
LAT0, LON0 = c.execute("SELECT estacao_lat, estacao_lon FROM ensaio WHERE estacao_lat <> 0 LIMIT 1").fetchone()
K = math.cos(math.radians(LAT0))


def novo(lat, lon):
    """(lat, lon) reais em graus -> fictícios em graus, com a estação em (0, 0)."""
    return lat - LAT0, (lon - LON0) * K


def novo_e7(lat_e7, lon_e7):
    if lat_e7 == 0 and lon_e7 == 0:
        return 0, 0
    la, lo = novo(lat_e7 / 1e7, lon_e7 / 1e7)
    return round(la * 1e7), round(lo * 1e7)


# banco do ensaio de alcance
n = 0
for rowid, lat, lon in c.execute("SELECT rowid, lat, lon FROM pacote WHERE lat IS NOT NULL AND lat <> 0").fetchall():
    la, lo = novo(lat, lon)
    c.execute("UPDATE pacote SET lat = ?, lon = ? WHERE rowid = ?", (la, lo, rowid))
    n += 1
c.execute("UPDATE ensaio SET estacao_lat = 0, estacao_lon = 0")
c.commit()
c.execute("VACUUM")
c.close()
print(f"{DB_ALC}: {n} pacotes")

# CSV brutos do receptor: D,ms,fcnt,rssi,snr,seq,lat_e7,lon_e7,gnss,alt_baro_cm,flags (depois de pc_ms)
for arq in glob.glob(os.path.join(PASTA, "estacao_solo_robocore", "ensaios", "alcance_*.csv")):
    linhas, n = [], 0
    with open(arq, encoding="utf-8") as f:
        for l in f.read().splitlines():
            p = l.split(",")
            if len(p) >= 12 and p[1] == "D":
                try:
                    la, lo = novo_e7(int(p[7]), int(p[8]))
                    p[7], p[8] = str(la), str(lo)
                    n += 1
                except ValueError:
                    pass
            linhas.append(",".join(p))
    with open(arq, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(linhas) + "\n")
    print(f"{arq}: {n} linhas D")

# banco do supervisório
if os.path.exists(DB_SUP):
    c = sqlite3.connect(DB_SUP)
    rows = c.execute("SELECT rowid, lat_e7, lon_e7 FROM voo_quadro WHERE lat_e7 <> 0 OR lon_e7 <> 0").fetchall()
    for rowid, la, lo in rows:
        la2, lo2 = novo_e7(la, lo)
        c.execute("UPDATE voo_quadro SET lat_e7 = ?, lon_e7 = ? WHERE rowid = ?", (la2, lo2, rowid))
    c.commit()
    c.execute("VACUUM")
    c.close()
    print(f"{DB_SUP}: {len(rows)} quadros")
