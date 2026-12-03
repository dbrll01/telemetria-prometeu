"""Gera uma cópia do TCC v3 com a resposta a cada comentário do orientador (revisão de 28/11/2026).

Cada comentário é reposto no trecho correspondente do v3, com o texto original do orientador e a resposta do autor.
Entrada: TCC_Telemetria_LoRa_Daniel_Brasileiro_v3.docx (gerado por montar_tcc_v2.py).
Saída:   TCC_Telemetria_LoRa_Daniel_Brasileiro_v3_comentarios_respondidos.docx
"""
import os
import docx

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "TCC_Telemetria_LoRa_Daniel_Brasileiro_v3.docx")
OUT = os.path.join(RAIZ, "TCC_Telemetria_LoRa_Daniel_Brasileiro_v3_comentarios_respondidos.docx")
AUTOR, INICIAIS = "Daniel Brasileiro de Jesus", "DBJ"

# (início do parágrafo no v3, comentário do orientador, resposta)
COMENTARIOS = [
    ("GUSTAVO BILOBRAN NEVES", "Lembrar de atualizar",
     "{membro2}"),
    ("Este trabalho apresenta o projeto", "Verificar se a fonte do resumo é mesmo Arial",
     "Verificado: Arial 12, justificado, sem recuo e com espaçamento simples, como pede o item 1.1 b do template. "
     "A nota \"Fonte times 10\" do exemplo do template contradiz o item 1.1 b; foi seguido o item 1.1 b."),
    ("Este trabalho apresenta o projeto", "O Resumo tem 268 palavras; o template limita a 250.",
     "Resolvido: o resumo passou a 243 palavras e o abstract a 223."),
    ("Este trabalho apresenta o projeto", "Esses requisitos estão no decorrer do trabalho?",
     "Sim: os requisitos RQ1 a RQ9 estão no Quadro 2 (subseção 3.1). O Quadro 4 (Apêndice B) agora identifica cada "
     "verificação pelo requisito, a subseção 4.7 resume a situação de cada um e o fim do resumo diz quais foram "
     "atendidos e quais dependem da placa definitiva."),
    ("Foguetes experimentais desenvolvidos", "Vírgula entre sujeito e verbo. Retirar a vírgula antes de \"reúnem\"",
     "Resolvido: vírgula retirada."),
    ("Quadro 1 –", "Centralizar legenda e fonte dos Quadros 1–5, mantendo-as abaixo (como pede o template).",
     "Resolvido: legendas e fontes dos Quadros 1 a 5 centralizadas e abaixo dos quadros, como nas figuras."),
    ("Perda inferior a 5 % a 500 m", "Primeira ocorrência de RSSI, colocar também por extenso",
     "Resolvido: RSSI por extenso na primeira ocorrência (Quadro 1); depois, só a sigla. Também foram expandidas na "
     "primeira ocorrência USB, GND, TR, ERC e WPF."),
    ("(1)", "Refazer as equações no editor de equações do Word; a Eq. (3) e a Eq. (6) ficam pouco legíveis como texto.",
     "Resolvido: as nove equações foram refeitas no editor de equações do Word, com frações, expoentes, teto e "
     "radicais."),
    ("É importante distinguir a camada física", "\"Trocam\" implica ida e volta, o que contradiz \"unidirecional\".",
     "Resolvido: trocado por \"o transmissor envia os pacotes diretamente ao receptor\"."),
    ("O leiaute foi desenvolvido no KiCad",
     "Dizer se a USB-C carrega a bateria LiPo e descrever a proteção e a medição da tensão da bateria.",
     "Resolvido: a placa não carrega a bateria (carregador externo) nem mede sua tensão. USB-C e bateria são "
     "combinadas por diodos Schottky, que também protegem contra inversão da bateria. A medição por divisor resistivo "
     "em uma entrada analógica ficou como melhoria para a próxima revisão."),
    ("Figura 2 –", "O esquemático não aparece no artigo. Publicar os arquivos do KiCad, o firmware e os dados dos "
                   "ensaios em um repositório público e citá-lo aqui",
     "{repositorio}"),
    ("Quadro 3 –", "Especificar o formato de cada campo (tipo, escala, ordem dos bytes).",
     "Resolvido: o Quadro 3 traz o tipo e a escala de cada campo, e o título, a ordem dos bytes (little-endian); os "
     "parâmetros do CRC-16 estão na subseção 3.3."),
    ("O firmware foi implementado", "\"firmware\" aparece sem itálico; também \"software-in-the-loop\", "
                                    "\"hardware-in-the-loop\" e \"bootloader\". Uniformizar",
     "Resolvido: firmware, bootloader, watchdog, backup, gateways, software-in-the-loop, hardware-in-the-loop e os "
     "demais termos estrangeiros estão em itálico no texto, nas legendas e nos quadros (o Abstract, em inglês, e as "
     "referências ficaram como estão)."),
    ("O firmware foi implementado", "Agora há duas taxas: 50 Hz no projeto e 25 Hz no protótipo. Definir a taxa da "
                                    "placa definitiva e deixar claro que 25 Hz é restrição do protótipo.",
     "Resolvido: a placa definitiva adquire a 50 Hz com o BMP388, como nas subseções 3.4 e 4.3; os 25 Hz são o limite "
     "do BMP280 do protótipo."),
    ("O ensaio utiliza", "Na bancada, os pacotes enviados foram estimados, e não contados. Declarar como limitação e "
                         "explicar como o \"pacote corrompido\" foi identificado.",
     "Resolvido: o texto diz que os enviados foram estimados pela taxa medida vezes a janela, com incerteza de ±1 "
     "pacote, e que isso é uma limitação do ensaio. Corrompido é o pacote que o módulo receptor sinaliza com erro de "
     "CRC da camada física."),
    ("Em campo, o transmissor é levado", "A fonte da Tabela 3 informa paradas de 65 s a 257 s. Corrigir. Dizer também "
                                         "por que o percurso, planejado até cerca de 2 km, não passou de 583 m.",
     "{percurso}"),
    ("Como o sistema ainda não foi lançado", "Conferir os termos de uso dos registros e, se possível, citar o autor "
                                             "dos voos.",
     "{termos}"),
    ("Na etapa HIL", "Descrever o supervisório em uma ou duas frases.",
     "Resolvido: supervisório desenvolvido pelo autor em C# com WPF; lê os quadros pela porta serial, confere o CRC-16, "
     "grava as sessões em banco SQLite e mostra as grandezas e a fase de voo em gráficos."),
    ("O principal produto do trabalho", "Executar e relatar o ERC.",
     "{erc}"),
    ("Mesmo no cenário mais exigente", "O texto diz que a revisão \"é discutida na seção 5\", mas a Conclusão só diz "
                                       "que os valores \"devem ser revistos\"",
     "Resolvido: a Tabela 2 foi recalculada com o STM32F411CEU6 a 96 MHz, o microcontrolador do projeto e dos ensaios, e "
     "com a queda no diodo da bateria; a autonomia no cenário mais exigente passou a 6,6 h. A seção 5 registra que são "
     "estimativas sem medição e que, mesmo com o dobro da corrente do microcontrolador, ela ficaria acima de cinco horas."),
    ("A Tabela 3 apresenta os resultados", "Colocar esses dados (altura das antenas, visada e obstáculos).",
     "{antenas}"),
    ("Em bancada, a taxa de recepção foi de 99,7", "Explicar como o pacote corrompido foi identificado.",
     "Resolvido: pelo evento de erro de CRC da camada física informado pelo módulo receptor (1 caso, na primeira "
     "repetição)."),
]

PENDENTE = "Pendente: depende de informação do autor."


def respostas(texto_doc):
    """Respostas que dependem do que já foi preenchido no documento."""
    tem = lambda s: s in texto_doc
    return {
        "membro2": PENDENTE + " Nome do segundo membro da banca." if tem("NOME DO MEMBRO 2")
        else "Resolvido: membros da banca atualizados na capa (Ronaldo Mendes Evaristo e Gustavo Bilobran Neves).",
        "repositorio": "Resolvido: o repositório com os arquivos do KiCad, o firmware e os dados dos ensaios é citado na "
                       "metodologia (Brasileiro, 2026) e nas referências; o repositório é público, com as coordenadas "
                       "GPS dos ensaios deslocadas para um referencial fictício que preserva as distâncias. A v2.0 não tem esquemático: foi "
                       "desenhada direto no leiaute, como agora dizem o objetivo (b) e as subseções 3.2 e 4.1." + (
                           "" if not tem("[informar o resultado do ERC") else
                           " O esquemático da v2.0 ainda precisa ser incluído no repositório."),
        "percurso": "Resolvido: a duração das paradas (65 s a 257 s) está na subseção 4.4. A subseção 4.4 explica que a "
                    "recepção cessou depois de 583 m por obstrução, e não por distância, e que o automóvel não passou de "
                    "cerca de 760 m." + (" Falta informar por que o percurso ficou abaixo dos 2 km."
                                         if tem("[informar o motivo do percurso") else ""),
        "termos": "{termos_txt}",
        "erc": PENDENTE + " O pacote do projeto só tem o leiaute (.kicad_pcb); falta o esquemático da v2.0 para "
                          "executar o ERC." if tem("[informar o resultado do ERC") else
        ("Resolvido: a v2.0 foi desenhada direto no editor de leiaute, sem esquemático (o projeto KiCad não tem folhas de "
         "esquemático), então não há ERC. Em seu lugar, a lista de conexões do leiaute foi conferida por script: 41 redes, "
         "249 terminais, nenhuma rede com um único terminal, todas as alimentações e terras ligadas; os 56 terminais sem "
         "conexão são pinos livres, saídas e interrupções não usadas e terminais mecânicos. O resultado está na subseção 4.1."),
        "antenas": PENDENTE + " Altura das antenas, visada e obstáculos de cada parada."
        if tem("[Informar a altura das antenas") else "Resolvido: altura das antenas, visada e obstáculos incluídos.",
    }


def paragrafos(d):
    for p in d.paragraphs:
        yield p
    for t in d.tables:
        for r in t.rows:
            for c in r.cells:
                yield from c.paragraphs


def main(termos_txt=None):
    d = docx.Document(SRC)
    texto = "\n".join(p.text for p in paragrafos(d))
    resp = respostas(texto)
    resp["termos"] = termos_txt or (
        "Resolvido: os termos foram conferidos no site pelo autor. O uso é gratuito, e o site pede crédito com link quando "
        "os dados são usados em produto ou serviço comercial. O trabalho é acadêmico, mas o crédito foi incluído nas fontes "
        "da Tabela 4 e da Figura 11 e nas referências. A página do foguete informa só que é um kit Estes Payloader II de um "
        "estágio, construído por Bernard, sem sobrenome; o nome foi citado na subseção 3.6 e na referência.")
    pend = 0
    for inicio, orig, r in COMENTARIOS:
        r = r.format(**resp)
        alvo = next((p for p in paragrafos(d) if p.text.strip().startswith(inicio)), None)
        if alvo is None:
            raise KeyError(inicio)
        runs = [x for x in alvo.runs if x.text.strip()] or alvo.runs
        d.add_comment(runs=[runs[0], runs[-1]], text=f"Orientador: {orig}\nResposta: {r}", author=AUTOR,
                      initials=INICIAIS)
        pend += r.startswith("Pendente")
    d.save(OUT)
    print(f"salvo: {OUT} ({len(COMENTARIOS)} comentários respondidos, {pend} pendentes)")


if __name__ == "__main__":
    main()
