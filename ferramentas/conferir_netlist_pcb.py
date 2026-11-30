"""Confere a lista de conexões gravada no leiaute KiCad (a v2.0 não tem esquemático, então não há ERC).

Uso: python ferramentas/conferir_netlist_pcb.py PCB_TELEMETRY_v2.0_Prometeu/kicad/telemetria.kicad_pcb [U1 U2 ...]
Mostra redes, pads sem rede, redes com um único pad e, para cada referência pedida, o mapa pino -> rede.
"""
import re,collections,io,sys
t=io.open(sys.argv[1],encoding='utf-8').read()
# split footprints
fps=[]; i=0
for m in re.finditer(r'\n\t?\s*\(footprint "',t):
    fps.append(m.start())
fps.append(len(t))
nets=collections.defaultdict(list); semnet=[]
for a,b in zip(fps,fps[1:]):
    blk=t[a:b]
    ref=re.search(r'\(property "Reference" "([^"]+)"',blk) or re.search(r'\(fp_text reference "([^"]+)"',blk)
    ref=ref.group(1) if ref else '?'
    val=re.search(r'\(property "Value" "([^"]+)"',blk); val=val.group(1) if val else ''
    for pm in re.finditer(r'\(pad "([^"]*)" (\w+)',blk):
        # pad block until next "(pad " 
        s=pm.start(); e=blk.find('(pad "',s+5); e=len(blk) if e<0 else e
        pb=blk[s:e]
        if pm.group(2)=='np_thru_hole' or pm.group(1)=='': continue
        nm=re.search(r'\(net (\d+) "([^"]*)"\)',pb)
        if nm: nets[nm.group(2)].append(f"{ref}.{pm.group(1)}")
        else: semnet.append(f"{ref}.{pm.group(1)} ({val})")
print("footprints:",len(fps)-1,"redes:",len(nets),"pads com rede:",sum(map(len,nets.values())),"pads sem rede:",len(semnet))
um=[(n,p) for n,p in nets.items() if len(p)==1 and not n.startswith('unconnected-')]
print("redes com um único pad (possível erro):",len(um))
for n,p in sorted(um): print("  ",n,p)
nc=[n for n in nets if n.startswith('unconnected-')]
print("pads marcados como não conectados:",len(nc))
print("sem rede:",semnet[:60])
for k in ['GND','+3V3','VBUS','VBAT','+1V8']:
    for n in nets:
        if n.strip('/').upper()==k.upper(): print(k,len(nets[n]))
print(sorted(nets)[:80])
pin=collections.defaultdict(dict)
for n,ps in nets.items():
    for p in ps:
        r,k=p.split('.',1); pin[r][k]=n
for r in sys.argv[2:]:
    print(r, dict(sorted(pin[r].items(), key=lambda x:(len(x[0]),x[0]))))
