'use strict';
// Tests theme-builder/tokens/import_export.py against a throwaway copy of theme-builder,
// so the real tokens/ folder (indigo.tokens.json) is never written.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = path.resolve(__dirname, '..');
const TB = path.join(ROOT, 'theme-builder');
const ENV = { ...process.env, PYTHONIOENCODING: 'utf-8' };
const py = spawnSync('python', ['--version']);
const HAVE_PY = !py.error && py.status === 0;
const opts = { skip: !HAVE_PY && 'python not available' };

const SANDBOX = fs.mkdtempSync(path.join(os.tmpdir(), 'gf-import-export-'));
const SB_TB = path.join(SANDBOX, 'theme-builder');
if (HAVE_PY) {
  fs.mkdirSync(SB_TB, { recursive: true });
  fs.cpSync(path.join(TB, 'scripts'), path.join(SB_TB, 'scripts'), { recursive: true });
  fs.cpSync(path.join(TB, 'tokens'), path.join(SB_TB, 'tokens'), { recursive: true });
  fs.rmSync(path.join(SB_TB, 'tokens', 'indigo.tokens.json'), { force: true });
}
test.after(() => fs.rmSync(SANDBOX, { recursive: true, force: true }));

const SCRIPT = path.join(SB_TB, 'tokens', 'import_export.py');
const run = (code) => spawnSync('python', ['-I', '-c', code], { cwd: SB_TB, env: ENV, encoding: 'utf8' });

// Base theme (crisp + refine-crisp) as { light:{--var:val}, dark:{--var:val} } plus var->path map.
const BASE_PY = `
import sys, json, os
sys.path.insert(0, os.path.join(os.getcwd(), 'scripts'))
from build_tokens import load_merged, flatten_modes, css_name
files = ['tokens/baseline.tokens.json','tokens/structure.tokens.json','tokens/direction-crisp.tokens.json','tokens/refine-crisp.tokens.json']
EXTRA
fl = flatten_modes(load_merged(files))
light = fl['light']; dark = {**light, **fl['dark']}
print(json.dumps({'light': {css_name(k): str(v) for k, v in light.items()}, 'dark': {css_name(k): str(v) for k, v in dark.items()}}))
`;
function baseVars(extraFile) {
  const code = BASE_PY.replace('EXTRA', extraFile ? `files.append(${JSON.stringify(extraFile)})` : '');
  const r = run(code);
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
}
const BASE = HAVE_PY ? baseVars() : null;

let n = 0;
function exportCss({ light = {}, dark = {}, full = true, extraBlocks = '' }) {
  const L = full ? { ...BASE.light, ...light } : light;
  const D = full ? { ...BASE.dark, ...dark } : dark;
  const body = (o) => Object.entries(o).map(([k, v]) => `  ${k}: ${v};`).join('\n');
  return `/* export */\n:root, [data-theme="light"] {\n${body(L)}\n}\n[data-theme="dark"] {\n${body(D)}\n}\n${extraBlocks}`;
}
function importExport(css, args = []) {
  const name = 'tmp' + (++n);
  const src = path.join(SANDBOX, name + '.tokens.css');
  fs.writeFileSync(src, css);
  const r = spawnSync('python', ['-I', SCRIPT, src, name, ...args], { cwd: SB_TB, env: ENV, encoding: 'utf8' });
  const out = path.join(SB_TB, 'tokens', name + '.tokens.json');
  const json = fs.existsSync(out) ? JSON.parse(fs.readFileSync(out, 'utf8')) : null;
  return { r, json, name, file: `tokens/${name}.tokens.json` };
}
function leaf(tree, p) { return p.split('.').reduce((n, k) => n && n[k], tree); }
const dark = (leafNode) => leafNode.$extensions && leafNode.$extensions['theme-builder'].modes.dark;
// all token leaves ($value nodes) in a tree
function leaves(node, pre = [], out = {}) {
  for (const [k, v] of Object.entries(node)) {
    if (k.startsWith('$') || typeof v !== 'object') continue;
    if ('$value' in v) out[[...pre, k].join('.')] = v;
    leaves(v, [...pre, k], out);
  }
  return out;
}

test('import_export: an export equal to the base writes no tokens', opts, () => {
  const { r, json } = importExport(exportCss({}));
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /0 tokens changed/);
  assert.deepEqual(Object.keys(leaves(json)), []);
  assert.match(json.$description, /imported from tmp\d+\.tokens\.css on top of crisp \+ refine-crisp/);
});

test('import_export: only differing tokens are written', opts, () => {
  const { r, json } = importExport(exportCss({
    light: { '--color-text-primary': '#111111' },
    dark: { '--color-text-primary': '#eeeeee', '--color-border-default': '#123456' },
  }));
  assert.equal(r.status, 0, r.stderr);
  assert.deepEqual(Object.keys(leaves(json)).sort(), ['color.border.default', 'color.text.primary']);
});

test('import_export: dark value stored only when it differs from light', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--color-text-primary': '#111111', '--color-border-default': '#222222' },
    dark: { '--color-text-primary': '#eeeeee', '--color-border-default': '#222222' },
  }));
  const t = leaf(json, 'color.text.primary');
  assert.equal(t.$value, '#111111');
  assert.equal(dark(t), '#eeeeee');
  const b = leaf(json, 'color.border.default');
  assert.equal(b.$value, '#222222');
  assert.equal(b.$extensions, undefined, 'no dark extension when dark equals light');
});

test('import_export: a dark-only change keeps light at the new light value and stores dark', opts, () => {
  const { json } = importExport(exportCss({ dark: { '--color-border-default': '#abcdef' } }));
  const b = leaf(json, 'color.border.default');
  assert.equal(b.$value, BASE.light['--color-border-default']);
  assert.equal(dark(b), '#abcdef');
});

test('import_export: non-colour tokens are imported without --colours', opts, () => {
  const { json } = importExport(exportCss({ light: { '--size-row': '30px' }, dark: { '--size-row': '30px' } }));
  assert.equal(leaf(json, 'size.row').$value, '30px');
});

test('import_export: --colours drops non-colour tokens and keeps colour ones', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--size-row': '30px', '--color-text-primary': '#111111' },
    dark: { '--size-row': '30px', '--color-text-primary': '#111111' },
  }), ['--colours']);
  assert.deepEqual(Object.keys(leaves(json)), ['color.text.primary']);
});

test('import_export: --skip drops a path prefix and the exact path, not look-alike siblings', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--color-bg-canvas': '#101010', '--color-bg-selected': '#20202020', '--color-border-default': '#303030', '--color-border': '#404040' },
    dark: { '--color-bg-canvas': '#101010', '--color-bg-selected': '#20202020', '--color-border-default': '#303030', '--color-border': '#404040' },
  }), ['--skip', 'color.bg', '--skip', 'color.border.default']);
  const keys = Object.keys(leaves(json));
  assert.ok(!keys.some((k) => k.startsWith('color.bg')), keys.join());
  assert.ok(!keys.includes('color.border.default'));
});

test('import_export: --skip matches whole path segments only', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--color-bg-control': '#101010', '--color-bg-control-hover': '#202020' },
    dark: { '--color-bg-control': '#101010', '--color-bg-control-hover': '#202020' },
  }), ['--skip', 'color.bg.control']);
  const keys = Object.keys(leaves(json));
  assert.ok(!keys.includes('color.bg.control'));
  assert.ok(keys.includes('color.bg.control-hover'), 'control-hover is a different token, not under control');
});

test('import_export: --keep re-includes one skipped token only', opts, () => {
  const v = { '--color-bg-canvas': '#101010', '--color-bg-selected': '#20202020' };
  const { json } = importExport(exportCss({ light: v, dark: v }), ['--skip', 'color.bg', '--keep', 'color.bg.selected']);
  assert.deepEqual(Object.keys(leaves(json)), ['color.bg.selected']);
});

test('import_export: the indigo command line shape works (--colours --skip --keep together)', opts, () => {
  const v = { '--color-bg-canvas': '#101010', '--color-bg-selected': '#20202020', '--size-row': '30px', '--color-text-primary': '#111111' };
  const { r, json } = importExport(exportCss({ light: v, dark: v }),
    ['--colours', '--skip', 'color.bg', '--skip', 'console.bg', '--skip', 'color.terminal', '--keep', 'color.bg.selected']);
  assert.equal(r.status, 0, r.stderr);
  assert.deepEqual(Object.keys(leaves(json)).sort(), ['color.bg.selected', 'color.text.primary']);
});

test('import_export: unknown vars are reported and not written', opts, () => {
  const { r, json } = importExport(exportCss({
    light: { '--not-a-token': '1px', '--color-text-primary': '#111111' },
    dark: { '--also-fake': 'red' },
  }));
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /ignored \(no such token\):.*--not-a-token/);
  assert.match(r.stdout, /--also-fake/);
  assert.ok(!JSON.stringify(json).includes('not-a-token'));
  assert.deepEqual(Object.keys(leaves(json)), ['color.text.primary']);
});

test('import_export: blocks other than :root and dark (e.g. data-density) are ignored', opts, () => {
  const { json } = importExport(exportCss({
    extraBlocks: '[data-density="compact"] {\n  --size-row: 99px;\n  --color-text-primary: #010101;\n}\n',
  }));
  assert.deepEqual(Object.keys(leaves(json)), []);
});

test('import_export: a partial export (vars missing from dark) falls back to the light value', opts, () => {
  const { json } = importExport(exportCss({ full: false, light: { '--color-text-primary': '#111111' } }));
  const t = leaf(json, 'color.text.primary');
  assert.equal(t.$value, '#111111');
  assert.equal(t.$extensions, undefined);
});

test('import_export: CSS comments are stripped before parsing', opts, () => {
  const css = exportCss({ full: false }).replace('[data-theme="dark"] {', '/* c { --color-text-primary: #000000; } */\n[data-theme="dark"] {')
    .replace(':root, [data-theme="light"] {\n', ':root, [data-theme="light"] {\n  /* --color-text-primary: #fafafa; */\n  --color-text-primary: #111111;\n');
  const { json } = importExport(css);
  assert.equal(leaf(json, 'color.text.primary').$value, '#111111');
});

test('import_export: no arguments prints usage and exits non-zero', opts, () => {
  const r = spawnSync('python', ['-I', SCRIPT], { cwd: SB_TB, env: ENV, encoding: 'utf8' });
  assert.notEqual(r.status, 0);
  assert.match(r.stderr + r.stdout, /import_export\.py/);
});

test('import_export: round trip, applying the layer on the base gives the export values for imported tokens', opts, () => {
  const light = { '--color-text-primary': '#111111', '--color-border-default': '#222222', '--size-row': '31px' };
  const darkV = { '--color-text-primary': '#eeeeee', '--color-border-default': '#222222', '--size-row': '31px', '--color-border-strong': '#778899' };
  const { json, file } = importExport(exportCss({ light, dark: darkV }));
  const merged = baseVars(file);
  for (const [k, v] of Object.entries(light)) assert.equal(merged.light[k], v, 'light ' + k);
  for (const [k, v] of Object.entries(darkV)) assert.equal(merged.dark[k], v, 'dark ' + k);
  // untouched tokens remain at base
  assert.equal(merged.light['--color-bg-canvas'], BASE.light['--color-bg-canvas']);
  assert.equal(merged.dark['--color-bg-canvas'], BASE.dark['--color-bg-canvas']);
  assert.ok(json);
});

test('import_export: re-importing the same export on top of its own layer yields no changes', opts, () => {
  const { file } = importExport(exportCss({ light: { '--color-text-primary': '#111111' }, dark: { '--color-text-primary': '#eeeeee' } }));
  const merged = baseVars(file);
  const css = exportCss({ full: false, light: merged.light, dark: merged.dark });
  const name = path.basename(file, '.tokens.json');
  const src = path.join(SANDBOX, 'again.tokens.css');
  fs.writeFileSync(src, css);
  const r = spawnSync('python', ['-I', SCRIPT, src, 'again', 'crisp', 'refine-crisp', name], { cwd: SB_TB, env: ENV, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /0 tokens changed/);
});

test('import_export: every written token carries $type', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--color-text-primary': '#111111', '--size-row': '31px' }, dark: { '--color-text-primary': '#eeeeee', '--size-row': '31px' },
  }));
  const ls = leaves(json);
  assert.ok(Object.keys(ls).length >= 2);
  for (const [k, v] of Object.entries(ls)) assert.equal(typeof v.$type, 'string', 'type on ' + k);
  assert.equal(ls['color.text.primary'].$type, 'color');
  assert.equal(ls['size.row'].$type, 'dimension');
});

test('import_export: an alias token whose value equals its target stays out of the layer', opts, () => {
  // button.primary.bg -> {color.action.primary}; both exported at the same new value
  const l = { '--color-action-primary': '#102030', '--button-primary-bg': '#102030' };
  const d = { '--color-action-primary': '#405060', '--button-primary-bg': '#405060' };
  const { json } = importExport(exportCss({ light: l, dark: d }));
  assert.deepEqual(Object.keys(leaves(json)), ['color.action.primary']);
});

test('import_export: an alias follows through a chain (graph.lane-1 -> status.warning)', opts, () => {
  const v = '#0a0b0c';
  const { json } = importExport(exportCss({ light: { '--color-status-warning': v, '--color-graph-lane-1': v }, dark: { '--color-status-warning': '#0d0e0f', '--color-graph-lane-1': '#0d0e0f' } }));
  assert.deepEqual(Object.keys(leaves(json)), ['color.status.warning']);
});

test('import_export: an alias given a value different from its target is written (alias break)', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--color-action-primary': '#102030', '--button-primary-bg': '#aa0000' },
    dark: { '--color-action-primary': '#405060', '--button-primary-bg': '#bb0000' },
  }));
  assert.deepEqual(Object.keys(leaves(json)).sort(), ['button.primary.bg', 'color.action.primary']);
  const b = leaf(json, 'button.primary.bg');
  assert.equal(b.$value, '#aa0000');
  assert.equal(dark(b), '#bb0000');
});

test('import_export: alias breaks when only the dark value differs from its target', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--color-action-primary': '#102030', '--button-primary-bg': '#102030' },
    dark: { '--color-action-primary': '#405060', '--button-primary-bg': '#bb0000' },
  }));
  assert.ok(leaf(json, 'button.primary.bg'), 'button.primary.bg written');
});

test('import_export: an alias whose target is skipped is written when its value differs from the base', opts, () => {
  const l = { '--color-action-primary': '#102030', '--button-primary-bg': '#102030' };
  const { json } = importExport(exportCss({ light: l, dark: l }), ['--skip', 'color.action']);
  const keys = Object.keys(leaves(json));
  assert.ok(!keys.includes('color.action.primary'));
  assert.ok(keys.includes('button.primary.bg'), 'alias must be written because its target stays at base');
});

test('import_export: --colours keeps a non-color.* hex token (alias broken)', opts, () => {
  const { json } = importExport(exportCss({
    light: { '--button-primary-bg': '#aa0000', '--size-row': '31px' },
    dark: { '--button-primary-bg': '#bb0000', '--size-row': '31px' },
  }), ['--colours']);
  assert.deepEqual(Object.keys(leaves(json)), ['button.primary.bg']);
});

test('import_export: a layer written with aliases passes build_tokens --check', opts, () => {
  const { file } = importExport(exportCss({
    light: { '--color-action-primary': '#102030', '--button-primary-bg': '#aa0000' },
    dark: { '--color-action-primary': '#405060', '--button-primary-bg': '#bb0000' },
  }));
  const r = spawnSync('python', ['-I', '../scripts/build_tokens.py', '--check', 'baseline.tokens.json', 'structure.tokens.json',
    'direction-crisp.tokens.json', 'refine-crisp.tokens.json', path.basename(file)], { cwd: path.join(SB_TB, 'tokens'), env: ENV, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.match(r.stdout, /0 problems/);
});

test('import_export: bad layer names exit non-zero and write nothing', opts, () => {
  const tokensDir = path.join(SB_TB, 'tokens');
  const before = fs.readdirSync(tokensDir).sort();
  const crisp = path.join(tokensDir, 'direction-crisp.tokens.json');
  const crispBefore = fs.readFileSync(crisp);
  const refine = path.join(tokensDir, 'refine-crisp.tokens.json');
  const refineBefore = fs.readFileSync(refine);
  const src = path.join(SANDBOX, 'bad.tokens.css');
  fs.writeFileSync(src, exportCss({ light: { '--color-text-primary': '#111111' } }));
  for (const bad of ['crisp', 'refine-crisp', 'baseline', 'structure', '../evil', 'a/b', 'Upper', '-x', 'a b', '']) {
    const r = spawnSync('python', ['-I', SCRIPT, src, bad], { cwd: SB_TB, env: ENV, encoding: 'utf8' });
    assert.notEqual(r.status, 0, `name ${JSON.stringify(bad)} must fail`);
    if (bad) assert.match(r.stderr, /bad layer name/, bad);
    assert.doesNotMatch(r.stderr, /Traceback/, bad);
  }
  assert.deepEqual(fs.readdirSync(tokensDir).sort(), before, 'no new files');
  assert.deepEqual(fs.readFileSync(crisp), crispBefore, 'base layer untouched');
  assert.deepEqual(fs.readFileSync(refine), refineBefore, 'base layer untouched');
  assert.ok(!fs.existsSync(path.join(SB_TB, 'evil.tokens.json')));
  assert.ok(!fs.existsSync(path.join(SANDBOX, 'evil.tokens.json')));
});

test('import_export: a name equal to a custom base part is rejected too', opts, () => {
  const src = path.join(SANDBOX, 'bad2.tokens.css');
  fs.writeFileSync(src, exportCss({}));
  const r = spawnSync('python', ['-I', SCRIPT, src, 'refine-crisp', 'crisp', 'refine-crisp'], { cwd: SB_TB, env: ENV, encoding: 'utf8' });
  assert.notEqual(r.status, 0);
  assert.match(r.stderr, /bad layer name/);
});

test('import_export: an export without a :root block exits non-zero with a clear message', opts, () => {
  const src = path.join(SANDBOX, 'noroot.tokens.css');
  fs.writeFileSync(src, '[data-theme="dark"] {\n  --color-text-primary: #eeeeee;\n}\n');
  const r = spawnSync('python', ['-I', SCRIPT, src, 'noroot'], { cwd: SB_TB, env: ENV, encoding: 'utf8' });
  assert.notEqual(r.status, 0);
  assert.match(r.stderr, /no :root block/);
  assert.doesNotMatch(r.stderr, /Traceback|StopIteration/);
  assert.ok(!fs.existsSync(path.join(SB_TB, 'tokens', 'noroot.tokens.json')));
});

test('build_tokens --check on the default parts (baseline structure crisp refine-crisp indigo) reports 0 problems', opts, () => {
  const tdir = path.join(TB, 'tokens');
  const r = spawnSync('python', ['-I', '../scripts/build_tokens.py', '--check', 'baseline.tokens.json', 'structure.tokens.json',
    'direction-crisp.tokens.json', 'refine-crisp.tokens.json', 'indigo.tokens.json'], { cwd: tdir, env: ENV, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.match(r.stdout, /\b0 problems/);
});

test('indigo.tokens.json: every token has $type and the following aliases are not written', () => {
  const j = JSON.parse(fs.readFileSync(path.join(TB, 'tokens/indigo.tokens.json'), 'utf8'));
  const ls = leaves(j);
  for (const [k, v] of Object.entries(ls)) assert.equal(typeof v.$type, 'string', 'type on ' + k);
  for (const k of ['button.primary.bg', 'button.primary.text', 'tab.active.indicator', 'card.border', 'color.graph.lane-1', 'color.graph.lane-4']) {
    assert.ok(!(k in ls), k + ' should follow its target, not be written');
  }
});

// --- the shipped indigo layer / generated stylesheet ---

test('styles.css: indigo accent is applied (dark #657bd2, light #354fb6)', () => {
  const css = fs.readFileSync(path.join(ROOT, 'src/renderer/styles.css'), 'utf8');
  const dark = /(^|\n):root\s*\{([^}]*)\}/.exec(css)[2];
  const light = /(^|\n):root\.light\s*\{([^}]*)\}/.exec(css)[2];
  assert.match(dark, /--ac:\s*#657bd2;/);
  assert.match(light, /--ac:\s*#354fb6;/);
});

test('styles.css: backgrounds stay Crisp (dark --bg #090a0d, --p1 #0f1115, --p2 #161920)', () => {
  const css = fs.readFileSync(path.join(ROOT, 'src/renderer/styles.css'), 'utf8');
  const dark = /(^|\n):root\s*\{([^}]*)\}/.exec(css)[2];
  assert.match(dark, /--bg:\s*#090a0d;/);
  assert.match(dark, /--p1:\s*#0f1115;/);
  assert.match(dark, /--p2:\s*#161920;/);
});

test('indigo.tokens.json: valid, colour-only, leaves backgrounds (except selected), console.bg and terminal alone', () => {
  const j = JSON.parse(fs.readFileSync(path.join(TB, 'tokens/indigo.tokens.json'), 'utf8'));
  const keys = Object.keys(leaves(j));
  assert.ok(keys.length > 0);
  for (const k of keys) {
    assert.ok(k.startsWith('color.') || /^#/.test(leaf(j, k).$value), 'colour token: ' + k);
    assert.ok(!k.startsWith('color.terminal'), k);
    assert.ok(!k.startsWith('console.bg'), k);
    if (k.startsWith('color.bg.')) assert.equal(k, 'color.bg.selected');
  }
});

test('apply_theme.py default parts are crisp, refine-crisp, indigo', () => {
  const src = fs.readFileSync(path.join(TB, 'apply_theme.py'), 'utf8');
  assert.match(src, /\["crisp",\s*"refine-crisp",\s*"indigo"\]/);
});
