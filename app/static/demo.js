const $ = id => document.getElementById(id);
const english = `Tax invoice
Supplier: Paper House
Invoice no: INV-204
Date: 2026-10-18
Subtotal: 1200.00
VAT: 60.00
Total: 1260.00`;
const examples = [
  [`فاتورة ضريبية
المورد: دار الورق
رقم الفاتورة: SHJ-082
التاريخ: 2026-10-18
المجموع الفرعي: ٨٠٠٫٠٠
الضريبة: ٤٠٫٠٠
الإجمالي: ٨٦٠٫٠٠`, 'Try changing the last amount from ٨٦٠٫٠٠ to ٨٤٠٫٠٠, then run again.'],
  [english, 'Change the total to see why a balanced invoice can be held.'],
  [english.replace('Invoice no', 'Invoice refernce'), 'A typo in the label triggers a second pass. Confirm the suggested number.'],
  [english.replace('Invoice no: INV-204', 'Invoice no:'), 'Add INV-204 after “Invoice no:” and run the checks again.']
];
const tabs = [...document.querySelectorAll('[data-i]')];
let selected = 0;
let current;
function clearResult() {
  current = null;
  for (const id of ['speed','issues','fields','feedback','steps']) $(id).replaceChildren();
  $('status').className = '';
  $('status').textContent = 'Ready to check';
  $('feedback').textContent = 'Run checks to inspect the extracted fields, VAT and total.';
  $('trace').hidden = $('actions').hidden = true;
}
function choose(index) {
  selected = index;
  tabs.forEach((tab,i) => tab.setAttribute('aria-pressed', i === index));
  $('source').value = examples[index][0];
  $('source').dir = index === 0 ? 'rtl' : 'ltr';
  $('source').lang = index === 0 ? 'ar' : 'en';
  $('hint').textContent = examples[index][1];
  clearResult();
}
function add(parent,tag,text) {
  const node = document.createElement(tag);
  node.textContent = text;
  $(parent).append(node);
  return node;
}
function render(r) {
  current = r;
  $('status').textContent = r.can_approve ? (r.status === 'ready' ? 'Ready for approval' : 'Confirm suggested field') : 'Needs correction';
  $('status').className = r.status === 'ready' ? 'ok' : 'hold';
  $('speed').textContent = `${r.steps.length} steps · ${r.ms} ms`;
  for (const issue of r.issues) add('issues','p',issue);
  if (!r.issues.length) add('issues','p','Required fields, 5% VAT and total passed.');
  const entries = {supplier:'Supplier', number:'Invoice no.', date:'Date', subtotal:'Subtotal', vat:'VAT', total:'Stated total', expected:'Calculated total'};
  for (const [key, label] of Object.entries(entries)) {
    const suggested = r.suggested?.includes(key);
    add('fields','dt', label + (suggested ? ' (suggested)' : ''));
    const value = key === 'expected' ? r.expected : r.fields[key];
    const money = ['subtotal','vat','total','expected'].includes(key);
    add('fields','dd',value ? (money ? 'AED ' : '') + value : 'Missing').dir = 'auto';
  }
  $('approve').disabled = !r.can_approve;
  $('approve').textContent = r.suggested?.length ? 'Confirm & approve' : 'Approve';
  $('actions').hidden = $('trace').hidden = false;
  $('feedback').textContent = r.can_approve ? 'Only this demo run is affected.' : 'Correct the source and rerun, or reject this invoice.';
  for (const step of r.steps) add('steps','li',step === 'recover' && r.engine ? `recover (${r.engine})` : step);
}
async function request(path, payload, onSuccess) {
  const controls = [...document.querySelectorAll('button,textarea')];
  const enabled = controls.filter(el=>!el.disabled);
  controls.forEach(el=>el.disabled=true);
  $('feedback').textContent = 'Working…';
  try {
    if (window.localChecks) {
      $('feedback').textContent = 'Starting Python in your browser…';
      const check = await window.localChecks;
      onSuccess(check(path,payload));
      return;
    }
    const response = await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(80000)});
    const r = await response.json();
    if (!response.ok) throw Error(typeof r.detail === 'string' ? r.detail : 'Check the invoice text and try again.');
    onSuccess(r);
  } catch (err) {
    $('feedback').textContent = err.message + ' Run the checks again.';
    $('status').textContent = 'Request unsuccessful';
    $('actions').hidden = true;
  } finally {
    enabled.forEach(el=>el.disabled=false);
    $('approve').disabled = !current?.can_approve;
  }
}
function run() {
  clearResult();
  $('status').textContent = 'Checking invoice…';
  request('/triage',{text:$('source').value},render);
}
for (const action of ['approve','reject']) $(action).onclick = () => {
  request('/review',{run_id:current.run_id,action},r=>{
    $('actions').hidden = true;
    $('status').textContent = r.status === 'approved' ? 'Approved' : 'Rejected';
    $('status').className = r.status === 'approved' ? 'ok' : 'hold';
    $('feedback').textContent = 'Demo decision complete. Run again to start a new review.';
  });
};
tabs.forEach((tab,i)=>tab.onclick=()=>choose(i));
$('source').oninput = clearResult;
$('reset').onclick = () => choose(selected);
$('run').onclick = run;
choose(0);
run();
