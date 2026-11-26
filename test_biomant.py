import unittest,json,time
from pathlib import Path
from engine import analyze,register_demo,SAMPLE
cases=[('V01','valido',SAMPLE),('V02','valido',SAMPLE.replace('CORRECTIVO','PREVENTIVO')),('V03','valido',SAMPLE.replace('ALTA','BAJA')),('V04','valido',SAMPLE.replace('EQ-VEN-023','EQ-MON-001').replace('TEC-014','TEC-001')),('V05','valido',SAMPLE.replace('2026-10-29','2024-02-29')),('L01','lexico',SAMPLE.replace('EQ-VEN-023','EQ-VE1-023')),('L02','lexico',SAMPLE.replace('ALTA','URGENTE')),('L03','lexico',SAMPLE.replace('CORRECTIVO','OTRO')),('L04','lexico',SAMPLE.replace('CALIBRAR','AJUSTAR')),('L05','lexico',SAMPLE.replace('TEC-014','TEC-14')),('L06','lexico',SAMPLE.replace('2026-10-29','29/10/2026')),('S01','sintactico',SAMPLE.replace(' TECNICO TEC-014','')),('S02','sintactico',SAMPLE.replace(' PRIORIDAD ALTA\n ACCION CALIBRAR',' ACCION CALIBRAR\n PRIORIDAD ALTA')),('S03','sintactico',SAMPLE[:-1]),('S04','sintactico',SAMPLE+' OT'),('S05','sintactico',SAMPLE.replace(' EQUIPO EQ-VEN-023',' EQUIPO EQ-VEN-023 EQUIPO EQ-VEN-023')),('M01','semantico',SAMPLE.replace('2026-10-29','2026-02-30')),('M02','semantico',SAMPLE.replace('2026-10-29','2026-13-01')),('M03','semantico',SAMPLE.replace('EQ-VEN-023','EQ-XYZ-999')),('M04','semantico',SAMPLE.replace('TEC-014','TEC-999'))]
class Tests(unittest.TestCase):
    def test_cases(self):
        for id,stage,text in cases:
            with self.subTest(id=id):
                r=analyze(text);self.assertEqual(stage,r['stage']);self.assertEqual(r,analyze(text));self.assertEqual(stage=='valido',register_demo(r));self.assertEqual(stage=='valido',bool(r['json'] and r['sql']))
    def test_limit(self):self.assertEqual(analyze(' '*2097153+'OT')['stage'],'lexico')
    def test_large(self):self.assertEqual(analyze(SAMPLE+' '*(2097152-len(SAMPLE)))['stage'],'valido')
if __name__=='__main__':
    rows=[]
    for id,stage,text in cases:
        start=time.perf_counter();r=analyze(text);ms=(time.perf_counter()-start)*1000
        rows.append(dict(id=id,expected=stage,observed=r['stage'],ms=round(ms,3),input=text,errors=r['errors'],sqlite=register_demo(r)))
    start=time.perf_counter();large=analyze(SAMPLE+' '*(2097152-len(SAMPLE)));large_ms=(time.perf_counter()-start)*1000
    Path(__file__).with_name('resultados.json').write_text(json.dumps({'cases':rows,'large_ms':round(large_ms,3),'large_stage':large['stage']},indent=2,ensure_ascii=False),encoding='utf-8')
    unittest.main()
