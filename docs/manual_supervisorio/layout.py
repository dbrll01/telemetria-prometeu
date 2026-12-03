"""Layout do datasheet da TLM-1 (HTML impresso pelo Chrome): estilos, blocos de conteúdo e montagem do PDF.

Duas passagens: a primeira descobre a página de cada seção, a segunda imprime o sumário com os números. Cabeçalho e
rodapé entram por sobreposição (a capa fica sem eles). Requer Chrome e pymupdf. Fontes: Inter e JetBrains Mono (OFL).
"""
import os, re, subprocess, tempfile
import pymupdf

AQUI = os.path.dirname(os.path.abspath(__file__))
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
URL = "file:///" + AQUI.replace("\\", "/")

FONTES = "".join(f"@font-face{{font-family:Inter;font-weight:{w};src:url({URL}/fontes/inter-latin-{w}-normal.woff2)}}"
                 for w in (400, 600, 700, 800)) + \
    f"@font-face{{font-family:JBM;src:url({URL}/fontes/jetbrains-mono-latin-400-normal.woff2)}}"
CSS = FONTES + """
*{box-sizing:border-box} html{-webkit-print-color-adjust:exact}
body{margin:0;font:400 8.9pt/1.52 Inter,'Segoe UI','Segoe UI Symbol',sans-serif;color:#1a1a1a}
strong{font-weight:600} code{font:7.9pt JBM,Consolas,monospace} td code{font-size:7.5pt} p{margin:0 0 7pt}
h1{font-size:14.5pt;line-height:1.2;font-weight:700;margin:0 0 14pt;padding-bottom:8pt;border-bottom:.75pt solid #1a1a1a;break-before:page;display:flex;break-after:avoid}
h1 span{width:30pt;flex:none}
h2{font-size:10.6pt;font-weight:600;margin:20pt 0 8pt;break-after:avoid} h1+h2{margin-top:0}
h3{font-size:9.1pt;font-weight:600;margin:9pt 0 4pt;break-after:avoid}
ul,ol{margin:0 0 8pt;padding-left:14pt} li{margin:0 0 3pt;padding-left:1pt} ol{padding-left:16pt}
.c2{columns:2;column-gap:24pt} .c2 div{break-inside:avoid} .c2 h3{margin-top:0}
table{width:100%;border-collapse:collapse;font-size:8pt;line-height:1.5;margin:0 0 13pt}
caption{font-size:8.3pt;font-weight:600;padding:2pt 0 5pt;break-after:avoid}
th{background:#ececec;text-align:left;font-weight:600;border-top:.75pt solid #1a1a1a;border-bottom:.75pt solid #1a1a1a;padding:4.4pt 5.5pt}
td{border-bottom:.75pt solid #c7c7c7;padding:3.8pt 5.5pt;vertical-align:top} tr{break-inside:avoid} thead{display:table-header-group}
.nota{border:.75pt solid #8a8a8a;padding:6pt 9pt;font-size:8.2pt;margin:4pt 0 12pt;break-inside:avoid}
.pe{font-size:7.5pt;color:#444;margin:-7pt 0 12pt}
pre{font:7.9pt/1.55 JBM,Consolas,monospace;background:#f4f4f4;border-left:2pt solid #1a1a1a;padding:6pt 9pt;margin:0 0 9pt;white-space:pre-wrap;break-inside:avoid}
figure{margin:4pt 0 13pt;text-align:center;break-inside:avoid} figure img{display:block;margin:0 auto;border:.75pt solid #c7c7c7}
figcaption{font-size:8.3pt;font-weight:600;margin-top:6pt}
.mapa{position:relative} .mapa b{position:absolute;width:17pt;height:17pt;margin:-8.5pt;border-radius:50%;background:#111;color:#fff;border:1.5pt solid #fff;font:700 8pt/14pt Inter;text-align:center}
.leg{display:grid;grid-template-columns:1fr 1fr 1fr;gap:2pt 12pt;font-size:7.5pt;text-align:left;margin-top:6pt} .leg b{display:inline-block;width:14pt}
.chk{list-style:none;padding:0} .chk li::before{content:'';display:inline-block;width:7pt;height:7pt;border:.75pt solid #1a1a1a;margin-right:7pt;vertical-align:-.5pt}
.capa{height:244mm;position:relative}
.capa .t{display:flex;justify-content:space-between;font-size:7.5pt;letter-spacing:.05em;color:#333;border-bottom:.75pt solid #1a1a1a;padding-bottom:6pt}
.capa h6{font-size:44.5pt;font-weight:800;letter-spacing:-.02em;line-height:1.1;margin:72pt 0 4pt}
.capa .a{font-size:14.5pt;line-height:1.35} .capa .b{font-size:11.6pt;color:#555}
.capa .r{width:66pt;height:3pt;background:#1a1a1a;margin:24pt 0 18pt} .capa .d{font-size:9.2pt;color:#333} .capa .e{font-size:9.7pt;margin-top:8pt}
.capa img{display:block;width:360pt;margin:26pt auto 0;border:.75pt solid #c7c7c7}
.capa .f{position:absolute;bottom:0;left:0;right:0;border-top:.75pt solid #1a1a1a;padding-top:8pt;display:flex;justify-content:space-between;align-items:flex-end;font-size:8.2pt;color:#333}
.capa .f strong{display:block;font-size:15.5pt;font-weight:700;color:#1a1a1a;line-height:1.3}
.toc a{display:flex;color:#333;text-decoration:none;font-size:8.3pt;border-bottom:.75pt dotted #b5b5b5;padding:2.1pt 0 2.1pt 19pt}
.toc a i{font-style:normal;width:22pt} .toc a u{text-decoration:none;margin-left:auto}
.toc a.n1{font-weight:600;color:#1a1a1a;padding-left:0;margin-top:3pt}
svg text{font-family:Inter}
"""

_n = {"sec": 0, "tab": 0, "fig": 0, "h2": 0}
itens = []                                  # (nível, número, título) para o sumário


def fmt(t):
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)


def H1(t):
    _n.update(sec=_n["sec"] + 1, tab=0, fig=0, h2=0)
    itens.append((1, str(_n["sec"]), t))
    return f"<h1 id='s{_n['sec']}'><span>{_n['sec']}</span>{t}</h1>"


def H2(t):
    _n["h2"] += 1
    k = f"{_n['sec']}.{_n['h2']}"
    itens.append((2, k, t))
    return f"<h2 id='s{k.replace('.', '-')}'>{k} {t}</h2>"


def H3(t): return f"<h3>{t}</h3>"
def P(t): return f"<p>{fmt(t)}</p>"
def L(*i, tag="ul", c=""): return f"<{tag} class='{c}'>" + "".join(f"<li>{fmt(x)}</li>" for x in i) + f"</{tag}>"
def N(*i): return L(*i, tag="ol")
def NOTA(t, r="Nota"): return f"<div class='nota'><strong>{r}:</strong> {fmt(t)}</div>"
def PE(t): return f"<p class='pe'>Nota: {fmt(t)}</p>"
def COD(t): return f"<pre>{t}</pre>"


def T(titulo, cab, linhas, larg):
    _n["tab"] += 1
    return (f"<table><caption>Tabela {_n['sec']}-{_n['tab']}. {titulo}</caption><colgroup>"
            + "".join(f"<col style='width:{w}%'>" for w in larg) + "</colgroup><thead><tr>"
            + "".join(f"<th>{c}</th>" for c in cab) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{fmt(c)}</td>" for c in l) + "</tr>" for l in linhas) + "</tbody></table>")


def CAP(t):
    _n["fig"] += 1
    return f"<figcaption>Figura {_n['sec']}-{_n['fig']}. {t}</figcaption>"


def F(arq, t, w=100): return f"<figure><img src='{URL}/figuras/{arq}.png' style='width:{w}%'>{CAP(t)}</figure>"


def MAPA(arq, pts, t):
    """pts: (x px, y px, legenda) sobre uma figura de 1422 × 891 px."""
    b = "".join(f"<b style='left:{x/14.22:.2f}%;top:{y/8.91:.2f}%'>{i}</b>" for i, (x, y, _) in enumerate(pts, 1))
    g = "".join(f"<div><b>{i}</b>{l}</div>" for i, (_, _, l) in enumerate(pts, 1))
    return (f"<figure><div class='mapa'><img src='{URL}/figuras/{arq}.png' style='width:100%'>{b}</div>"
            f"<div class='leg'>{g}</div>{CAP(t)}</figure>")


def _imprimir(h, d, nome):
    f, p = os.path.join(d, nome + ".html"), os.path.join(d, nome + ".pdf")
    with open(f, "w", encoding="utf-8") as a:
        a.write(h)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={os.path.join(d, 'perfil')}",
                    "--allow-file-access-from-files", "--no-pdf-header-footer", "--virtual-time-budget=5000",
                    f"--print-to-pdf={p}", f], check=True, capture_output=True, timeout=120)
    with open(p, "rb") as a:
        return pymupdf.open("pdf", a.read())


def montar(saida, capa, corpo, titulo, assunto, cab_esq, cab_dir, rodape):
    def html(pag):
        toc = "".join(f"<a class='n{n}' href='#s{k.replace('.', '-')}'><i>{k}</i>{t}<u>{pag.get(k, 0)}</u></a>" for n, k, t in itens)
        return (f"<!doctype html><html lang='pt-BR'><meta charset='utf-8'><title>{titulo}</title>"
                f"<style>@page{{size:A4;margin:24mm 18mm 22mm}}{CSS}</style>{capa}<h1>Conteúdo</h1>"
                f"<div class='toc'>{toc}</div>{corpo}</html>")

    def paginas(doc):
        l = sorted((x for x in doc[1].get_links() if x["kind"] in (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED)),
                   key=lambda x: x["from"].y0)
        assert len(l) == len(itens), (len(l), len(itens))
        return {k: x["page"] + 1 for (_, k, _), x in zip(itens, l)}

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        pag = paginas(_imprimir(html({}), d, "p1"))
        doc = _imprimir(html(pag), d, "p2")
        assert paginas(doc) == pag
        n = len(doc)
        folhas = "".join("<section>" + ("" if i == 0 else
                         f"<div class=c><span>{cab_esq}</span><span>{cab_dir}</span></div>"
                         f"<div class=r><span>{rodape}</span><span>{i+1} / {n}</span></div>") + "</section>" for i in range(n))
        sob = _imprimir("<!doctype html><meta charset=utf-8><style>@page{size:A4;margin:0}" + FONTES +
                        "body{margin:0;font:5.6pt/1.2 Inter;color:#333}section{height:296.9mm;position:relative;break-after:page;overflow:hidden}"
                        "section:last-child{break-after:auto}b{font-weight:600}div{position:absolute;left:18mm;right:18mm;display:flex;justify-content:space-between}"
                        ".c{top:40.5pt}.r{top:792.8pt;border-top:.75pt solid #999;padding-top:4pt}</style>" + folhas, d, "cab")
        assert len(sob) == n, (len(sob), n)
        for i in range(1, n):
            doc[i].show_pdf_page(doc[i].rect, sob, i)
        doc.set_toc([[a, f"{k} {t}", pag[k]] for a, k, t in itens])
        doc.set_metadata({"title": titulo, "author": "Daniel Brasileiro", "subject": assunto})
        doc.save(saida, garbage=4, deflate=True)
    print(f"salvo {saida}: {n} páginas")
