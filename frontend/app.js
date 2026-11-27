const form = document.querySelector('#scan');
const result = document.querySelector('#result');
let pendingKey = null;
let pendingBody = null;
form.addEventListener('input', () => { pendingKey = null; pendingBody = null; });
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button');
  button.disabled = true;
  result.hidden = false;
  result.textContent = 'Analyzing...';
  try {
    const body = JSON.stringify({type: document.querySelector('#type').value, content: document.querySelector('#content').value});
    if (!pendingKey || pendingBody !== body) {
      pendingKey = crypto.randomUUID();
      pendingBody = body;
    }
    const submittedKey = pendingKey;
    const response = await fetch('/api/scans', {
      method: 'POST', headers: {'Content-Type': 'application/json', 'Idempotency-Key': submittedKey},
      body
    });
    if (!response.ok) throw new Error('Scan failed (' + response.status + '). Check input or retry.');
    const data = await response.json();
    if (pendingKey === submittedKey) { pendingKey = null; pendingBody = null; }
    result.textContent = (data.level === 'INCONCLUSIVE' ? 'Assessment unavailable' : (data.type === 'SMS' ? 'Spam model score: ' : 'Risk indicator: ') + data.score + '/100') + ' — ' + data.level + '\n\n' +
      (data.evidence.length ? data.evidence.map(x => '• ' + x).join('\n') : 'No configured warning signs found.') +
      '\nMethod: ' + data.method + '\n\nVerify independently before sending money or credentials. This is not a fraud probability.\nScan ID: ' + data.id;
  } catch (error) {
    result.textContent = error.message;
  } finally { button.disabled = false; }
});
