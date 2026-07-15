/**
 * Node.js port of tests/test_roundtrip.py.
 *
 * Extracts the pure conversion functions from index.html via new Function()
 * so the same code that runs in the browser is tested here without any DOM.
 *
 * Run: node --test tests/test_converter.mjs
 */

import { readFileSync } from 'node:fs';
import { test }         from 'node:test';
import assert           from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const __dirname = dirname(fileURLToPath(import.meta.url));

// ── Load conversion logic from index.html ────────────────────────────────────
// new Function() wraps the script body in a function scope so const/let/function
// declarations are all reachable by the return statement we append.
// boot() is stripped because it calls document.getElementById immediately.
const html = readFileSync(join(__dirname, '..', 'index.html'), 'utf8');
const [, scriptSrc] = html.match(/<script>([\s\S]+)<\/script>/);
const code = scriptSrc.replace(/\nboot\(\);\s*$/, '') + `
return {
  FMT,
  ftm150Parse, ftm150Serialize,
  vrn76Parse, vrn76SerializeOne, vrn76SerializeGroups,
  vrn76Empty, convertChannels,
};`;

const {
  FMT,
  ftm150Parse, ftm150Serialize,
  vrn76Parse, vrn76SerializeOne, vrn76SerializeGroups,
  vrn76Empty,
  convertChannels,
} = new Function(code)();

// ── Fixtures — mirror of test_roundtrip.py ───────────────────────────────────

// FTM-150 rows (no header).  Only fields surviving FTM→N76→FTM are tested;
// see test_roundtrip.py module docstring for the full constraint list.
const FTM_FIXTURE = [
  '1,145.50000,145.50000,0.00000,OFF,FM,TEST1,OFF,88.5 Hz,023,1500 Hz,HIGH,OFF,YES,25.0KHz,OFF,OFF,,0',
  '2,434.90000,439.90000,5.00000,+RPT,FM,RPTR2,TONE,123.0 Hz,023,1500 Hz,LOW,OFF,YES,12.5KHz,OFF,OFF,,0',
  '3,146.80500,146.20500,0.60000,-RPT,FM,TSQL3,TSQL,94.8 Hz,023,94.8 Hz,MID,OFF,YES,25.0KHz,OFF,OFF,,0',
  '4,438.00000,438.00000,0.00000,OFF,FM,DCS4,DCS,88.5 Hz,023,1500 Hz,HIGH,OFF,NO,25.0KHz,OFF,OFF,,0',
].join('\n');

// VR-N76 rows (15-col, no bclo column — matches real-hardware export).
const N76_HEADER =
  'title,tx_freq,rx_freq,' +
  'tx_sub_audio(CTCSS=freq/DCS=number),rx_sub_audio(CTCSS=freq/DCS=number),' +
  'tx_power(H/M/L),bandwidth(12500/25000),scan(0=OFF/1=ON),' +
  'talk around(0=OFF/1=ON),pre_de_emph_bypass(0=OFF/1=ON),sign(0=OFF/1=ON),' +
  'tx_dis(0=OFF/1=ON),mute(0=OFF/1=ON),' +
  'rx_modulation(0=FM/1=AM),tx_modulation(0=FM/1=AM)';

const N76_FIXTURE = [
  N76_HEADER,
  'TEST1,145500000,145500000,0,0,H,25000,1,0,0,0,0,0,0,0',
  'RPTR2,439900000,434900000,12300,0,L,12500,1,0,0,0,0,0,0,0',
  'TSQL3,146205000,146805000,9480,9480,M,25000,1,0,0,0,0,0,0,0',
  'DCS4,438000000,438000000,23,23,H,25000,0,0,0,0,0,0,0,0',
].join('\n');

// Fields compared after FTM→N76→FTM.  "step" is excluded: it is FTM-only
// tuning-knob granularity with no N76 equivalent.
const FTM_CMP_FIELDS = [
  'ch_num', 'rx_freq', 'tx_freq', 'offset', 'duplex', 'mode', 'name',
  'tone_mode', 'ctcss_tx', 'dcs_code', 'ctcss_rx', 'power', 'favgroup',
  'scan', 'narrow_fm', 'clock_shift', 'comment', 'bank',
];

// Fields compared after N76→FTM→N76 (bclo absent in fixture → '0' in both).
const N76_CMP_FIELDS = [
  'title', 'tx_freq', 'rx_freq', 'tx_sub_audio', 'rx_sub_audio',
  'tx_power', 'bandwidth', 'scan', 'talk_around', 'pre_de_emph',
  'sign', 'tx_dis', 'mute', 'rx_modulation', 'tx_modulation',
];

// ── Helpers ───────────────────────────────────────────────────────────────────

const active = chs => chs.filter(c => !c._empty);

function assertChannelsEqual(original, result, fields, label) {
  const orig = active(original);
  const res  = active(result);
  assert.equal(orig.length, res.length,
    `${label}: active channel count: expected ${orig.length}, got ${res.length}`);
  for (let i = 0; i < orig.length; i++) {
    for (const field of fields) {
      assert.equal(orig[i][field], res[i][field],
        `${label} ch#${i + 1}: field '${field}': ` +
        `expected ${JSON.stringify(orig[i][field])}, got ${JSON.stringify(res[i][field])}`);
    }
  }
}

// ── Forward-conversion tests ──────────────────────────────────────────────────
// FTM_FIXTURE and N76_FIXTURE represent the same 4 channels in both formats.
// These tests verify that the JS conversion produces the correct intermediate
// output when converting in each direction, not just that round-trips are stable.

test('ftm150 → vrn76 forward conversion: TEST1 simplex no-tone', () => {
  const ch = active(convertChannels(ftm150Parse(FTM_FIXTURE), 'ftm150', 'vrn76', {}, {}, null))[0];
  assert.equal(ch.title,        'TEST1');
  assert.equal(ch.tx_freq,      '145500000');
  assert.equal(ch.rx_freq,      '145500000');
  assert.equal(ch.tx_sub_audio, '0');
  assert.equal(ch.rx_sub_audio, '0');
  assert.equal(ch.tx_power,     'H');
  assert.equal(ch.scan,         '1');
});

test('ftm150 → vrn76 forward conversion: RPTR2 +offset TONE CTCSS', () => {
  const ch = active(convertChannels(ftm150Parse(FTM_FIXTURE), 'ftm150', 'vrn76', {}, {}, null))[1];
  assert.equal(ch.title,        'RPTR2');
  assert.equal(ch.tx_freq,      '439900000');
  assert.equal(ch.rx_freq,      '434900000');
  assert.equal(ch.tx_sub_audio, '12300');   // 123.0 Hz × 100
  assert.equal(ch.rx_sub_audio, '0');
  assert.equal(ch.tx_power,     'L');
});

test('ftm150 → vrn76 forward conversion: TSQL3 -offset TSQL both directions', () => {
  const ch = active(convertChannels(ftm150Parse(FTM_FIXTURE), 'ftm150', 'vrn76', {}, {}, null))[2];
  assert.equal(ch.title,        'TSQL3');
  assert.equal(ch.tx_freq,      '146205000');
  assert.equal(ch.rx_freq,      '146805000');
  assert.equal(ch.tx_sub_audio, '9480');    // 94.8 Hz × 100
  assert.equal(ch.rx_sub_audio, '9480');
  assert.equal(ch.tx_power,     'M');
  assert.equal(ch.scan,         '1');
});

test('ftm150 → vrn76 forward conversion: DCS4 simplex DCS scan-off', () => {
  const ch = active(convertChannels(ftm150Parse(FTM_FIXTURE), 'ftm150', 'vrn76', {}, {}, null))[3];
  assert.equal(ch.title,        'DCS4');
  assert.equal(ch.tx_freq,      '438000000');
  assert.equal(ch.rx_freq,      '438000000');
  assert.equal(ch.tx_sub_audio, '23');      // DCS code, not Hz×100
  assert.equal(ch.rx_sub_audio, '23');
  assert.equal(ch.tx_power,     'H');
  assert.equal(ch.scan,         '0');
});

test('vrn76 → ftm150 forward conversion: TEST1 simplex no-tone', () => {
  const ch = active(convertChannels(vrn76Parse(N76_FIXTURE), 'vrn76', 'ftm150', {}, {}, null))[0];
  assert.equal(ch.name,       'TEST1');
  assert.equal(ch.rx_freq,    '145.50000');
  assert.equal(ch.tx_freq,    '145.50000');
  assert.equal(ch.duplex,     'OFF');
  assert.equal(ch.tone_mode,  'OFF');
  assert.equal(ch.power,      'HIGH');
  assert.equal(ch.scan,       'YES');
  assert.equal(ch.narrow_fm,  'OFF');
});

test('vrn76 → ftm150 forward conversion: RPTR2 +offset TONE narrow', () => {
  const ch = active(convertChannels(vrn76Parse(N76_FIXTURE), 'vrn76', 'ftm150', {}, {}, null))[1];
  assert.equal(ch.name,       'RPTR2');
  assert.equal(ch.rx_freq,    '434.90000');
  assert.equal(ch.tx_freq,    '439.90000');
  assert.equal(ch.duplex,     '+RPT');
  assert.equal(ch.tone_mode,  'TONE');
  assert.equal(ch.ctcss_tx,   '123.0 Hz');
  assert.equal(ch.power,      'LOW');
  assert.equal(ch.narrow_fm,  'ON');        // bandwidth=12500 in N76 fixture → narrow
  assert.equal(ch.scan,       'YES');
});

test('vrn76 → ftm150 forward conversion: TSQL3 -offset TSQL both tones', () => {
  const ch = active(convertChannels(vrn76Parse(N76_FIXTURE), 'vrn76', 'ftm150', {}, {}, null))[2];
  assert.equal(ch.name,       'TSQL3');
  assert.equal(ch.rx_freq,    '146.80500');
  assert.equal(ch.tx_freq,    '146.20500');
  assert.equal(ch.duplex,     '-RPT');
  assert.equal(ch.tone_mode,  'TSQL');
  assert.equal(ch.ctcss_tx,   '94.8 Hz');
  assert.equal(ch.ctcss_rx,   '94.8 Hz');
  assert.equal(ch.power,      'MID');
});

test('vrn76 → ftm150 forward conversion: DCS4 simplex DCS scan-off', () => {
  const ch = active(convertChannels(vrn76Parse(N76_FIXTURE), 'vrn76', 'ftm150', {}, {}, null))[3];
  assert.equal(ch.name,       'DCS4');
  assert.equal(ch.rx_freq,    '438.00000');
  assert.equal(ch.tx_freq,    '438.00000');
  assert.equal(ch.duplex,     'OFF');
  assert.equal(ch.tone_mode,  'DCS');
  assert.equal(ch.dcs_code,   '023');
  assert.equal(ch.power,      'HIGH');
  assert.equal(ch.scan,       'NO');
});

// ── Round-trip tests ──────────────────────────────────────────────────────────

test('ftm150 → vrn76 → ftm150 round-trip', () => {
  const original    = ftm150Parse(FTM_FIXTURE);
  const n76Channels = convertChannels(original, 'ftm150', 'vrn76', {}, {}, null);
  const n76Parsed   = vrn76Parse(vrn76SerializeOne(n76Channels));
  const ftmChannels = convertChannels(n76Parsed, 'vrn76', 'ftm150', {}, {}, null);
  const result      = ftm150Parse(ftm150Serialize(ftmChannels));
  assertChannelsEqual(original, result, FTM_CMP_FIELDS, 'FTM→N76→FTM');
});

test('vrn76 → ftm150 → vrn76 round-trip', () => {
  const original    = vrn76Parse(N76_FIXTURE);
  const ftmChannels = convertChannels(original, 'vrn76', 'ftm150', {}, {}, null);
  const ftmParsed   = ftm150Parse(ftm150Serialize(ftmChannels));
  const n76Channels = convertChannels(ftmParsed, 'ftm150', 'vrn76', {}, {}, null);
  const result      = vrn76Parse(vrn76SerializeOne(n76Channels));
  assertChannelsEqual(original, result, N76_CMP_FIELDS, 'N76→FTM→N76');
});

test('ftm150 → vrn76 active channel count preserved', () => {
  const original    = ftm150Parse(FTM_FIXTURE);
  const n76Channels = convertChannels(original, 'ftm150', 'vrn76', {}, {}, null);
  const n76Parsed   = vrn76Parse(vrn76SerializeOne(n76Channels));
  assert.equal(active(original).length, active(n76Parsed).length);
});

test('vrn76 → ftm150 active channel count preserved', () => {
  const original    = vrn76Parse(N76_FIXTURE);
  const ftmChannels = convertChannels(original, 'vrn76', 'ftm150', {}, {}, null);
  const ftmParsed   = ftm150Parse(ftm150Serialize(ftmChannels));
  assert.equal(active(original).length, active(ftmParsed).length);
});

test('ftm150 serialize always pads to 999 rows', () => {
  const channels = ftm150Parse(FTM_FIXTURE);
  const result   = ftm150Parse(ftm150Serialize(channels));
  assert.equal(result.length, FMT.ftm150.max_channels);
});

test('vrn76 serialize always pads to 32 rows per group', () => {
  const channels = vrn76Parse(N76_FIXTURE);
  const result   = vrn76Parse(vrn76SerializeOne(channels));
  assert.equal(result.length, FMT.vrn76.channels_per_file);
});

test('vrn76 serialize_groups pins ch1 to every group with content', () => {
  const total    = 6 * 32;  // NUM_GROUPS * CHANNELS_PER_GROUP
  const channels = Array.from({ length: total }, (_, i) => vrn76Empty(i + 1));

  const activeCh = (idx, title, freq) => ({
    _empty: false, _index: idx, title,
    tx_freq: String(freq), rx_freq: String(freq),
    tx_sub_audio: '0', rx_sub_audio: '0',
    tx_power: 'H', bandwidth: '25000',
    scan: '1', talk_around: '0',
    pre_de_emph: '0', sign: '0',
    tx_dis: '0', bclo: '0', mute: '0',
    rx_modulation: '0', tx_modulation: '0',
  });

  channels[0]  = activeCh(1,  'APRS',  144390000);  // ch1 — to be pinned
  channels[33] = activeCh(34, 'RELAY', 434900000);  // group 2, slot 1 (0-based index 1)
  channels[65] = activeCh(66, 'LOCAL', 146805000);  // group 3, slot 1

  const files = vrn76SerializeGroups(channels);

  // Groups 4-6 are entirely empty → only 3 files written
  assert.equal(files.length, 3);

  // ch1 must appear in slot 0 of groups 2 and 3
  for (const g of [2, 3]) {
    const f = files.find(x => x.name === `group_${g}.csv`);
    assert.ok(f, `group_${g}.csv not in output`);
    const parsed = vrn76Parse(f.content);
    assert.equal(parsed[0]._empty, false, `group ${g} slot 0 should be active`);
    assert.equal(parsed[0].title, 'APRS', `group ${g} slot 0 title`);
  }

  // Group 1 slot 0 is the original ch1
  const g1 = vrn76Parse(files.find(x => x.name === 'group_1.csv').content);
  assert.equal(g1[0].title, 'APRS');
});

test('vrn76 serialize_groups skips empty groups even when ch1 is active', () => {
  const total    = 6 * 32;
  const channels = Array.from({ length: total }, (_, i) => vrn76Empty(i + 1));

  // Only ch1 active — all other slots empty in every group
  channels[0] = {
    _empty: false, _index: 1, title: 'APRS',
    tx_freq: '144390000', rx_freq: '144390000',
    tx_sub_audio: '0', rx_sub_audio: '0',
    tx_power: 'H', bandwidth: '25000',
    scan: '1', talk_around: '0',
    pre_de_emph: '0', sign: '0',
    tx_dis: '0', bclo: '0', mute: '0',
    rx_modulation: '0', tx_modulation: '0',
  };

  const files = vrn76SerializeGroups(channels);

  // Only group 1 should be written; groups 2-6 have no real content beyond ch1
  assert.equal(files.length, 1);
  assert.equal(files[0].name, 'group_1.csv');
});
