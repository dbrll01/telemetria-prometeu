"""Monta TCC_Telemetria_LoRa_Daniel_Brasileiro_v2.docx a partir do preliminar (que fica intacto).

Edita uma cópia preservando a formatação do preliminar (Arial, 1,5, recuo, legendas Arial 10).
Marcação no texto: *itálico* e **negrito**. Trechos entre colchetes [ ] são lacunas que dependem
do ensaio de alcance em campo ou de dados que só o autor tem.
"""
import copy, os, re
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
SRC = os.path.join(os.environ["USERPROFILE"], "Downloads", "TCC_Telemetria_LoRa_Daniel_Brasileiro.docx")
OUT = os.path.join(RAIZ, "TCC_Telemetria_LoRa_Daniel_Brasileiro_v3.docx")   # v3: revisão do orientador
FIG = os.path.join(AQUI, "figuras")

d = docx.Document(SRC)
body = d._body


# ---------------------------------------------------------------- utilidades
def fp(prefixo):
    for p in d.paragraphs:
        if p.text.strip().startswith(prefixo):
            return p
    raise KeyError(prefixo)


def rpr_de(p):
    for r in p.runs:
        rp = r._r.find(qn("w:rPr"))
        if rp is not None:
            rp = copy.deepcopy(rp)
            for tag in ("w:b", "w:bCs", "w:i", "w:iCs", "w:highlight"):
                for e in rp.findall(qn(tag)):
                    rp.remove(e)
            return rp
    return None


def preencher(p, texto, rpr=None, negrito=False):
    if rpr is None:
        rpr = rpr_de(p)
    for r in list(p._p):
        if r.tag != qn("w:pPr"):
            p._p.remove(r)
    for parte in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]*]{15,}\])", texto):
        if not parte:
            continue
        b = parte.startswith("**")
        i = not b and parte.startswith("*") and len(parte) > 1
        lac = parte.startswith("[") and parte.endswith("]") and " " in parte
        t = parte[2:-2] if b else parte[1:-1] if i else parte
        run = p.add_run(t)
        if lac:
            run.font.highlight_color = 7                       # amarelo: lacuna a preencher
        if rpr is not None:
            run._r.insert(0, copy.deepcopy(rpr))
        if b or negrito:
            run.bold = True
        if i:
            run.italic = True
    return p


def depois(modelo, texto, apos, negrito=False):
    """Novo parágrafo com a formatação de `modelo`, inserido logo após o elemento `apos`."""
    novo = copy.deepcopy(modelo._p)
    for e in list(novo):
        if e.tag != qn("w:pPr"):
            novo.remove(e)
    apos.addnext(novo)
    p = Paragraph(novo, body)
    preencher(p, texto, rpr_de(modelo), negrito or modelo in (M_H1, M_H2))
    return p


def el(x):
    return x._p if hasattr(x, "_p") else x._tbl if hasattr(x, "_tbl") else x


def sequencia(apos, itens):
    """itens: lista de (modelo, texto) ou callables(apos)->elemento. Devolve o último elemento."""
    cur = el(apos)
    for it in itens:
        if callable(it):
            cur = el(it(cur))
        else:
            modelo, texto = it[0], it[1]
            cur = el(depois(modelo, texto, cur, negrito=len(it) > 2 and it[2]))
    return cur


# modelos de formatação tirados do próprio preliminar
M_TXT = fp("Foguetes experimentais desenvolvidos")
M_H1 = fp("3 METODOLOGIA")
M_H2 = fp("3.2 Projeto eletrônico")
M_CAP_TAB = fp("Tabela 1 –")
M_FONTE_TAB = fp("Fonte: Elaborado pelo autor (2026), com sensibilidade")
M_CAP_FIG = fp("Figura 1 –")
M_FONTE_FIG = Paragraph(M_CAP_FIG._p.getnext(), body)
M_CAP_QUADRO = fp("Quadro 2 –")
M_FONTE_QUADRO = Paragraph(M_CAP_QUADRO._p.getnext(), body)
M_EQ = fp("TR = 100")
M_REF = fp("AUGUSTIN")
M_IMG = next(p for p in d.paragraphs if p._p.findall(".//" + qn("w:drawing")))
# Figura 1: diagrama refeito (STM32F411CEU6, placa de 2 camadas); mesma largura da figura original
_ext = M_IMG._p.find(".//" + qn("wp:extent"))
_cx = int(_ext.get("cx"))
for _e in list(M_IMG._p):
    if _e.tag != qn("w:pPr"):
        M_IMG._p.remove(_e)
M_IMG.add_run().add_picture(os.path.join(FIG, "fig1_diagrama_blocos.png"), width=_cx)
M_TAB = d.tables[6]                                    # Tabela 3: bordas e larguras do preliminar
_c0 = M_TAB.cell(0, 0).paragraphs[0]
RPR_CEL = rpr_de(_c0)
PPR_CEL = copy.deepcopy(_c0._p.find(qn("w:pPr")))


def tabela(linhas, apos, larguras_cm=None, alinhar_esq=(0,)):
    t = d.add_table(rows=len(linhas), cols=len(linhas[0]))
    tbl = t._tbl
    tbl.remove(tbl.tblPr)
    tbl.insert(0, copy.deepcopy(M_TAB._tbl.tblPr))
    for i, linha in enumerate(linhas):
        for j, val in enumerate(linha):
            c = t.cell(i, j)
            p = c.paragraphs[0]
            if PPR_CEL is not None:
                old = p._p.find(qn("w:pPr"))
                if old is not None:
                    p._p.remove(old)
                p._p.insert(0, copy.deepcopy(PPR_CEL))
            preencher(p, val, RPR_CEL, negrito=(i == 0))
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j in alinhar_esq and i > 0 else WD_ALIGN_PARAGRAPH.CENTER
            if larguras_cm:
                c.width = Cm(larguras_cm[j])
    el(apos).addnext(tbl)
    return t


def figura(apos, arquivos, larg_cm, legenda, fonte):
    p = depois(M_IMG, "", el(apos))
    for k, a in enumerate(arquivos):
        if k:
            p.add_run("  ")
        p.add_run().add_picture(a, width=Cm(larg_cm))
    c = depois(M_CAP_FIG, legenda, p._p)
    return depois(M_FONTE_FIG, fonte, c._p)


def trocar(prefixo, texto):
    return preencher(fp(prefixo), texto)


# ---------------------------------------------------------------- Resumo e Abstract
RESUMO_PT = (
    "Este trabalho apresenta o projeto e a validação de um sistema embarcado de telemetria para foguetes experimentais, "
    "com comunicação LoRa ponto a ponto entre a unidade de voo e uma estação de solo. A unidade é concebida em torno do "
    "microcontrolador STM32F411CEU6 e integra unidade de medição inercial de nove eixos (ICM-20948), barômetro (BMP388), "
    "sensor de temperatura (TMP117), receptor GNSS (NEO-M8N), memória flash de 64 Mbit e transceptor SX1276 em 915 MHz. "
    "A pesquisa é aplicada e compreende definição de requisitos, projeto no KiCad de uma placa de duas camadas com "
    "50 × 40 mm, dimensionamento analítico, implementação do *firmware* em um protótipo de bancada e ensaios. Para o "
    "quadro de 57 bytes, o tempo no ar calculado em SF7 é de 108 ms, valor confirmado no protótipo, o que limita o envio a "
    "cerca de nove pacotes por segundo. Em bancada, o enlace recebeu 99,7 % dos 600 pacotes enviados, com RSSI médio de "
    "−29,8 dBm. A detecção das fases de voo foi validada por simulação *software-in-the-loop* e *hardware-in-the-loop* "
    "com três registros de voo reais de terceiros: decolagem, apogeu e pouso foram detectados em todos os casos, com "
    "apogeu a menos de 0,5 m do registrado. Em campo, em área urbana, houve recepção até 583 m. "
    "A placa definitiva ainda não foi fabricada e o sistema não foi lançado; os requisitos de processamento, enlace "
    "e detecção de fases foram atendidos no protótipo e em simulação, e os demais dependem da placa definitiva.")
RESUMO_EN = (
    "This work presents the design and validation of an embedded telemetry system for experimental rockets, with "
    "point-to-point LoRa communication between the flight unit and a ground station. The unit is built around the "
    "STM32F411CEU6 microcontroller and integrates a nine-axis inertial measurement unit (ICM-20948), a barometer (BMP388), "
    "a temperature sensor (TMP117), a GNSS receiver (NEO-M8N), a 64 Mbit flash memory and an SX1276 transceiver at "
    "915 MHz. The research is applied and comprises requirement definition, the KiCad design of a two-layer 50 × 40 mm "
    "board, sizing analyses, firmware implementation on a bench prototype and tests. For the 57-byte frame, the computed "
    "time on air at SF7 is 108 ms, a value confirmed on the prototype, which limits transmission to about nine packets per "
    "second. In bench tests, the link delivered 99.7% of 600 packets, with a mean RSSI of −29.8 dBm. Flight-phase "
    "detection was validated by software-in-the-loop and hardware-in-the-loop simulation with three real third-party "
    "flight logs: lift-off, apogee and landing were detected in all cases, with the apogee within 0.5 m of the logged "
    "value. In an urban field test, packets were received up to 583 m. The final board has "
    "not yet been manufactured and the system has not flown; the processing, link and flight-phase requirements were met "
    "on the prototype and in simulation, and the others depend on the final board.")
for _pref, _txt in (("Este trabalho apresenta o projeto", RESUMO_PT), ("This work presents", RESUMO_EN)):
    _n = len(re.sub(r"[*]", "", _txt).split())
    assert _n <= 250, (_pref, _n)
    print(f"resumo '{_pref[:20]}': {_n} palavras")
    _p = trocar(_pref, _txt)
    for _r in _p.runs:                                   # template 1.1 b: Arial 12, espaçamento simples
        _r.font.name = "Arial"
        _r.font.size = Pt(12)
    _p.paragraph_format.line_spacing = 1.0

# ---------------------------------------------------------------- Introdução
trocar("b) desenvolver no KiCad", "b) desenvolver no KiCad o leiaute de uma PCB compacta de duas camadas, com componentes em uma única face;")
trocar("d) definir o quadro de dados", "d) definir o quadro de dados e implementar o firmware de aquisição e transmissão em um protótipo de bancada;")
e_ = trocar("e) estabelecer e aplicar", "e) estabelecer e aplicar um protocolo de ensaio do enlace LoRa;")
depois(e_, "f) validar a lógica de detecção das fases de voo por simulação *software-in-the-loop* (SIL) e *hardware-in-the-loop* (HIL).", e_._p)
trocar("A PCB definitiva ainda não foi fabricada", (
    "A PCB definitiva ainda não foi fabricada e o sistema ainda não foi lançado. Por isso, os resultados apresentados "
    "distinguem o que decorre do projeto e de cálculos baseados nas folhas de dados, o que foi medido no protótipo de "
    "bancada e o que foi obtido por simulação com registros de voo de terceiros. Os Apêndices A, B e C reúnem os ensaios complementares, a matriz de verificação dos requisitos e os problemas resolvidos no desenvolvimento."))

# ---------------------------------------------------------------- 3 Metodologia
trocar("A pesquisa é aplicada", (
    "A pesquisa é aplicada, pois busca gerar conhecimento para a solução de um problema prático, e tem caráter exploratório "
    "e descritivo (Gil, 2017; Prodanov; Freitas, 2013). Trata-se de desenvolvimento tecnológico com validação experimental: "
    "o projeto eletrônico e as análises de dimensionamento são produtos do trabalho, e a etapa experimental, de abordagem "
    "quantitativa, compreende o ensaio do enlace LoRa e a validação do firmware em um protótipo de bancada, por medição e "
    "por simulação. O desenvolvimento seguiu oito etapas: revisão bibliográfica e documental; definição de requisitos; "
    "seleção de componentes; projeto no KiCad; dimensionamento analítico; implementação do firmware no protótipo; ensaio do "
    "enlace; e validação por SIL e HIL. A pesquisa não envolve seres humanos nem animais; as imagens são de autoria "
    "própria, e os registros de voo usados na simulação são públicos e citados como dados de terceiros. Os arquivos do "
    "projeto no KiCad, o código do *firmware* e os dados dos ensaios estão disponíveis em repositório público "
    "(Brasileiro, 2026)."))
q2 = d.tables[1]
for r in q2.rows:
    if r.cells[0].text.startswith("RQ5"):
        preencher(r.cells[1].paragraphs[0], "STM32F411CEU6, núcleo Cortex-M4 com unidade de ponto flutuante, até 100 MHz (STMicroelectronics, 2024)")
    if r.cells[0].text.startswith("RQ9"):
        preencher(r.cells[1].paragraphs[0], "PCB de duas camadas com 50 × 40 mm e componentes em uma única face")

trocar("A Figura 1 apresenta a arquitetura", (
    "A Figura 1 apresenta a arquitetura. O microcontrolador comunica-se com os sensores pelo barramento serial I²C (do "
    "inglês *inter-integrated circuit*), com o receptor GNSS por UART (do inglês *universal asynchronous "
    "receiver-transmitter*) e com a memória e o transceptor pelo barramento SPI (do inglês *serial peripheral interface*). "
    "A bateria alimenta o conversor *buck-boost*, que mantém a tensão de 3,3 V tanto com a bateria carregada quanto próxima "
    "da descarga."))
trocar("O esquemático e o leiaute foram desenvolvidos", (
    "O leiaute foi desenvolvido no KiCad 7 (Figura 2), direto no editor de placas, sem esquemático. Uma primeira versão previa quatro camadas e "
    "35 × 45 mm; como otimização de engenharia, a versão final (v2.0) passou a ter duas camadas, com 50 × 40 mm, laminado "
    "FR-4 de 1,6 mm, cobre de 1 oz e todos os componentes em uma única face. A redução de camadas e a montagem em uma só face "
    "diminuem o custo de fabricação e permitem a montagem automatizada em uma única etapa, ao custo de uma área maior. As duas "
    "faces recebem planos de terra (GND, do inglês *ground*) costurados por vias, o que mantém um caminho de retorno contínuo sob as trilhas. O "
    "transceptor (módulo RFM95W, baseado no SX1276) e o receptor GNSS levam suas antenas a conectores U.FL independentes, e "
    "a entrada GNSS alimenta antena ativa por *bias-tee*. A IMU opera com entrada e saída de 1,8 V, com regulador próprio e "
    "conversores de nível no barramento I²C, e a entrada USB-C (do inglês *universal serial bus*, conector tipo C) tem "
    "proteção contra descargas eletrostáticas. A USB-C e a "
    "bateria são combinadas por diodos Schottky, que também protegem contra inversão da bateria; a placa não carrega a "
    "bateria, carregada externamente, nem mede sua tensão, o que fica para a próxima revisão. O resultado da "
    "verificação de regras de projeto (DRC, do inglês *design rules check*) do leiaute está na subseção 4.1."))
# Figura 2: troca o quadro reservado pelo leiaute real
f2tab = d.tables[2]._tbl
ant = f2tab.getprevious()
f2tab.getparent().remove(f2tab)
pimg = depois(M_IMG, "", ant)
pimg.add_run().add_picture(os.path.join(FIG, "fig2_pcb_topo.png"), width=Cm(6.6))
pimg.add_run("  ")
pimg.add_run().add_picture(os.path.join(FIG, "fig2_pcb_vista_3D.png"), width=Cm(6.6))
trocar("Figura 2 –", "Figura 2 – Leiaute da placa v2.0: face superior (a) e vista 3D (b)")
preencher(Paragraph(fp("Figura 2 –")._p.getnext(), body), "Fonte: Elaborado pelo autor (2026), no KiCad 7.")

# 3.3: firmware implementado
_f3img = fp("Figura 3 –")._p.getprevious()
for _ext in _f3img.findall(".//" + qn("wp:extent")) + _f3img.findall(".//" + qn("a:ext")):
    _ext.set("cx", str(int(int(_ext.get("cx")) * 0.85)))
    _ext.set("cy", str(int(int(_ext.get("cy")) * 0.85)))
f3fonte = Paragraph(fp("Figura 3 –")._p.getnext(), body)
depois(M_TXT, (
    "O firmware foi implementado em linguagem C, sem sistema operacional e sem bibliotecas de abstração de hardware, e "
    "executado em um protótipo de bancada com o mesmo microcontrolador (placa WeAct Black Pill, STM32F411CEU6 a 96 MHz), "
    "barômetro BMP280, receptor NEO-6M e módulo SX1276. No protótipo, a aquisição ocorre a 25 Hz, limite do BMP280 com "
    "sobreamostragem de 16 vezes; na placa definitiva, o BMP388 permite a taxa de 50 Hz adotada no projeto (subseções 3.4 e "
    "4.3). O CRC-16 do quadro (polinômio 0x1021, valor inicial 0xFFFF) cobre os bytes 0 a 54. Um *watchdog* independente reinicia o sistema em caso de travamento, e o estado de voo, a pressão de referência "
    "e o contador de quadros ficam em registradores de *backup*, que sobrevivem à reinicialização. O protótipo não tem memória "
    "flash, de modo que o registro local fica para a placa definitiva. Para depuração, o firmware oferece uma porta serial "
    "virtual pela USB, com o estado dos sensores e comandos de diagnóstico."), f3fonte._p)

# 3.5: protocolo com as plataformas reais (bancada e campo)
trocar("O ensaio utiliza", (
    "O ensaio utiliza, como transmissor, o protótipo de bancada descrito na subseção 3.3, com o mesmo quadro de 57 bytes "
    "previsto para a unidade de voo, e, como receptor, a placa IoT DevKit LoRaWAN (RoboCore), com módulo SMW-SX1276M0 e antena "
    "integrada, ligada a um computador pela USB. A configuração é a prevista para a unidade de voo: frequência de 915,2 MHz, "
    "BW de 125 kHz, SF7, CR de 4/5, preâmbulo de oito símbolos, palavra de sincronismo 0x12 e potência de +17 dBm. O ensaio "
    "tem duas etapas. Em bancada, com transmissor e receptor a cerca de 1 m, o transmissor envia continuamente e o receptor "
    "opera no modo de teste de rádio do módulo, que informa o RSSI e a SNR de cada pacote válido e sinaliza com um evento de "
    "erro cada pacote com CRC da camada física inválido, contado como corrompido. Fixam-se 200 pacotes "
    "por repetição e três repetições. Como o módulo não entrega o conteúdo dos pacotes, os enviados não são contados: são "
    "estimados pela taxa de transmissão medida no protótipo, de 9,26 pacotes por segundo, multiplicada pela duração da "
    "janela, com incerteza de ±1 pacote, o que é uma limitação desse ensaio. O módulo informa a SNR em quartos de decibel; "
    "os valores apresentados foram convertidos para decibel."))
trocar("O transmissor registra", (
    "Em campo, o transmissor é levado em um automóvel por um percurso urbano planejado até cerca de 2 km da estação de solo, "
    "com paradas em distâncias crescentes. Como o módulo receptor não entrega o conteúdo de pacotes LoRa sem a camada LoRaWAN, o firmware "
    "intercala, a cada segundo, um pacote com o quadro encapsulado em LoRaWAN, que o módulo decodifica, e três pacotes LoRa "
    "com o quadro de 57 bytes, com 250 ms entre pacotes e a mesma configuração de rádio. O pacote encapsulado informa a "
    "posição GNSS do transmissor e um contador de pacotes: entre dois pacotes encapsulados recebidos com contadores a e b, "
    "foram enviados 3(b − a) pacotes de 57 bytes. A distância de cada pacote é interpolada no tempo entre as posições "
    "recebidas e medida até a posição da estação. Registram-se a altura e a orientação das antenas, a existência de linha de "
    "visada e os obstáculos, e cada ensaio gera um arquivo CSV (do inglês *comma-separated values*) com o instante, o RSSI e a "
    "SNR de cada pacote. A taxa de recepção (TR) é calculada pela Equação (9), em que Nrec é o número de pacotes de 57 bytes válidos "
    "recebidos e Nenv é o número de pacotes enviados no mesmo intervalo; a perda de pacotes corresponde a 100 − TR."))

# 3.6 nova: SIL e HIL
sequencia(M_EQ, [
    (M_H2, "3.6 Validação por simulação SIL e HIL"),
    (M_TXT, "Como o sistema ainda não foi lançado, a lógica embarcada de detecção das fases de voo foi verificada por simulação "
            "em duas etapas: *software-in-the-loop* (SIL), em que o algoritmo do firmware é executado em computador, e "
            "*hardware-in-the-loop* (HIL), em que o próprio protótipo processa medidas de voo injetadas no lugar dos sensores. "
            "Foram utilizados três registros de voo reais (identificadores 3041, 3056 e 3057) do foguete *30 Payloader II*, "
            "um *kit* comercial Estes Payloader II de um estágio construído por Bernard, "
            "obtidos por um altímetro comercial BECs Nano e disponibilizados publicamente na plataforma *Altimeter Cloud* "
            "(Altimeter Cloud, [20--]). Os registros não são voos do sistema aqui proposto; eles fornecem perfis realistas de "
            "pressão, aceleração e velocidade angular, com apogeus de 139,7 m, 220,5 m e 246,3 m."),
    (M_TXT, "Cada registro foi reamostrado a 25 Hz, taxa de aquisição do protótipo, e convertido às unidades dos sensores "
            "embarcados, com repouso acrescentado no início e no fim; a preparação dos dados está detalhada no Apêndice A."),
    (M_TXT, "Na etapa HIL, as amostras foram gravadas na memória de programa do protótipo e reproduzidas a 25 Hz por um comando "
            "enviado pela USB. Durante a reprodução, a pressão e as medidas inerciais substituem as leituras do barômetro e da "
            "IMU, enquanto a temperatura e o GNSS continuam reais. Os demais blocos do firmware operam sem alteração: cálculo "
            "da altitude, critérios das fases de voo, montagem e CRC do quadro e transmissão. Os critérios são: decolagem com "
            "altitude acima de 20 m ou aceleração acima de 3 g por três amostras; apogeu com altitude 5 m abaixo da máxima por "
            "três amostras; e pouso com variação inferior a 2 m por 5 s. Os quadros simulados recebem uma marca no campo do "
            "magnetômetro, com valor fora do fundo de escala do sensor, que os distingue de medidas reais. Nesse ensaio, os "
            "quadros foram transmitidos com encapsulamento LoRaWAN, exigido pelo firmware do módulo receptor, e gravados pelo "
            "programa supervisório da estação de solo, desenvolvido pelo autor em C# com a interface *Windows Presentation Foundation*, que lê os quadros pela porta serial, "
            "confere o CRC-16, grava as sessões em banco SQLite e mostra as grandezas e a fase de voo em gráficos."),
    (M_TXT, "A etapa SIL corresponde ao modelo digital de Kritzinger et al. (2018), sem troca automática de dados com o objeto "
            "físico; compará-la ao HIL verifica se o modelo reproduz o hardware, primeiro passo para uma sombra digital, "
            "alimentada pela telemetria, e para um gêmeo digital, com dados nos dois sentidos."),
])

# ---------------------------------------------------------------- 4 Resultados
trocar("O principal produto do trabalho", (
    "O principal produto do trabalho é o projeto eletrônico completo da unidade embarcada, apresentado nas Figuras 1 e 2: "
    "uma PCB de duas camadas, com 50 × 40 mm e componentes em uma única face, que integra em uma única placa processamento, "
    "sensoriamento, registro, comunicação e alimentação. A verificação de regras de projeto do leiaute (KiCad 7) não apontou "
    "erros nem conexões pendentes; os 83 avisos restantes não têm efeito elétrico (66 de biblioteca de *footprints* não "
    "configurada no computador que gerou o relatório e 17 de serigrafia). Como a v2.0 foi desenhada direto no leiaute, sem "
    "esquemático, não há verificação de regras elétricas (ERC, do inglês *electrical rules check*); em seu lugar, a lista de "
    "conexões do leiaute foi conferida por *script*: nenhuma das 41 redes tem terminal único, e todos os pinos de alimentação "
    "e terra estão ligados. Essas verificações confirmam a "
    "conformidade do desenho com as regras configuradas; o funcionamento elétrico da placa depende da fabricação, montagem e "
    "ensaio, que não fazem parte desta etapa."))
p_ = fp("Mesmo no cenário mais exigente")
preencher(p_, p_.text.replace("autonomia estimada de 7,0 h", "autonomia estimada de 6,6 h") +
          " Esses valores ainda não foram medidos (seção 5).")
# Tabela 2 recalculada com o STM32F411 a 96 MHz e a queda no diodo da bateria (mesmo método do memorial de cálculo)
_t2 = next(t for t in d.tables if t.cell(0, 0).text.startswith("Cenário"))
for _l, _v in zip(_t2.rows[1:] if isinstance(_t2.rows, list) else list(_t2.rows)[1:],
                  (("94,4", "380", "6,6"), ("66,2", "266", "9,4"), ("77,8", "313", "8,0"))):
    for _c, _x in zip(_l.cells[3:], _v):
        _rr = _c.paragraphs[0].runs
        _rr[0].text = _x
        for _r in _rr[1:]: _r.text = ""

trocar("A Tabela 3 apresenta os resultados", (
    "A Tabela 3 apresenta os resultados do ensaio (subseção 3.5), realizado em 26 de novembro de 2026: em bancada, em "
    "ambiente interno e sem obstáculos; em campo, em área urbana, com a estação de solo dentro de uma residência "
    "e o transmissor no interior de um automóvel, alimentado por bateria; as distâncias da Tabela 3 são as das paradas, "
    "medidas pela posição GNSS do transmissor, e cada parada durou de 65 s a 257 s. A antena da estação ficou a cerca de "
    "1 m do piso e a do transmissor a cerca de 1 m do solo; em nenhuma parada houve linha de visada, com casas e muros "
    "entre as antenas."))
t3 = next(t for t in d.tables if t.cell(0, 0).text.startswith("Distância (m)"))
_ant3 = t3._tbl.getprevious()
t3._tbl.getparent().remove(t3._tbl)
tabela([["Distância (m)", "SF", "Enviados", "Recebidos válidos", "TR (%)", "RSSI médio (dBm)", "SNR médio (dB)"],
        ["1 (bancada)", "7", "600", "598", "99,7", "−29,8", "6,7"],
        ["5 (campo)", "7", "771", "764", "99,1", "−57,7", "6,5"],
        ["257", "7", "198", "145", "73,2", "−124,9", "−8,2"],
        ["297", "7", "195", "194", "99,5", "−111,7", "2,5"],
        ["414", "7", "402", "392", "97,5", "−111,1", "3,0"],
        ["563", "7", "267", "212", "79,4", "−122,7", "−6,6"]], _ant3, [2.6, 1.0, 2.0, 2.4, 1.8, 3.1, 3.1])
trocar("Fonte: Elaborado pelo autor (2026). Valores médios", (
    "Fonte: Elaborado pelo autor (2026). Bancada: três repetições de 200 pacotes, com TR de 99,0 %, 100 % e 100 %. Campo: "
    "paradas de 65 s a 257 s; enviados contados pelo contador dos pacotes encapsulados (subseção 3.5)."))
trocar("[Discutir os resultados", (
    "Em bancada, a taxa de recepção foi de 99,7 %, com um pacote corrompido em 600, identificado pelo evento de erro de CRC "
    "da camada física informado pelo módulo receptor; a diferença de um pacote em uma das "
    "repetições está dentro da incerteza de ±1 pacote da contagem por janela. O RSSI de −29,8 dBm fica 93 dB acima da "
    "sensibilidade de −123 dBm em SF7 (Tabela 1), e a SNR de 6,7 dB fica 14,2 dB acima do limite de demodulação de −7,5 dB, "
    "com pequena dispersão (Apêndice A). Essa margem mostra que a configuração de rádio está correta de ponta a ponta, mas não "
    "permite estimar o alcance, que depende do ambiente e da zona de Fresnel (subseção 4.2)."))
_disc = fp("Em bancada, a taxa de recepção foi de 99,7")
sequencia(_disc, [
    (M_TXT, "Em campo, a taxa de recepção não caiu de forma monótona com a distância (Tabela 3 e Figura 4): ficou acima de 97 % "
            "a 297 m e a 414 m, mas foi de 73,2 % a 257 m e de 79,4 % a 563 m. Nas duas paradas com mais perdas, o RSSI médio, "
            "de −124,9 dBm e −122,7 dBm, e a SNR, de −8,2 dB e −6,6 dB, ficaram no limite de demodulação de SF7, enquanto nas "
            "demais o RSSI ficou perto de −111 dBm, com cerca de 10 dB de margem. A partir de 150 m, o RSSI ficou entre −100 dBm "
            "e −130 dBm, muito abaixo do previsto em espaço livre, o que indica que a obstrução do percurso por edificações, a "
            "antena da estação dentro da residência e o transmissor no interior do automóvel pesaram mais que a distância. O "
            "último pacote foi recebido a 583 m, seguido de cerca de 110 s sem recepção, em que a distância não foi medida; "
            "com metade desse intervalo à maior velocidade observada, o automóvel não passou de cerca de 760 m, abaixo dos "
            "2 km planejados, porque o traçado das ruas do bairro não permitiu maior afastamento da estação. A recepção cessou pela obstrução, e não pela distância."),
    (M_TXT, "Os alcances relatados por Silva et al. (2025), de 1 km em campo aberto, e por Marmirolli (2026), com perda inferior "
            "a 5 % a 500 m, foram obtidos em condições mais favoráveis que as deste ensaio, junto ao solo e em área urbana; em "
            "voo, a elevação do foguete tende a liberar a primeira zona de Fresnel (subseção 4.2)."),
    lambda a: figura(a, [os.path.join(RAIZ, "estacao_solo_robocore", "ensaios", "alcance_20261126_145747_rssi_pacotes.png")], 10,
                     "Figura 4 – RSSI de cada pacote de 57 bytes recebido no ensaio de campo, em função da distância à estação",
                     "Fonte: Elaborada pelo autor (2026). A linha pontilhada indica a sensibilidade de −123 dBm em SF7."),
])

ancora = fp("Esses resultados caracterizam o enlace")
_ant_anc = ancora._p.getprevious()
ancora._p.getparent().remove(ancora._p)          # repetia as limitações 1 e 4 da seção 5
fim = sequencia(_ant_anc, [
    (M_H2, "4.5 Validação do firmware no protótipo"),
    (M_TXT, "O tempo no ar medido no protótipo, de 108 ms em SF7, coincide com o calculado (107,8 ms), e a taxa de envio medida, "
            "de 9,26 pacotes por segundo, confirma que o envio fica limitado pelo tempo no ar; o tempo no ar foi medido pelo firmware entre o comando de "
            "transmissão e a interrupção de fim de transmissão, com resolução de 1 ms. Ao longo de cerca de "
            "47 minutos de operação contínua, o protótipo transmitiu mais de 26 mil quadros sem reinicialização do rádio nem "
            "erro no barramento I²C."),
    (M_TXT, "Em repouso, a altitude barométrica teve desvio-padrão de 0,31 m e deriva de cerca de 4 m em 45 minutos, pela "
            "variação da pressão atmosférica após a calibração de p0, que deve ser feita pouco antes do lançamento; em uma "
            "caminhada de 28,5 minutos, o supervisório gravou 6.670 quadros sem erro de CRC (Apêndice A)."),
    (M_H2, "4.6 Validação por SIL e HIL"),
    (M_TXT, "A Tabela 4 resume a validação. Nos três voos, a decolagem foi detectada em até 0,18 s após a ignição, pelo critério "
            "de aceleração, antes de o foguete atingir 20 m. O apogeu foi confirmado de 1,6 s a 1,9 s depois do ponto mais alto, "
            "atraso imposto pelo critério de queda de 5 m, que evita falsos apogeus causados por ruído e pelo pico de pressão da "
            "carga de ejeção. O pouso foi detectado em todos os casos. O apogeu calculado ficou a menos de 0,5 m do valor do "
            "registro, diferença compatível com a reamostragem e com o uso da pressão bruta, sem o filtro do altímetro comercial. "
            "Estrela (2024) também valida por simulação a lógica de um computador de voo (Quadro 1)."),
    (M_CAP_TAB, "Tabela 4 – Validação da detecção de fases com três registros de voo reais"),
    lambda a: tabela([["Voo", "Apogeu no registro (m)", "Apogeu SIL (m)", "Apogeu HIL (m)", "Decolagem (s)",
                       "Atraso do apogeu (s)", "Pouso (s)", "Quadros HIL recebidos"],
                      ["3041", "139,7", "139,6", "139,45", "0,10", "1,6", "39,3", "294"],
                      ["3056", "220,5", "220,2", "220,18", "0,11", "1,9", "57,0", "310"],
                      ["3057", "246,3", "245,9", "245,89", "0,18", "1,6", "67,7", "355"]], a,
                     [1.4, 2.2, 1.9, 1.9, 2.0, 2.2, 1.8, 2.6], alinhar_esq=()),
    (M_FONTE_TAB, "Fonte: Elaborada pelo autor (2026), com dados de AltimeterCloud.com (Altimeter Cloud, [20--]). Tempos da etapa SIL, "
                  "contados a partir da ignição; na etapa HIL, as três fases ocorreram na mesma ordem, com a resolução de 1 s do "
                  "registro de estado do protótipo, e os quadros chegaram à estação a cerca de 3,9 por segundo."),
    (M_TXT, "Os apogeus das etapas SIL e HIL diferem em no máximo 0,15 m. O valor HIL é o máximo entre os quadros recebidos pela "
            "estação de solo: a cerca de 3,9 quadros por segundo, contra 25 Hz de aquisição, a amostra exata do apogeu pode não "
            "ter sido transmitida. A concordância indica que o modelo digital reproduz o firmware embarcado e que a cadeia, do "
            "processamento a bordo ao supervisório (Figura 11, Apêndice A), preserva os dados. Em uma "
            "reprodução adicional do voo 3041, a estação de solo recebeu as mensagens de decolagem, apogeu e pouso, cada uma três "
            "vezes, como previsto, sem quadros com CRC inválido. Esses resultados não substituem um ensaio em voo (seção 5)."),
    (M_H2, "4.7 Síntese da verificação"),
    (M_TXT, "O Quadro 4 (Apêndice B) consolida a verificação dos requisitos RQ1 a RQ9 do Quadro 2. Cada um tem uma evidência "
            "própria, e o tipo dessa evidência, projeto, cálculo, medida em bancada, medida em campo ou simulação, indica o "
            "alcance da conclusão que ela sustenta: RQ2, RQ4, RQ5 e RQ7 foram verificados no protótipo, RQ9 em projeto e RQ1 e "
            "RQ8 parcialmente; RQ3 e RQ6 dependem da placa definitiva."),
])

# ---------------------------------------------------------------- 5 Conclusão
trocar("Este trabalho apresentou o projeto", (
    "Este trabalho apresentou o projeto e a validação de um sistema embarcado de telemetria para foguetes experimentais, com "
    "aquisição multissensorial, registro local e transmissão LoRa ponto a ponto. A partir de requisitos explícitos, foram "
    "selecionados os componentes e desenvolvida no KiCad uma PCB de duas camadas com 50 × 40 mm e componentes em uma única "
    "face, que integra microcontrolador, IMU, barômetro, sensor de temperatura, receptor GNSS, memória flash, transceptor "
    "LoRa e conversor *buck-boost*."))
trocar("As análises de dimensionamento mostram", (
    "As análises de dimensionamento mostram que o quadro de 57 bytes permite de 0,4 a nove pacotes por segundo, conforme o "
    "fator de espalhamento, com perda máxima admissível entre 144 e 157 dB; que a autonomia estimada supera seis horas; e que "
    "a memória comporta cerca de 49 minutos de registro a 50 Hz. A separação entre o registro completo a bordo e a "
    "transmissão do quadro mais recente torna o sistema tolerante a perdas no enlace. O firmware, implementado em um "
    "protótipo de bancada, confirmou o tempo no ar calculado de 108 ms em SF7; em bancada, o enlace recebeu 99,7 % dos "
    "pacotes; e a validação por SIL e HIL com três registros de voo reais detectou decolagem, apogeu e pouso em todos os "
    "casos, com apogeu a menos de 0,5 m do registrado. Em campo, em área urbana e com a estação dentro de uma residência, "
    "houve recepção até 583 m, e a obstrução do percurso pesou mais que a distância."))
lim = trocar("Os resultados limitam-se ao projeto", (
    "Os resultados têm quatro limites. Primeiro, os ensaios usaram o protótipo de bancada (STM32F411CEU6, BMP280, NEO-6M e "
    "módulo SX1276), e não a placa projetada, que emprega BMP388, TMP117, NEO-M8N e memória flash. Segundo, o consumo "
    "e a autonomia são estimativas com correntes típicas de folhas de dados, sem medição; mesmo com o dobro da corrente do "
    "microcontrolador, a autonomia estimada no cenário mais exigente ficaria acima de cinco horas. Terceiro, o sistema não foi lançado: a lógica de voo "
    "foi verificada com registros reais de outro veículo, injetados no protótipo, o que não reproduz a vibração, a dinâmica "
    "nem as condições de rádio de um voo. Quarto, o enlace foi caracterizado junto ao solo, em área urbana e até 583 m, com a "
    "antena da estação dentro de uma residência, e não nas distâncias e altitudes de operação."))
depois(M_TXT, (
    "Como trabalhos futuros, propõem-se: a fabricação da placa e a adaptação do firmware aos seus sensores; a repetição do "
    "ensaio de alcance em campo aberto, com a antena da estação elevada, com a PCB definitiva e com fatores de espalhamento maiores; o ensaio do *watchdog* e a medição do "
    "consumo real; e o ensaio em voo. Propõe-se também evoluir o modelo digital para uma sombra digital, executando o modelo "
    "no supervisório com a telemetria recebida em tempo real e comparando o estado previsto com o recebido, assim como o RSSI "
    "previsto pelo orçamento de enlace com o RSSI medido (Kritzinger et al., 2018)."), lim._p)

# ---------------------------------------------------------------- Referências
def ref_depois(prefixo, texto):
    return depois(M_REF, texto, fp(prefixo)._p)

ref_depois("AGÊNCIA NACIONAL DE TELECOMUNICAÇÕES (Brasil). Ato", (
    "ALTIMETER CLOUD. **30 Payloader II**: registros de voo 3041, 3056 e 3057, altímetro BECs Nano, foguete construído por Bernard. [*S. l.*]: Altimeter "
    "Cloud, [20--]. Disponível em: https://www.altimetercloud.com/pt/rockets/30_payloader_ii/. Acesso em: 26 nov. 2026."))
_refs = []
_em_refs = False
for _p in d.paragraphs:
    if _p.text.strip() == "REFERÊNCIAS":
        _em_refs = True
        continue
    if _em_refs:
        if not _p.text.strip():
            continue
        if _p.text.strip().startswith("APÊNDICE"):
            break
        _refs.append(_p)
_ant_bras = [p for p in _refs if p.text.strip().upper() < "BRASILEIRO"][-1]
depois(M_REF, (
    "BRASILEIRO, D. **Telemetria do foguete Prometeu**: projeto da placa no KiCad, *firmware* e dados dos ensaios. "
    "[*S. l.*]: GitHub, 2026. Disponível em: https://github.com/dbrll01/telemetria-prometeu. Acesso em: 29 nov. 2026."),
    _ant_bras._p)
ref_depois("KAPLAN", (
    "KRITZINGER, W.; KARNER, M.; TRAAR, G.; HENJES, J.; SIHN, W. Digital Twin in manufacturing: a categorical literature "
    "review and classification. **IFAC-PapersOnLine**, v. 51, n. 11, p. 1016-1022, 2018. DOI: 10.1016/j.ifacol.2018.08.474."))
r1 = ref_depois("STMICROELECTRONICS. RM0368", (
    "STMICROELECTRONICS. **STM32F411xC, STM32F411xE**: Arm Cortex-M4 32b MCU+FPU, 125 DMIPS, 512KB Flash, 128KB RAM: "
    "datasheet. DS10314 Rev. 8. Geneva: STMicroelectronics, 2024."))
# o template pede só as referências citadas: os manuais RM0368 e RM0383 não são citados no texto
_rm = fp("STMICROELECTRONICS. RM0368")
_rm._p.getparent().remove(_rm._p)
_rm = fp("STMICROELECTRONICS. STM32F401")        # o projeto e os ensaios usam só o STM32F411
_rm._p.getparent().remove(_rm._p)

# ---------------------------------------------------------------- Apêndices
ultima = fp("ZADOROZHNY")
hA = depois(M_H1, "APÊNDICE A – Ensaios complementares do protótipo", ultima._p, negrito=True)
hA.paragraph_format.page_break_before = True
sequencia(hA, [
    (M_TXT, "Preparação dos registros de voo (subseção 3.6). Cada registro foi reamostrado a 25 Hz por interpolação linear, taxa de aquisição do protótipo, e convertido às "
            "unidades dos sensores embarcados: pressão em pascal, e aceleração e velocidade angular nas escalas de ±16 g e "
            "±2000 °/s do ICM-20948, com saturação nesses limites. Acrescentaram-se 5 s de repouso no início, para a "
            "calibração da pressão de referência p0 da Equação (6), e 10 s em repouso no fim. Os registros 3056 e 3057 terminam "
            "a cerca de 20 m de altura; nesses casos, a descida foi prolongada até o solo com a última velocidade registrada "
            "(5,0 s e 5,9 s de trecho sintético), para permitir a verificação da detecção de pouso."),
    (M_TXT, "As Figuras 5 e 6 detalham o ensaio de bancada do enlace (subseção 4.4); a Tabela 5 e a Figura 7, o barômetro em "
            "repouso (subseção 4.5); as Figuras 8 e 9, a caminhada de 28,5 minutos com a cadeia completa, com a posição em "
            "metros relativos ao primeiro ponto com solução GNSS; a Figura 10, o percurso do ensaio de campo do enlace; e a Figura 11, o supervisório durante a validação HIL (subseção 4.6)."),
    lambda a: figura(a, [os.path.join(FIG, "fig_rssi_snr_por_pacote_bancada.png")], 14.5,
                     "Figura 5 – RSSI e SNR de cada pacote recebido no ensaio de bancada (três repetições de 200 pacotes, 1 m, SF7)",
                     "Fonte: Elaborada pelo autor (2026)."),
    lambda a: figura(a, [os.path.join(FIG, "fig_histograma_rssi_snr_bancada.png")], 14.5,
                     "Figura 6 – Distribuição do RSSI e da SNR dos 598 pacotes recebidos no ensaio de bancada",
                     "Fonte: Elaborada pelo autor (2026)."),
    (M_CAP_TAB, "Tabela 5 – Barômetro BMP280 em repouso (199 amostras, uma por segundo)"),
    lambda a: tabela([["Grandeza", "Média", "Desvio-padrão", "Mínimo", "Máximo"],
                      ["Pressão (hPa)", "932,76", "0,035", "932,68", "932,84"],
                      ["Altitude barométrica (m)", "4,10", "0,31", "3,41", "4,78"],
                      ["Temperatura (°C)", "25,58", "0,11", "25,32", "25,72"]], a, [5, 2.6, 2.8, 2.6, 2.6]),
    (M_FONTE_TAB, "Fonte: Elaborada pelo autor (2026)."),
    lambda a: figura(a, [os.path.join(FIG, "fig_bmp280_repouso.png")], 14.5,
                     "Figura 7 – Altitude barométrica e pressão medidas pelo BMP280 com o protótipo em repouso, ao longo de 199 s",
                     "Fonte: Elaborada pelo autor (2026)."),
    lambda a: figura(a, [os.path.join(AQUI, "ensaio_devkit", "sessao_13", "trajeto.png")], 10.5,
                     "Figura 8 – Trajeto GNSS da caminhada, em metros relativos ao primeiro ponto com solução, colorido pelo tempo",
                     "Fonte: Elaborada pelo autor (2026). Os pontos isolados a noroeste surgiram em cerca de 15 s de solução instável."),
    lambda a: figura(a, [os.path.join(AQUI, "ensaio_devkit", "sessao_13", "recepcao_distancia.png")], 15,
                     "Figura 9 – Quadros recebidos por segundo (janelas de 5 s) e distância do ponto inicial durante a caminhada",
                     "Fonte: Elaborada pelo autor (2026). As quedas entre 4 e 6,5 min correspondem à regravação do firmware e à troca da alimentação pela USB por uma bateria."),
    lambda a: figura(a, [os.path.join(RAIZ, "estacao_solo_robocore", "ensaios", "alcance_20261126_145747_trajeto.png")], 10.5,
                     "Figura 10 – Pontos do percurso do ensaio de campo com pacote encapsulado recebido, em metros relativos à estação; cor indica o RSSI",
                     "Fonte: Elaborada pelo autor (2026). Trechos sem pontos correspondem a pacotes perdidos."),
    lambda a: figura(a, [os.path.join(FIG, "hil", "voo_3057_descida.png")], 15.5,
                     "Figura 11 – Supervisório durante a reprodução HIL do voo 3057, na fase de descida",
                     "Fonte: Elaborada pelo autor (2026), com dados de AltimeterCloud.com (Altimeter Cloud, [20--])."),
])
hM = depois(M_H1, "APÊNDICE B – Matriz de verificação dos requisitos", fp("Figura 11 –")._p.getnext(), negrito=True)
hM.paragraph_format.page_break_before = True
sequencia(hM, [
    (M_TXT, "O Quadro 4 relaciona cada requisito à forma como foi verificado, ao tipo de evidência e ao resultado (subseção 4.7)."),
    lambda a: tabela([["Requisito", "Como foi verificado", "Evidência", "Resultado", "Situação"],
                      ["RQ1 – IMU (ICM-20948)", "Módulo sem resposta no I²C na varredura de 26/11/2026", "HIL", "Só com dados injetados", "Parcial"],
                      ["RQ2 – Altitude barométrica", "Protótipo em repouso (BMP280)", "Bancada", "Desvio-padrão de 0,31 m", "Verificado"],
                      ["RQ2, RQ5 – Detecção de decolagem, apogeu e pouso", "Três registros de voo reais", "SIL e HIL", "Três fases nos três voos (Tabela 4)", "Verificado"],
                      ["RQ3 – Temperatura (TMP117)", "Sensor ausente no protótipo", "—", "—", "Pendente"],
                      ["RQ4 – Posição GNSS", "Caminhada de 28,5 min a céu aberto (NEO-6M)", "Campo", "Solução com 4 a 8 satélites", "Verificado"],
                      ["RQ5 – Quadro de 57 B com CRC-16 a 25 Hz", "Registro pela USB e conferência do CRC na estação", "Bancada", "Quadros íntegros, 25 Hz", "Verificado"],
                      ["RQ5 – *Watchdog*", "Travamento forçado do firmware", "Bancada", "—", "Pendente"],
                      ["RQ6 – Registro local em flash", "Exige a placa definitiva", "—", "—", "Pendente"],
                      ["RQ7 – Enlace LoRa (SF7, 915,2 MHz, +17 dBm)", "600 pacotes a cerca de 1 m", "Bancada", "TR 99,7 %; RSSI −29,8 dBm; SNR 6,7 dB", "Verificado"],
                      ["RQ7 – Alcance do enlace", "Automóvel em área urbana, paradas de 257 a 563 m", "Campo", "Recepção até 583 m; TR de 73,2 % a 99,5 % nas paradas", "Verificado"],
                      ["RQ7 – Mensagens de evento à estação", "Reprodução HIL do voo 3041", "HIL", "9 mensagens, sem CRC inválido", "Verificado"],
                      ["RQ7 – Cadeia até o supervisório", "Protótipo na bateria, estação em residência", "Campo", "6.670 quadros sem erro de CRC", "Verificado"],
                      ["RQ8 – Bateria LiPo e autonomia", "Folhas de dados (Tabela 2); protótipo em bateria externa", "Cálculo", "6,6 h estimadas, sem medição", "Parcial"],
                      ["RQ9 – Dimensões da placa", "Leiaute e DRC no KiCad", "Projeto", "50 × 40 mm, sem erros de DRC", "Verificado em projeto"]], a,
                     [3.6, 3.8, 1.8, 4.2, 2.1], alinhar_esq=(0, 1, 3)),
    (M_CAP_QUADRO, "Quadro 4 – Matriz de verificação dos requisitos"),
    (M_FONTE_QUADRO, "Fonte: Elaborado pelo autor (2026)."),
])
hB = depois(M_H1, "APÊNDICE C – Problemas encontrados no desenvolvimento e correções", fp("Quadro 4 –")._p.getnext(), negrito=True)
hB.paragraph_format.page_break_before = True
sequencia(hB, [
    (M_TXT, "O Quadro 5 registra os problemas resolvidos durante a implementação do firmware no protótipo, úteis para a montagem "
            "da placa definitiva."),
    lambda a: tabela([["Problema", "Como apareceu", "Correção"],
                      ["Barramento I²C travava após um NACK (sensor ausente)", "SCL preso em nível baixo no modo de função alternativa, mesmo com o periférico em reset", "NACK passa a gerar só a condição de parada; filtro analógico do I²C desligado (errata do STM32F4)"],
                      ["Gravação pelo bootloader de ROM (DFU) falhava", "Falha na solicitação de descritor no computador", "Gravação pelo bootloader HID da placa, com a aplicação em 0x08004000"],
                      ["Sem saída de depuração", "Validação dos sensores dependia de equipamento externo", "Porta serial virtual pela USB, sem driver, com comandos de diagnóstico"],
                      ["Altitude deslocada em repouso", "+4 m cerca de 45 minutos depois da calibração", "Calibrar p0 pouco antes do lançamento"],
                      ["Receptor não entregava pacotes LoRa sem LoRaWAN", "Módulo da estação de solo com firmware fechado", "Encapsulamento LoRaWAN do quadro (AES-128 e AES-CMAC) e intervalo de 250 ms entre pacotes"]], a,
                     [4.6, 5.4, 6.0], alinhar_esq=(0, 1, 2)),
    (M_CAP_QUADRO, "Quadro 5 – Problemas encontrados no desenvolvimento e correções"),
    (M_FONTE_QUADRO, "Fonte: Elaborado pelo autor (2026)."),
])

# ---------------------------------------------------------------- revisão do orientador (comentários de 28/11)
def todos_paragrafos():
    for p in d.paragraphs:
        yield p
    for t in d.tables:
        for r in t.rows:
            for c in r.cells:
                for p in c.paragraphs:
                    yield p


def substituir(velho, novo, obrigatorio=True):
    """Troca um trecho que está dentro de um único run (texto do preliminar)."""
    n = 0
    for p in todos_paragrafos():
        if velho not in p.text:
            continue
        for r in p.runs:
            if velho in r.text:
                r.text = r.text.replace(velho, novo)
                n += 1
                break
        else:
            raise ValueError(f"trecho dividido entre runs: {velho!r}")
    if obrigatorio and not n:
        raise KeyError(velho)
    return n


# capa: membros da banca (o primeiro foi escrito pelo orientador no arquivo comentado)
substituir("equivalente a cerca de ±0,66 m (Bosch Sensortec, 2018)",
           "(Bosch Sensortec, 2018), equivalente, pela Equação (6), a cerca de ±0,67 m ao nível do mar")
substituir("alcances de 0,5 a 1,5 km", "alcances de 0,5 a 1 km")
substituir("cerca de 51,1 mA", "cerca de 47,5 mA")
substituir("microcontrolador a 84 MHz", "microcontrolador a 96 MHz")
substituir("STM32F401CEU6, 23,4 mA (STMicroelectronics, 2015)",
           "STM32F411CEU6, 19,7 mA a 96 MHz, interpolados entre 84 e 100 MHz (STMicroelectronics, 2024)")
substituir("eficiência de 90 % para o conversor", "queda de 0,35 V no diodo da bateria, eficiência de 90 % para o conversor")
substituir("NOME DO MEMBRO 1", "RONALDO MENDES EVARISTO")
substituir("NOME DO MEMBRO 2", "GUSTAVO BILOBRAN NEVES")
for _nome in ("RONALDO MENDES EVARISTO", "GUSTAVO BILOBRAN NEVES"):   # tira o amarelo de "a preencher"
    for _r in fp(_nome).runs:
        _r.font.highlight_color = None
# vírgula entre sujeito e verbo; "trocam" contradiz enlace unidirecional
substituir("competições estudantis, reúnem", "competições estudantis reúnem")
substituir("transmissor e receptor trocam pacotes diretamente", "o transmissor envia os pacotes diretamente ao receptor")
# primeira ocorrência de RSSI (Quadro 1) por extenso
for p in todos_paragrafos():
    if p.text.startswith("Perda inferior a 5 % a 500 m, RSSI"):
        preencher(p, "Perda inferior a 5 % a 500 m, indicador de intensidade do sinal recebido (RSSI, do inglês "
                     "*received signal strength indicator*) próximo de −85 dBm")

# Quadro 3: tipo e escala de cada campo
_q3 = next(t for t in d.tables if [c.text for c in t.rows[0].cells] == ["Campo", "Bytes", "Campo", "Bytes"])
_campos = {
    "Identificador do sistema": "Identificador do sistema (uint8)",
    "Número de sequência": "Número de sequência (uint32)",
    "Carimbo de tempo (ms)": "Carimbo de tempo (uint32, ms)",
    "Aceleração (três eixos)": "Aceleração (3 × int16, 2048 LSB/g)",
    "Velocidade angular (três eixos)": "Velocidade angular (3 × int16, 16,4 LSB por °/s)",
    "Campo magnético (três eixos)": "Campo magnético (3 × int16, 0,15 µT/LSB)",
    "Pressão": "Pressão (uint32, Pa × 100)",
    "Temperatura (TMP117)": "Temperatura TMP117 (int16, °C × 100)",
    "Altitude barométrica": "Altitude barométrica (int32, cm)",
    "Latitude": "Latitude (int32, graus × 10⁷)",
    "Longitude": "Longitude (int32, graus × 10⁷)",
    "Altitude GNSS": "Altitude GNSS (int32, cm)",
    "Estado do GNSS (solução e satélites)": "Estado do GNSS (uint8: solução e satélites)",
    "Distância horizontal": "Distância horizontal (uint32, cm)",
    "Estado de voo / sinalizadores": "Estado de voo e sinalizadores (uint8, bits)",
    "CRC-16 da aplicação": "CRC-16/CCITT da aplicação (uint16)",
}
for _r in _q3.rows[1:]:
    for _c in (_r.cells[0], _r.cells[2]):
        _t = _c.text.strip()
        assert _t in _campos, _t
        preencher(_c.paragraphs[0], _campos[_t])
trocar("Quadro 3 –", "Quadro 3 – Estrutura do quadro de telemetria (57 bytes, inteiros em ordem little-endian)")

# legendas e fontes dos quadros centralizadas, como as das figuras
for _p in d.paragraphs:
    if re.match(r"Quadro \d+ –", _p.text.strip()):
        _p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _f = Paragraph(_p._p.getnext(), body)
        if _f.text.startswith("Fonte"):
            _f.alignment = WD_ALIGN_PARAGRAPH.CENTER

# equações no editor de equações do Word (OMML)
MNS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
from lxml import etree


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def mr(s, normal=False):
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if normal else ""
    return f'<m:r>{sty}<m:t xml:space="preserve">{_esc(s)}</m:t></m:r>'


def mt(s):          # nome de várias letras (SF, BW, MAL...) em estilo normal
    return mr(s, True)


def sub(b, s):
    return f"<m:sSub><m:e>{b}</m:e><m:sub>{s}</m:sub></m:sSub>"


def sup(b, s):
    return f"<m:sSup><m:e>{b}</m:e><m:sup>{s}</m:sup></m:sSup>"


def frac(n, den, lin=False):
    tp = '<m:fPr><m:type m:val="lin"/></m:fPr>' if lin else ""
    return f"<m:f>{tp}<m:num>{n}</m:num><m:den>{den}</m:den></m:f>"


def dl(x, beg="(", end=")", sep=None):
    pr = f'<m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/>'
    if sep:
        pr += f'<m:sepChr m:val="{sep}"/>'
    pr += "</m:dPr>"
    xs = x if isinstance(x, list) else [x]
    return f"<m:d>{pr}" + "".join(f"<m:e>{e}</m:e>" for e in xs) + "</m:d>"


def rad(x):
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{x}</m:e></m:rad>'


def fn(nome, arg):
    return f"<m:func><m:fName>{mt(nome)}</m:fName><m:e>{arg}</m:e></m:func>"


DOT = mt(" · ")
EQS = {
    "Tsym =": (1, sub(mr("T"), mt("sym")) + mt(" = ") + frac(sup(mt("2"), mt("SF")), mt("BW"))),
    "Rb =": (2, sub(mr("R"), mt("b")) + mt(" = ") + mt("SF") + DOT + frac(mt("BW"), sup(mt("2"), mt("SF"))) + DOT
             + frac(mt("4"), mt("4 + CR"))),
    "npayload =": (3, sub(mr("n"), mt("payload")) + mt(" = 8 + ") + fn("máx", dl([
        dl(frac(mr("A"), mt("4") + dl(mt("SF − 2DE"))), "⌈", "⌉") + DOT + dl(mt("CR + 4")), mt("0")], sep=";"))),
    "MAL =": (4, mt("MAL = ") + sub(mr("P"), mt("TX")) + mt(" + ") + sub(mr("G"), mt("TX")) + mt(" + ")
              + sub(mr("G"), mt("RX")) + mt(" − ") + sub(mr("S"), mt("RX"))),
    "LEL =": (5, sub(mr("L"), mt("EL")) + mt(" = 20") + sub(mt("log"), mt("10")) + dl(mr("d")) + mt(" + 20")
              + sub(mt("log"), mt("10")) + dl(mr("f")) + mt(" + 32,44")),
    "h = 44330": (6, mr("h") + mt(" = 44330") + DOT + dl(mt("1 − ") + sup(dl(frac(mr("p"), sub(mr("p"), mt("0")))),
                                                                       frac(mt("1"), mt("5,255"), lin=True)), "[", "]")),
    "a = sen": (7, mr("a") + mt(" = ") + sup(mt("sen"), mt("2")) + dl(frac(mt("Δ") + mr("φ"), mt("2")))
                + mt(" + cos ") + sub(mr("φ"), mt("1")) + DOT + mt("cos ") + sub(mr("φ"), mt("2")) + DOT
                + sup(mt("sen"), mt("2")) + dl(frac(mt("Δ") + mr("λ"), mt("2")))),
    "d = 2R": (8, mr("d") + mt(" = 2") + mr("R") + DOT + mt("atan2") + dl([rad(mr("a")), rad(mt("1 − ") + mr("a"))],
                                                                         sep=";")),
    "TR = 100": (9, mt("TR = 100") + DOT + frac(sub(mr("N"), mt("rec")), sub(mr("N"), mt("env")))),
}
_feitas = set()
for _p in d.paragraphs:
    _t = _p.text.strip()
    for _k, (_n, _om) in EQS.items():
        if _t.startswith(_k) and _t.endswith(f"({_n})"):
            for _e in list(_p._p):
                if _e.tag != qn("w:pPr"):
                    _p._p.remove(_e)
            _p.add_run().add_tab()
            _p._p.append(etree.fromstring(f'<m:oMath xmlns:m="{MNS}">{_om}</m:oMath>'))
            _rn = _p.add_run()
            _rn.add_tab()
            _rn.add_text(f"({_n})")
            _feitas.add(_n)
assert _feitas == set(range(1, 10)), sorted(_feitas)

# termos estrangeiros em itálico (template, item k), fora do Abstract e das referências
ESTRANGEIROS = re.compile(r"\b(firmware|bootloader|software-in-the-loop|hardware-in-the-loop|watchdog|backup|gateways?|"
                          r"little-endian|footprints|buck-boost|bias-tee)\b", re.I)
_fora = set()
_em = False
for _p in d.paragraphs:
    _t = _p.text.strip()
    if _t.startswith(("This work presents", "Keywords", "ABSTRACT")):
        _fora.add(_p._p)
    if _t == "REFERÊNCIAS":
        _em = True
    elif _t.startswith("APÊNDICE A"):
        _em = False
    if _em:
        _fora.add(_p._p)
_n_it = 0
for _p in todos_paragrafos():
    if _p._p in _fora:
        continue
    for _r in list(_p.runs):
        if _r.italic or not ESTRANGEIROS.search(_r.text):
            continue
        partes = ESTRANGEIROS.split(_r.text)
        base = _r._r
        for k, parte in enumerate(partes):
            if not parte:
                continue
            novo = copy.deepcopy(base)
            for _e in list(novo):
                if _e.tag != qn("w:rPr"):
                    novo.remove(_e)
            from docx.text.run import Run
            nr = Run(novo, _p)
            nr.text = parte
            if k % 2 == 1:
                nr.italic = True
                _n_it += 1
            base.addprevious(novo)
        base.getparent().remove(base)
print("termos estrangeiros postos em itálico:", _n_it)

# tabelas e quadros podem quebrar entre páginas (o preliminar travava cada linha e cada célula na seguinte,
# o que empurrava quadros inteiros para a página seguinte e deixava espaços em branco)
for t in d.tables:
    for e in t._tbl.findall(".//" + qn("w:cantSplit")):
        e.getparent().remove(e)
    for i, r in enumerate(t.rows):
        for c in r.cells:
            for q in c.paragraphs:
                # tabelas pequenas ficam inteiras; nas grandes, só o cabeçalho fica com a 1ª linha
                q.paragraph_format.keep_with_next = (i == 0) or (len(t.rows) <= 8 and i < len(t.rows) - 1)

d.save(OUT)
print("salvo:", OUT)
