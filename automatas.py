from collections import defaultdict, deque
from pathlib import Path
import json
import string
import re
import xml.etree.ElementTree as ET

DIGITS = string.digits
UPPER = string.ascii_uppercase
LOWER = string.ascii_lowercase
ACCENTS = 'ÁÉÍÓÚÜÑáéíóúüñ'
PUNCT = ',.:;-/()'
TEXT_NON_SPACE = UPPER + LOWER + ACCENTS + DIGITS + PUNCT
TEXT_ALL = TEXT_NON_SPACE + ' '
SERVICIO_TAIL = UPPER + DIGITS + '_'


def subset_determinize(n_states, finals, edges):
    alpha = sorted({c for _, c, _ in edges if c})
    trans = defaultdict(set)
    for a, c, b in edges:
        trans[a, c].add(b)

    def closure(states):
        out = set(states)
        todo = list(states)
        while todo:
            cur = todo.pop()
            for nxt in trans[cur, ''] - out:
                out.add(nxt)
                todo.append(nxt)
        return frozenset(out)

    init = closure([0])
    ids = {init: 0}
    queue = deque([init])
    dfa_edges = []
    dfa_finals = []
    finals_set = set(finals)

    while queue:
        subset = queue.popleft()
        src = ids[subset]
        if subset & finals_set:
            dfa_finals.append(src)
        for ch in alpha:
            nxt_set = closure(set().union(*(trans[s, ch] for s in subset)))
            if not nxt_set:
                continue
            if nxt_set not in ids:
                ids[nxt_set] = len(ids)
                queue.append(nxt_set)
            dfa_edges.append((src, ch, ids[nxt_set]))

    return {
        'nfa': {'states': n_states, 'finals': sorted(finals_set), 'edges': edges},
        'dfa': {'states': len(ids), 'finals': sorted(dfa_finals), 'edges': dfa_edges,
                'subsets': [sorted(subset) for subset in ids]},
    }


def make_branches(branches):
    n = 1
    edges = []
    finals = []
    for path in branches:
        start = n
        n += 1
        edges.append((0, '', start))
        for chars in path:
            end = n
            n += 1
            edges.extend((start, ch, end) for ch in chars)
            start = end
        finals.append(start)
    return subset_determinize(n, finals, edges)


SERVICIOS_PERMITIDOS = [
    'UCI_ADULTOS',
    'UCI_PEDIATRICA',
    'EMERGENCIA',
    'HOSPITALIZACION',
    'CENTRO_QUIRURGICO',
    'CUIDADOS_INTENSIVOS',
    'NEONATOLOGIA',
    'IMAGENOLOGIA',
    'LABORATORIO',
]


def make_servicio():
    return make_branches([list(x) for x in SERVICIOS_PERMITIDOS])


def make_contacto():
    edges = []
    for i in range(9):
        edges.extend((i, ch, i + 1) for ch in DIGITS)
    return subset_determinize(10, list(range(3, 10)), edges)


def make_texto():
    edges = [(0, '"', 1), (1, ' ', 1)]
    edges.extend((1, ch, 2) for ch in TEXT_NON_SPACE)
    edges.extend((2, ch, 2) for ch in TEXT_ALL)
    edges.append((2, '"', 3))
    return subset_determinize(4, [3], edges)


TOKEN_SPECS = [
    {
        'token': 'ID_ORDEN',
        'shared_by': ['CODIGO_ORDEN'],
        'example': 'OT-2026-0081',
        'regex': 'OT-[0-9]{4}-[0-9]{4}',
        'set_notation': '{"OT-"} · D⁴ · {"-"} · D⁴, D={0..9}',
        'builder': lambda: make_branches([['O', 'T', '-'] + [DIGITS] * 4 + ['-'] + [DIGITS] * 4]),
        'valid': ['OT-2026-0081', 'OT-2025-0001'],
        'invalid': ['OT-26-0081', 'OT-2026-081', 'ORD-2026-0081'],
    },
    {
        'token': 'ID_SOLICITUD',
        'shared_by': ['SOLICITUD'],
        'example': 'SOL-2026-0042',
        'regex': 'SOL-[0-9]{4}-[0-9]{4}',
        'set_notation': '{"SOL-"} · D⁴ · {"-"} · D⁴, D={0..9}',
        'builder': lambda: make_branches([['S', 'O', 'L', '-'] + [DIGITS] * 4 + ['-'] + [DIGITS] * 4]),
        'valid': ['SOL-2026-0042', 'SOL-2026-0001'],
        'invalid': ['SOL-26-0042', 'SOL-2026-042', 'SOL-2026-ABCD'],
    },
    {
        'token': 'SERVICIO_VAL',
        'shared_by': ['SERVICIO'],
        'example': 'UCI_ADULTOS',
        'regex': '(UCI_ADULTOS|UCI_PEDIATRICA|EMERGENCIA|HOSPITALIZACION|CENTRO_QUIRURGICO|CUIDADOS_INTENSIVOS|NEONATOLOGIA|IMAGENOLOGIA|LABORATORIO)',
        'set_notation': '{"UCI_ADULTOS", "UCI_PEDIATRICA", "EMERGENCIA", "HOSPITALIZACION", "CENTRO_QUIRURGICO", "CUIDADOS_INTENSIVOS", "NEONATOLOGIA", "IMAGENOLOGIA", "LABORATORIO"}',
        'builder': make_servicio,
        'valid': ['UCI_ADULTOS', 'EMERGENCIA', 'CENTRO_QUIRURGICO'],
        'invalid': ['uci_adultos', 'URGENTE', 'OTRO'],
    },
    {
        'token': 'TEXTO',
        'shared_by': ['UBICACION', 'FALLA', 'MOMENTO_FALLA', 'ALARMA'],
        'example': '"Pabellón B, piso 2, box 04"',
        'regex': '" *[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9,.:;\\-/()][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 ,.:;\\-/()]*"',
        'set_notation': '{"\\""} · {" "}* · Tₙ · T* · {"\\""}, Tₙ=L∪Lₘ∪Tildes∪D∪Signos, T=Tₙ∪{" "}',
        'builder': make_texto,
        'valid': [
            '"Pabellón B, piso 2, box 04"',
            '"La pantalla permanece en negro al encender"',
            '"Durante la revisión previa al uso"',
            '"E-17"',
        ],
        'invalid': ['""', '"   "', '"Falla@critica"', '"Sin cierre'],
    },
    {
        'token': 'ID_REPORTANTE',
        'shared_by': ['REPORTANTE'],
        'example': 'PER-103',
        'regex': 'PER-[0-9]{3}',
        'set_notation': '{"PER-"} · D³, D={0..9}',
        'builder': lambda: make_branches([['P', 'E', 'R', '-'] + [DIGITS] * 3]),
        'valid': ['PER-103', 'PER-001'],
        'invalid': ['PER-13', 'PER-A03', 'TEC-103'],
    },
    {
        'token': 'FECHA_VAL',
        'shared_by': ['FECHA_REPORTE', 'FECHA'],
        'example': '2026-11-26',
        'regex': '[0-9]{4}-[0-9]{2}-[0-9]{2}',
        'set_notation': 'D⁴ · {"-"} · D² · {"-"} · D², D={0..9}',
        'builder': lambda: make_branches([[DIGITS] * 4 + ['-'] + [DIGITS] * 2 + ['-'] + [DIGITS] * 2]),
        'valid': ['2026-11-26', '2024-02-29'],
        'invalid': ['26-11-2026', '2026/11/26', '2026-1-26'],
    },
    {
        'token': 'HORA_VAL',
        'shared_by': ['HORA_REPORTE', 'HORA'],
        'example': '09:35',
        'regex': '[0-9]{2}:[0-9]{2}',
        'set_notation': 'D² · {":"} · D², D={0..9}',
        'builder': lambda: make_branches([[DIGITS] * 2 + [':'] + [DIGITS] * 2]),
        'valid': ['09:35', '10:05'],
        'invalid': ['9:35', '09-35', '10:05:00'],
    },
    {
        'token': 'ID_EQUIPO',
        'shared_by': ['EQUIPO'],
        'example': 'EQ-VEN-023',
        'regex': 'EQ-[A-Z]{3}-[0-9]{3}',
        'set_notation': '{"EQ-"} · A³ · {"-"} · D³, A={A..Z}, D={0..9}',
        'builder': lambda: make_branches([['E', 'Q', '-'] + [UPPER] * 3 + ['-'] + [DIGITS] * 3]),
        'valid': ['EQ-VEN-023', 'EQ-MON-001'],
        'invalid': ['EQ-VE1-023', 'EQ-VEN-23', 'VEN-023'],
    },
    {
        'token': 'ESTADO_EQUIPO_VAL',
        'shared_by': ['ESTADO_EQUIPO'],
        'example': 'NO_DISPONIBLE',
        'regex': '(NO_DISPONIBLE|OPERATIVO_CON_FALLA|FUERA_DE_SERVICIO|RESTRINGIDO)',
        'set_notation': '{"NO_DISPONIBLE", "OPERATIVO_CON_FALLA", "FUERA_DE_SERVICIO", "RESTRINGIDO"}',
        'builder': lambda: make_branches([
            list(x) for x in ['NO_DISPONIBLE', 'OPERATIVO_CON_FALLA', 'FUERA_DE_SERVICIO', 'RESTRINGIDO']
        ]),
        'valid': ['NO_DISPONIBLE', 'OPERATIVO_CON_FALLA'],
        'invalid': ['INOPERATIVO', 'NO DISPONIBLE'],
    },
    {
        'token': 'CONTACTO_VAL',
        'shared_by': ['CONTACTO'],
        'example': '214',
        'regex': '[0-9]{3,9}',
        'set_notation': 'D³ ∪ D⁴ ∪ ... ∪ D⁹, D={0..9}',
        'builder': make_contacto,
        'valid': ['214', '987654321'],
        'invalid': ['21', '1234567890', '21A'],
    },
    {
        'token': 'TIPO_VAL',
        'shared_by': ['TIPO'],
        'example': 'CORRECTIVO',
        'regex': '(PREVENTIVO|CORRECTIVO)',
        'set_notation': '{"PREVENTIVO", "CORRECTIVO"}',
        'builder': lambda: make_branches([list(x) for x in ['PREVENTIVO', 'CORRECTIVO']]),
        'valid': ['CORRECTIVO', 'PREVENTIVO'],
        'invalid': ['OTRO', 'URGENTE'],
    },
    {
        'token': 'PRIORIDAD_VAL',
        'shared_by': ['PRIORIDAD'],
        'example': 'ALTA',
        'regex': '(BAJA|MEDIA|ALTA|CRITICA)',
        'set_notation': '{"BAJA", "MEDIA", "ALTA", "CRITICA"}',
        'builder': lambda: make_branches([list(x) for x in ['BAJA', 'MEDIA', 'ALTA', 'CRITICA']]),
        'valid': ['ALTA', 'CRITICA'],
        'invalid': ['URGENTE', 'alta'],
    },
    {
        'token': 'ACCION_VAL',
        'shared_by': ['ACCION'],
        'example': 'INSPECCIONAR',
        'regex': '(INSPECCIONAR|LIMPIAR|CALIBRAR|REPARAR|REEMPLAZAR)',
        'set_notation': '{"INSPECCIONAR", "LIMPIAR", "CALIBRAR", "REPARAR", "REEMPLAZAR"}',
        'builder': lambda: make_branches([
            list(x) for x in ['INSPECCIONAR', 'LIMPIAR', 'CALIBRAR', 'REPARAR', 'REEMPLAZAR']
        ]),
        'valid': ['INSPECCIONAR', 'CALIBRAR'],
        'invalid': ['AJUSTAR', 'REVISAR'],
    },
    {
        'token': 'ID_TECNICO',
        'shared_by': ['TECNICO'],
        'example': 'TEC-014',
        'regex': 'TEC-[0-9]{3}',
        'set_notation': '{"TEC-"} · D³, D={0..9}',
        'builder': lambda: make_branches([['T', 'E', 'C', '-'] + [DIGITS] * 3]),
        'valid': ['TEC-014', 'TEC-001'],
        'invalid': ['TEC-14', 'TEC-A14'],
    },
]


# Fixed tokens are grouped for teaching; Lark keeps each KW_* and brace distinct.
KEYWORDS = re.findall(r'^KW_[A-Z_]+\.2: /([A-Z_]+)', Path(__file__).with_name('biomant.lark').read_text(encoding='utf-8'), re.M)
TOKEN_SPECS.extend([
    {
        'token': 'PALABRAS_RESERVADAS', 'shared_by': ['KW_' + word for word in KEYWORDS],
        'example': 'FECHA_REPORTE', 'regex': '(' + '|'.join(KEYWORDS) + ')',
        'set_notation': '{' + ', '.join(KEYWORDS) + '}',
        'builder': lambda: make_branches([list(word) for word in KEYWORDS]),
        'valid': KEYWORDS, 'invalid': ['equipo', 'FECHA_EXTRA', 'OTX'],
    },
    {
        'token': 'DELIMITADORES', 'shared_by': ['LBRACE', 'RBRACE'],
        'example': '{', 'regex': r'[{}]', 'set_notation': '{"{", "}"}',
        'builder': lambda: make_branches([list('{'), list('}')]),
        'valid': ['{', '}'], 'invalid': ['[', ']', '{}'],
    },
])


def accepts(machine, text):
    trans = {(a, c): b for a, c, b in machine['edges']}
    state = 0
    for ch in text:
        state = trans.get((state, ch), -1)
        if state < 0:
            return False
    return state in machine['finals']


def write_jff(machine, path):
    root = ET.Element('structure')
    ET.SubElement(root, 'type').text = 'fa'
    aut = ET.SubElement(root, 'automaton')
    for i in range(machine['states']):
        st = ET.SubElement(aut, 'state', id=str(i), name=f'q{i}')
        ET.SubElement(st, 'x').text = str(80 + (i % 8) * 110)
        ET.SubElement(st, 'y').text = str(80 + (i // 8) * 90)
        if i == 0:
            ET.SubElement(st, 'initial')
        if i in machine['finals']:
            ET.SubElement(st, 'final')
    for frm, ch, to in machine['edges']:
        tr = ET.SubElement(aut, 'transition')
        ET.SubElement(tr, 'from').text = str(frm)
        ET.SubElement(tr, 'to').text = str(to)
        ET.SubElement(tr, 'read').text = ch
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


def build_all(export_jff=True):
    base = Path(__file__).parent
    jflap_dir = base / 'jflap'
    if export_jff:
        jflap_dir.mkdir(exist_ok=True)
        for old in jflap_dir.glob('*.jff'):
            old.unlink()

    out = {}
    for spec in TOKEN_SPECS:
        token = spec['token']
        machine = spec['builder']()
        for sample in spec['valid']:
            assert accepts(machine['dfa'], sample), f"{token} DFA rejected valid {sample}"
        for bad in spec['invalid']:
            assert not accepts(machine['dfa'], bad), f"{token} DFA accepted invalid {bad}"
        assert not accepts(machine['dfa'], '?'), f"{token} DFA accepted ?"

        if export_jff:
            for kind in ('nfa', 'dfa'):
                write_jff(machine[kind], jflap_dir / f'{token}_{kind}.jff')

        out[token] = {
            'token': token,
            'shared_by': spec['shared_by'],
            'example': spec['example'],
            'regex': spec['regex'],
            'set_notation': spec['set_notation'],
            'nfa': machine['nfa'],
            'dfa': machine['dfa'],
            'jflap_files': {
                'nfa': f'jflap/{token}_nfa.jff',
                'dfa': f'jflap/{token}_dfa.jff',
            },
            'jflap_cases': {
                'valid': spec['valid'],
                'invalid': spec['invalid'],
            },
            'verification': {
                'python_dfa': 'Verificado automáticamente en Python',
                'jflap_gui': 'Pendiente de apertura y prueba visual manual en JFLAP',
            },
        }
    return out


if __name__ == '__main__':
    machines = build_all(export_jff=True)
    Path(__file__).with_name('automatas.json').write_text(
        json.dumps(machines, ensure_ascii=False),
        encoding='utf-8',
    )
    summary = {k: (v['nfa']['states'], v['dfa']['states']) for k, v in machines.items()}
    print(f'Generados {len(machines)} tipos de token ({len(machines) * 2} archivos .jff):')
    print(json.dumps(summary, indent=2))
