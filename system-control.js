const FORMAT = {
  normal: 'Normal',
  audio: 'Audio',
  coding: 'Coding',
  nightly: 'Nightly',
  protection: 'Protection',
};

const bytes = value => Number.isFinite(value) ? `${(value / 1024 ** 3).toFixed(1)} GiB` : 'Unavailable';
const modeName = value => FORMAT[value] || 'Unknown';

export async function mountSystemControl({api}) {
  const panel = document.createElement('section');
  panel.className = 'system-control';
  panel.setAttribute('aria-labelledby', 'system-control-title');
  panel.innerHTML = `
    <div class="system-heading">
      <div>
        <h2 id="system-control-title">System Control</h2>
        <p data-mode class="system-mode">Reading operating state…</p>
        <p data-reason class="subtle" hidden></p>
      </div>
      <button type="button" class="secondary" data-refresh>Refresh system</button>
    </div>
    <div class="system-actions">
      <label>Operating mode <select data-select disabled></select></label>
      <button type="button" data-apply disabled>Apply mode</button>
      <button type="button" class="secondary" data-drain disabled>Drain heavy work</button>
      <button type="button" class="secondary" data-resume disabled>Resume heavy work</button>
    </div>
    <p data-hold class="hint">A maintenance hold pauses new heavy work while intake and reads continue.</p>
    <p data-message role="status" hidden></p>
    <dl class="system-metrics">
      <div><dt>Meeting worker</dt><dd data-worker>Unavailable</dd></div>
      <div><dt>Processing slot</dt><dd data-slot>Unavailable</dd></div>
      <div><dt>CPU</dt><dd data-cpu>Unavailable</dd></div>
      <div><dt>Available memory</dt><dd data-memory>Unavailable</dd></div>
      <div><dt>Free swap</dt><dd data-swap>Unavailable</dd></div>
      <div><dt>Free storage</dt><dd data-disk>Unavailable</dd></div>
      <div><dt>GPU activity</dt><dd data-gpu>Unavailable</dd></div>
      <div><dt>Resident models</dt><dd data-models>Unavailable</dd></div>
    </dl>
    <p data-time class="footnote"></p>`;
  const queueSummary = document.getElementById('resources');
  queueSummary.before(panel);
  const $ = name => panel.querySelector(`[data-${name}]`);
  const select = $('select');
  let state, reading = false, saving = false, refreshFailed = false, revision = 0;

  function message(text, error = false) {
    const node = $('message');
    node.textContent = text;
    node.hidden = !text;
    node.classList.toggle('error', error);
  }

  function updateButtons() {
    select.disabled = saving || !state;
    $('apply').disabled = saving || !state || !select.value || select.value === state.configured_mode;
    $('drain').disabled = saving || !state || state.drain_requested;
    $('resume').disabled = saving || !state || !state.drain_requested;
  }

  function renderState(value, resetSelection = false) {
    const selection = select.value;
    const previous = state;
    state = value;
    if (!previous) {
      for (const mode of value.modes) select.add(new Option(modeName(mode), mode));
    }
    if (resetSelection || !previous || selection === previous.configured_mode) {
      select.value = value.configured_mode;
    }
    $('mode').textContent = 'Effective mode: ' + modeName(value.effective_mode);
    $('reason').textContent = value.reason || (value.effective_mode !== value.configured_mode
      ? 'Configured mode: ' + modeName(value.configured_mode) : '');
    $('reason').hidden = !$('reason').textContent;
    $('hold').textContent = value.drain_requested
      ? (value.slot_busy === false ? 'Maintenance hold active. The heavy slot is drained.'
        : value.slot_busy === true ? 'Maintenance hold active. Waiting for running work to finish.'
          : 'Maintenance hold active. Heavy slot state is unavailable.')
      : 'A maintenance hold pauses new heavy work while intake and reads continue.';
    $('worker').textContent = value.worker_alive === true ? 'Running'
      : value.worker_alive === false ? 'Stopped' : 'Unavailable';
    $('slot').textContent = value.slot_busy === true ? 'Busy' : value.slot_busy === false ? 'Idle' : 'Unavailable';
    updateButtons();
  }

  function renderMetrics(data) {
    const {cpu, memory, disk, gpu, ollama} = data;
    $('cpu').textContent = Number.isFinite(cpu.busy_percent) ? `${cpu.busy_percent}% busy` : 'Unavailable';
    $('memory').textContent = bytes(memory.host_available_bytes);
    $('swap').textContent = bytes(memory.swap_free_bytes);
    $('disk').textContent = bytes(disk?.free_bytes);
    const activities = (gpu || []).map(device => device.busy_percent).filter(Number.isFinite);
    $('gpu').textContent = activities.length ? activities.map(value => `${value}%`).join(' / ') : 'Unavailable';
    const resident = ollama?.resident_models;
    $('models').textContent = Array.isArray(resident)
      ? resident.map(model => model.name).join(', ') || 'None loaded' : 'Unavailable';
    $('time').textContent = 'Sampled ' + new Date(data.observed_at).toLocaleTimeString();
  }

  async function refresh() {
    if (reading || saving) return;
    reading = true;
    const sampledRevision = revision;
    try {
      const data = await api('system');
      if (sampledRevision !== revision) return;
      renderState(data.state);
      renderMetrics(data);
      queueSummary.hidden = true;
      if (refreshFailed) message('');
      refreshFailed = false;
    } catch (error) {
      if (sampledRevision === revision) {
        message(error.message, true);
        queueSummary.hidden = false;
        refreshFailed = true;
        $('time').textContent = 'Refresh failed. Displayed readings may be out of date.';
        state = undefined;
        select.replaceChildren();
        updateButtons();
      }
    } finally {
      reading = false;
    }
  }

  async function change(action) {
    if (saving || !state) return;
    const body = {action, acknowledge: true};
    if (action === 'set-mode') body.mode = select.value;
    revision += 1;
    saving = true;
    updateButtons();
    try {
      const result = await api('system', body);
      renderState(result.state, true);
      message(result.message);
    } catch (error) {
      message(error.message, true);
    } finally {
      saving = false;
      updateButtons();
    }
  }

  select.addEventListener('change', updateButtons);
  $('refresh').addEventListener('click', refresh);
  $('apply').addEventListener('click', () => change('set-mode'));
  $('drain').addEventListener('click', () => change('drain'));
  $('resume').addEventListener('click', () => change('resume'));
  await refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 10000);
}
