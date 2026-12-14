import {makeClient} from './client.mjs';
window.localChecks = makeClient(
  async () => {
    const {loadPyodide} = await import('./runtime/pyodide.mjs');
    return loadPyodide({indexURL:new URL('./runtime/',location.href).href});
  },
  async file => {
    const response = await fetch('./'+file);
    if (!response.ok) throw Error('Python files unavailable. Refresh this page.');
    return response.text();
  }
);
await import('./demo.js');
