/* Demo helpers: no external libraries, the same automata as the JFLAP exports. */
const EQUIPMENT_PHOTOS = {
  'EQ-VEN-023': {name:'Ventilador mecánico', image:'ventilador.jpg'},
  'EQ-MON-001': {name:'Monitor de signos vitales', image:'monitor.jpg'},
  'EQ-BOM-002': {name:'Bomba de infusión', image:'bomba-infusion.jpg'}
};

function renderOrderCard(result) {
  const card = document.getElementById('orderCard');
  card.replaceChildren();
  card.hidden = !result || result.stage !== 'valido';
  if (card.hidden) return;
  const order = JSON.parse(result.json).orden_mantenimiento;
  const equipment = EQUIPMENT_PHOTOS[order.equipo];
  const heading = document.createElement('h3');
  heading.textContent = 'Orden de trabajo · ' + order.codigo_orden;
  const badge = document.createElement('span'); badge.className = 'badge ok';
  badge.textContent = 'Validada · simulación';
  card.append(heading, badge);
  if (equipment) {
    const image = document.createElement('img'); image.src = 'assets/equipos/' + equipment.image;
    image.alt = 'Fotografía de referencia: ' + equipment.name;
    card.append(image);
  }
  const fields = [['Equipo', equipment ? equipment.name + ' · ' + order.equipo : order.equipo], ['Falla reportada',order.falla], ['Estado del equipo',order.estado_equipo], ['Prioridad',order.prioridad], ['Acción',order.accion], ['Técnico',order.tecnico], ['Programación',order.fecha + ' · ' + order.hora], ['Servicio',order.servicio], ['Ubicación',order.ubicacion]];
  if (order.alarma) fields.push(['Alarma',order.alarma]);
  const list = document.createElement('dl');
  for (const [label,value] of fields) {
    const item = document.createElement('div');
    const term = document.createElement('dt'); term.textContent = label;
    const detail = document.createElement('dd'); detail.textContent = value;
    item.append(term,detail); list.append(item);
  }
  card.append(list);
  const note = document.createElement('p'); note.textContent = 'Lista para exportar. Esta validación no registra la orden en un sistema hospitalario. Créditos de las fotografías en «A) Caso y entrada».';
  card.append(note);
}

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.equipment-photo').forEach(figure => {
    const code = figure.querySelector('code').textContent;
    const equipment = EQUIPMENT_PHOTOS[code];
    const button = document.createElement('button'); button.className = 'btn equipment-select';
    button.textContent = 'Seleccionar'; button.setAttribute('aria-label', 'Seleccionar ' + equipment.name);
    button.setAttribute('aria-pressed','false');
    button.onclick = () => {
      document.querySelectorAll('.equipment-select').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
      const detail = document.getElementById('equipmentDetail'); detail.hidden = false; detail.replaceChildren();
      const title = document.createElement('strong'); title.textContent = equipment.name;
      const info = document.createElement('p'); info.textContent = code + ' · Equipo del catálogo simulado';
      const use = document.createElement('button'); use.className = 'btn primary'; use.textContent = 'Usar en mi orden';
      use.onclick = () => {
        const text = editor.value.trim() ? editor.value : SAMPLE;
        if (!/^\s*EQUIPO\s+\S+/m.test(text)) {
          info.textContent = 'Añade el campo EQUIPO a tu orden para poder asignar este código.'; return;
        }
        editor.value = text.replace(/^(\s*EQUIPO\s+)\S+/m, (_, prefix) => prefix + code);
        last = null; resetResults(); editorState(); syncLineNumbers();
        info.textContent = code + ' asignado. Revisa la falla y los demás campos antes de analizar.';
        editor.focus();
      };
      detail.append(title,info,use);
    };
    figure.querySelector('figcaption').append(button);
  });
});
function syncLineNumbers() {
  const input = document.getElementById('editor');
  const gutter = document.getElementById('lineNumbers');
  gutter.textContent = Array.from({length: input.value.split('\n').length}, (_, i) => i + 1).join('\n');
  gutter.style.maxHeight = input.clientHeight + 'px';
  gutter.scrollTop = input.scrollTop;
}

const HISTORY_KEY = 'biomant.history.v1';
let validationHistory = [];
function persistHistory() {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(validationHistory));
    document.getElementById('historyNotice').textContent = '';
  } catch {
    document.getElementById('historyNotice').textContent = 'El navegador no permite guardar el historial; estará disponible durante esta sesión.';
  }
}
function rememberAnalysis(text, stage) {
  // Bound stored content to avoid filling storage with the maximum-size test.
  if (text.length > 100000) {
    document.getElementById('historyNotice').textContent = 'Esta orden supera el límite de 100 000 caracteres del historial y no se guardó.';
    return;
  }
  validationHistory.unshift({text, stage, date: new Date().toISOString()});
  validationHistory = validationHistory.slice(0, 10);
  persistHistory();
  renderHistory();
}
function renderHistory() {
  const box = document.getElementById('historyList');
  box.replaceChildren();
  if (!validationHistory.length) box.textContent = 'Aún no hay validaciones guardadas.';
  validationHistory.forEach(item => {
    const row = document.createElement('div'); row.className = 'history-row';
    const label = document.createElement('span');
    label.textContent = `${new Date(item.date).toLocaleString('es-PE')} · ${item.stage === 'valido' ? 'Válida' : 'Rechazada: ' + item.stage} · ${item.text.match(/CODIGO_ORDEN\s+(\S+)/)?.[1] || 'Sin código'}`;
    const button = document.createElement('button'); button.className = 'btn'; button.textContent = 'Recuperar';
    button.onclick = () => { editor.value = item.text; last = null; resetResults(); editorState(); setView('case'); editor.focus(); };
    row.append(label, button); box.append(row);
  });
}

// Epsilon closure makes the simulation valid for both AFND and AFD.
function machineTrace(machine, input) {
  const transitions = new Map();
  for (const [from, symbol, to] of machine.edges) {
    const key = from + ':' + symbol;
    if (!transitions.has(key)) transitions.set(key, []);
    transitions.get(key).push(to);
  }
  function closure(states) {
    const found = new Set(states), pending = [...states];
    while (pending.length) {
      for (const next of transitions.get(pending.pop() + ':') || []) {
        if (!found.has(next)) { found.add(next); pending.push(next); }
      }
    }
    return [...found].sort((a, b) => a - b);
  }
  let states = closure([0]);
  const trace = [{symbol: 'Inicio / cierre ε', states}];
  for (const symbol of input) {
    states = closure(states.flatMap(s => transitions.get(s + ':' + symbol) || []));
    trace.push({symbol, states});
  }
  return trace;
}

function machineGraph(machine) {
  const depth = new Map([[0, 0]]), queue = [0], grouped = new Map();
  const outgoing = new Map();
  for (const [a, c, b] of machine.edges) {
    const key = a + ':' + b;
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key).push(c || 'ε');
    if (!outgoing.has(a)) outgoing.set(a, new Set());
    outgoing.get(a).add(b);
  }
  for (let i = 0; i < queue.length; i++) {
    for (const b of outgoing.get(queue[i]) || []) {
      if (!depth.has(b)) { depth.set(b, depth.get(queue[i]) + 1); queue.push(b); }
    }
  }
  const columns = new Map(), positions = new Map();
  for (let s = 0; s < machine.states; s++) {
    const d = depth.get(s) ?? 0;
    if (!columns.has(d)) columns.set(d, []);
    columns.get(d).push(s);
  }
  const rows = Math.max(...[...columns.values()].map(c => c.length));
  const height = Math.max(200, rows * 100 + 80);
  for (const [d, states] of columns) states.forEach((s, i) => positions.set(s, [85 + d * 155, 70 + i * 100]));
  const width = (Math.max(...columns.keys()) + 1) * 155 + 70;
  let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" role="img" aria-label="Diagrama de estados y transiciones del autómata"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#64748b"/></marker></defs><path d="M 15 70 L 57 70" stroke="#64748b" marker-end="url(#arrow)"/>`;
  for (const [key, symbols] of grouped) {
    const [a,b] = key.split(':').map(Number), [x,y] = positions.get(a), [xx,yy] = positions.get(b);
    const label = symbols.length === 10 && '0123456789'.split('').every(c => symbols.includes(c)) ? '0–9' : symbols.length > 10 ? `${symbols.length} símbolos` : symbols.map(c => c === ' ' ? '␠' : c).join(',');
    const path = a === b ? `M ${x-15} ${y-22} C ${x-55} ${y-78} ${x+55} ${y-78} ${x+15} ${y-22}` : `M ${x+27} ${y} L ${xx-28} ${yy}`;
    svg += `<g><title>${esc(symbols.map(c => c === ' ' ? '(espacio)' : c).join(', '))}</title><path d="${path}" fill="none" stroke="#94a3b8" marker-end="url(#arrow)"/><text class="edge-label" text-anchor="middle" x="${a === b ? x : (x+xx)/2}" y="${a === b ? y-60 : (y+yy)/2-9}">${esc(label)}</text></g>`;
  }
  for (const [s,[x,y]] of positions) {
    svg += `<g class="state ${machine.finals.includes(s) ? 'accepting' : ''}" data-state="${s}"><circle cx="${x}" cy="${y}" r="26"/>${machine.finals.includes(s) ? `<circle cx="${x}" cy="${y}" r="21"/>` : ''}<text x="${x}" y="${y+4}" text-anchor="middle">q${s}</text></g>`;
  }
  return svg + '</svg>';
}

function renderMachineExplorer(spec, kind) {
  const box = document.getElementById('machineExplorer'), machine = spec[kind];
  box.innerHTML = `<div class="btnRow"><a class="btn" download href="/${esc(spec.jflap_files.nfa)}">Descargar AFND (.jff)</a><a class="btn" download href="/${esc(spec.jflap_files.dfa)}">Descargar AFD (.jff)</a></div>
    <p>16 grupos léxicos · 32 archivos JFLAP. Flecha de entrada: q0. Doble círculo: estado final. Color: estados activos. ε no consume un carácter. Desplaza el diagrama para recorrerlo; la tabla muestra todos los símbolos.</p>
    <details><summary>Cómo se obtiene el AFD desde el AFND</summary><p>q0 del AFD = cierre ε({q0 del AFND}). Para cada símbolo se calcula cierre ε(mover(subconjunto, símbolo)). Un estado del AFD es final si su subconjunto contiene algún final del AFND. Las transiciones ausentes rechazan la cadena (estado pozo implícito). El AFD generado no tiene transiciones ε.</p><div class="tableWrap"><table><thead><tr><th>Estado AFD</th><th>Subconjunto AFND</th><th>Final</th></tr></thead><tbody>${spec.dfa.subsets.map((states, i) => `<tr><td>q${i}</td><td>{${states.map(s => 'q' + s).join(', ')}}</td><td>${spec.dfa.finals.includes(i) ? 'Sí' : 'No'}</td></tr>`).join('')}</tbody></table></div></details>
    <div class="machine-scroll">${machineGraph(machine)}</div>
    <label for="machineInput">Cadena para simular (sin el nombre del campo):</label>
    <div class="machine-controls"><input id="machineInput" maxlength="200" spellcheck="false"><button class="btn" id="machineReset">Reiniciar</button><button class="btn primary" id="machineStep">Siguiente carácter</button><button class="btn" id="machineFinish">Ver resultado</button></div>
    <div class="btnRow" id="machineExamples"></div><div id="machineResult" class="status" role="status"></div>
    <p>Esta simulación comprueba el patrón léxico. Fechas reales, cronología y catálogos se validan después en la fase semántica. Puedes abrir las descargas en JFLAP con File → Open y probar estas cadenas con Input → Multiple Run.</p>`;
  const input = document.getElementById('machineInput'); input.value = spec.example;
  let trace, cursor;
  function show() {
    const current = trace[cursor], done = cursor === trace.length - 1;
    const accepted = current.states.some(s => machine.finals.includes(s));
    const result = document.getElementById('machineResult');
    const rejected = current.states.length === 0 || (done && !accepted);
    result.className = 'status ' + (rejected ? 'bad' : done ? 'ok' : '');
    result.textContent = `${done ? accepted ? 'Cadena aceptada' : 'Cadena rechazada' : rejected ? 'Sin transición: cadena rechazada' : 'Simulación en curso'} · Paso ${cursor}/${trace.length - 1} · ${cursor ? 'Leído: ' + JSON.stringify(current.symbol) : current.symbol} · Estados: ${current.states.map(s => 'q' + s).join(', ') || '∅'}`;
    box.querySelectorAll('[data-state]').forEach(el => el.classList.toggle('active', current.states.includes(Number(el.dataset.state))));
    document.getElementById('machineStep').disabled = done;
  }
  function reset() { trace = machineTrace(machine, input.value); cursor = 0; show(); }
  input.oninput = reset;
  document.getElementById('machineReset').onclick = reset;
  document.getElementById('machineStep').onclick = () => { cursor = Math.min(cursor + 1, trace.length - 1); show(); };
  document.getElementById('machineFinish').onclick = () => { cursor = trace.length - 1; show(); };
  for (const [label, samples] of [['Válida', spec.jflap_cases.valid], ['Inválida', spec.jflap_cases.invalid]]) {
    for (const sample of samples) {
      const button = document.createElement('button'); button.className = 'btn'; button.textContent = `${label}: ${sample}`;
      button.onclick = () => { input.value = sample; reset(); };
      document.getElementById('machineExamples').append(button);
    }
  }
  reset();
}

document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('downloadOut').onclick = () => {
    if (!last || last.stage !== 'valido') { alert('Solo se descargan traducciones de órdenes válidas.'); return; }
    const sql = document.getElementById('format').value === 'sql';
    const content = sql ? JSON.stringify({sql:last.sql, parameters:last.params}, null, 2) : last.json;
    const blob = new Blob([content], {type:'application/json;charset=utf-8'});
    const link = document.createElement('a'); link.href = URL.createObjectURL(blob);
    link.download = sql ? 'orden_sql_parametrizado.json' : 'orden_mantenimiento.json';
    link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  editor.addEventListener('scroll', syncLineNumbers);
  new ResizeObserver(syncLineNumbers).observe(editor);
  document.getElementById('demoCase').onchange = event => {
    const cases = {valid: SAMPLE, lex: SAMPLE.replace('SOL-2026-0042', 'SOL-26-0042'), syntax: SAMPLE.replace('  FALLA "La pantalla permanece en negro al encender"\n', ''), semantic: SAMPLE.replace('HORA 10:05', 'HORA 09:20'), reporter: SAMPLE.replace('PER-103', 'PER-999')};
    if (!(event.target.value in cases)) return;
    editor.value = cases[event.target.value]; last = null; resetResults(); editorState(); editor.focus();
  };
  for (const id of ['syntaxTree', 'semanticTree']) {
    const bar = document.createElement('div'); bar.className = 'btnRow';
    for (const [label, open] of [['Expandir todo', true], ['Contraer todo', false]]) {
      const button = document.createElement('button'); button.className = 'btn'; button.textContent = label;
      button.onclick = () => document.getElementById(id).querySelectorAll('details').forEach(d => d.open = open);
      bar.append(button);
    }
    document.getElementById(id).before(bar);
  }
  try {
    const stored = JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]');
    if (Array.isArray(stored)) validationHistory = stored.filter(x => x && typeof x.text === 'string' && x.text.length <= 100000 && ['valido', 'lexico', 'sintactico', 'semantico'].includes(x.stage) && typeof x.date === 'string' && Number.isFinite(Date.parse(x.date))).slice(0, 10);
  } catch { document.getElementById('historyNotice').textContent = 'No se pudo recuperar el historial guardado.'; }
  document.getElementById('clearHistory').onclick = () => { validationHistory = []; persistHistory(); renderHistory(); };
  renderHistory();
});

function renderAttributes(attributes) {
  const box = document.getElementById('semanticAttributes');
  if (!attributes.length) { box.textContent = 'No se evaluaron atributos: la entrada debe superar léxico y sintaxis.'; return; }
  box.innerHTML = '<table><thead><tr><th>Clase</th><th>Nodo.atributo</th><th>Valor calculado / recibido</th><th>Regla</th></tr></thead><tbody>' + attributes.map(a => `<tr><td>${esc(a.kind)}</td><td><code>${esc(a.node + '.' + a.attribute)}</code></td><td><code>${esc(JSON.stringify(a.value))}</code></td><td>${esc(a.rule)}</td></tr>`).join('') + '</tbody></table>';
}
