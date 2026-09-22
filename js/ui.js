// App state
let srcChannels = [];
let defChannels = [];
let defFmtId    = '';
let srcFmtId    = '';
let dstFmtId    = '';
let INFO        = null;
let srcF        = [];
let dstF        = [];
let fstate      = {};
let lastResult  = null;
let loadedFiles = [];

// ── Setup ──────────────────────────────────────────────
function boot() {
  const fmtList = Object.values(FMT);
  const opts = fmtList.map(f => `<option value="${f.id}">${esc(f.name)}</option>`).join('');
  document.getElementById('setup-src').innerHTML = opts;
  document.getElementById('setup-dst').innerHTML = opts;
  if (fmtList.length >= 2) document.getElementById('setup-dst').selectedIndex = 1;
  onSrcChange();
}

function onSrcChange() {
  const id = document.getElementById('setup-src').value;
  const fmt = FMT[id];
  document.getElementById('input-hint').textContent = fmt?.multi_file
    ? 'Multi-file format — select all group files at once (or one merged file).'
    : '';
  clearFiles();
}

function handleDrop(ev) {
  ev.preventDefault();
  document.getElementById('dropzone').classList.remove('drag');
  handleFileSelect(ev.dataTransfer.files);
}

function handleFileSelect(files) {
  loadedFiles = Array.from(files).filter(f => f.name.endsWith('.csv'));
  renderFileList();
}

function clearFiles() {
  loadedFiles = [];
  const fi = document.getElementById('file-input');
  if (fi) fi.value = '';
  renderFileList();
}

function renderFileList() {
  const el  = document.getElementById('dz-files');
  const btn = document.getElementById('load-btn');
  if (!loadedFiles.length) { el.innerHTML = ''; btn.disabled = true; return; }
  el.innerHTML = loadedFiles.map(f => `<span class="dz-file">${esc(f.name)}</span>`).join('');
  btn.disabled = false;
}

async function doLoad() {
  if (!loadedFiles.length) { setSetupErr('Please select at least one CSV file.'); return; }
  setSetupErr('');
  const btn = document.getElementById('load-btn');
  btn.disabled = true; btn.textContent = 'Loading…';
  try {
    srcFmtId = document.getElementById('setup-src').value;
    dstFmtId = document.getElementById('setup-dst').value;
    const texts = await loadFileTexts(loadedFiles, srcFmtId);
    if (FMT[srcFmtId].multi_file || texts.length > 1)
      srcChannels = vrn76ParseGroups(texts);
    else
      srcChannels = srcFmtId === 'chirp' ? chirpParse(texts[0])
                  : srcFmtId === 'ftm150' ? ftm150Parse(texts[0])
                  : vrn76Parse(texts[0]);

    const active = srcChannels.filter(c => !c._empty).length;
    const sample = srcChannels.find(c => !c._empty) ?? {};

    INFO = {
      src: FMT[srcFmtId],
      dst: FMT[dstFmtId],
      src_filenames: loadedFiles.map(f => f.name),
      src_active: active,
      src_total:  srcChannels.length,
      src_sample: sample,
    };
    enterConversionMode(INFO);
  } catch (e) {
    setSetupErr('Error loading file: ' + e.message);
  } finally {
    btn.disabled = false; btn.textContent = 'Load & Configure →';
  }
}

function setSetupErr(msg) {
  const el = document.getElementById('setup-err');
  el.textContent = msg;
  el.classList.toggle('hidden', !msg);
}

function enterSetupMode() {
  document.getElementById('setup-section').style.display = 'flex';
  document.getElementById('main-section').style.display  = 'none';
  ['hdr-src','hdr-arr','hdr-dst','hdr-info','hdr-change','hdr-preview','hdr-convert']
    .forEach(id => document.getElementById(id).classList.add('hidden'));
  setSetupErr('');
  hideDlBar();
}

// ── Conversion view ────────────────────────────────────
function enterConversionMode(info) {
  srcF = info.src.fields;
  dstF = info.dst.fields;

  document.getElementById('hdr-src').textContent  = info.src.name;
  document.getElementById('hdr-dst').textContent  = info.dst.name;
  const fname = info.src_filenames[0] || '';
  document.getElementById('hdr-info').textContent =
    `${fname}  ·  ${info.src_active} active / ${info.src_total} slots`;
  ['hdr-src','hdr-arr','hdr-dst','hdr-info','hdr-change','hdr-preview','hdr-convert']
    .forEach(id => document.getElementById(id).classList.remove('hidden'));

  document.getElementById('repeat-opt').style.display = info.dst.multi_file ? 'flex' : 'none';
  document.getElementById('def-opt').style.display = info.dst.multi_file ? 'flex' : 'none';
  document.getElementById('def-status').textContent = 'none loaded';
  document.getElementById('def-status').style.color = 'var(--muted)';
  defChannels = []; defFmtId = '';

  buildSourcePanel();
  buildMappingTable();
  hideDlBar();

  document.getElementById('setup-section').style.display = 'none';
  document.getElementById('main-section').style.display  = 'grid';
  doPreview();
}

function buildSourcePanel() {
  document.getElementById('src-badge').textContent = srcF.length + ' fields';
  const s = INFO.src_sample;
  document.getElementById('src-list').innerHTML = srcF.map(f => {
    const v = s[f.name]; const empty = v === undefined || v === '' || v === null;
    return `<div class="sf">
      <span class="sf-n">${esc(f.name)}</span>
      <span class="sf-d">${esc(f.description)}</span>
      <span class="sf-v${empty?' em':''}" title="${esc(String(v??''))}">${empty?'—':esc(String(v))}</span>
    </div>`;
  }).join('');
}

function buildMappingTable() {
  fstate = {};
  const srcOpts = srcF.map(sf =>
    `<option value="${sf.name}">${esc(sf.name)} — ${esc(sf.description)}</option>`
  ).join('');

  dstF.forEach(f => {
    fstate[f.name] = { mode: 'auto', force: String(f.default ?? ''), mapfrom: srcF[0]?.name || '' };
  });

  document.getElementById('mt-body').innerHTML = dstF.map(f => {
    const hasChoices = f.choices?.length > 0;
    const choicesStr = hasChoices ? f.choices.join(', ') : '—';
    const defVal = String(f.default ?? '');
    const forceCtrl = hasChoices
      ? `<select class="sel hidden" id="fc-${f.name}" onchange="fstate['${f.name}'].force=this.value">
           ${f.choices.map(c => `<option value="${c}"${c===defVal?' selected':''}>${esc(c)}</option>`).join('')}
         </select>`
      : `<input class="inp hidden" id="fi-${f.name}" type="text"
               value="${esc(defVal)}" placeholder="${esc(choicesStr)}"
               oninput="fstate['${f.name}'].force=this.value">`;
    return `<tr id="tr-${f.name}">
      <td class="dot-cell"><span class="dot auto" id="dot-${f.name}"></span></td>
      <td class="td-name">${esc(f.name)}</td>
      <td class="td-desc" title="${esc(f.description)}">${esc(f.description)}</td>
      <td><div class="ctrl">
        <div class="tabs">
          <button class="tab on"      id="t-${f.name}-auto"    onclick="setMode('${f.name}','auto')">Auto</button>
          <button class="tab force"   id="t-${f.name}-force"   onclick="setMode('${f.name}','force')">=&nbsp;Force</button>
          <button class="tab mapfrom" id="t-${f.name}-mapfrom" onclick="setMode('${f.name}','mapfrom')">↔&nbsp;Map</button>
        </div>
        ${forceCtrl}
        <select class="sel hidden" id="ms-${f.name}" onchange="fstate['${f.name}'].mapfrom=this.value">
          ${srcOpts}
        </select>
      </div></td>
      <td class="td-vals">${esc(choicesStr)}</td>
    </tr>`;
  }).join('');
}

function setMode(name, mode) {
  const f = dstF.find(x => x.name === name);
  const hasChoices = f?.choices?.length > 0;
  fstate[name].mode = mode;
  ['auto','force','mapfrom'].forEach(m =>
    document.getElementById(`t-${name}-${m}`)?.classList.toggle('on', m === mode)
  );
  const fi = document.getElementById(`fi-${name}`);
  const fc = document.getElementById(`fc-${name}`);
  const ms = document.getElementById(`ms-${name}`);
  if (fi) fi.classList.toggle('hidden', mode !== 'force' || hasChoices);
  if (fc) fc.classList.toggle('hidden', mode !== 'force' || !hasChoices);
  if (ms) ms.classList.toggle('hidden', mode !== 'mapfrom');
  const dot = document.getElementById(`dot-${name}`);
  dot.className = 'dot ' + (mode === 'force' ? 'force' : mode === 'mapfrom' ? 'mapfrom' : 'auto');
}

function resetAll() {
  dstF.forEach(f => {
    fstate[f.name] = { mode: 'auto', force: String(f.default ?? ''), mapfrom: srcF[0]?.name || '' };
    setMode(f.name, 'auto');
    const fi = document.getElementById(`fi-${f.name}`);
    const fc = document.getElementById(`fc-${f.name}`);
    if (fi) fi.value = f.default ?? '';
    if (fc) fc.value = f.default ?? '';
  });
}

function collect() {
  const forces = {}, remap = {};
  for (const [name, st] of Object.entries(fstate)) {
    if (st.mode === 'force'   && st.force)   forces[name] = st.force;
    if (st.mode === 'mapfrom' && st.mapfrom) remap[name]  = st.mapfrom;
  }
  return {
    forces, remap,
    range:       document.getElementById('o-range').value.trim(),
    limit:       parseInt(document.getElementById('o-limit').value) || 8,
    repeatCount: parseInt(document.getElementById('o-repeat')?.value) || 1,
  };
}

// ── Defaults file ──────────────────────────────────────
async function loadDefaults(file) {
  if (!file) return;
  const el = document.getElementById('def-status');
  el.textContent = 'Loading…'; el.style.color = 'var(--muted)';
  try {
    const text = await readText(file, 'utf-8');
    defChannels = vrn76Parse(text);
    defFmtId    = dstFmtId;
    const active = defChannels.filter(c => !c._empty).length;
    el.textContent = `✔ ${active} channels from ${file.name}`;
    el.style.color = 'var(--green)';
  } catch (e) {
    el.textContent = '✖ ' + e.message;
    el.style.color = 'var(--red)';
  }
}

// ── Preview ────────────────────────────────────────────
function doPreview() {
  clearStatus();
  const { forces, remap, range, limit } = collect();
  const channelRange = range ? parseRange(range) : null;
  try {
    const dst = convertChannels(srcChannels, srcFmtId, dstFmtId, forces, remap, channelRange);
    const fields = FMT[dstFmtId].fields.map(f => f.name);
    const rows = dst.filter(c => !c._empty).slice(0, limit)
      .map(ch => Object.fromEntries(fields.map(f => [f, ch[f] ?? ''])));
    renderPreview(fields, rows, forces, remap);
    document.getElementById('prev-badge').textContent = rows.length + ' channels';
  } catch (e) {
    showStatus('Preview error: ' + e.message, 'error');
  }
}

function renderPreview(fields, rows, forces, remap) {
  document.getElementById('pt-head').innerHTML =
    '<tr>' + fields.map(f => `<th>${esc(f)}</th>`).join('') + '</tr>';
  document.getElementById('pt-body').innerHTML = rows.map(row =>
    '<tr>' + fields.map(f => {
      const v = row[f]; const emp = v === '' || v === undefined || v === null;
      const cls = emp ? 'em' : forces[f] !== undefined ? 'frc' : remap[f] !== undefined ? 'map' : '';
      return `<td class="${cls}">${emp ? '—' : esc(String(v))}</td>`;
    }).join('') + '</tr>'
  ).join('');
}

// ── Convert ────────────────────────────────────────────
async function doConvert() {
  const btn = document.getElementById('hdr-convert');
  btn.innerHTML = '<span class="spin"></span> Converting…';
  btn.disabled = true;
  clearStatus(); hideDlBar();
  try {
    const { forces, remap, range, repeatCount } = collect();
    const channelRange = range ? parseRange(range) : null;
    let dst = convertChannels(srcChannels, srcFmtId, dstFmtId, forces, remap, channelRange);

    if (defChannels.length && defFmtId === dstFmtId)
      dst = applyDefaults(dst, defChannels);

    const active = dst.filter(c => !c._empty).length;
    const stem = (loadedFiles[0]?.name ?? 'output').replace(/\.csv$/i, '');

    if (dstFmtId === 'vrn76') {
      const groupFiles = vrn76SerializeGroups(dst, repeatCount);
      const mergedContent = vrn76SerializeMerged(dst, repeatCount);
      const mergedName = `${stem}_vrn76_merged.csv`;
      lastResult = {
        active,
        files: groupFiles,
        merged: { name: mergedName, content: mergedContent, encoding: 'utf-8' },
      };
      showConvertResult();
    } else {
      const content = dstFmtId === 'chirp'  ? chirpSerialize(dst)
                    : dstFmtId === 'ftm150' ? ftm150Serialize(dst)
                    : '';
      const name = `${stem}_${dstFmtId}.csv`;
      const enc  = dstFmtId === 'ftm150' ? 'latin-1' : 'utf-8';
      lastResult = { active, files: [{ name, content, encoding: enc }], merged: null };
      downloadFile(name, content, enc);
      showStatus(`✔ ${active} active channels — downloading ${name}`, 'ok');
      doPreview();
    }
  } catch (e) {
    showStatus('✖ ' + e.message, 'error');
  } finally {
    btn.innerHTML = '⬇ Convert';
    btn.disabled = false;
  }
}

function showConvertResult() {
  if (!lastResult?.merged) return;
  const res = lastResult;
  showStatus(`✔ ${res.active} active channels converted.`, 'ok');
  const groupBtns = res.files.map(f =>
    `<button class="btn btn-outline btn-sm" onclick="dlGroup('${esc(f.name)}')" >⬇ ${esc(f.name)}</button>`
  ).join('');
  const bar = document.getElementById('dl-bar');
  bar.innerHTML = `
    <span class="dl-label">Groups</span>
    <button class="btn btn-success btn-sm" onclick="dlAllGroups()">⬇ All groups (${res.files.length} files)</button>
    ${groupBtns}
    <span class="dl-label" style="margin-left:8px">Merged</span>
    <button class="btn btn-outline btn-sm" onclick="dlMerged()">⬇ ${esc(res.merged.name)}</button>
  `;
  bar.classList.remove('hidden');
  doPreview();
}

function downloadFile(name, content, encoding = 'utf-8') {
  let blob;
  if (encoding === 'latin-1') {
    const bytes = new Uint8Array(content.length);
    for (let i = 0; i < content.length; i++) bytes[i] = content.charCodeAt(i) & 0xff;
    blob = new Blob([bytes], { type: 'text/csv' });
  } else {
    blob = new Blob([content], { type: 'text/csv;charset=utf-8' });
  }
  const url = URL.createObjectURL(blob);
  const a   = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function dlAllGroups() {
  if (!lastResult?.files) return;
  lastResult.files.forEach((f, i) =>
    setTimeout(() => downloadFile(f.name, f.content, f.encoding), i * 250)
  );
}
function dlGroup(name) {
  const f = lastResult?.files?.find(x => x.name === name);
  if (f) downloadFile(f.name, f.content, f.encoding);
}
function dlMerged() {
  const m = lastResult?.merged;
  if (m) downloadFile(m.name, m.content, m.encoding);
}
function hideDlBar() {
  const bar = document.getElementById('dl-bar');
  bar.classList.add('hidden');
  bar.innerHTML = '';
  lastResult = null;
}

// ── Misc helpers ───────────────────────────────────────
function showStatus(msg, cls) {
  const el = document.getElementById('status');
  el.textContent = msg; el.className = cls; el.style.display = '';
}
function clearStatus() {
  const el = document.getElementById('status');
  el.textContent = ''; el.className = ''; el.style.display = 'none';
}

boot();
