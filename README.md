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
-jflap automatas: archivos para ver los autómatas.
-test_biomant.py: pruebas.
-resultados.json: resultados obtenidos.
-requirements.txt: librerías necesarias.

Otros comandos:

python test_biomant.py (ejecutar pruebas).
python automatas.py (generar autómatas).

Se probaron 20 órdenes simuladas con resultados correctos. No se necesita una base de datos externa.