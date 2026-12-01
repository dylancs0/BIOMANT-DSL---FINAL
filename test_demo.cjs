const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const context = vm.createContext({document: {addEventListener() {}}});
vm.runInContext(fs.readFileSync('demo.js', 'utf8'), context);
const machines = JSON.parse(fs.readFileSync('automatas.json', 'utf8'));
let count = 0;
for (const spec of Object.values(machines)) {
  for (const kind of ['nfa', 'dfa']) {
    for (const [group, expected] of [['valid', true], ['invalid', false]]) {
      for (const sample of spec.jflap_cases[group]) {
        const trace = context.machineTrace(spec[kind], sample);
        const accepted = trace.at(-1).states.some(s => spec[kind].finals.includes(s));
        assert.equal(accepted, expected, `${spec.token}/${kind}: ${sample}`);
        assert.equal(trace.length, Array.from(sample).length + 1);
        count++;
      }
    }
    assert.equal(context.machineTrace(spec[kind], '').at(-1).states.some(s => spec[kind].finals.includes(s)), false);
  }
}
// Epsilon cycle must terminate and may reach a final state without input.
assert.deepEqual(Array.from(context.machineTrace({edges:[[0,'',1],[1,'',0]], finals:[1]}, '')[0].states), [0,1]);
const html = fs.readFileSync('index.html', 'utf8');
for (const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) new vm.Script(match[1]);
console.log(`${count} simulaciones AFND/AFD correctas; cierre epsilon y sintaxis JS verificados.`);
