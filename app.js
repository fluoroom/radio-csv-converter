// ═══════════════════════════════════════════════════════
//  CTCSS table
// ═══════════════════════════════════════════════════════
const CTCSS_TONES = [
  67.0, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5, 94.8,
  97.4, 100.0, 103.5, 107.2, 110.9, 114.8, 118.8, 123.0, 127.3, 131.8,
  136.5, 141.3, 146.2, 151.4, 156.7, 162.2, 167.9, 173.8, 179.9, 186.2,
  192.8, 203.5, 210.7, 218.1, 225.7, 233.6, 241.8, 250.3, 254.1,
];

// ═══════════════════════════════════════════════════════
//  Format definitions (user-visible fields for UI only)
// ═══════════════════════════════════════════════════════
const FMT = {
  chirp: {
    id: 'chirp', name: 'CHIRP', multi_file: false, name_max_len: 8,
    fields: [
      { name:'name',         description:'Channel name',                          default:'',           choices:null },
      { name:'frequency',    description:'RX frequency (MHz)',                    default:'0.000000',   choices:null },
      { name:'duplex',       description:'Duplex direction',                      default:'',           choices:['','+'  ,'-','split','off'] },
      { name:'offset',       description:'Offset / TX frequency (MHz)',           default:'0.000000',   choices:null },
      { name:'tone',         description:'Tone/squelch mode',                     default:'',           choices:['','Tone','TSQL','DTCS','Cross'] },
      { name:'rtonefreq',    description:'TX CTCSS tone (Hz)',                    default:'88.5',       choices:null },
      { name:'ctonefreq',    description:'RX CTCSS tone (Hz)',                    default:'88.5',       choices:null },
      { name:'dtcscode',     description:'TX DCS code (3-digit)',                 default:'023',        choices:null },
      { name:'dtcspolarity', description:'DCS polarity',                          default:'NN',         choices:['NN','NR','RN','RR'] },
      { name:'rxdtcscode',   description:'RX DCS code (3-digit)',                 default:'023',        choices:null },
      { name:'crossmode',    description:'Cross-mode descriptor',                 default:'Tone->Tone', choices:null },
      { name:'mode',         description:'Modulation mode',                       default:'FM',         choices:['FM','NFM','AM','WFM','DV'] },
      { name:'tstep',        description:'Tuning step (kHz)',                     default:'5.00',       choices:null },
      { name:'skip',         description:'Scan behaviour',                        default:'',           choices:['','S','P'] },
      { name:'power',        description:'TX power (free text, e.g. 10W)',        default:'10W',        choices:null },
      { name:'comment',      description:'Free-text comment',                     default:'',           choices:null },
    ],
  },
  ftm150: {
    id: 'ftm150', name: 'Yaesu FTM-150 (CLNFTM15000)', multi_file: false, name_max_len: 8, max_channels: 999,
    fields: [
      { name:'rx_freq',     description:'Receive frequency (MHz)',               default:'',       choices:null },
      { name:'tx_freq',     description:'Transmit frequency (MHz)',              default:'',       choices:null },
      { name:'mode',        description:'Operating mode',                        default:'FM',     choices:['FM','AM','WFM','NFM'] },
      { name:'name',        description:'Channel name (max 8 chars)',            default:'',       choices:null },
      { name:'tone_mode',   description:'Tone/squelch mode',                     default:'OFF',    choices:['OFF','TONE','TSQL','DCS','D.COD','PAGER','PR FREQ'] },
      { name:'ctcss_tx',    description:"TX CTCSS tone (e.g. '100.0 Hz')",      default:'88.5 Hz',choices:null },
      { name:'dcs_code',    description:"DCS code (e.g. '023')",                default:'023',    choices:null },
      { name:'ctcss_rx',    description:'RX CTCSS squelch tone',                default:'1500 Hz',choices:null },
      { name:'power',       description:'TX power level',                        default:'HIGH',   choices:['HIGH','MID','LOW'] },
      { name:'favgroup',    description:'Favourite group membership',            default:'OFF',    choices:['OFF','ON'] },
      { name:'scan',        description:'Add to scan list',                      default:'YES',    choices:['YES','NO'] },
      { name:'step',        description:'Frequency tuning step',                 default:'25.0KHz',choices:['5.0KHz','10.0KHz','12.5KHz','25.0KHz','50.0KHz','100.0KHz'] },
      { name:'narrow_fm',   description:'Narrow FM (NFM) flag',                  default:'OFF',    choices:['OFF','ON'] },
      { name:'clock_shift', description:'Clock shift (birdie workaround)',        default:'OFF',    choices:['OFF','ON'] },
      { name:'comment',     description:'Free-text comment',                     default:'',       choices:null },
    ],
  },
  vrn76: {
    id: 'vrn76', name: 'VGC / Vero VR-N76', multi_file: true, name_max_len: 16, max_channels: 192,
    channels_per_file: 32,
    fields: [
      { name:'title',         description:'Channel name',                                         default:'',      choices:null },
      { name:'tx_freq',       description:'TX frequency (Hz)',                                    default:'0',     choices:null },
      { name:'rx_freq',       description:'RX frequency (Hz)',                                    default:'0',     choices:null },
      { name:'tx_sub_audio',  description:'TX subtone (CTCSS: Hz×100; DCS: code)',               default:'0',     choices:null },
      { name:'rx_sub_audio',  description:'RX subtone (CTCSS: Hz×100; DCS: code)',               default:'0',     choices:null },
      { name:'tx_power',      description:'TX power (H/M/L)',                                    default:'H',     choices:['H','M','L'] },
      { name:'bandwidth',     description:'Bandwidth (12500 or 25000 Hz)',                        default:'25000', choices:['12500','25000'] },
      { name:'scan',          description:'Scan enable (0=off, 1=on)',                            default:'1',     choices:['0','1'] },
      { name:'talk_around',   description:'Talk-around / reverse (0/1)',                          default:'0',     choices:['0','1'] },
      { name:'pre_de_emph',   description:'Pre/de-emphasis bypass (0=applied/1=bypassed)',        default:'0',     choices:['0','1'] },
      { name:'sign',          description:'Sign / scrambler (0/1)',                               default:'0',     choices:['0','1'] },
      { name:'tx_dis',        description:'TX disable (0=enabled, 1=off)',                        default:'0',     choices:['0','1'] },
      { name:'bclo',          description:'Busy channel lockout (0/1) [optional]',               default:'0',     choices:['0','1'] },
      { name:'mute',          description:'Mute (0/1)',                                           default:'0',     choices:['0','1'] },
      { name:'rx_modulation', description:'RX modulation (0=FM, 1=AM)',                          default:'0',     choices:['0','1'] },
      { name:'tx_modulation', description:'TX modulation (0=FM, 1=AM)',                          default:'0',     choices:['0','1'] },
    ],
  },
};

// ═══════════════════════════════════════════════════════
//  CSV utilities
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  Frequency / CTCSS / power utilities
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  CHIRP format
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  FTM-150 format
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  VR-N76 format
// ═══════════════════════════════════════════════════════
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

function vrn76SerializeGroups(channels) {
  const PER = 32, NUM = 6;
  let ch1 = channels[0] && !channels[0]._empty ? channels[0] : null;
  if (ch1) ch1 = { ...ch1, pre_de_emph: '1', mute: '1', scan: '0', bclo: '1' };

  const files = [];
  for (let g = 0; g < NUM; g++) {
    const group = channels.slice(g * PER, (g + 1) * PER);
    while (group.length < PER) group.push(vrn76Empty(group.length + 1));
    if (ch1) {
      if (g === 0) group[0] = ch1;
      else if (group.slice(1).some(c => !c._empty)) group[0] = ch1;
    }
    if (group.every(c => c._empty)) continue;
    files.push({ name: `group_${g + 1}.csv`, content: vrn76SerializeOne(group), encoding: 'utf-8' });
  }
  return files;
}

function vrn76SerializeMerged(channels) {
  const PER = 32, NUM = 6;
  const result = channels.slice();
  const ch1 = result[0] && !result[0]._empty ? result[0] : null;
  if (ch1) {
    for (let g = 1; g < NUM; g++) {
      const slot = g * PER;
      if (slot < result.length && !result[slot]._empty) {
        const s = result[slot];
        if (s.rx_freq === ch1.rx_freq && s.title === ch1.title)
          result[slot] = vrn76Empty(slot + 1);
      }
    }
  }
  return VRN76_HEADER + '\n' + result.map(vrn76WriteRow).join('\n');
}

// ═══════════════════════════════════════════════════════
//  Format dispatch
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  Core conversion
// ═══════════════════════════════════════════════════════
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
    // Apply field remaps
    for (const [dstF, srcF] of Object.entries(remap)) {
      if (srcFieldNames.has(srcF) && srcRow[srcF] !== undefined)
        dstRow[dstF] = srcRow[srcF];
    }
    dst.push(dstRow);
  }
  return dst;
}

// ═══════════════════════════════════════════════════════
//  File reading
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  App state
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  UI — setup
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  UI — conversion view
// ═══════════════════════════════════════════════════════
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
    range: document.getElementById('o-range').value.trim(),
    limit: parseInt(document.getElementById('o-limit').value) || 8,
  };
}

// ═══════════════════════════════════════════════════════
//  Defaults file (for vrn76 destination)
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  Preview
// ═══════════════════════════════════════════════════════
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

// ═══════════════════════════════════════════════════════
//  Convert
// ═══════════════════════════════════════════════════════
async function doConvert() {
  const btn = document.getElementById('hdr-convert');
  btn.innerHTML = '<span class="spin"></span> Converting…';
  btn.disabled = true;
  clearStatus(); hideDlBar();
  try {
    const { forces, remap, range } = collect();
    const channelRange = range ? parseRange(range) : null;
    let dst = convertChannels(srcChannels, srcFmtId, dstFmtId, forces, remap, channelRange);

    if (defChannels.length && defFmtId === dstFmtId)
      dst = applyDefaults(dst, defChannels);

    const active = dst.filter(c => !c._empty).length;
    const stem = (loadedFiles[0]?.name ?? 'output').replace(/\.csv$/i, '');

    if (dstFmtId === 'vrn76') {
      const groupFiles = vrn76SerializeGroups(dst);
      const mergedContent = vrn76SerializeMerged(dst);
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

// ═══════════════════════════════════════════════════════
//  Misc helpers
// ═══════════════════════════════════════════════════════
function showStatus(msg, cls) {
  const el = document.getElementById('status');
  el.textContent = msg; el.className = cls; el.style.display = '';
}
function clearStatus() {
  const el = document.getElementById('status');
  el.textContent = ''; el.className = ''; el.style.display = 'none';
}
function esc(s) {
  return String(s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

boot();