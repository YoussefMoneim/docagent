// Pyodide loads only the dependency-free invoice nodes, never LangGraph or API keys.
export async function makeClient(load, read) {
  const [py, core, recovery] = await Promise.all([load(), read('core.py'), read('recovery.py')]);
  py.FS.mkdir('app');
  py.FS.writeFile('app/__init__.py','');
  py.FS.writeFile('app/core.py',core);
  py.FS.writeFile('app/recovery.py',recovery);
  const check = py.runPython(`import json
from app.core import in_browser
lambda text: json.dumps(in_browser(text))`);
  let pending;
  return (path, data) => {
    if (path === '/triage') {
      pending = null;
      if (!data.text.trim() || data.text.length > 2000) throw Error('Use 1–2,000 characters.');
      const start = performance.now();
      const result = JSON.parse(check(data.text));
      const run_id = crypto.randomUUID();
      pending = {run_id, allowed:result.can_approve};
      return {...result,run_id,ms:(performance.now()-start).toFixed(2)};
    }
    if (path !== '/review' || !pending || data.run_id !== pending.run_id) throw Error('Run the checks again.');
    if (data.action !== 'reject' && (data.action !== 'approve' || !pending.allowed)) throw Error('Correct the invoice first.');
    pending = null;
    return {status:data.action === 'approve' ? 'approved' : 'rejected'};
  };
}
