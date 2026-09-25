// ── CHIRP ──────────────────────────────────────────────
const CHIRP_HEADER = ['Location','Name','Frequency','Duplex','Offset','Tone',
  'rToneFreq','cToneFreq','DtcsCode','DtcsPolarity','RxDtcsCode','CrossMode',
  'Mode','TStep','Skip','Power','Comment','URCALL','RPT1CALL','RPT2CALL','DVCODE'];

function chirpParse(text) {
  const lines = text.split(/\r?\n/);
  if (!lines.length) return [];
  const header = parseCsvLine(lines[0]);
  const idx = k => header.findIndex(h => h.trim().toLowerCase() === k.toLowerCase());
  const g = (row, k, d = '') => (row[idx(k)] ?? '').trim() || d;

  const channels = [];
  for (let li = 1; li < lines.length; li++) {
    const raw = lines[li];
    if (!raw.trim()) continue;
    const row = parseCsvLine(raw);
    let loc;
    try { loc = parseInt(g(row, 'Location', '0')); } catch { continue; }
    if (isNaN(loc)) continue;
    while (channels.length < loc) channels.push({ _empty: true, _index: channels.length + 1 });
    const isEmpty = !g(row, 'Name') && !g(row, 'Frequency');
    channels.push({
      _empty:       isEmpty,
      _index:       loc + 1,
      location:     String(loc),
      name:         g(row, 'Name'),
      frequency:    g(row, 'Frequency', '0.000000'),
      duplex:       g(row, 'Duplex'),
      offset:       g(row, 'Offset', '0.000000'),
      tone:         g(row, 'Tone'),
      rtonefreq:    g(row, 'rToneFreq', '88.5'),
      ctonefreq:    g(row, 'cToneFreq', '88.5'),
      dtcscode:     g(row, 'DtcsCode', '023'),
      dtcspolarity: g(row, 'DtcsPolarity', 'NN'),
      rxdtcscode:   g(row, 'RxDtcsCode', '023'),
      crossmode:    g(row, 'CrossMode', 'Tone->Tone'),
      mode:         g(row, 'Mode', 'FM'),
      tstep:        g(row, 'TStep', '5.00'),
      skip:         g(row, 'Skip'),
      power:        g(row, 'Power', '10W'),
      comment:      g(row, 'Comment'),
      urcall:       g(row, 'URCALL'),
      rpt1call:     g(row, 'RPT1CALL'),
      rpt2call:     g(row, 'RPT2CALL'),
      dvcode:       g(row, 'DVCODE'),
    });
  }
  return channels;
}

function chirpToCanonical(row) {
  const rxHz = parseFreqMHz(row.frequency || '0');
  const offsetMHz = parseFloat(row.offset || '0') || 0;
  const duplex = (row.duplex || '').trim();
  let txHz;
  if (duplex === '+') txHz = rxHz + Math.round(offsetMHz * 1e6);
  else if (duplex === '-') txHz = rxHz - Math.round(offsetMHz * 1e6);
  else if (duplex === 'split') txHz = Math.round(offsetMHz * 1e6);
  else txHz = rxHz;

  const rt = parseFloat(row.rtonefreq || '88.5') || 88.5;
  const ct = parseFloat(row.ctonefreq || '88.5') || 88.5;
  const dcsT = parseInt((row.dtcscode || '023').replace(/^0+/, '') || '0') || 23;
  const dcsR = parseInt((row.rxdtcscode || '023').replace(/^0+/, '') || '0') || 23;

  const tone = (row.tone || '').trim().toUpperCase();
  let toneMode, ctcssT, ctcssR, dcsTx, dcsRx;
  if (tone === '' || tone === 'OFF') {
    toneMode = 'OFF'; ctcssT = ctcssR = 0.0; dcsTx = dcsRx = 0;
  } else if (tone === 'TONE') {
    toneMode = 'TONE'; ctcssT = rt; ctcssR = 0.0; dcsTx = dcsRx = 0;
  } else if (tone === 'TSQL') {
    toneMode = 'TSQL'; ctcssT = rt; ctcssR = ct; dcsTx = dcsRx = 0;
  } else if (tone === 'DTCS') {
    toneMode = 'DCS'; ctcssT = ctcssR = 0.0; dcsTx = dcsT; dcsRx = dcsR;
  } else {
    toneMode = rt > 0 ? 'TONE' : 'OFF'; ctcssT = rt; ctcssR = 0.0; dcsTx = dcsRx = 0;
  }

  const modeStr = (row.mode || 'FM').trim().toUpperCase();
  return {
    index: row._index, is_empty: false,
    rx_freq_hz: rxHz, tx_freq_hz: txHz,
    name: (row.name || '').slice(0, 8),
    mode: modeStr === 'AM' ? 'AM' : 'FM',
    power: wattsToStd(row.power || '10W'),
    bandwidth_hz: modeStr === 'NFM' ? 12500 : 25000,
    tone_mode: toneMode,
    ctcss_tx_hz: ctcssT, ctcss_rx_hz: ctcssR,
    dcs_tx: dcsTx, dcs_rx: dcsRx,
    scan: (row.skip || '').trim().toUpperCase() !== 'S',
    reverse: false, bclo: false,
    extras: {
      chirp_power: row.power || '10W',
      chirp_duplex: duplex,
      chirp_offset: row.offset || '0.000000',
      chirp_tstep: row.tstep || '5.00',
      chirp_dtcspol: row.dtcspolarity || 'NN',
      chirp_crossmode: row.crossmode || 'Tone->Tone',
      chirp_comment: row.comment || '',
      chirp_urcall: row.urcall || '',
      chirp_rpt1call: row.rpt1call || '',
      chirp_rpt2call: row.rpt2call || '',
      chirp_dvcode: row.dvcode || '',
    },
  };
}

function chirpFromCanonical(ch, idx, ov) {
  if (ch.is_empty) return chirpEmpty(idx);
  const o = (f, v) => ov[f] ?? v;
  const diff = ch.tx_freq_hz - ch.rx_freq_hz;
  let duplex, offset;
  if (diff === 0) { duplex = ''; offset = '0.000000'; }
  else if (diff > 0) { duplex = '+'; offset = fmtFreqMHz(diff, 6); }
  else { duplex = '-'; offset = fmtFreqMHz(-diff, 6); }

  let tone, rtone, ctone, dcsT, dcsR, cross;
  const tm = ch.tone_mode;
  if (tm === 'TONE') {
    tone = 'Tone'; rtone = ch.ctcss_tx_hz.toFixed(1); ctone = (ch.ctcss_rx_hz || ch.ctcss_tx_hz).toFixed(1);
    dcsT = '023'; dcsR = '023'; cross = 'Tone->Tone';
  } else if (tm === 'TSQL') {
    tone = 'TSQL'; rtone = ch.ctcss_tx_hz.toFixed(1); ctone = (ch.ctcss_rx_hz || ch.ctcss_tx_hz).toFixed(1);
    dcsT = '023'; dcsR = '023'; cross = 'Tone->Tone';
  } else if (tm === 'DCS') {
    tone = 'DTCS'; rtone = '88.5'; ctone = '88.5';
    dcsT = ch.dcs_tx ? String(ch.dcs_tx).padStart(3, '0') : '023';
    dcsR = ch.dcs_rx ? String(ch.dcs_rx).padStart(3, '0') : '023';
    cross = 'DTCS->';
  } else {
    tone = ''; rtone = (ch.ctcss_tx_hz || 88.5).toFixed(1); ctone = (ch.ctcss_rx_hz || 88.5).toFixed(1);
    dcsT = '023'; dcsR = '023'; cross = 'Tone->Tone';
  }

  const modeOut = ch.mode === 'AM' ? 'AM' : ch.bandwidth_hz <= 12500 ? 'NFM' : 'FM';
  const powerOut = ch.extras?.chirp_power ?? (STD_TO_WATTS[ch.power] || '10W');

  return {
    _empty: false, _index: idx,
    location: o('location', String(idx - 1)),
    name:         o('name',         ch.name.slice(0, 8)),
    frequency:    o('frequency',    fmtFreqMHz(ch.rx_freq_hz, 6)),
    duplex:       o('duplex',       duplex),
    offset:       o('offset',       offset),
    tone:         o('tone',         tone),
    rtonefreq:    o('rtonefreq',    rtone),
    ctonefreq:    o('ctonefreq',    ctone),
    dtcscode:     o('dtcscode',     dcsT),
    dtcspolarity: o('dtcspolarity', ch.extras?.chirp_dtcspol ?? 'NN'),
    rxdtcscode:   o('rxdtcscode',   dcsR),
    crossmode:    o('crossmode',    ch.extras?.chirp_crossmode ?? cross),
    mode:         o('mode',         modeOut),
    tstep:        o('tstep',        ch.extras?.chirp_tstep ?? '5.00'),
    skip:         o('skip',         ch.scan ? '' : 'S'),
    power:        o('power',        powerOut),
    comment:      o('comment',      ch.extras?.chirp_comment ?? ''),
    urcall:       ch.extras?.chirp_urcall   ?? '',
    rpt1call:     ch.extras?.chirp_rpt1call ?? '',
    rpt2call:     ch.extras?.chirp_rpt2call ?? '',
    dvcode:       ch.extras?.chirp_dvcode   ?? '',
  };
}

function chirpEmpty(idx) {
  return { _empty: true, _index: idx, location: String(idx - 1) };
}

function chirpSerialize(channels) {
  const rows = [CHIRP_HEADER.join(',')];
  let loc = 0;
  for (const ch of channels) {
    if (ch._empty) continue;
    rows.push(csvLine([
      String(loc++), ch.name || '', ch.frequency || '',
      ch.duplex || '', ch.offset || '0.000000', ch.tone || '',
      ch.rtonefreq || '88.5', ch.ctonefreq || '88.5',
      ch.dtcscode || '023', ch.dtcspolarity || 'NN', ch.rxdtcscode || '023',
      ch.crossmode || 'Tone->Tone', ch.mode || 'FM', ch.tstep || '5.00',
      ch.skip || '', ch.power || '', ch.comment || '',
      ch.urcall || '', ch.rpt1call || '', ch.rpt2call || '', ch.dvcode || '',
    ]));
  }
  return rows.join('\n');
}

// ── FTM-150 ────────────────────────────────────────────
const CTCSS_RX_UNUSED = '1500 Hz';
const CTCSS_RX_UNUSED_HZ = 1500.0;

function ftm150Parse(text) {
  const channels = [];
  const lines = text.split(/\r?\n/);
  for (let li = 0; li < lines.length; li++) {
    const raw = lines[li];
    if (!raw.trim() && channels.length === 0) continue;
    const row = parseCsvLine(raw);
    if (!row.length) continue;
    const col = (n, d = '') => (row[n] ?? '').trim() || d;
    const lineNo = li + 1;
    const isEmpty = row.length < 2 || row.slice(1, row.length - 1).every(v => !v.trim());
    channels.push({
      _empty:      isEmpty,
      _index:      lineNo,
      ch_num:      col(0, String(lineNo)),
      rx_freq:     col(1),
      tx_freq:     col(2),
      offset:      col(3),
      duplex:      col(4, 'OFF'),
      mode:        col(5, 'FM'),
      name:        col(6),
      tone_mode:   col(7, 'OFF'),
      ctcss_tx:    col(8, '88.5 Hz'),
      dcs_code:    col(9, '023'),
      ctcss_rx:    col(10, CTCSS_RX_UNUSED),
      power:       col(11, 'HIGH'),
      favgroup:    col(12, 'OFF'),
      scan:        col(13, 'YES'),
      step:        col(14, '25.0KHz'),
      narrow_fm:   col(15, 'OFF'),
      clock_shift: col(16, 'OFF'),
      comment:     col(17),
      bank:        col(18, '0'),
    });
  }
  return channels;
}

function ftm150ToCanonical(row) {
  const rxHz = parseFreqMHz(row.rx_freq);
  const txHz = parseFreqMHz(row.tx_freq);
  const toneMode = row.tone_mode || 'OFF';
  const ctcssTxVal = parseCTCSS_FTM(row.ctcss_tx || '0');
  const ctcssRxRaw = parseCTCSS_FTM(row.ctcss_rx || CTCSS_RX_UNUSED);
  const ctcssRxVal = ctcssRxRaw >= CTCSS_RX_UNUSED_HZ ? 0.0 : ctcssRxRaw;
  const dcsVal = parseInt((row.dcs_code || '023').replace(/^0+/, '') || '0') || 0;

  let ctcssT, ctcssR, dcsTx, dcsRx;
  if (['TONE','PR FREQ','PAGER','D.COD'].includes(toneMode)) {
    ctcssT = ctcssTxVal; ctcssR = 0.0; dcsTx = dcsRx = 0;
  } else if (toneMode === 'TSQL') {
    ctcssT = ctcssTxVal; ctcssR = ctcssRxVal > 0 ? ctcssRxVal : ctcssTxVal; dcsTx = dcsRx = 0;
  } else if (toneMode === 'DCS') {
    ctcssT = ctcssR = 0.0; dcsTx = dcsRx = dcsVal;
  } else {
    ctcssT = ctcssR = 0.0; dcsTx = dcsRx = 0;
  }

  const modeStr = (row.mode || 'FM').toUpperCase();
  const narrow = modeStr === 'NFM' || (row.narrow_fm || 'OFF').toUpperCase() === 'ON';
  return {
    index: row._index, is_empty: false,
    rx_freq_hz: rxHz, tx_freq_hz: txHz,
    name: (row.name || '').slice(0, 8),
    mode: modeStr === 'AM' ? 'AM' : 'FM',
    power: PWR_FTM_TO_STD[(row.power || 'HIGH').toUpperCase()] || 'H',
    bandwidth_hz: narrow ? 12500 : 25000,
    tone_mode: ['OFF','TONE','TSQL','DCS'].includes(toneMode) ? toneMode : 'TONE',
    ctcss_tx_hz: ctcssT, ctcss_rx_hz: ctcssR,
    dcs_tx: dcsTx, dcs_rx: dcsRx,
    scan: (row.scan || 'YES').toUpperCase() === 'YES',
    reverse: (row.clock_shift || 'OFF').toUpperCase() === 'ON',
    bclo: false,
    extras: {
      favgroup:     row.favgroup    || 'OFF',
      narrow_fm:    row.narrow_fm   || 'OFF',
      clock_shift:  row.clock_shift || 'OFF',
      comment:      row.comment     || '',
      step_raw:     row.step        || '25.0KHz',
      dcs_code:     row.dcs_code    || '023',
      ctcss_rx_raw: row.ctcss_rx    || CTCSS_RX_UNUSED,
    },
  };
}

function ftm150FromCanonical(ch, idx, ov) {
  if (ch.is_empty) return ftm150Empty(idx);
  const o = (f, v) => ov[f] ?? v;
  const diff = ch.tx_freq_hz - ch.rx_freq_hz;
  let duplex, offset;
  if (diff === 0) { duplex = 'OFF'; offset = '0.00000'; }
  else if (diff > 0) { duplex = '+RPT'; offset = fmtFreqMHz(diff); }
  else { duplex = '-RPT'; offset = fmtFreqMHz(-diff); }

  const ctcssRxOut = ch.ctcss_rx_hz > 0
    ? fmtCTCSS_FTM(ch.ctcss_rx_hz)
    : (ch.extras?.ctcss_rx_raw ?? CTCSS_RX_UNUSED);

  const dcsCodeOut = ch.dcs_tx
    ? String(ch.dcs_tx).padStart(3, '0')
    : (ch.extras?.dcs_code ?? '023');

  const narrow = (ch.bandwidth_hz || 25000) <= 12500;

  return {
    _empty: false, _index: idx,
    ch_num:      o('ch_num',      String(idx)),
    rx_freq:     o('rx_freq',     fmtFreqMHz(ch.rx_freq_hz)),
    tx_freq:     o('tx_freq',     fmtFreqMHz(ch.tx_freq_hz)),
    offset, duplex,
    mode:        o('mode',        ch.mode === 'AM' ? 'AM' : 'FM'),
    name:        o('name',        ch.name.slice(0, 8)),
    tone_mode:   o('tone_mode',   ch.tone_mode),
    ctcss_tx:    o('ctcss_tx',    fmtCTCSS_FTM(ch.ctcss_tx_hz || 88.5)),
    dcs_code:    o('dcs_code',    dcsCodeOut),
    ctcss_rx:    o('ctcss_rx',    ctcssRxOut),
    power:       o('power',       PWR_STD_TO_FTM[ch.power] || 'HIGH'),
    favgroup:    o('favgroup',    ch.extras?.favgroup    ?? 'OFF'),
    scan:        o('scan',        ch.scan ? 'YES' : 'NO'),
    step:        o('step',        ch.extras?.step_raw    ?? '25.0KHz'),
    narrow_fm:   o('narrow_fm',   narrow ? 'ON' : (ch.extras?.narrow_fm ?? 'OFF')),
    clock_shift: o('clock_shift', ch.extras?.clock_shift ?? 'OFF'),
    comment:     o('comment',     ch.extras?.comment     ?? ''),
    bank: '0',
  };
}

function ftm150Empty(idx) {
  return {
    _empty:true, _index:idx, ch_num:String(idx),
    rx_freq:'', tx_freq:'', offset:'', duplex:'', mode:'', name:'',
    tone_mode:'', ctcss_tx:'', dcs_code:'', ctcss_rx:'', power:'',
    favgroup:'', scan:'', step:'', narrow_fm:'', clock_shift:'', comment:'', bank:'0',
  };
}

function ftm150Serialize(channels) {
  const MAX = 999;
  const result = channels.slice();
  while (result.length < MAX) result.push(ftm150Empty(result.length + 1));
  return result.slice(0, MAX).map(ch => [
    ch.ch_num, ch.rx_freq, ch.tx_freq, ch.offset, ch.duplex, ch.mode,
    ch.name, ch.tone_mode, ch.ctcss_tx, ch.dcs_code, ch.ctcss_rx,
    ch.power, ch.favgroup, ch.scan, ch.step, ch.narrow_fm, ch.clock_shift,
    ch.comment, ch.bank,
  ].join(',')).join('\n');
}

// ── VR-N76 ─────────────────────────────────────────────
const VRN76_HEADER = 'title,tx_freq,rx_freq,' +
  'tx_sub_audio(CTCSS=freq/DCS=number),rx_sub_audio(CTCSS=freq/DCS=number),' +
  'tx_power(H/M/L),bandwidth(12500/25000),scan(0=OFF/1=ON),' +
  'talk around(0=OFF/1=ON),pre_de_emph_bypass(0=OFF/1=ON),sign(0=OFF/1=ON),' +
  'tx_dis(0=OFF/1=ON),mute(0=OFF/1=ON),' +
  'rx_modulation(0=FM/1=AM),tx_modulation(0=FM/1=AM)';

const VRN76_COL_ALIASES = { pre_de_emph_bypass: 'pre_de_emph' };

function vrn76NormalizeCol(s) {
  s = s.replace(/\([^)]*\)/g, '').trim().toLowerCase().replace(/ /g, '_');
  return VRN76_COL_ALIASES[s] ?? s;
}

function vrn76Parse(text, groupIdx = 0) {
  const lines = text.split(/\r?\n/);
  if (!lines.length) return [];
  const colMap = {};
  parseCsvLine(lines[0]).forEach((h, i) => { colMap[vrn76NormalizeCol(h)] = i; });

  const channels = [];
  let chIdx = 1;
  for (let li = 1; li < lines.length; li++) {
    const raw = lines[li];
    const isEmpty = !raw.trim() || parseCsvLine(raw).every(v => !v.trim());
    if (isEmpty) {
      channels.push({ _empty: true, _index: chIdx, _group: groupIdx + 1 });
    } else {
      const row = parseCsvLine(raw);
      const g = (name, def = '') => {
        const i = colMap[name];
        if (i !== undefined && i < row.length) { const v = row[i].trim(); return v !== '' ? v : def; }
        return def;
      };
      channels.push({
        _empty:        false,
        _index:        chIdx,
        _group:        groupIdx + 1,
        title:         g('title'),
        tx_freq:       g('tx_freq',       '0'),
        rx_freq:       g('rx_freq',       '0'),
        tx_sub_audio:  g('tx_sub_audio',  '0'),
        rx_sub_audio:  g('rx_sub_audio',  '0'),
        tx_power:      g('tx_power',      'H'),
        bandwidth:     g('bandwidth',     '25000'),
        scan:          g('scan',          '1'),
        talk_around:   g('talk_around',   '0'),
        pre_de_emph:   g('pre_de_emph',   '0'),
        sign:          g('sign',          '0'),
        tx_dis:        g('tx_dis',        '0'),
        bclo:          g('bclo',          '0'),
        mute:          g('mute',          '0'),
        rx_modulation: g('rx_modulation', '0'),
        tx_modulation: g('tx_modulation', '0'),
      });
    }
    chIdx++;
  }
  return channels;
}

function vrn76ParseGroups(texts) {
  return texts.flatMap((t, i) => vrn76Parse(t, i));
}

function vrn76ToCanonical(row) {
  const rxHz  = parseInt(row.rx_freq  || '0') || 0;
  const txHz  = parseInt(row.tx_freq  || '0') || 0;
  const txSub = decodeSubAudio(row.tx_sub_audio || '0');
  const rxSub = decodeSubAudio(row.rx_sub_audio || '0');

  let toneMode;
  if (txSub.ctcss > 0 && rxSub.ctcss > 0) toneMode = 'TSQL';
  else if (txSub.ctcss > 0) toneMode = 'TONE';
  else if (txSub.dcs > 0) toneMode = 'DCS';
  else toneMode = 'OFF';

  const power = ['H','M','L'].includes((row.tx_power || 'H').toUpperCase())
    ? (row.tx_power || 'H').toUpperCase() : 'H';
  const bw = clampBW(parseInt(row.bandwidth || '25000') || 25000);

  return {
    index: row._index, is_empty: false,
    rx_freq_hz: rxHz, tx_freq_hz: txHz,
    name: (row.title || '').slice(0, 16),
    mode: (row.rx_modulation || '0').trim() === '1' ? 'AM' : 'FM',
    power, bandwidth_hz: bw, tone_mode: toneMode,
    ctcss_tx_hz: txSub.ctcss, ctcss_rx_hz: rxSub.ctcss,
    dcs_tx: txSub.dcs, dcs_rx: rxSub.dcs,
    scan:    (row.scan        || '1').trim() === '1',
    reverse: (row.talk_around || '0').trim() === '1',
    bclo:    (row.bclo        || '0').trim() === '1',
    extras: {
      pre_de_emph:   row.pre_de_emph   || '0',
      sign:          row.sign          || '0',
      tx_dis:        row.tx_dis        || '0',
      mute:          row.mute          || '0',
      tx_modulation: row.tx_modulation || '0',
    },
  };
}

function vrn76FromCanonical(ch, idx, ov) {
  if (ch.is_empty) return vrn76Empty(idx);
  const o = (f, v) => ov[f] ?? v;
  const txSub = encodeSubAudio(ch.ctcss_tx_hz, ch.dcs_tx);
  const rxSub = encodeSubAudio(ch.ctcss_rx_hz, ch.dcs_rx);
  const power = ['H','M','L'].includes(ch.power) ? ch.power : 'H';
  const rxMod = ch.mode === 'AM' ? '1' : '0';
  return {
    _empty: false, _index: idx,
    title:         o('title',         ch.name.slice(0, 16)),
    tx_freq:       o('tx_freq',       String(ch.tx_freq_hz)),
    rx_freq:       o('rx_freq',       String(ch.rx_freq_hz)),
    tx_sub_audio:  o('tx_sub_audio',  txSub),
    rx_sub_audio:  o('rx_sub_audio',  rxSub),
    tx_power:      o('tx_power',      power),
    bandwidth:     o('bandwidth',     String(clampBW(ch.bandwidth_hz))),
    scan:          o('scan',          ch.scan    ? '1' : '0'),
    talk_around:   o('talk_around',   ch.reverse ? '1' : '0'),
    pre_de_emph:   o('pre_de_emph',   ch.extras?.pre_de_emph   ?? '0'),
    sign:          o('sign',          ch.extras?.sign           ?? '0'),
    tx_dis:        o('tx_dis',        ch.extras?.tx_dis         ?? '0'),
    bclo:          o('bclo',          ch.bclo    ? '1' : '0'),
    mute:          o('mute',          ch.extras?.mute           ?? '0'),
    rx_modulation: o('rx_modulation', rxMod),
    tx_modulation: o('tx_modulation', ch.extras?.tx_modulation  ?? rxMod),
  };
}

function vrn76Empty(idx) { return { _empty: true, _index: idx }; }

function vrn76WriteRow(ch) {
  if (ch._empty) return '';
  return [
    ch.title || '', ch.tx_freq || '0', ch.rx_freq || '0',
    ch.tx_sub_audio || '0', ch.rx_sub_audio || '0',
    ch.tx_power || 'H', ch.bandwidth || '25000',
    ch.scan || '1', ch.talk_around || '0', ch.pre_de_emph || '0',
    ch.sign || '0', ch.tx_dis || '0', ch.mute || '0',
    ch.rx_modulation || '0', ch.tx_modulation || '0',
  ].join(',');
}

function vrn76SerializeOne(channels) {
  const PER = 32;
  const result = channels.slice(0, PER);
  while (result.length < PER) result.push(vrn76Empty(result.length + 1));
  return VRN76_HEADER + '\n' + result.map(vrn76WriteRow).join('\n');
}

function vrn76SerializeGroups(channels, repeatCount = 1) {
  const PER = 32, NUM = 6;
  const REPEAT_FLAGS = { pre_de_emph: '1', mute: '1', scan: '0', bclo: '1' };
  const repeats = Array.from({ length: repeatCount }, (_, i) =>
    channels[i] && !channels[i]._empty ? { ...channels[i], ...REPEAT_FLAGS } : null
  );
  const freeSlots = PER - repeatCount;

  const files = [];
  let cursor = PER;
  for (let g = 0; g < NUM; g++) {
    let group;
    if (g === 0) {
      group = channels.slice(0, PER);
      while (group.length < PER) group.push(vrn76Empty(group.length + 1));
    } else {
      const src = channels.slice(cursor, cursor + freeSlots);
      cursor += freeSlots;
      group = new Array(PER);
      for (let i = 0; i < repeatCount; i++) group[i] = vrn76Empty(i + 1);
      for (let i = 0; i < freeSlots; i++) group[repeatCount + i] = src[i] || vrn76Empty(repeatCount + i + 1);
    }
    if (g === 0 || group.slice(repeatCount).some(c => !c._empty)) {
      repeats.forEach((ch, i) => { if (ch) group[i] = ch; });
    }
    if (group.every(c => c._empty)) continue;
    files.push({ name: `group_${g + 1}.csv`, content: vrn76SerializeOne(group), encoding: 'utf-8' });
  }
  return files;
}

function vrn76SerializeMerged(channels, repeatCount = 1) {
  const PER = 32, NUM = 6;
  const result = channels.slice();
  const repeats = Array.from({ length: repeatCount }, (_, i) =>
    result[i] && !result[i]._empty ? result[i] : null
  );
  for (let g = 1; g < NUM; g++) {
    repeats.forEach((ch, i) => {
      if (!ch) return;
      const slot = g * PER + i;
      if (slot < result.length && !result[slot]._empty) {
        const s = result[slot];
        if (s.rx_freq === ch.rx_freq && s.title === ch.title)
          result[slot] = vrn76Empty(slot + 1);
      }
    });
  }
  return VRN76_HEADER + '\n' + result.map(vrn76WriteRow).join('\n');
}

// ── Dispatch ───────────────────────────────────────────
function toCanonical(row, fmtId) {
  if (row._empty) return { index: row._index, is_empty: true };
  if (fmtId === 'chirp')  return chirpToCanonical(row);
  if (fmtId === 'ftm150') return ftm150ToCanonical(row);
  if (fmtId === 'vrn76')  return vrn76ToCanonical(row);
  throw new Error('Unknown format: ' + fmtId);
}

function fromCanonical(ch, idx, fmtId, ov = {}) {
  if (ch.is_empty) return emptyChannel(idx, fmtId);
  if (fmtId === 'chirp')  return chirpFromCanonical(ch, idx, ov);
  if (fmtId === 'ftm150') return ftm150FromCanonical(ch, idx, ov);
  if (fmtId === 'vrn76')  return vrn76FromCanonical(ch, idx, ov);
  throw new Error('Unknown format: ' + fmtId);
}

function emptyChannel(idx, fmtId) {
  if (fmtId === 'chirp')  return chirpEmpty(idx);
  if (fmtId === 'ftm150') return ftm150Empty(idx);
  if (fmtId === 'vrn76')  return vrn76Empty(idx);
  throw new Error('Unknown format: ' + fmtId);
}
