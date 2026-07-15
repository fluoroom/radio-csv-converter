// CSV utilities
function parseCsvLine(line, sep = ',') {
  if (!line.includes('"')) return line.split(sep);
  const fields = [];
  let field = '', inQ = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"') {
      if (inQ && line[i + 1] === '"') { field += '"'; i++; }
      else inQ = !inQ;
    } else if (c === sep && !inQ) { fields.push(field); field = ''; }
    else field += c;
  }
  fields.push(field);
  return fields;
}

function quoteField(v, sep) {
  if (v.includes(sep) || v.includes('"') || v.includes('\n') || v.includes('\r'))
    return '"' + v.replace(/"/g, '""') + '"';
  return v;
}

function csvLine(fields, sep = ',') {
  return fields.map(f => quoteField(String(f ?? ''), sep)).join(sep);
}

// Frequency / CTCSS / power utilities
function parseFreqMHz(s) { return Math.round(parseFloat(String(s).trim() || '0') * 1e6) || 0; }
function fmtFreqMHz(hz, dp = 5) { return (hz / 1e6).toFixed(dp); }

function parseCTCSS_FTM(s) {
  const m = String(s).trim().match(/^(\d+\.?\d*)\s*Hz$/i);
  return m ? parseFloat(m[1]) : 0.0;
}
function fmtCTCSS_FTM(hz) { return hz.toFixed(1) + ' Hz'; }

function parseBW_FTM(s) {
  const m = String(s).trim().match(/^(\d+\.?\d*)KHz$/i);
  return m ? Math.round(parseFloat(m[1]) * 1000) : 25000;
}

function clampBW(hz) { return hz <= 12500 ? 12500 : 25000; }

const PWR_FTM_TO_STD = { HIGH:'H', MID:'M', LOW:'L' };
const PWR_STD_TO_FTM = { H:'HIGH', M:'MID', L:'LOW' };

function wattsToStd(s) {
  const w = parseFloat(String(s).toUpperCase().replace('W', '')) || 0;
  return w >= 25 ? 'H' : w >= 5 ? 'M' : 'L';
}
const STD_TO_WATTS = { H:'50W', M:'10W', L:'5W' };

// VR-N76 sub-audio: values ≥ 6700 are CTCSS (Hz × 100), 1-6699 are DCS codes
function decodeSubAudio(raw) {
  const v = parseInt(parseFloat(String(raw).trim())) || 0;
  if (v === 0) return { ctcss: 0.0, dcs: 0 };
  if (v >= 6700) return { ctcss: v / 100.0, dcs: 0 };
  return { ctcss: 0.0, dcs: v };
}
function encodeSubAudio(ctcss, dcs) {
  if (ctcss > 0) return String(Math.round(ctcss * 100));
  if (dcs > 0) return String(dcs);
  return '0';
}

function esc(s) {
  return String(s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
