from collections import defaultdict,deque
from pathlib import Path
import string,json,xml.etree.ElementTree as ET
D=string.digits; A=string.ascii_uppercase
paths={'ID_EQUIPO':[list('EQ-')+[A]*3+['-']+[D]*3],'TIPO_VAL':[list(x) for x in ['PREVENTIVO','CORRECTIVO']],'PRIORIDAD_VAL':[list(x) for x in ['BAJA','MEDIA','ALTA','CRITICA']],'ACCION_VAL':[list(x) for x in ['INSPECCIONAR','LIMPIAR','CALIBRAR','REPARAR','REEMPLAZAR']],'FECHA_VAL':[[D]*4+['-']+[D]*2+['-']+[D]*2],'ID_TECNICO':[list('TEC-')+[D]*3]}
def make(branches):
    n=1; edges=[]; finals=[]
    for path in branches:
        start=n;n+=1;edges.append((0,'',start))
        for chars in path:
            end=n;n+=1;edges.extend((start,c,end) for c in chars);start=end
        finals.append(start)
    alpha=sorted({c for _,c,_ in edges if c}); trans=defaultdict(set)
    for a,c,b in edges:trans[a,c].add(b)
    def closure(states):
        out=set(states); todo=list(states)
        while todo:
            for b in trans[todo.pop(),'']-out:out.add(b);todo.append(b)
        return frozenset(out)
    init=closure([0]); ids={init:0}; q=deque([init]); de=[]; df=[]
    while q:
        s=q.popleft();i=ids[s]
        if s.intersection(finals):df.append(i)
        for c in alpha:
            t=closure(set().union(*(trans[a,c] for a in s)))
            if t not in ids:ids[t]=len(ids);q.append(t)
            de.append((i,c,ids[t]))
    return {'nfa':{'states':n,'finals':finals,'edges':edges},'dfa':{'states':len(ids),'finals':df,'edges':de}}
def accepts(machine,text):
    t={(a,c):b for a,c,b in machine['edges']};s=0
    for c in text:
        s=t.get((s,c),-1)
        if s<0:return False
    return s in machine['finals']
def jff(machine,path):
    root=ET.Element('structure');ET.SubElement(root,'type').text='fa';a=ET.SubElement(root,'automaton')
    for i in range(machine['states']):
        s=ET.SubElement(a,'state',id=str(i),name='q'+str(i));ET.SubElement(s,'x').text=str(80+(i%8)*110);ET.SubElement(s,'y').text=str(80+(i//8)*90)
        if i==0:ET.SubElement(s,'initial')
        if i in machine['finals']:ET.SubElement(s,'final')
    for f,c,t in machine['edges']:
        tr=ET.SubElement(a,'transition');ET.SubElement(tr,'from').text=str(f);ET.SubElement(tr,'to').text=str(t);ET.SubElement(tr,'read').text=c
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
if __name__=='__main__':
    p=Path(__file__).parent; (p/'jflap').mkdir(exist_ok=True);m={k:make(v) for k,v in paths.items()}
    for k,v in m.items():
        for typ,ma in v.items():jff(ma,p/'jflap'/f'{k}_{typ}.jff')
        for x in paths[k]:assert accepts(v['dfa'],''.join(c[0] for c in x))
        assert not accepts(v['dfa'],'?')
    (p/'automatas.json').write_text(json.dumps(m));print({k:(v['nfa']['states'],v['dfa']['states']) for k,v in m.items()})
