from contextlib import closing
from pathlib import Path
from datetime import date, time, datetime
import json
import re
import sqlite3
from lark import Lark, Tree, Token, UnexpectedInput, UnexpectedCharacters

PARSER = Lark.open(
    str(Path(__file__).with_name('biomant.lark')),
    start='orden',
    parser='lalr',
    lexer='basic',
    propagate_positions=True,
)

EQUIPOS = {'EQ-VEN-023', 'EQ-MON-001', 'EQ-BOM-002'}
TECNICOS = {'TEC-014', 'TEC-001', 'TEC-002'}
SERVICIOS_CATALOGO = {
    'UCI_ADULTOS',
    'UCI_PEDIATRICA',
    'EMERGENCIA',
    'HOSPITALIZACION',
    'CENTRO_QUIRURGICO',
    'NEONATOLOGIA',
}
REPORTANTES_CATALOGO = {'PER-103', 'PER-101', 'PER-102'}

FIELDS = (
    'codigo_orden',
    'solicitud',
    'servicio',
    'ubicacion',
    'reportante',
    'fecha_reporte',
    'hora_reporte',
    'equipo',
    'falla',
    'momento_falla',
    'estado_equipo',
    'alarma',
    'contacto',
    'tipo',
    'prioridad',
    'accion',
    'fecha',
    'hora',
    'tecnico',
)

SQL = (
    'INSERT INTO orden_mantenimiento ('
    + ', '.join(FIELDS)
    + ') VALUES ('
    + ', '.join(['?'] * len(FIELDS))
    + ');'
)

SAMPLE = (
    'OT {\n'
    '  CODIGO_ORDEN OT-2026-0081\n'
    '  SOLICITUD SOL-2026-0042\n'
    '  SERVICIO UCI_ADULTOS\n'
    '  UBICACION "Pabellón B, piso 2, box 04"\n'
    '  REPORTANTE PER-103\n'
    '  FECHA_REPORTE 2026-11-26\n'
    '  HORA_REPORTE 09:35\n'
    '  EQUIPO EQ-VEN-023\n'
    '  FALLA "La pantalla permanece en negro al encender"\n'
    '  MOMENTO_FALLA "Durante la revisión previa al uso"\n'
    '  ESTADO_EQUIPO NO_DISPONIBLE\n'
    '  CONTACTO 214\n'
    '  TIPO CORRECTIVO\n'
    '  PRIORIDAD ALTA\n'
    '  ACCION INSPECCIONAR\n'
    '  FECHA 2026-11-26\n'
    '  HORA 10:05\n'
    '  TECNICO TEC-014\n'
    '}'
)

FIELD_LABELS = {
    'KW_OT': 'OT',
    'KW_CODIGO_ORDEN': 'CODIGO_ORDEN',
    'KW_SOLICITUD': 'SOLICITUD',
    'KW_SERVICIO': 'SERVICIO',
    'KW_UBICACION': 'UBICACION',
    'KW_REPORTANTE': 'REPORTANTE',
    'KW_FECHA_REPORTE': 'FECHA_REPORTE',
    'KW_HORA_REPORTE': 'HORA_REPORTE',
    'KW_EQUIPO': 'EQUIPO',
    'KW_FALLA': 'FALLA',
    'KW_MOMENTO_FALLA': 'MOMENTO_FALLA',
    'KW_ESTADO_EQUIPO': 'ESTADO_EQUIPO',
    'KW_ALARMA': 'ALARMA',
    'KW_CONTACTO': 'CONTACTO',
    'KW_TIPO': 'TIPO',
    'KW_PRIORIDAD': 'PRIORIDAD',
    'KW_ACCION': 'ACCION',
    'KW_FECHA': 'FECHA',
    'KW_HORA': 'HORA',
    'KW_TECNICO': 'TECNICO',
    'ID_ORDEN': 'CODIGO_ORDEN (OT-AAAA-NNNN)',
    'ID_SOLICITUD': 'SOLICITUD (SOL-AAAA-NNNN)',
    'SERVICIO_VAL': 'SERVICIO',
    'TEXTO': 'Texto entre comillas ("...")',
    'ID_REPORTANTE': 'REPORTANTE (PER-NNN)',
    'FECHA_VAL': 'Fecha (AAAA-MM-DD)',
    'HORA_VAL': 'Hora (HH:MM)',
    'ID_EQUIPO': 'EQUIPO (EQ-AAA-NNN)',
    'ESTADO_EQUIPO_VAL': 'ESTADO_EQUIPO',
    'CONTACTO_VAL': 'CONTACTO (3 a 9 dígitos)',
    'TIPO_VAL': 'TIPO',
    'PRIORIDAD_VAL': 'PRIORIDAD',
    'ACCION_VAL': 'ACCION',
    'ID_TECNICO': 'TECNICO (TEC-NNN)',
    'LBRACE': 'Llave de apertura {',
    'RBRACE': 'Llave de cierre }',
    '$END': 'Fin de la orden',
}

KW_TO_FIELD = {
    k: v for k, v in FIELD_LABELS.items() if k.startswith('KW_')
}


def tree_dict(n):
    if isinstance(n, Token):
        return {'label': f'{n.type}: {n}', 'children': []}
    return {'label': str(n.data), 'children': [tree_dict(c) for c in n.children]}


def derivation(tree):
    parts = [tree]
    lines = ['<orden>']
    while any(isinstance(x, Tree) for x in parts):
        i = next(idx for idx, x in enumerate(parts) if isinstance(x, Tree))
        parts[i : i + 1] = parts[i].children
        lines.append(
            '⇒ '
            + ' '.join(
                f'<{x.data}>' if isinstance(x, Tree) else str(x)
                for x in parts
            )
        )
    return '\n'.join(lines)


def _bad_lexeme_snippet(text, pos):
    tail = text[pos:]
    if tail.startswith('"'):
        m = re.match(r'"[^\r\n]{0,40}', tail)
        return m.group(0) if m else '"'
    m = re.match(r'[^\s{}]{1,40}', tail)
    return m.group(0) if m else tail[:1]


def _parse_hhmm(value):
    hh, mm = map(int, value.split(':'))
    return time(hour=hh, minute=mm)


def _diagnose_syntax_error(exc, tokens):
    expected_raw = sorted(getattr(exc, 'expected', []) or [])
    expected_names = [FIELD_LABELS.get(t, t) for t in expected_raw]
    tok = getattr(exc, 'token', None)
    found_type = tok.type if tok is not None else '$END'
    found_lexeme = str(tok) if tok is not None and str(tok) else 'fin de entrada'
    found_name = FIELD_LABELS.get(found_type, found_type)
    seen_keywords = {
        t['token']
        for t in tokens
        if t['ok']
        and t['token'].startswith('KW_')
        and (t['line'], t['column']) < (exc.line, exc.column)
    }

    if found_type == '$END':
        field = 'Orden (})'
        cause = (
            f'Entrada incompleta en línea {exc.line}, columna {exc.column}; '
            f'se esperaba {", ".join(expected_names) or "cierre de bloque }"}.'
        )
    elif len(expected_raw) == 1 and expected_raw[0] in KW_TO_FIELD:
        expected_kw = expected_raw[0]
        expected_field = KW_TO_FIELD[expected_kw]
        if found_type in seen_keywords:
            field = KW_TO_FIELD.get(found_type, expected_field)
            cause = (
                f'El campo {field} está duplicado o fuera de orden en línea {exc.line}, '
                f'columna {exc.column}; se esperaba {expected_field}.'
            )
        elif found_type in KW_TO_FIELD or found_type == 'RBRACE':
            field = expected_field
            cause = (
                f'Falta el campo obligatorio {expected_field} o aparece fuera de orden '
                f'antes de {found_name} (línea {exc.line}, columna {exc.column}).'
            )
        else:
            field = expected_field
            cause = (
                f'Se encontró "{found_lexeme}" en línea {exc.line}, columna {exc.column}; '
                f'se esperaba {expected_field}.'
            )
    elif expected_raw == ['KW_ALARMA', 'KW_CONTACTO']:
        if found_type in seen_keywords:
            field = KW_TO_FIELD.get(found_type, 'CONTACTO')
            cause = (
                f'El campo {field} está duplicado o fuera de orden en línea {exc.line}, '
                f'columna {exc.column}; se esperaba ALARMA (opcional) o CONTACTO.'
            )
        else:
            field = 'CONTACTO'
            cause = (
                f'Falta el campo obligatorio CONTACTO (o ALARMA opcional) antes de '
                f'{found_name} en línea {exc.line}, columna {exc.column}.'
            )
    elif len(expected_raw) == 1 and not expected_raw[0].startswith('KW_'):
        last_kw = next((t['token'] for t in reversed(tokens) if t['ok'] and t['token'].startswith('KW_')), None)
        field = KW_TO_FIELD.get(last_kw, expected_names[0])
        cause = (
            f'Falta o es inválido el valor de {field} en línea {exc.line}, '
            f'columna {exc.column}; se esperaba {expected_names[0]} y se encontró "{found_lexeme}".'
        )
    else:
        field = expected_names[0] if expected_names else found_name
        cause = (
            f'Estructura inválida cerca de "{found_lexeme}" en línea {exc.line}, '
            f'columna {exc.column}; se esperaba {", ".join(expected_names) or "una estructura válida"}.'
        )

    return {
        'phase': 'Sintáctico',
        'field': field,
        'cause': cause,
        'line': exc.line,
        'column': exc.column,
    }


def _strip_quotes(val):
    if len(val) >= 2 and val.startswith('"') and val.endswith('"'):
        return val[1:-1]
    return val


def analyze(text):
    r = {
        'stage': 'lexico',
        'completed_phases': [],
        'tokens': [],
        'errors': [],
        'error_details': [],
        'data': {},
        'tree': None,
        'derivation': '',
        'ast': None,
        'semantic_rules': [],
        'semantic_attributes': [],
        'json': '',
        'sql': '',
        'params': [],
    }

    if not text.strip() or len(text.encode('utf-8')) > 2 * 1024 * 1024:
        cause = 'La entrada está vacía o supera el límite de 2 MiB.'
        r['errors'] = [f'Léxico: {cause}']
        r['error_details'] = [{'phase': 'Léxico', 'field': 'Entrada', 'cause': cause, 'line': 1, 'column': 1}]
        return r

    try:
        for t in PARSER.lex(text):
            r['tokens'].append({
                'token': t.type,
                'lexeme': str(t),
                'ok': True,
                'line': t.line,
                'column': t.column,
            })
    except UnexpectedCharacters as e:
        snippet = _bad_lexeme_snippet(text, e.pos_in_stream)
        last_tok = r['tokens'][-1]['token'] if r['tokens'] else None
        field = KW_TO_FIELD.get(last_tok, 'Léxico general')
        expected_desc = (
            f'un valor válido para {field}'
            if last_tok in KW_TO_FIELD
            else 'una palabra reservada o delimitador válido'
        )
        cause = (
            f'Lexema o carácter no reconocido "{snippet}" en línea {e.line}, columna {e.column}; '
            f'se esperaba {expected_desc}.'
        )
        r['tokens'].append({
            'token': 'ERROR_LEXICO',
            'lexeme': snippet,
            'ok': False,
            'line': e.line,
            'column': e.column,
            'expected': expected_desc,
        })
        r['errors'] = [f'Léxico ({field}): {cause}']
        r['error_details'] = [{
            'phase': 'Léxico',
            'field': field,
            'cause': cause,
            'line': e.line,
            'column': e.column,
        }]
        return r

    r['completed_phases'].append('lexico')
    r['stage'] = 'sintactico'

    try:
        tree = PARSER.parse(text)
    except UnexpectedInput as e:
        diag = _diagnose_syntax_error(e, r['tokens'])
        r['error_details'] = [diag]
        r['errors'] = [f"Sintáctico ({diag['field']}): {diag['cause']}"]
        return r

    r['completed_phases'].append('sintactico')

    raw_map = {str(c.data): str(c.children[1]) for c in tree.children if isinstance(c, Tree)}
    d = {}
    for key in FIELDS:
        if key not in raw_map:
            d[key] = None
        elif key in ('ubicacion', 'falla', 'momento_falla', 'alarma'):
            d[key] = _strip_quotes(raw_map[key])
        else:
            d[key] = raw_map[key]

    r.update(
        stage='semantico',
        data=d,
        tree=tree_dict(tree),
        derivation=derivation(tree),
    )

    rules = []
    checks = {}
    # Context inherited by field checks from the order's validation environment.
    context = {'equipos': EQUIPOS, 'tecnicos': TECNICOS, 'reportantes': REPORTANTES_CATALOGO}

    def add_rule(rule_id, field, label, ok, cause=''):
        rules.append({
            'id': rule_id,
            'field': field,
            'label': label,
            'ok': ok,
            'detail': 'Cumplida' if ok else cause,
        })
        if not ok and cause:
            r['errors'].append(f'Semántico ({field}): {cause}')
            r['error_details'].append({
                'phase': 'Semántico',
                'field': field,
                'cause': cause,
                'line': None,
                'column': None,
            })

    f_rep = h_rep = f_ord = h_ord = None

    try:
        f_rep = date.fromisoformat(d['fecha_reporte'])
        checks['fecha_reporte'] = True
        add_rule('fecha_reporte_valida', 'FECHA_REPORTE', 'Fecha de reporte existente en calendario', True)
    except ValueError:
        checks['fecha_reporte'] = False
        add_rule(
            'fecha_reporte_valida',
            'FECHA_REPORTE',
            'Fecha de reporte existente en calendario',
            False,
            f"La fecha de reporte {d['fecha_reporte']} no existe en el calendario.",
        )

    try:
        h_rep = _parse_hhmm(d['hora_reporte'])
        checks['hora_reporte'] = True
        add_rule('hora_reporte_valida', 'HORA_REPORTE', 'Hora de reporte válida (00:00–23:59)', True)
    except ValueError:
        checks['hora_reporte'] = False
        add_rule(
            'hora_reporte_valida',
            'HORA_REPORTE',
            'Hora de reporte válida (00:00–23:59)',
            False,
            f"La hora de reporte {d['hora_reporte']} no es válida en formato de 24 horas.",
        )

    try:
        f_ord = date.fromisoformat(d['fecha'])
        checks['fecha'] = True
        add_rule('fecha_orden_valida', 'FECHA', 'Fecha de orden existente en calendario', True)
    except ValueError:
        checks['fecha'] = False
        add_rule(
            'fecha_orden_valida',
            'FECHA',
            'Fecha de orden existente en calendario',
            False,
            f"La fecha de orden {d['fecha']} no existe en el calendario.",
        )

    try:
        h_ord = _parse_hhmm(d['hora'])
        checks['hora'] = True
        add_rule('hora_orden_valida', 'HORA', 'Hora de orden válida (00:00–23:59)', True)
    except ValueError:
        checks['hora'] = False
        add_rule(
            'hora_orden_valida',
            'HORA',
            'Hora de orden válida (00:00–23:59)',
            False,
            f"La hora de orden {d['hora']} no es válida en formato de 24 horas.",
        )

    context['reporte_minimo'] = datetime.combine(f_rep, h_rep) if f_rep and h_rep else None
    if f_rep and h_rep and f_ord and h_ord:
        dt_rep = datetime.combine(f_rep, h_rep)
        dt_ord = datetime.combine(f_ord, h_ord)
        chron_ok = dt_ord >= context['reporte_minimo']
        checks['cronologia'] = chron_ok
        add_rule(
            'cronologia_reporte_orden',
            'FECHA / HORA',
            'Creación de orden igual o posterior al reporte',
            chron_ok,
            ''
            if chron_ok
            else (
                f"La fecha y hora de la orden ({d['fecha']} {d['hora']}) es anterior al reporte "
                f"({d['fecha_reporte']} {d['hora_reporte']})."
            ),
        )
    else:
        checks['cronologia'] = False
        rules.append({
            'id': 'cronologia_reporte_orden',
            'field': 'FECHA / HORA',
            'label': 'Creación de orden igual o posterior al reporte',
            'ok': False,
            'detail': 'No evaluable por fecha u hora inválida.',
        })

    eq_ok = d['equipo'] in context['equipos']
    checks['equipo'] = eq_ok
    add_rule(
        'equipo_en_catalogo',
        'EQUIPO',
        'Equipo registrado en catálogo simulado',
        eq_ok,
        '' if eq_ok else f"El equipo {d['equipo']} no existe en el catálogo simulado.",
    )

    tec_ok = d['tecnico'] in context['tecnicos']
    checks['tecnico'] = tec_ok
    add_rule(
        'tecnico_en_catalogo',
        'TECNICO',
        'Técnico registrado en catálogo simulado',
        tec_ok,
        '' if tec_ok else f"El técnico {d['tecnico']} no existe en el catálogo simulado.",
    )

    rep_ok = d['reportante'] in context['reportantes']
    checks['reportante'] = rep_ok
    add_rule(
        'reportante_en_catalogo',
        'REPORTANTE',
        'Reportante registrado en catálogo simulado',
        rep_ok,
        '' if rep_ok else f"El reportante {d['reportante']} no existe en el catálogo simulado.",
    )
    r['semantic_rules'] = rules
    attributes = []
    for field, catalog in [('equipo', 'equipos'), ('tecnico', 'tecnicos'), ('reportante', 'reportantes')]:
        attributes.append({'kind': 'Heredado', 'node': field, 'attribute': 'catalogo',
                           'value': sorted(context[catalog]), 'rule': 'El contexto de la orden entrega el catálogo al campo.'})
    attributes.append({'kind': 'Heredado', 'node': 'fecha_hora_orden', 'attribute': 'minimo',
                       'value': context['reporte_minimo'].isoformat(' ') if context['reporte_minimo'] else None,
                       'rule': 'El instante sintetizado por el reporte se transmite como límite mínimo a la orden.'})
    for field, ok in checks.items():
        attributes.append({'kind': 'Sintetizado', 'node': field, 'attribute': 'valido', 'value': ok,
                           'rule': 'Resultado de validar el valor del campo o la relación cronológica.'})
    attributes.append({'kind': 'Sintetizado', 'node': 'orden', 'attribute': 'valida',
                       'value': not r['errors'], 'rule': 'Conjunción de las reglas semánticas; solo true habilita la traducción.'})
    r['semantic_attributes'] = attributes

    solicitud_keys = (
        'solicitud',
        'servicio',
        'ubicacion',
        'reportante',
        'fecha_reporte',
        'hora_reporte',
        'equipo',
        'falla',
        'momento_falla',
        'estado_equipo',
        'alarma',
        'contacto',
    )
    orden_keys = ('codigo_orden', 'tipo', 'prioridad', 'accion', 'fecha', 'hora', 'tecnico')

    def ast_field_node(k):
        val = d[k] if d[k] is not None else '(no especificada)'
        suffix = f" | válido = {str(checks[k]).lower()}" if k in checks else ''
        return {'label': f'{k}: {val}{suffix}', 'children': []}

    r['ast'] = {
        'label': f"ORDEN_MANTENIMIENTO | válida = {str(not r['errors']).lower()}",
        'children': [
            {
                'label': 'ATRIBUTOS HEREDADOS (contexto hacia los campos)',
                'children': [{'label': f"{a['node']}.{a['attribute']} = {json.dumps(a['value'], ensure_ascii=False)}", 'children': []}
                             for a in attributes if a['kind'] == 'Heredado'],
            },
            {
                'label': 'DATOS_SOLICITUD',
                'children': [ast_field_node(k) for k in solicitud_keys if k != 'alarma' or d[k] is not None],
            },
            {
                'label': 'DATOS_ORDEN',
                'children': [ast_field_node(k) for k in orden_keys],
            },
            {
                'label': 'REGLAS_SEMANTICAS',
                'children': [
                    {
                        'label': f"{rule['field']} ({rule['label']}) -> {'CUMPLIDA' if rule['ok'] else 'FALLIDA'}",
                        'children': [],
                    }
                    for rule in rules
                ],
            },
        ],
    }

    if r['errors']:
        return r

    r['completed_phases'].extend(['semantico', 'traduccion'])
    r.update(
        stage='valido',
        json=json.dumps({'orden_mantenimiento': d}, ensure_ascii=False, indent=2),
        sql=SQL,
        params=[d[k] for k in FIELDS],
    )
    return r


def register_demo(r):
    if r['stage'] != 'valido':
        return False
    cols_ddl = ', '.join(f'{col} TEXT' for col in FIELDS)
    with closing(sqlite3.connect(':memory:')) as db:
        with db:
            db.execute(f'CREATE TABLE orden_mantenimiento ({cols_ddl})')
            db.execute(r['sql'], r['params'])
            row = db.execute('SELECT * FROM orden_mantenimiento').fetchone()
            return tuple(r['params']) == row
