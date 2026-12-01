Para ejecutar:

1. Abrir la terminal en la carpeta del proyecto.

2. Instalar las librerías:
python -m pip install -r requirements.txt

3. Ejecutar:
python server.py

4. Abrir http://127.0.0.1:8000


Archivos principales:

-index.html: interfaz web.
-server.py: servidor.
-engine.py: análisis y traducción.
-biomant.lark: gramática del lenguaje.
-automatas.py y automatas.json: autómatas y transiciones.
-jflap/: 28 archivos .jff (14 AFND y 14 AFD agrupados por tipo de token).
-api/analyze.py y vercel.json: soporte serverless para Vercel.
-test_biomant.py: pruebas de aceptación y regresión.
-resultados.json: resultados obtenidos.
-requirements.txt: librerías necesarias.

Otros comandos:

py test_biomant.py (ejecutar pruebas).
node test_demo.cjs (verificar 138 simulaciones AFND/AFD del navegador).
py automatas.py (generar autómatas y archivos .jff).

Se probaron 22 órdenes simuladas con resultados correctos. No se necesita una base de datos externa.

Demostración en la web:

- En el editor: selector de casos válidos y errores por fase, números de línea e historial local de las últimas 10 validaciones (hasta 100 000 caracteres por orden).
- En Proceso interno > 3.1 Léxico: 14 tipos de token, diagramas AFND/AFD, simulación carácter por carácter con cierre epsilon y descarga de los 28 archivos JFLAP.
- En 3.2 y 3.3: árboles con nodos colapsables y botones para expandir o contraer todo.
- La fase semántica comprueba EQUIPO, TECNICO y REPORTANTE contra catálogos simulados. PER-999 se rechaza y bloquea la traducción.
- La simulación de autómatas solo valida patrones léxicos; la aceptación de un token no implica que la orden completa sea válida.
- Los .jff se generan con los mismos estados y transiciones que automatas.json. La apertura y prueba manual en la aplicación JFLAP sigue siendo una evidencia independiente.

Para la exposición: seleccionar un caso, analizarlo, revisar Resultado y recorrer las fases en Proceso interno. En Resultado se puede guardar/imprimir el reporte PDF desde el navegador.
