"""Procura valores e afirmações antigas (dicionário F) em todos os documentos do projeto. Rodar na raiz depois de cada mudança."""
import glob,re,subprocess,os,sys,pymupdf,docx
docs={}
for n,g in {"TCC":"TCC_*_v3.pdf","DATASHEET":"PCB*/TLM*.pdf","MEMORIAL":"PCB*/Memorial*.pdf","MANUAL":"MANUAL_Supervisorio.pdf"}.items():
    for f in glob.glob(g): docs[n]=" ".join(" ".join(p.get_text().split()) for p in pymupdf.open(f))
for f in subprocess.check_output(["git","ls-files","*.md"],text=True).split("\n"):
    if f and os.path.exists(f): docs[f]=" ".join(open(f,encoding="utf-8").read().split())
for f in glob.glob("TCC_*_comentarios_respondidos.docx"): docs["RESPOSTAS"]=" ".join(c.text for c in docx.Document(f).comments)
SUP=os.path.expanduser("~/Documents/Portifolio/supervisorio-telemetria/")
for n,f in (("SLIDES","tcc/montar_apresentacao.py"),("sup:FOGUETE",SUP+"docs/FOGUETE.md"),("sup:README",SUP+"README.md")):
    if os.path.exists(f): docs[n]=" ".join(open(f,encoding="utf-8").read().split())
F={"F401":r"F401|RM0368|84 MHz(?! (e|e 20))","autonomia antiga":r"7,0 h|\b9,8 h|8,4 h|51,1 mA|23,4 mA","SF9 corrente":r"77[.,]9","3V3 faixa antiga":r"3[.,]20[ –]|3[.,]36","baro 0,66":r"0[.,]66 m","1,5 km":r"1[.,]5 km","SNR crua":r"2[67],\d dB","IMU ausente":r"não (estava |está )?(montad|ligad)[oa]|ICM-20948 ausente|IMU ausente","esquemático":r"esquem[áa]tico","TCC v2":r"TCC v2|Brasileiro_v2","privado":r"reposit[óo]rio é privado|\(privado\)","ramo antigo":r"feature/aba-voo","satélites":r"4 a 10 sat","pendente campo":r"campo por distância: pendente","camadas antigas":r"35 × 45","HIL quadros":r"\b(312|357)\b","Rev memorial":r"Rev\. 2\b","v0.2":r"Datasheet_v0\.2","bidirecional":r"bidirecional|igni[çc][ãa]o remota"}
for k,rx in F.items():
    print("##",k)
    for n,t in docs.items():
        for m in list(re.finditer(rx,t))[:6]: print("   ",n,"|",t[max(0,m.start()-60):m.end()+50])
