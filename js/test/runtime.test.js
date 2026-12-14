import test from 'node:test';
import assert from 'node:assert/strict';
import {
  createThemeRuntime, parseThemeCss, isSafeValue, memoryStorage, localStorageAdapter,
} from '../runtime.js';
import { fakeRoot, fakeMatchMedia, fakeStorage, MANIFEST } from './helpers.js';

function make(over = {}) {
  const root = fakeRoot();
  const matchMedia = over.matchMedia ?? fakeMatchMedia(false);
  const storage = over.storage ?? fakeStorage();
  const rt = createThemeRuntime({ manifest: MANIFEST, root, storage, matchMedia, ...over.opts });
  return { rt, root, matchMedia, storage };
}

const DEFAULT_STATE = { theme: 'alpha', mode: 'system', resolvedMode: 'light', density: 'comfortable' };

// ---- initial state and switching ----

test('initial state uses manifest default, system mode and comfortable density', () => {
  const { rt, root } = make();
  assert.deepEqual(rt.get(), DEFAULT_STATE);
  assert.equal(root.getAttribute('data-theme'), 'alpha');
  assert.equal(root.getAttribute('data-mode'), 'light');
  assert.equal(root.getAttribute('data-density'), 'comfortable');
});

test('defaults option overrides the initial state', () => {
  const { rt } = make({ opts: { defaults: { theme: 'beta', mode: 'dark', density: 'compact' } } });
  assert.deepEqual(rt.get(), { theme: 'beta', mode: 'dark', resolvedMode: 'dark', density: 'compact' });
});

test('setTheme switches the data-theme attribute', () => {
  const { rt, root } = make();
  rt.setTheme('beta');
  assert.equal(rt.get().theme, 'beta');
  assert.equal(root.getAttribute('data-theme'), 'beta');
});

test('setMode dark/light set data-mode directly', () => {
  const { rt, root } = make();
  rt.setMode('dark');
  assert.equal(root.getAttribute('data-mode'), 'dark');
  rt.setMode('light');
  assert.equal(root.getAttribute('data-mode'), 'light');
});

test('setDensity switches data-density', () => {
  const { rt, root } = make();
  rt.setDensity('spacious');
  assert.equal(root.getAttribute('data-density'), 'spacious');
});

test('setTheme / setMode / setDensity reject invalid values and keep state', () => {
  const { rt } = make();
  assert.throws(() => rt.setTheme('nope'), /unknown theme/);
  assert.throws(() => rt.setMode('sepia'), /mode must be/);
  assert.throws(() => rt.setDensity('huge'), /density must be/);
  assert.deepEqual(rt.get(), DEFAULT_STATE);
});

test('listThemes returns built-ins with labels and user:false', () => {
  const { rt } = make();
  const l = rt.listThemes();
  assert.deepEqual(l.map((t) => [t.id, t.label, t.user]), [['alpha', 'Alpha', false], ['beta', 'Beta', false]]);
});

test('throws without a root element', () => {
  assert.throws(() => createThemeRuntime({ manifest: MANIFEST, root: null, storage: fakeStorage() }), /no root element/);
});

test('works without matchMedia: system resolves to light', () => {
  const rt = createThemeRuntime({ manifest: MANIFEST, root: fakeRoot(), storage: fakeStorage(), matchMedia: null });
  assert.equal(rt.get().resolvedMode, 'light');
});

test('manifest default that is not a theme falls back to the first theme', () => {
  const rt = createThemeRuntime({ manifest: { ...MANIFEST, default: 'ghost' }, root: fakeRoot(), storage: fakeStorage(), matchMedia: fakeMatchMedia() });
  assert.equal(rt.get().theme, 'alpha');
});

// ---- system mode ----

test('system mode follows matchMedia changes', () => {
  const mm = fakeMatchMedia(false);
  const { rt, root } = make({ matchMedia: mm });
  assert.equal(root.getAttribute('data-mode'), 'light');
  mm.set(true);
  assert.equal(root.getAttribute('data-mode'), 'dark');
  assert.equal(rt.get().resolvedMode, 'dark');
  assert.equal(rt.get().mode, 'system');
  mm.set(false);
  assert.equal(root.getAttribute('data-mode'), 'light');
});

test('system mode starts dark when the media query matches', () => {
  const { rt, root } = make({ matchMedia: fakeMatchMedia(true) });
  assert.equal(root.getAttribute('data-mode'), 'dark');
  assert.equal(rt.get().resolvedMode, 'dark');
});

test('matchMedia query is prefers-color-scheme: dark', () => {
  const mm = fakeMatchMedia();
  make({ matchMedia: mm });
  assert.deepEqual(mm.state.queries, ['(prefers-color-scheme: dark)']);
});

test('explicit mode ignores matchMedia changes', () => {
  const mm = fakeMatchMedia(false);
  const { root, rt } = make({ matchMedia: mm });
  rt.setMode('light');
  mm.set(true);
  assert.equal(root.getAttribute('data-mode'), 'light');
});

test('system change does not notify listeners when mode is explicit', () => {
  const mm = fakeMatchMedia(false);
  const { rt } = make({ matchMedia: mm });
  rt.setMode('dark');
  let n = 0;
  rt.onChange(() => n++);
  mm.set(true);
  assert.equal(n, 0);
});

test('destroy removes the matchMedia listener and clears onChange listeners', () => {
  const mm = fakeMatchMedia(false);
  const { rt, root } = make({ matchMedia: mm });
  let n = 0;
  rt.onChange(() => n++);
  rt.destroy();
  assert.equal(mm.state.listeners.size, 0);
  mm.set(true);
  assert.equal(root.getAttribute('data-mode'), 'light');
  assert.equal(n, 0);
});

test('legacy addListener/removeListener media query objects are supported', () => {
  const ls = new Set();
  const mql = { matches: false, addListener: (f) => ls.add(f), removeListener: (f) => ls.delete(f) };
  const root = fakeRoot();
  const rt = createThemeRuntime({ manifest: MANIFEST, root, storage: fakeStorage(), matchMedia: () => mql });
  assert.equal(ls.size, 1);
  mql.matches = true;
  for (const f of ls) f();
  assert.equal(root.getAttribute('data-mode'), 'dark');
  rt.destroy();
  assert.equal(ls.size, 0);
});

// ---- persistence ----

test('state persists to storage and is restored by a new runtime', () => {
  const storage = fakeStorage();
  const a = make({ storage });
  a.rt.setTheme('beta'); a.rt.setMode('dark'); a.rt.setDensity('compact');
  const b = make({ storage });
  assert.deepEqual(b.rt.get(), { theme: 'beta', mode: 'dark', resolvedMode: 'dark', density: 'compact' });
  assert.equal(b.root.getAttribute('data-theme'), 'beta');
});

test('custom storageKey is used', () => {
  const storage = fakeStorage();
  make({ storage, opts: { storageKey: 'my-key' } }).rt.setMode('dark');
  assert.ok(storage.data.has('my-key'));
  assert.ok(!storage.data.has('theme-runtime'));
});

test('corrupt storage JSON falls back to defaults', () => {
  const { rt } = make({ storage: fakeStorage({ 'theme-runtime': '{not json' }) });
  assert.deepEqual(rt.get(), DEFAULT_STATE);
});

test('storage holding JSON null / a number falls back to defaults', () => {
  for (const raw of ['null', '5', '"x"']) {
    const { rt } = make({ storage: fakeStorage({ 'theme-runtime': raw }) });
    assert.deepEqual(rt.get(), DEFAULT_STATE, raw);
  }
});

test('unknown stored theme falls back to manifest default', () => {
  const stored = JSON.stringify({ theme: 'ghost', mode: 'dark', density: 'compact' });
  const { rt } = make({ storage: fakeStorage({ 'theme-runtime': stored }) });
  assert.equal(rt.get().theme, 'alpha');
  assert.equal(rt.get().mode, 'dark');
  assert.equal(rt.get().density, 'compact');
});

test('invalid stored mode and density are ignored individually', () => {
  const stored = JSON.stringify({ theme: 'beta', mode: 'sepia', density: 'huge' });
  const { rt } = make({ storage: fakeStorage({ 'theme-runtime': stored }) });
  assert.deepEqual(rt.get(), { theme: 'beta', mode: 'system', resolvedMode: 'light', density: 'comfortable' });
});

test('a throwing storage.get does not break creation', () => {
  const { rt } = make({ storage: { get() { throw new Error('blocked'); }, set() {} } });
  assert.equal(rt.get().theme, 'alpha');
});

test('a throwing storage.set does not break switching', () => {
  const { rt, root } = make({ storage: { get: () => null, set() { throw new Error('quota'); } } });
  rt.setTheme('beta');
  assert.equal(root.getAttribute('data-theme'), 'beta');
});

// ---- user themes ----

test('user theme: accepts allowed vars and reports counts', () => {
  const { rt } = make();
  const r = rt.addUserTheme({ id: 'mine', label: 'Mine', vars: { light: { '--bg': '#111', '--tx': 'rgb(1, 2, 3)' }, dark: { '--bg': '#000' } } });
  assert.deepEqual(r, { id: 'mine', accepted: 3, rejected: [] });
  assert.deepEqual(rt.listThemes().find((t) => t.id === 'mine'), { id: 'mine', label: 'Mine', description: '', swatches: {}, user: true, base: 'alpha' });
});

test('user theme: vars not in the manifest are rejected', () => {
  const { rt } = make();
  const r = rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111', '--evil': '#fff', color: 'red' } } });
  assert.equal(r.accepted, 1);
  assert.deepEqual(r.rejected.sort(), ['--evil', 'color']);
});

for (const [name, value] of [
  ['url(', 'url(http://x/y.png)'],
  ['url with space before paren', 'URL (x)'],
  ['image-set(', 'image-set("a" 1x)'],
  ['@import', '@import "x"'],
  ['expression(', 'expression(alert(1))'],
  ['javascript:', 'javascript:alert(1)'],
  ['semicolon', 'red; background: blue'],
  ['open brace', 'red { x'],
  ['close brace', 'red }'],
  ['less-than', 'red<'],
  ['greater-than', '>red'],
  ['backslash', 'red\\'],
  ['empty', ''],
  ['whitespace only', '   '],
  ['too long', 'a'.repeat(201)],
]) {
  test(`user theme: unsafe value rejected (${name})`, () => {
    const { rt } = make();
    const r = rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111', '--tx': value } } });
    assert.deepEqual(r.rejected, ['--tx']);
    assert.equal(r.accepted, 1);
  });
}

test('user theme: unsafe value in dark block is rejected too', () => {
  const { rt } = make();
  const r = rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' }, dark: { '--bg': 'url(x)' } } });
  assert.deepEqual(r.rejected, ['--bg']);
});

test('user theme: non-string values are rejected', () => {
  const { rt } = make();
  const r = rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111', '--tx': 5, '--ac': null } } });
  assert.deepEqual(r.rejected.sort(), ['--ac', '--tx']);
});

test('user theme: values are trimmed', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '  #123456  ' } } });
  rt.setTheme('mine');
  assert.equal(root.style.getPropertyValue('--bg'), '#123456');
});

test('user theme: a theme with no accepted var throws', () => {
  const { rt } = make();
  assert.throws(() => rt.addUserTheme({ id: 'mine', vars: { light: { '--evil': '1' } } }), /sets none/);
  assert.throws(() => rt.addUserTheme({ id: 'mine', vars: {} }), /sets none/);
  assert.equal(rt.listThemes().length, 2);
});

test('user theme: bad ids are rejected', () => {
  const { rt } = make();
  const vars = { light: { '--bg': '#111' } };
  for (const id of ['', 'Upper', '-x', 'a b', 'a/b', '../x', 'a'.repeat(65), undefined, null]) {
    assert.throws(() => rt.addUserTheme({ id, vars }), /id must be/, JSON.stringify(id));
  }
});

test('user theme: 64-char id is accepted', () => {
  const { rt } = make();
  assert.equal(rt.addUserTheme({ id: 'a'.repeat(64), vars: { light: { '--bg': '#111' } } }).accepted, 1);
});

test('user theme: built-in id clash is rejected', () => {
  const { rt } = make();
  assert.throws(() => rt.addUserTheme({ id: 'alpha', vars: { light: { '--bg': '#111' } } }), /built-in/);
});

test('user theme: unknown base is rejected, valid base accepted', () => {
  const { rt } = make();
  const vars = { light: { '--bg': '#111' } };
  assert.throws(() => rt.addUserTheme({ id: 'mine', base: 'ghost', vars }), /unknown base theme/);
  rt.addUserTheme({ id: 'mine', base: 'beta', vars });
  assert.equal(rt.listThemes().find((t) => t.id === 'mine').base, 'beta');
});

test('user theme: a user theme cannot be the base of another', () => {
  const { rt } = make();
  rt.addUserTheme({ id: 'one', vars: { light: { '--bg': '#111' } } });
  assert.throws(() => rt.addUserTheme({ id: 'two', base: 'one', vars: { light: { '--bg': '#111' } } }), /unknown base theme/);
});

test('user theme: non-object definitions throw', () => {
  const { rt } = make();
  for (const d of [null, undefined, 'x', 5]) assert.throws(() => rt.addUserTheme(d), /must be an object/);
});

test('user theme: label defaults to id and is capped at 80 chars', () => {
  const { rt } = make();
  rt.addUserTheme({ id: 'one', vars: { light: { '--bg': '#111' } } });
  rt.addUserTheme({ id: 'two', label: 'x'.repeat(200), vars: { light: { '--bg': '#111' } } });
  const l = Object.fromEntries(rt.listThemes().map((t) => [t.id, t.label]));
  assert.equal(l.one, 'one');
  assert.equal(l.two.length, 80);
});

test('user theme applied: data-theme is the base id and vars are inline', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', base: 'beta', vars: { light: { '--bg': '#111' } } });
  rt.setTheme('mine');
  assert.equal(root.getAttribute('data-theme'), 'beta');
  assert.equal(rt.get().theme, 'mine');
  assert.equal(root.style.getPropertyValue('--bg'), '#111');
});

test('inline props are cleared when switching away from a user theme', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111', '--tx': '#eee' } } });
  rt.setTheme('mine');
  assert.equal(root.props.size, 2);
  rt.setTheme('beta');
  assert.equal(root.props.size, 0);
  assert.equal(root.getAttribute('data-theme'), 'beta');
});

test('inline props from one user theme do not leak into another', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'one', vars: { light: { '--bg': '#111' } } });
  rt.addUserTheme({ id: 'two', vars: { light: { '--tx': '#222' } } });
  rt.setTheme('one');
  rt.setTheme('two');
  assert.deepEqual([...root.props.keys()], ['--tx']);
});

test('dark user vars apply only in dark mode and override light', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#fff', '--tx': '#111' }, dark: { '--bg': '#000' } } });
  rt.setTheme('mine');
  rt.setMode('light');
  assert.equal(root.style.getPropertyValue('--bg'), '#fff');
  rt.setMode('dark');
  assert.equal(root.style.getPropertyValue('--bg'), '#000');
  assert.equal(root.style.getPropertyValue('--tx'), '#111');
  rt.setMode('light');
  assert.equal(root.style.getPropertyValue('--bg'), '#fff');
});

test('a dark-only var is absent in light mode', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', vars: { dark: { '--ac': '#abc' } } });
  rt.setTheme('mine');
  rt.setMode('light');
  assert.equal(root.style.getPropertyValue('--ac'), '');
  rt.setMode('dark');
  assert.equal(root.style.getPropertyValue('--ac'), '#abc');
});

test('user theme follows system mode changes', () => {
  const mm = fakeMatchMedia(false);
  const { rt, root } = make({ matchMedia: mm });
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#fff' }, dark: { '--bg': '#000' } } });
  rt.setTheme('mine');
  mm.set(true);
  assert.equal(root.style.getPropertyValue('--bg'), '#000');
});

test('user theme from editor css export', () => {
  const { rt, root } = make();
  const css = '/* x */\n:root, [data-theme="light"] {\n  --bg: #fff;\n  --nope: red;\n}\n[data-theme="dark"] {\n  --bg: #000\n}\n';
  const r = rt.addUserTheme({ id: 'exp', css });
  assert.equal(r.accepted, 2);
  assert.deepEqual(r.rejected, ['--nope']);
  rt.setTheme('exp'); rt.setMode('dark');
  assert.equal(root.style.getPropertyValue('--bg'), '#000');
});

test('removeUserTheme while active falls back to the default theme and clears inline props', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', base: 'beta', vars: { light: { '--bg': '#111' } } });
  rt.setTheme('mine');
  assert.equal(rt.removeUserTheme('mine'), true);
  assert.equal(rt.get().theme, 'alpha');
  assert.equal(root.getAttribute('data-theme'), 'alpha');
  assert.equal(root.props.size, 0);
  assert.ok(!rt.listThemes().some((t) => t.id === 'mine'));
});

test('removeUserTheme of a non-active theme leaves the active one', () => {
  const { rt } = make();
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' } } });
  rt.setTheme('beta');
  assert.equal(rt.removeUserTheme('mine'), true);
  assert.equal(rt.get().theme, 'beta');
});

test('removeUserTheme with unknown or built-in id returns false', () => {
  const { rt } = make();
  assert.equal(rt.removeUserTheme('ghost'), false);
  assert.equal(rt.removeUserTheme('alpha'), false);
  assert.ok(rt.listThemes().some((t) => t.id === 'alpha'));
});

test('removeUserTheme falls back to defaults.theme option', () => {
  const { rt } = make({ opts: { defaults: { theme: 'beta' } } });
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' } } });
  rt.setTheme('mine');
  rt.removeUserTheme('mine');
  assert.equal(rt.get().theme, 'beta');
});

test('user themes and the active user theme persist and are restored', () => {
  const storage = fakeStorage();
  const a = make({ storage });
  a.rt.addUserTheme({ id: 'mine', label: 'Mine', base: 'beta', vars: { light: { '--bg': '#111' }, dark: { '--bg': '#000' } } });
  a.rt.setTheme('mine');
  const b = make({ storage });
  assert.equal(b.rt.get().theme, 'mine');
  assert.equal(b.root.getAttribute('data-theme'), 'beta');
  assert.equal(b.root.style.getPropertyValue('--bg'), '#111');
});

test('removed user theme is gone after reload', () => {
  const storage = fakeStorage();
  const a = make({ storage });
  a.rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' } } });
  a.rt.removeUserTheme('mine');
  assert.ok(!make({ storage }).rt.listThemes().some((t) => t.id === 'mine'));
});

test('stored user theme with unsafe values is re-sanitised on load', () => {
  const stored = JSON.stringify({
    theme: 'mine', mode: 'light', density: 'comfortable',
    userThemes: [{ id: 'mine', label: 'M', base: 'alpha', vars: { light: { '--bg': 'url(x)', '--tx': '#222' } } }],
  });
  const { rt, root } = make({ storage: fakeStorage({ 'theme-runtime': stored }) });
  assert.equal(rt.get().theme, 'mine');
  assert.equal(root.style.getPropertyValue('--bg'), '');
  assert.equal(root.style.getPropertyValue('--tx'), '#222');
});

test('a bad stored user theme is skipped while good ones load', () => {
  const stored = JSON.stringify({
    userThemes: [{ id: 'BAD', vars: { light: { '--bg': '#111' } } }, { id: 'good', vars: { light: { '--bg': '#111' } } }, null],
  });
  const { rt } = make({ storage: fakeStorage({ 'theme-runtime': stored }) });
  assert.deepEqual(rt.listThemes().filter((t) => t.user).map((t) => t.id), ['good']);
});

test('stored active theme that points at a rejected user theme falls back', () => {
  const stored = JSON.stringify({ theme: 'bad', userThemes: [{ id: 'bad', vars: { light: { '--evil': '1' } } }] });
  const { rt } = make({ storage: fakeStorage({ 'theme-runtime': stored }) });
  assert.equal(rt.get().theme, 'alpha');
});

test('adding a user theme does not activate it', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' } } });
  assert.equal(rt.get().theme, 'alpha');
  assert.equal(root.props.size, 0);
});

test('re-adding the active user theme re-applies its new vars', () => {
  const { rt, root } = make();
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' } } });
  rt.setTheme('mine');
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#222' } } });
  assert.equal(root.style.getPropertyValue('--bg'), '#222');
});

// ---- onChange ----

test('onChange receives snapshots and unsubscribe stops notifications', () => {
  const { rt } = make();
  const seen = [];
  const off = rt.onChange((s) => seen.push(s));
  rt.setTheme('beta');
  assert.equal(seen.length, 1);
  assert.deepEqual(seen[0], { theme: 'beta', mode: 'system', resolvedMode: 'light', density: 'comfortable' });
  off();
  rt.setMode('dark');
  assert.equal(seen.length, 1);
});

test('a throwing listener does not stop others or the state change', () => {
  const { rt, root } = make();
  const orig = console.error;
  const errors = [];
  console.error = (...a) => errors.push(a);
  try {
    let second = 0;
    rt.onChange(() => { throw new Error('boom'); });
    rt.onChange(() => { second++; });
    rt.setTheme('beta');
    assert.equal(second, 1);
    assert.equal(root.getAttribute('data-theme'), 'beta');
    assert.equal(errors.length, 1);
  } finally {
    console.error = orig;
  }
});

test('unsubscribing inside a listener is safe', () => {
  const { rt } = make();
  let n = 0;
  const off = rt.onChange(() => { n++; off(); });
  rt.onChange(() => { n += 10; });
  rt.setTheme('beta');
  rt.setTheme('alpha');
  assert.equal(n, 21);
});

// ---- parseThemeCss ----

test('parseThemeCss reads :root as light and [data-theme="dark"] as dark', () => {
  const r = parseThemeCss(':root, [data-theme="light"] { --a: 1; --b: #fff; }\n[data-theme="dark"] { --a: 2; }');
  assert.deepEqual(r, { light: { '--a': '1', '--b': '#fff' }, dark: { '--a': '2' } });
});

test('parseThemeCss keeps a last declaration without a semicolon', () => {
  const r = parseThemeCss(':root { --a: 1; --last: red }');
  assert.deepEqual(r.light, { '--a': '1', '--last': 'red' });
});

test('parseThemeCss strips comments, including ones holding declarations', () => {
  const r = parseThemeCss('/* a { --x: 1; } */ :root { /* --c: 3; */ --a: 1; }');
  assert.deepEqual(r.light, { '--a': '1' });
});

test('parseThemeCss ignores other selectors and handles empty input', () => {
  assert.deepEqual(parseThemeCss('[data-density="compact"] { --a: 1; } .x { --b: 2 }'), { light: {}, dark: {} });
  assert.deepEqual(parseThemeCss(''), { light: {}, dark: {} });
  assert.deepEqual(parseThemeCss(undefined), { light: {}, dark: {} });
});

test('parseThemeCss counts :root-prefixed selectors as light', () => {
  assert.deepEqual(parseThemeCss(':root.light { --a: 1 }').light, { '--a': '1' });
});

test('parseThemeCss only treats exactly the dark selector as dark', () => {
  assert.deepEqual(parseThemeCss('[data-theme="dark"][x] { --a: 1 }').dark, {});
});

// ---- helpers ----

test('isSafeValue accepts ordinary CSS values and rejects non-strings', () => {
  for (const v of ['#fff', 'rgb(1, 2, 3)', '12px', '"Inter", sans-serif', 'var(--x)', '0 1px 2px rgba(0,0,0,.4)']) assert.equal(isSafeValue(v), true, v);
  for (const v of [5, null, undefined, {}, '']) assert.equal(isSafeValue(v), false, String(v));
});

test('isSafeValue is case-insensitive for unsafe functions', () => {
  for (const v of ['URL(x)', 'Image-Set(x)', '@IMPORT x', 'EXPRESSION(x)', 'JavaScript:x']) assert.equal(isSafeValue(v), false, v);
});

test('memoryStorage get/set round trip, null when missing', () => {
  const s = memoryStorage();
  assert.equal(s.get('k'), null);
  s.set('k', 'v');
  assert.equal(s.get('k'), 'v');
});

test('localStorageAdapter wraps a working localStorage', () => {
  const m = new Map();
  const win = { localStorage: { setItem: (k, v) => m.set(k, v), getItem: (k) => (m.has(k) ? m.get(k) : null), removeItem: (k) => m.delete(k) } };
  const s = localStorageAdapter(win);
  s.set('a', 'b');
  assert.equal(s.get('a'), 'b');
  assert.equal(m.size, 1, 'probe key removed');
});

test('localStorageAdapter falls back to memory when localStorage throws or is missing', () => {
  for (const win of [{ localStorage: { setItem() { throw new Error('denied'); } } }, {}]) {
    const s = localStorageAdapter(win);
    s.set('a', 'b');
    assert.equal(s.get('a'), 'b');
  }
});

// ---- dormant stored user themes and addUserTheme notifications ----

const KEY = 'theme-runtime';
const storedIds = (storage) => JSON.parse(storage.get(KEY)).userThemes.map((t) => t.id);
const dormantStore = (...themes) => fakeStorage({ [KEY]: JSON.stringify({ userThemes: themes }) });
const ORPHAN = { id: 'orphan', label: 'Orphan', base: 'gamma', vars: { light: { '--bg': '#111' } } };

test('dormant: stored theme with an unknown base is not listed or applied', () => {
  const { rt, root } = make({ storage: dormantStore(ORPHAN) });
  assert.ok(!rt.listThemes().some((t) => t.id === 'orphan'));
  assert.equal(rt.get().theme, 'alpha');
  assert.equal(root.props.size, 0);
});

test('dormant: unknown-base theme stays in storage after setMode', () => {
  const storage = dormantStore(ORPHAN);
  const { rt } = make({ storage });
  rt.setMode('dark');
  assert.deepEqual(storedIds(storage), ['orphan']);
  assert.deepEqual(JSON.parse(storage.get(KEY)).userThemes[0], ORPHAN, 'persisted unchanged');
});

test('dormant: stored theme whose id is now built-in is kept but not listed as a user theme', () => {
  const clash = { id: 'beta', label: 'Old', base: 'alpha', vars: { light: { '--bg': '#111' } } };
  const storage = dormantStore(clash);
  const { rt } = make({ storage });
  assert.deepEqual(rt.listThemes().filter((t) => t.user), []);
  rt.setTheme('beta');
  assert.deepEqual(JSON.parse(storage.get(KEY)).userThemes, [clash]);
});

test('dormant: stored theme with no allowed vars is kept unchanged', () => {
  const none = { id: 'novars', label: 'N', base: 'alpha', vars: { light: { '--evil': '1' } } };
  const storage = dormantStore(none);
  const { rt } = make({ storage });
  assert.ok(!rt.listThemes().some((t) => t.id === 'novars'));
  rt.setDensity('compact');
  assert.deepEqual(JSON.parse(storage.get(KEY)).userThemes, [none]);
});

test('dormant: good and dormant stored themes are both persisted', () => {
  const storage = dormantStore(ORPHAN, { id: 'good', vars: { light: { '--bg': '#111' } } });
  const { rt } = make({ storage });
  rt.setMode('light');
  assert.deepEqual(storedIds(storage).sort(), ['good', 'orphan']);
});

test('dormant: a stored theme becomes usable again when the manifest has its base', () => {
  const storage = dormantStore(ORPHAN);
  make({ storage }).rt.setMode('dark');
  const manifest = { ...MANIFEST, themes: [...MANIFEST.themes, { id: 'gamma', label: 'Gamma' }] };
  const rt = createThemeRuntime({ manifest, root: fakeRoot(), storage, matchMedia: fakeMatchMedia() });
  assert.ok(rt.listThemes().some((t) => t.id === 'orphan' && t.user));
});

test('dormant: adding a theme with the same id replaces the dormant copy', () => {
  const storage = dormantStore(ORPHAN);
  const { rt } = make({ storage });
  rt.addUserTheme({ id: 'orphan', label: 'Fresh', base: 'beta', vars: { light: { '--bg': '#222' } } });
  assert.deepEqual(storedIds(storage), ['orphan'], 'exactly one copy');
  assert.equal(JSON.parse(storage.get(KEY)).userThemes[0].label, 'Fresh');
  assert.deepEqual(rt.listThemes().filter((t) => t.user).map((t) => t.id), ['orphan']);
});

test('dormant: removeUserTheme removes a dormant entry, persists and returns true', () => {
  const storage = dormantStore(ORPHAN);
  const { rt } = make({ storage });
  assert.equal(rt.removeUserTheme('orphan'), true);
  assert.deepEqual(storedIds(storage), []);
  assert.equal(rt.removeUserTheme('orphan'), false, 'second removal is a no-op');
});

test('dormant: removing a dormant entry leaves other stored themes alone', () => {
  const storage = dormantStore(ORPHAN, { id: 'good', vars: { light: { '--bg': '#111' } } });
  const { rt } = make({ storage });
  rt.removeUserTheme('orphan');
  assert.deepEqual(storedIds(storage), ['good']);
});

test('dormant: removing an unknown id does not write storage', () => {
  const storage = dormantStore(ORPHAN);
  const { rt } = make({ storage });
  const before = storage.get(KEY);
  assert.equal(rt.removeUserTheme('nothing'), false);
  assert.equal(storage.get(KEY), before);
});

test('addUserTheme fires onChange even when the new theme is not active', () => {
  const { rt } = make();
  const seen = [];
  rt.onChange((s) => seen.push(s));
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' } } });
  assert.equal(seen.length, 1);
  assert.equal(seen[0].theme, 'alpha');
});

test('a rejected addUserTheme does not fire onChange', () => {
  const { rt } = make();
  const seen = [];
  rt.onChange((s) => seen.push(s));
  assert.throws(() => rt.addUserTheme({ id: 'mine', vars: { light: { '--evil': '1' } } }));
  assert.equal(seen.length, 0);
});

// ---- dormant stored user themes ----

const STORE_KEY = 'theme-runtime';
const stored = (storage) => JSON.parse(storage.get(STORE_KEY));
const dormantTheme = { id: 'old', label: 'Old', base: 'gone', vars: { light: { '--bg': '#123' } } };

function withDormant(extra = {}) {
  const storage = fakeStorage({ [STORE_KEY]: JSON.stringify({ theme: 'alpha', mode: 'light', density: 'comfortable', userThemes: [dormantTheme] }) });
  return make({ storage, ...extra });
}

test('a stored theme whose base is missing from the manifest is not listed or applied', () => {
  const { rt, root } = withDormant();
  assert.deepEqual(rt.listThemes().filter((t) => t.user), []);
  assert.throws(() => rt.setTheme('old'), /unknown theme/);
  assert.equal(root.getAttribute('data-theme'), 'alpha');
  assert.equal(root.props.size, 0);
});

test('a dormant theme is persisted back unchanged after any setting changes', () => {
  const { rt, storage } = withDormant();
  rt.setMode('dark');
  rt.setDensity('compact');
  rt.setTheme('beta');
  assert.deepEqual(stored(storage).userThemes, [dormantTheme]);
  assert.equal(stored(storage).mode, 'dark');
});

test('stored themes that the manifest cannot load stay dormant: id now built-in, no allowed vars', () => {
  const builtinClash = { id: 'beta', label: 'B', base: 'alpha', vars: { light: { '--bg': '#111' } } };
  const noVars = { id: 'novars', base: 'alpha', vars: { light: { '--evil': '#111' } } };
  const storage = fakeStorage({ [STORE_KEY]: JSON.stringify({ userThemes: [builtinClash, noVars] }) });
  const { rt } = make({ storage });
  assert.deepEqual(rt.listThemes().filter((t) => t.user), []);
  rt.setMode('light');
  assert.deepEqual(stored(storage).userThemes, [builtinClash, noVars]);
});

test('a dormant theme becomes live when a later manifest can load it', () => {
  const storage = fakeStorage({ [STORE_KEY]: JSON.stringify({ userThemes: [dormantTheme] }) });
  make({ storage }).rt.setMode('light');
  const manifest = { ...MANIFEST, themes: [...MANIFEST.themes, { id: 'gone', label: 'Gone' }] };
  const { rt } = make({ storage, opts: { manifest } });
  assert.deepEqual(rt.listThemes().filter((t) => t.user).map((t) => t.id), ['old']);
});

test('adding a theme with the same id replaces its dormant copy', () => {
  const { rt, storage } = withDormant();
  rt.addUserTheme({ id: 'old', label: 'New', vars: { light: { '--bg': '#abc' } } });
  const list = stored(storage).userThemes;
  assert.equal(list.length, 1);
  assert.equal(list[0].label, 'New');
  assert.equal(list[0].base, 'alpha');
  assert.deepEqual(rt.listThemes().filter((t) => t.user).map((t) => t.id), ['old']);
});

test('removeUserTheme on a dormant theme removes it, persists and returns true', () => {
  const { rt, storage } = withDormant();
  assert.equal(rt.removeUserTheme('old'), true);
  assert.deepEqual(stored(storage).userThemes, []);
  assert.equal(rt.removeUserTheme('old'), false);
});

test('removeUserTheme of an unknown id returns false and keeps dormant entries', () => {
  const { rt, storage } = withDormant();
  assert.equal(rt.removeUserTheme('nope'), false);
  rt.setMode('dark');
  assert.deepEqual(stored(storage).userThemes, [dormantTheme]);
});

test('non-object entries in stored userThemes are dropped, not kept dormant', () => {
  const storage = fakeStorage({ [STORE_KEY]: JSON.stringify({ userThemes: [null, 5, 'x', dormantTheme] }) });
  const { rt } = make({ storage });
  rt.setMode('light');
  assert.deepEqual(stored(storage).userThemes, [dormantTheme]);
});

test('addUserTheme fires onChange even when the added theme is not active', () => {
  const { rt } = make();
  const seen = [];
  rt.onChange((s) => seen.push(s.theme));
  rt.addUserTheme({ id: 'mine', vars: { light: { '--bg': '#111' } } });
  assert.deepEqual(seen, ['alpha']);
});

test('silent loading from storage does not fire onChange or write storage', () => {
  const storage = fakeStorage({ [STORE_KEY]: JSON.stringify({ userThemes: [{ id: 'mine', base: 'alpha', vars: { light: { '--bg': '#111' } } }] }) });
  const writes = [];
  const orig = storage.set;
  storage.set = (k, v) => { writes.push(k); orig(k, v); };
  make({ storage });
  assert.equal(writes.length, 0);
});
