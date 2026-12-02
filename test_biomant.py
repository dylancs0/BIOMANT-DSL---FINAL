import json
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from automatas import build_all
from engine import SAMPLE, analyze, register_demo

SAMPLE_WITH_ALARM = SAMPLE.replace(
    '  ESTADO_EQUIPO NO_DISPONIBLE',
    '  ESTADO_EQUIPO NO_DISPONIBLE\n  ALARMA "E-17"',
)

CASES = [
    ('V01', 'valido', SAMPLE),
    ('V02', 'valido', SAMPLE_WITH_ALARM),
    ('V03', 'valido', SAMPLE.replace('CORRECTIVO', 'PREVENTIVO').replace('ALTA', 'BAJA')),
    (
        'V04',
        'valido',
        SAMPLE.replace('EQ-VEN-023', 'EQ-MON-001')
        .replace('TEC-014', 'TEC-001')
        .replace('HORA 10:05', 'HORA 09:35'),
    ),
    (
        'V05',
        'valido',
        SAMPLE.replace('FECHA_REPORTE 2026-11-26', 'FECHA_REPORTE 2024-02-29')
        .replace('FECHA 2026-11-26', 'FECHA 2024-02-29'),
    ),
    ('L01', 'lexico', SAMPLE.replace('SOL-2026-0042', 'SOL-26-0042')),
    ('L02', 'lexico', SAMPLE.replace('OT-2026-0081', 'OT-26-0081')),
    ('L03', 'lexico', SAMPLE.replace('EQ-VEN-023', 'EQ-VE1-023')),
    ('L04', 'lexico', SAMPLE.replace('ALTA', 'URGENTE')),
    ('L05', 'lexico', SAMPLE.replace('TEC-014', 'TEC-14')),
    ('L06', 'lexico', SAMPLE.replace('FALLA "La pantalla permanece en negro al encender"', 'FALLA "Error @ símbolo"')),
    ('S01', 'sintactico', SAMPLE.replace('  FALLA "La pantalla permanece en negro al encender"\n', '')),
    ('S02', 'sintactico', SAMPLE.replace('  PRIORIDAD ALTA\n  ACCION INSPECCIONAR', '  ACCION INSPECCIONAR\n  PRIORIDAD ALTA')),
    ('S03', 'sintactico', SAMPLE.replace('  EQUIPO EQ-VEN-023', '  EQUIPO EQ-VEN-023\n  EQUIPO EQ-VEN-023')),
    ('S04', 'sintactico', SAMPLE[:-1]),
    ('S05', 'sintactico', SAMPLE + ' OT'),
    ('M01', 'semantico', SAMPLE.replace('HORA 10:05', 'HORA 09:20')),
    ('M02', 'semantico', SAMPLE.replace('FECHA_REPORTE 2026-11-26', 'FECHA_REPORTE 2026-02-30')),
    ('M03', 'semantico', SAMPLE.replace('HORA 10:05', 'HORA 25:99')),
    ('M04', 'semantico', SAMPLE.replace('EQ-VEN-023', 'EQ-XYZ-999')),
    ('M05', 'semantico', SAMPLE.replace('TEC-014', 'TEC-999')),
    ('M06', 'semantico', SAMPLE.replace('PER-103', 'PER-999')),
]


class BioMantTests(unittest.TestCase):
    def test_acceptance_and_regression_cases(self):
        for case_id, expected_stage, text in CASES:
            with self.subTest(id=case_id):
                res = analyze(text)
                self.assertEqual(expected_stage, res['stage'])
                self.assertEqual(res, analyze(text))
                self.assertEqual(expected_stage == 'valido', register_demo(res))
                self.assertEqual(expected_stage == 'valido', bool(res['json'] and res['sql']))

                if expected_stage == 'sintactico':
                    self.assertTrue(len(res['tokens']) > 0)
                    self.assertEqual(res['completed_phases'], ['lexico'])
                elif expected_stage == 'semantico':
                    self.assertTrue(len(res['tokens']) > 0)
                    self.assertIsNotNone(res['tree'])
                    self.assertTrue(bool(res['derivation']))
                    self.assertIsNotNone(res['ast'])
                    self.assertTrue(any(not rule['ok'] for rule in res['semantic_rules']))

    def test_alarm_preserved_in_translation(self):
        res = analyze(SAMPLE_WITH_ALARM)
        self.assertEqual(res['stage'], 'valido')
        self.assertEqual(res['data']['alarma'], 'E-17')
        parsed_json = json.loads(res['json'])
        self.assertEqual(parsed_json['orden_mantenimiento']['alarma'], 'E-17')
        self.assertEqual(parsed_json['orden_mantenimiento']['solicitud'], 'SOL-2026-0042')
        self.assertIn('E-17', res['params'])
        self.assertTrue(register_demo(res))

    def test_size_limits(self):
        sample_bytes = len(SAMPLE.encode('utf-8'))
        self.assertEqual(analyze(' ' * 2097153 + 'OT')['stage'], 'lexico')
        self.assertEqual(analyze(SAMPLE + ' ' * (2097152 - sample_bytes))['stage'], 'valido')

    def test_automata_and_jff_artifacts(self):
        machines = build_all(export_jff=False)
        stored = json.loads(Path(__file__).with_name('automatas.json').read_text(encoding='utf-8'))
        self.assertEqual(len(machines), 16)
        jflap_dir = Path(__file__).with_name('jflap')
        for token, spec in machines.items():
            self.assertTrue((jflap_dir / f'{token}_nfa.jff').exists())
            self.assertTrue((jflap_dir / f'{token}_dfa.jff').exists())
            self.assertTrue(len(spec['jflap_cases']['valid']) >= 2)
            self.assertTrue(len(spec['jflap_cases']['invalid']) >= 2)
            for kind in ('nfa', 'dfa'):
                machine = spec[kind]
                self.assertEqual(stored[token][kind], json.loads(json.dumps(machine)))
                xml = ET.parse(jflap_dir / f'{token}_{kind}.jff').getroot()
                states = xml.findall('automaton/state')
                self.assertEqual(len(states), machine['states'])
                self.assertEqual([int(s.attrib['id']) for s in states if s.find('initial') is not None], [0])
                self.assertEqual(sorted(int(s.attrib['id']) for s in states if s.find('final') is not None), machine['finals'])
                edges = [(int(t.findtext('from')), t.findtext('read') or '', int(t.findtext('to'))) for t in xml.findall('automaton/transition')]
                self.assertEqual(sorted(edges), sorted(tuple(e) for e in machine['edges']))
            self.assertFalse(any(not symbol for _, symbol, _ in spec['dfa']['edges']))
            self.assertEqual(len(spec['dfa']['subsets']), spec['dfa']['states'])

    def test_semantic_attributes(self):
        for text, expected in [(SAMPLE, True), (SAMPLE.replace('HORA 10:05', 'HORA 09:20'), False), (SAMPLE.replace('PER-103', 'PER-999'), False)]:
            result = analyze(text)
            attributes = {(a['node'], a['attribute']): a for a in result['semantic_attributes']}
            self.assertEqual(attributes['orden', 'valida']['value'], expected)
            self.assertEqual(attributes['fecha_hora_orden', 'minimo']['value'], '2026-11-26 09:35:00')
            self.assertIn('PER-103', attributes['reportante', 'catalogo']['value'])
        invalid = analyze(SAMPLE.replace('FECHA_REPORTE 2026-11-26', 'FECHA_REPORTE 2026-02-30'))
        self.assertIsNone(next(a['value'] for a in invalid['semantic_attributes'] if a['attribute'] == 'minimo'))


if __name__ == '__main__':
    rows = []
    for case_id, expected_stage, text in CASES:
        start = time.perf_counter()
        res = analyze(text)
        ms = (time.perf_counter() - start) * 1000
        rows.append({
            'id': case_id,
            'expected': expected_stage,
            'observed': res['stage'],
            'ms': round(ms, 3),
            'input': text,
            'errors': res['errors'],
            'error_details': res['error_details'],
            'sqlite': register_demo(res),
        })

    sample_bytes = len(SAMPLE.encode('utf-8'))
    start = time.perf_counter()
    large = analyze(SAMPLE + ' ' * (2097152 - sample_bytes))
    large_ms = (time.perf_counter() - start) * 1000

    Path(__file__).with_name('resultados.json').write_text(
        json.dumps(
            {
                'total_cases': len(rows),
                'cases': rows,
                'large_ms': round(large_ms, 3),
                'large_stage': large['stage'],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding='utf-8',
    )
    unittest.main()
