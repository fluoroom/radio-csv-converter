function parseRange(spec) {
  const indices = new Set();
  for (const part of spec.split(',')) {
    const t = part.trim();
    if (t.includes('-')) {
      const [lo, hi] = t.split('-').map(Number);
      for (let i = lo; i <= hi; i++) indices.add(i);
    } else if (t) indices.add(Number(t));
  }
  return indices;
}

const DEFAULTS_SKIP = new Set(['title','rx_freq','tx_freq','tx_sub_audio','rx_sub_audio','tx_power']);

function applyDefaults(dstChannels, defChannels) {
  const lookup = new Map();
  for (const ch of defChannels) {
    if (!ch._empty) {
      const key = (ch.title || '').trim().toLowerCase() + '|' + (ch.rx_freq || '').trim();
      lookup.set(key, ch);
    }
  }
  return dstChannels.map(ch => {
    if (ch._empty) return ch;
    const key = (ch.title || '').trim().toLowerCase() + '|' + (ch.rx_freq || '').trim();
    const def = lookup.get(key);
    if (!def) return ch;
    const merged = { ...ch };
    for (const [f, v] of Object.entries(def)) {
      if (!f.startsWith('_') && !DEFAULTS_SKIP.has(f)) merged[f] = v;
    }
    return merged;
  });
}

function convertChannels(srcChannels, srcFmtId, dstFmtId, forces, remap, channelRange) {
  const srcFieldNames = new Set(FMT[srcFmtId]?.fields.map(f => f.name) ?? []);
  const dst = [];
  for (const srcRow of srcChannels) {
    const idx = srcRow._index ?? (dst.length + 1);
    if (channelRange && !srcRow._empty && !channelRange.has(idx)) {
      dst.push(emptyChannel(dst.length + 1, dstFmtId));
      continue;
    }
    if (srcRow._empty) { dst.push(emptyChannel(dst.length + 1, dstFmtId)); continue; }
    const canon = toCanonical(srcRow, srcFmtId);
    let dstRow = fromCanonical(canon, dst.length + 1, dstFmtId, forces);
    for (const [dstF, srcF] of Object.entries(remap)) {
      if (srcFieldNames.has(srcF) && srcRow[srcF] !== undefined)
        dstRow[dstF] = srcRow[srcF];
    }
    dst.push(dstRow);
  }
  return dst;
}

function readText(file, encoding = 'utf-8') {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = e => resolve(e.target.result);
    r.onerror = reject;
    r.readAsText(file, encoding);
  });
}

async function loadFileTexts(files, fmtId) {
  const encoding = fmtId === 'ftm150' ? 'iso-8859-1' : 'utf-8';
  return Promise.all(files.map(f => readText(f, encoding)));
}
