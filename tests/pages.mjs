import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {loadPyodide} from 'pyodide';
import {makeClient} from '../pages/client.mjs';

const html = await readFile('_site/index.html','utf8');
for (const url of ['https://doctriage-invoices.onrender.com/','https://doctriage-invoices.onrender.com/docs','https://github.com/YoussefMoneim/docagent']) {
  assert.ok(html.includes(`href="${url}"`),`Link missing: ${url}`);
}
assert.ok(!html.includes('href="/docs"'));
const api = await makeClient(loadPyodide, name=>readFile(`_site/${name}`,'utf8'));
const text='Tax invoice\nSupplier: Mirror\nInvoice refernce: PO-17\nDate: 2026-05-28\nSubtotal: 200\nVAT: 10\nTotal: 212';
const r=api('/triage',{text});
assert.equal(r.expected,'210.00');
assert.equal(r.fields.number,'PO-17');
assert.equal(r.can_approve,false);
assert.throws(()=>api('/review',{run_id:r.run_id,action:'approve'}));
const fixed=api('/triage',{text:text.replace('212','210')});
assert.equal(api('/review',{run_id:fixed.run_id,action:'approve'}).status,'approved');
assert.throws(()=>api('/review',{run_id:fixed.run_id,action:'approve'}));
assert.throws(()=>api('/triage',{text:'  '}));
console.log('PASS: Python/Wasm recovery, totals, approval gating, single-use review');
