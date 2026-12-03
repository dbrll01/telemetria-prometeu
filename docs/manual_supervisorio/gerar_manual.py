"""Gera MANUAL_Supervisorio.pdf na raiz do projeto, no layout do datasheet da TLM-1 (ver layout.py).
Figuras: telas reais do supervisório, capturadas com os simuladores do próprio programa."""
import os
from layout import *

OUT = os.path.abspath(os.path.join(AQUI, "..", "..", "MANUAL_Supervisorio.pdf"))
VERSAO, DATA = "1.0", "2026-12-03"


def bloco(x, y, a, b, w=92, h=34):
    return (f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='2' fill='#fff' stroke='#1a1a1a'/>"
            f"<text x='{x+w/2}' y='{y+h/2-2}' text-anchor='middle' font-size='8' font-weight='600'>{a}</text>"
            f"<text x='{x+w/2}' y='{y+h/2+9}' text-anchor='middle' font-size='6.6' fill='#555'>{b}</text>")


def seta(*p, rot=None, em=(0, 0)):
    return (f"<polyline points='{' '.join(f'{a},{b}' for a, b in p)}' fill='none' stroke='#1a1a1a' stroke-width='1.3' marker-end='url(#m)'/>"
            + (f"<text x='{em[0]}' y='{em[1]}' font-size='6.6' font-weight='600' text-anchor='middle'>{rot}</text>" if rot else ""))


DIAG = ("<figure><svg viewBox='0 0 494 190' width='74%'><defs><marker id='m' viewBox='0 0 6 6' refX='5.5' refY='3' markerWidth='6' "
        "markerHeight='6' orient='auto'><path d='M0 0L6 3L0 6z' fill='#1a1a1a'/></marker></defs>"
        + bloco(4, 14, "Foguete", "protótipo, 25 Hz") + bloco(4, 78, "RoboCore DevKit", "receptor, ~4 quadros/s")
        + bloco(4, 142, "Nós de medição", "receptor, 24 bytes") + seta((50, 48), (50, 78), rot="rádio", em=(66, 66))
        + "<rect x='190' y='62' width='112' height='66' rx='2' fill='#111418'/>"
          "<text x='246' y='88' text-anchor='middle' font-size='9.5' font-weight='700' fill='#fff'>Supervisório</text>"
          "<text x='246' y='102' text-anchor='middle' font-size='6.6' fill='#ccc'>valida o CRC-16,</text>"
          "<text x='246' y='112' text-anchor='middle' font-size='6.6' fill='#ccc'>calcula e grava</text>"
        + seta((96, 31), (150, 31), (150, 82), (190, 82), rot="USB", em=(122, 27)) + seta((96, 95), (190, 95), rot="USB", em=(122, 91))
        + seta((96, 159), (150, 159), (150, 108), (190, 108), rot="USB", em=(122, 155))
        + bloco(398, 14, "Telas", "gráficos de 60 s") + bloco(398, 78, "telemetria.db", "SQLite") + bloco(398, 142, "Replay e CSV", "sessões gravadas")
        + seta((302, 82), (350, 82), (350, 31), (398, 31)) + seta((302, 95), (398, 95)) + seta((444, 112), (444, 142)) + "</svg>")

c = []
A = c.append

A(H1("Visão geral"))
A(P("O supervisório é um programa para Windows que recebe a telemetria do foguete **Prometeu** pela porta USB, confere cada quadro pelo "
    "CRC-16, mostra os valores em tempo real e grava tudo em um banco SQLite. Ele também atende um sistema de dois nós de medição."))
A(P("As telas deste manual foram capturadas com os simuladores do programa. Os valores nelas não são medidas reais."))
A(H2("Recursos"))
A("<div class='c2'><div>" + H3("Aquisição") + L("Foguete pela USB, a 25 Hz", "Foguete por rádio, com o RoboCore IoT DevKit",
                                              "Dois nós de medição, quadro de 24 bytes", "Simuladores de voo e dos nós, sem hardware")
  + "</div><div>" + H3("Registro") + L("Gravação contínua em SQLite", "Replay de sessões de voo e dos nós", "Exportação de qualquer sessão para CSV")
  + "</div><div>" + H3("Visualização") + L("Altitude, velocidade, aceleração, giro, pressão e temperatura", "Fase de voo e estado dos sensores",
                                           "Posição GNSS e distância da rampa", "Qualidade do enlace e eventos") + "</div></div>")
A(H2("Fluxo dos dados"))
A(DIAG + CAP("Origens, processamento e saídas") + "</figure>")
A(H2("Origens de dados"))
A(T("Origens disponíveis na aba Configuração", ["Origem", "Quando usar", "Abas principais"], [
    ["Foguete — USB/serial (57 B)", "Protótipo pela USB ou recepção por rádio com o DevKit", "Voo (foguete)"],
    ["Foguete — simulador de voo (57 B)", "Treino e demonstração, sem hardware", "Voo (foguete)"],
    ["Nós DevKit — serial (24 B)", "Receptor dos dois nós de medição", "Monitor, Estatísticas"],
    ["Nós DevKit — simulador (24 B)", "Demonstração dos dois nós, sem hardware", "Monitor, Estatísticas"]], [35, 43, 22]))

A(H1("Instalação"))
A(H2("Requisitos"))
A(T("Requisitos", ["Item", "Descrição"], [
    ["Sistema", "Windows de 64 bits"], ["Plataforma", ".NET 8 SDK"],
    ["Compilador C (opcional)", "Gera a `telemetry.dll`. Sem ela, o programa usa a versão em C#, com o mesmo resultado"],
    ["Código", "Repositório `supervisorio-telemetria`, ramo `feature/aba-voo-foguete`"]], [28, 72]))
A(COD("winget install Microsoft.DotNet.SDK.8\nwinget install BrechtSanders.WinLibs.POSIX.UCRT"))
A(H2("Compilar e abrir"))
A(P("Na pasta do projeto `supervisorio-telemetria`:"))
A(COD("native\\build.bat\ndotnet run --project src\\Telemetria.App"))
A(P("Depois da primeira compilação, dá para abrir direto o executável. Vale criar um atalho para ele:"))
A(COD("src\\Telemetria.App\\bin\\Debug\\net8.0-windows\\win-x64\\Supervisorio.exe"))
A(H2("Primeiro uso, sem hardware"))
A(N("Abra a aba **Configuração**.", "Em **Origem**, escolha **Foguete — simulador de voo (57 B)**.",
    "Em **Descrição da sessão**, escreva “Teste com simulador”.", "Clique em **▶ Iniciar**. O programa muda sozinho para a aba **Voo (foguete)**.",
    "Acompanhe: 5 s no solo, subida até cerca de 476 m, descida a 8 m/s e pouso perto de 76 s.", "Clique em **■ Parar**."))

A(H1("Interface"))
A(H2("Janela principal"))
A(MAPA("voo_subida", [(575, 66, "Iniciar a aquisição"), (748, 27, "Parar"), (925, 66, "Pausar tela"), (790, 122, "Abas"),
                      (1010, 66, "Sessão, kernels e fps"), (250, 235, "Gráficos dos últimos 60 s"), (1262, 180, "Estado do enlace"),
                      (1060, 231, "Fase de voo"), (994, 282, "Sensores e reinícios"), (1130, 392, "Valores instantâneos"),
                      (1030, 876, "Barra de status")], "Aba Voo durante a subida (simulador de voo)"))
A(T("Comandos e indicadores", ["Elemento", "Função"], [
    ["▶ Iniciar", "Aplica e salva a configuração, abre a origem e começa uma sessão nova"],
    ["■ Parar", "Encerra a aquisição, grava o que falta e fecha a sessão"],
    ["Pausar tela", "Congela os gráficos. A recepção e a gravação continuam"],
    ["Kernels", "Mostra se o cálculo usa a `telemetry.dll` (C) ou a versão em C#"],
    ["Barra de status", "Mensagens do programa. Fica vermelha quando há erro"]], [24, 76]))
A(P("Fechar a janela durante a aquisição também encerra a sessão corretamente."))
A(H2("Zoom nos gráficos"))
A(P("Clique antes em **Pausar tela**; sem a pausa, a escala é refeita a cada atualização. Use a roda do mouse para o zoom e arraste com o "
    "botão esquerdo para mover. Clique de novo em **Pausar tela** para voltar."))

A(H1("Operação com o foguete"))
A(NOTA("Nunca ligue o protótipo sem a antena do rádio. Ele transmite assim que liga, e +17 dBm sem carga pode danificar o rádio.", "Atenção"))
A(NOTA("Ligue o protótipo parado, no chão, no ponto de lançamento. A pressão de referência da altitude é medida logo após ligar."))
A(H2("Pela USB do protótipo"))
A(N("Ligue o protótipo na USB. Ele aparece como uma porta COM (COM3 no computador do projeto).",
    "Feche o `ver_dados.ps1` e qualquer outro terminal que use essa porta.",
    "Em **Configuração**, escolha **Foguete — USB/serial (57 B)** e a porta COM. Se ela não aparecer, clique em **↻**.",
    "Deixe **Baud rate** em 115200 e preencha **Descrição da sessão**.",
    "Clique em **▶ Iniciar**. O estado deve mudar para **AO VIVO**, com cerca de 25 Hz em **Taxa de quadros**."))
A(P("O supervisório envia o comando `bin`, e o protótipo passa a mandar quadros binários. Ao parar, ele volta ao texto."))
A(H2("Por rádio, com o RoboCore IoT DevKit"))
A(P("O foguete transmite, e o DevKit, com o programa `receptor_devkit` gravado, entrega os quadros pela USB."))
A(N("Com a antena no protótipo, ligue-o na USB e abra o terminal na pasta `telemetria-prometeu`: `.\\ver_dados.ps1`.",
    "Digite `devkit` e tecle Enter. Feche o terminal com Ctrl+C.", "Ligue o DevKit na USB (COM4 no computador do projeto).",
    "No supervisório, escolha **Foguete — USB/serial (57 B)** e a porta **do DevKit**, não a do protótipo.",
    "Clique em **▶ Iniciar**. O normal é receber cerca de 4 quadros por segundo."))
A(NOTA("Ao perder a energia, o protótipo sai do modo `devkit` e volta ao modo padrão do firmware (hoje `alcance`, que manda só um quadro "
       "desse tipo por segundo). Envie `devkit` de novo."))
A(P("O modo `devkit` usa encapsulamento LoRaWAN, exigido pelo módulo do DevKit. Para medir o enlace LoRa puro do TCC, use os scripts de "
    "`estacao_solo_robocore`, com o supervisório parado, pois eles usam a mesma porta."))
A(H2("Leitura da aba Voo"))
A(T("Estados e indicadores", ["Indicador", "Significado"], [
    ["AO VIVO (verde)", "Chegou quadro válido no último segundo"],
    ["AO VIVO (amarelo)", "Chegam dados, mas houve reinício por watchdog ou do rádio"],
    ["AGUARDANDO", "A porta abriu, mas ainda não chegou nenhum quadro válido"],
    ["SEM DADOS", "Nenhum quadro há mais de 1 s, ou nenhuma aquisição iniciada"],
    ["PARADO", "Aquisição encerrada. A tela mostra os últimos valores recebidos"],
    ["SOLO, SUBIDA, DESCIDA, POUSADO", "Fase calculada pelo foguete (cinza, vermelho, amarelo, verde). O vermelho da subida não é alarme"],
    ["BARO, IMU, MAG, GNSS", "Verde: funcionando. Cinza: sem resposta ou, no GNSS, sem posição válida"],
    ["WDT, RÁDIO", "Cinza: normal. Vermelho: houve reinício por watchdog ou reinício do rádio"]], [32, 68]))
A(T("Campos do painel", ["Campo", "Como interpretar"], [
    ["Altitude", "Barométrica, em relação ao ponto em que o foguete foi ligado"],
    ["Máxima (apogeu)", "Maior altitude recebida. **Zerar máx.** recomeça a partir do valor atual"],
    ["Velocidade vertical", "Derivada da altitude em cerca de 1 s, pelo relógio do foguete"],
    ["|a|", "Módulo da aceleração, perto de 1 g em repouso. Sem a IMU ligada, o valor não vale"],
    ["Mag x", "Cerca de 4915 µT indica quadro do modo `sim` do protótipo, e não medida dos sensores"],
    ["Distância da rampa", "Distância horizontal, pelo GNSS, até o ponto de lançamento"],
    ["Saltos de seq", "Pela USB, é perda real. Por rádio, é normal: o foguete adquire a 25 Hz e transmite menos quadros"],
    ["Erros de CRC", "Quadros corrompidos, descartados. Deve ficar perto de zero"],
    ["Reinícios do foguete", "Vezes em que a contagem de quadros voltou para trás"],
    ["Gravados no SQLite", "Pode ficar um pouco atrás de **Quadros válidos**, porque a gravação é em lotes"],
    ["Descartados só da tela", "Quadros que não foram desenhados, mas foram gravados"]], [26, 74]))
A(H2("Encerrar e exportar"))
A(N("Clique em **■ Parar**. A barra de status informa quantos quadros foram gravados, e o estado muda para **PARADO**.",
    "Na aba **Voo**, role o painel até o fim e clique em **Exportar sessão de voo (CSV)**.",
    "Escolha a pasta e confira a mensagem na barra de status."))
A(F("voo_painel", "Parte inferior do painel (simulador; coordenadas fictícias)", 40))
A(P("Esse botão exporta a sessão atual ou a última. Para uma sessão mais antiga, use a aba **Replay** (seção 6)."))

A(H1("Operação com os dois nós"))
A(H2("Monitor"))
A(P("Escolha uma das origens **Nós DevKit** e clique em **▶ Iniciar**. A aba **Monitor** mostra ch0, ch1 e ch2 dos dois nós nos últimos 60 s. "
    "**Exibir sinal filtrado** alterna entre o sinal filtrado e o bruto em ch0 e ch1; o ch2 é sempre bruto. As linhas vermelhas tracejadas "
    "são os limites de alarme, visíveis quando cabem na escala."))
A(F("monitor", "Aba Monitor com os dois nós simulados", 88))
A(T("Estado de cada nó", ["Estado", "Significado"], [
    ["NORMAL (verde)", "Recebendo, com os valores dentro dos limites"], ["SATURADO (amarelo)", "O nó informou saturação do sensor"],
    ["ALARME (vermelho)", "O nó informou alarme, ou um canal saiu dos limites. O valor fora do limite fica com fundo rosado"],
    ["SEM DADOS (cinza)", "Nada recebido desse nó há mais de 1 s"]], [26, 74]))
A(H2("Qualidade do enlace"))
A(P("Com os nós, mostra perda de pacotes, taxa medida, variação do tempo de chegada (jitter) e os eventos, com os mais recentes primeiro."))
A(F("qualidade", "Qualidade do enlace dos nós, com falhas injetadas pelo simulador", 88))
A(P("Com o foguete, a aba troca os cartões pelos contadores do quadro de 57 bytes. Por rádio, a porcentagem de saltos **não** é a perda do "
    "enlace, porque o foguete transmite só o quadro mais recente."))
A(F("voo_qualidade", "Qualidade do enlace em uma sessão do foguete (simulador)", 88))
A(T("Eventos de enlace", ["Evento", "Significado"], [
    ["`PERDA_SEQ`", "Faltaram quadros entre dois recebidos"], ["`CRC_ERRO`", "Quadro corrompido, descartado"],
    ["`RESYNC`", "Bytes descartados até achar o próximo quadro válido"],
    ["`REINICIO_NO`", "A contagem voltou para trás: o nó ou o foguete reiniciou"]], [26, 74]))
A(H2("Estatísticas"))
A(P("Mostra média, desvio-padrão, mínimo e máximo de cada canal dos nós desde o início da sessão. **Zerar estatísticas** recomeça a conta, "
    "sem apagar dados gravados. Em **Frequência alvo**, informe uma frequência em Hz para ver a amplitude dela no ch0, como os 60 Hz da rede."))
A(F("estatisticas", "Aba Estatísticas", 88))

A(H1("Replay e exportação"))
A(P("A aba **Replay** reproduz qualquer sessão gravada, do foguete ou dos nós, em uma janela de 60 s."))
A(F("replay_voo", "Replay de uma sessão de voo (simulador)"))
A(N("Selecione a sessão na lista. Se ela não aparecer, clique em **Atualizar**.", "Escolha o **Canal** e a **Velocidade** (0,5× a 30×).",
    "Use **Play / Pausa** ou arraste a barra de tempo.",
    "Para salvar os dados, clique em **Exportar CSV…** O arquivo sai no formato da sessão, de voo ou dos nós."))
A(T("Canais disponíveis", ["Sessão", "Canais"], [
    ["Foguete", "Altitude, velocidade vertical, |a|, pressão e temperatura"], ["Nós", "ch0, ch1 e ch2, com os dois nós no mesmo gráfico"]], [26, 74]))
A(PE("se o foguete reiniciar durante a sessão, o tempo do replay continua crescendo. No CSV, `t_s` volta a zero, e as linhas ficam na ordem de chegada."))

A(H1("Configuração"))
A(F("config", "Aba Configuração"))
A(T("Campos", ["Campo", "O que informar"], [
    ["Origem, Porta COM, Baud rate", "Fonte dos dados. Só podem ser mudados com a aquisição parada"],
    ["Descrição da sessão", "Nome gravado com a sessão. **Ele fica salvo: troque a cada ensaio.** Vazio, usa o nome da origem"],
    ["Taxa por nó, fs", "Taxa de amostragem dos nós, até 2000 Hz. Não afeta o foguete"],
    ["Corte do filtro, fc", "Frequência de corte, menor que a metade de fs"], ["Kernels em C", "Marcado: usa a `telemetry.dll`, se existir"],
    ["Limiares de alarme", "Mínimo e máximo de ch0, ch1 e ch2. Os valores iniciais são provisórios"],
    ["Simulador — injeção de falhas", "Percentuais de perda, corrupção e ruído, só para o simulador dos nós"],
    ["Arquivo do banco", "Caminho do banco SQLite. **Abrir pasta** mostra onde ele está"]], [32, 68]))
A(P("Clique em **Aplicar e salvar**; o botão **▶ Iniciar** também aplica e salva. Use vírgula nos decimais. A configuração fica em "
    "`%LOCALAPPDATA%\\Supervisorio\\settings.json`. Para voltar ao padrão, feche o programa e apague esse arquivo."))

A(H1("Dados gravados"))
A(H2("Banco SQLite"))
A(P("Por padrão, tudo fica em `Documentos\\Supervisorio\\telemetria.db`. Cada clique em **▶ Iniciar** cria uma sessão."))
A(T("Tabelas do banco", ["Tabela", "Conteúdo"], [
    ["`sessao`", "Início, fim, descrição, porta e baud rate"], ["`voo_quadro`", "Quadros do foguete, com os valores brutos"],
    ["`amostra`", "Amostras dos dois nós"], ["`evento`", "Eventos de enlace"]], [26, 74]))
A(NOTA("Feche o supervisório antes de copiar o `telemetria.db`. Com ele aberto, parte dos dados pode estar no arquivo auxiliar `telemetria.db-wal`."))
A(H2("Arquivos CSV"))
A(T("Colunas do CSV de voo", ["Coluna", "Conteúdo"], [
    ["`seq`, `t_s`, `t_pc_utc`", "Número do quadro; tempo desde que o foguete ligou (s); chegada no computador (ms desde 01/01/1970, UTC)"],
    ["`ax_g`, `ay_g`, `az_g`", "Aceleração (g)"], ["`gx_dps`, `gy_dps`, `gz_dps`", "Velocidade angular (°/s)"],
    ["`mx_uT`, `my_uT`, `mz_uT`", "Campo magnético (µT)"], ["`pressao_hPa`, `temp_C`, `alt_baro_m`", "Pressão, temperatura e altitude barométrica"],
    ["`lat_deg`, `lon_deg`, `alt_gnss_m`", "Posição GNSS"], ["`fix`, `sats`, `dist_m`", "Qualidade da solução, satélites e distância da rampa"],
    ["`estado`, `flags`", "Fase de voo e byte de indicadores"]], [38, 62]))
A(P("O CSV dos nós tem as colunas `node_id`, `seq`, `t_ms`, `t_pc_utc`, `ch0`, `ch1`, `ch2` e `flags`."))
A(P("O separador é ponto e vírgula, e o decimal é **ponto**. No Excel em português, importe por **Dados → De Texto/CSV → Transformar Dados** e "
    "defina o tipo das colunas com a localidade inglês (Estados Unidos)."))
A(NOTA("O banco e o CSV de voo têm as coordenadas GNSS reais. Anonimize antes de publicar; para as cópias do repositório, use "
       "`ferramentas/anonimizar_coordenadas.py`.", "Privacidade"))

A(H1("Solução de problemas"))
A(H2("Sintomas e ações"))
A(T("Sintomas e ações", ["Sintoma", "O que fazer"], [
    ["“A porta … está em uso por outro programa”", "Feche o `ver_dados.ps1`, a IDE do Arduino, os scripts de ensaio ou outra janela do supervisório"],
    ["“A porta … não existe”", "Confira o cabo, clique em **↻** e escolha a porta de novo"],
    ["“Selecione a porta COM…”", "Escolha a porta em **Configuração**"],
    ["Nenhuma porta na lista", "Troque o cabo ou a porta USB; há cabos só de carga. Para o DevKit, confira o driver CP210x"],
    ["AGUARDANDO, pela USB", "Confira se escolheu a porta do protótipo e a origem **Foguete — USB/serial (57 B)**"],
    ["AGUARDANDO, por rádio", "Envie `devkit` ao protótipo de novo. Se continuar, confira o módulo do DevKit (seção 9.2)"],
    ["Cerca de 1 quadro por segundo, por rádio", "O protótipo está no modo `alcance`. Envie `devkit`"],
    ["IMU e MAG em cinza", "Esperado no protótipo atual: até 26/11/2026 o ICM-20948 não estava ligado. Se estiver, confira a ligação; o comando "
                           "`scan` no `ver_dados.ps1` lista os sensores"],
    ["GNSS em cinza", "Leve a antena para céu aberto e espere alguns minutos"],
    ["Altitude errada com o foguete parado", "Reinicie o protótipo parado, no ponto de lançamento"],
    ["“Aquisição do foguete interrompida”", "A USB foi desconectada. O que chegou está salvo. Reconecte e clique em **▶ Iniciar**"],
    ["“telemetry.dll não carregada”", "Pode continuar: o programa usa a versão em C#. Para recompilar, rode `native\\build.bat`"],
    ["“A frequência de corte deve ficar entre 0 e fs/2”", "Corrija **fc** ou **fs**. A conferência vale também para as origens do foguete"]], [36, 64]))
A(H2("Conferir o módulo do DevKit"))
A(P("O módulo já voltou uma vez à configuração de fábrica e parou de receber. Com o supervisório parado:"))
A(N("Abra o terminal na porta do DevKit: `.\\ver_dados.ps1 -Port COM4`.",
    "Envie `txt` e depois `at AT+REGION ?`. A resposta deve ser 1 (AU915).",
    "Se for outra, envie `config` e espere terminar. O comando regrava a região, as chaves e o modo P2P.",
    "Envie `bin`, feche com Ctrl+C e inicie o supervisório."))
A(H2("Limitações desta versão"))
A(L("Por rádio, cada salto normal de sequência gera um evento `PERDA_SEQ`.",
    "O programa não mostra RSSI nem SNR. Para essas medidas, use os scripts de `estacao_solo_robocore`.",
    "As mensagens de evento de voo enviadas por rádio (decolagem, apogeu e pouso) só aparecem no modo `txt` do DevKit."))

A(H1("Lista de conferência para ensaio"))
A(H2("Antes"))
A(L("Antena do rádio conectada no protótipo e no DevKit", "Bateria carregada e notebook com carga", "Protótipo ligado parado, no ponto de lançamento",
    "Modo `devkit` enviado (se for por rádio)", "Origem, porta e descrição da sessão conferidas",
    "AO VIVO, com a taxa esperada: 25 Hz na USB ou cerca de 4 Hz no rádio", "BARO e GNSS em verde; IMU e MAG também, se o ICM-20948 estiver ligado",
    "Altitude perto de 0 m e fase SOLO; |a| perto de 1 g, se houver IMU", "**Zerar máx.** clicado", c="chk"))
A(H2("Depois"))
A(L("**■ Parar** clicado e número de quadros gravados anotado", "CSV exportado e conferido", "Cópia do `telemetria.db` feita com o programa fechado", c="chk"))

A(H1("Documentação relacionada e histórico de revisões"))
A(L("TCC: “Sistema de telemetria para foguetes com comunicação LoRa ponto a ponto”, IFPR Telêmaco Borba, 2026 (v3).",
    "Folha de dados da placa TLM-1 (TELEMETRY v2.0).",
    "Supervisório: `docs/FOGUETE.md` e `docs/ARQUITETURA.md`, no repositório `supervisorio-telemetria`.",
    "Estação de solo: `estacao_solo_robocore/LEIAME.md`, no repositório `telemetria-prometeu`.", "Arquivos-fonte: `github.com/dbrll01`"))
A(T("Histórico de revisões", ["Data", "Versão", "Notas da versão"], [
    [DATA, VERSAO, "Primeira edição. Inclui o replay e a exportação de sessões de voo, o estado PARADO, os contadores do foguete na aba "
                   "Qualidade do enlace e a velocidade vertical por tempo."]], [14, 10, 76]))

CAPA = f"""<div class='capa'><div class='t'><span>DANIEL BRASILEIRO · IFPR TELÊMACO BORBA</span><span>MADE IN BRAZIL</span></div>
<h6>Supervisório</h6><div class='a'>Sistema de telemetria do foguete Prometeu</div><div class='b'>Aquisição, visualização e registro de dados de voo</div>
<div class='r'></div><div class='d'>Windows · C# / WPF · SQLite · CRC-16 · USB e LoRa 915 MHz · Replay · CSV</div>
<div class='e'>Quadro de voo de <strong>57 bytes</strong> · Foguete <strong>Prometeu</strong></div><img src='{URL}/figuras/voo_subida.png'>
<div class='f'><div><strong>Manual de uso</strong>Versão {VERSAO} · Edição para impressão</div>
<div style='text-align:right'>Português<br><code>github.com/dbrll01</code></div></div></div>"""

montar(OUT, CAPA, "".join(c), f"Manual de uso do supervisório v{VERSAO}", "Sistema de telemetria do foguete Prometeu",
       f"<b>Supervisório</b> Manual v{VERSAO}", "TELEMETRY v2.0 · Prometeu", "Daniel Brasileiro · github.com/dbrll01 · Made in Brazil")
