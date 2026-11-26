from pathlib import Path
from datetime import date
import json, sqlite3
from lark import Lark, Tree, Token, UnexpectedInput, UnexpectedCharacters
PARSER = Lark.open(str(Path(__file__).with_name('biomant.lark')), start='orden', parser='lalr', lexer='basic', propagate_positions=True)
EQUIPOS={'EQ-VEN-023','EQ-MON-001','EQ-BOM-002'}
TECNICOS={'TEC-014','TEC-001','TEC-002'}
SQL='INSERT INTO orden_mantenimiento (equipo, tipo, prioridad, accion, fecha, tecnico) VALUES (?, ?, ?, ?, ?, ?);'
FIELDS=('equipo','tipo','prioridad','accion','fecha','tecnico')
SAMPLE='OT {\n EQUIPO EQ-VEN-023\n TIPO CORRECTIVO\n PRIORIDAD ALTA\n ACCION CALIBRAR\n FECHA 2026-10-29\n TECNICO TEC-014\n}'
def tree_dict(n):
    if isinstance(n,Token): return {'label':n.type+': '+str(n),'children':[]}
    return {'label':str(n.data),'children':[tree_dict(c) for c in n.children]}
def derivation(tree):
    parts=[tree]; lines=['<orden>']
    while any(isinstance(x,Tree) for x in parts):
        i=next(i for i,x in enumerate(parts) if isinstance(x,Tree)); parts[i:i+1]=parts[i].children
        lines.append('⇒ '+' '.join('<'+str(x.data)+'>' if isinstance(x,Tree) else str(x) for x in parts))
    return '\n'.join(lines)
def analyze(text):
    r={'stage':'lexico','tokens':[],'errors':[],'data':{},'tree':None,'derivation':'','ast':None,'json':'','sql':'','params':[]}
    if not text.strip() or len(text.encode('utf-8'))>2*1024*1024:
        r['errors']=['Entrada vacía o mayor a 2 MiB.'];return r
    try:
        for t in PARSER.lex(text): r['tokens'].append({'token':t.type,'lexeme':str(t),'ok':True,'line':t.line,'column':t.column})
    except UnexpectedCharacters as e:
        r['tokens'].append({'token':'ERROR_LEXICO','lexeme':text[e.pos_in_stream:e.pos_in_stream+1],'ok':False,'line':e.line,'column':e.column});r['errors']=[f'Léxico: símbolo o lexema no reconocido en línea {e.line}, columna {e.column}.']; return r
    r['stage']='sintactico'
    try: tree=PARSER.parse(text)
    except UnexpectedInput as e:
        expected=', '.join(sorted(getattr(e,'expected',[]) or []));r['errors']=[f'Sintáctico: línea {e.line}, columna {e.column}; se esperaba {expected}.'];return r
    d={str(c.data):str(c.children[1]) for c in tree.children if isinstance(c,Tree)}
    r.update(stage='semantico',data=d,tree=tree_dict(tree),derivation=derivation(tree))
    checks={}
    try: date.fromisoformat(d['fecha']);checks['fecha']=True
    except ValueError: checks['fecha']=False;r['errors'].append('Semántico: fecha inexistente.')
    checks['equipo']=d['equipo'] in EQUIPOS;checks['tecnico']=d['tecnico'] in TECNICOS
    if not checks['equipo']:r['errors'].append('Semántico: equipo no registrado en catálogo simulado.')
    if not checks['tecnico']:r['errors'].append('Semántico: técnico no registrado en catálogo simulado.')
    r['ast']={'label':'ORDEN | válida = '+str(not r['errors']).lower(),'children':[{'label':f'{k}: {v}'+(f' | válido = {str(checks[k]).lower()}' if k in checks else ''),'children':[]} for k,v in d.items()]}
    if r['errors']:return r
    r.update(stage='valido',json=json.dumps({'orden_mantenimiento':d},ensure_ascii=False,indent=2),sql=SQL,params=[d[k] for k in FIELDS]);return r
def register_demo(r):
    if r['stage']!='valido':return False
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE orden_mantenimiento (equipo TEXT, tipo TEXT, prioridad TEXT, accion TEXT, fecha TEXT, tecnico TEXT)')
        db.execute(r['sql'],r['params']);return tuple(r['params'])==db.execute('SELECT * FROM orden_mantenimiento').fetchone()
