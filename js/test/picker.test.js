import test from 'node:test';
import assert from 'node:assert/strict';
import { defineThemePicker } from '../picker.js';
import { createThemeRuntime } from '../runtime.js';
import { fakeRoot, fakeMatchMedia, fakeStorage, MANIFEST } from './helpers.js';

// A minimal DOM: just enough of Element/select/option for the picker.
class FakeEl {
  constructor(tag, doc) {
    this.tagName = tag; this.ownerDocument = doc; this.children = []; this.attrs = new Map();
    this.listeners = {}; this._text = ''; this.value = ''; this.className = ''; this.name = '';
  }
  get options() { return this.children.filter((c) => c.tagName === 'option'); }
  set textContent(v) { this._text = v; if (v === '') this.children = []; }
  get textContent() { return this._text; }
  append(...kids) { this.children.push(...kids); }
  getAttribute(k) { return this.attrs.has(k) ? this.attrs.get(k) : null; }
  hasAttribute(k) { return this.attrs.has(k); }
  addEventListener(t, fn) { this.listeners[t] = fn; }
  find(name) {
    for (const c of this.children) {
      if (c.tagName === 'select' && c.name === name) return c;
      const f = c.find?.(name);
      if (f) return f;
    }
    return null;
  }
}

function setup() {
  const doc = { createElement: (t) => new FakeEl(t, doc) };
  const registry = new Map();
  class Base extends FakeEl { constructor() { super('theme-picker', doc); } }
  const win = {
    HTMLElement: Base,
    customElements: { get: (t) => registry.get(t), define: (t, c) => registry.set(t, c) },
  };
  const rt = createThemeRuntime({ manifest: MANIFEST, root: fakeRoot(), storage: fakeStorage(), matchMedia: fakeMatchMedia() });
  return { win, rt, registry };
}

test('defineThemePicker registers the tag once', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'theme-picker', win);
  const first = registry.get('theme-picker');
  assert.ok(first);
  defineThemePicker(rt, 'theme-picker', win);
  assert.equal(registry.get('theme-picker'), first);
});

test('defineThemePicker is a no-op without customElements', () => {
  const { rt } = setup();
  assert.doesNotThrow(() => defineThemePicker(rt, 'theme-picker', {}));
});

test('custom tag name is honoured', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'my-picker', win);
  assert.ok(registry.get('my-picker'));
});

test('picker renders theme and mode selects and follows the runtime', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'theme-picker', win);
  const el = new (registry.get('theme-picker'))();
  el.connectedCallback();
  const theme = el.find('theme');
  const mode = el.find('mode');
  assert.deepEqual(theme.options.map((o) => o.value), ['alpha', 'beta']);
  assert.deepEqual(mode.options.map((o) => o.value), ['system', 'light', 'dark']);
  assert.equal(el.find('density'), null);
  assert.equal(theme.value, 'alpha');
  rt.setTheme('beta');
  assert.equal(theme.value, 'beta');
});

test('changing a select calls the runtime', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'theme-picker', win);
  const el = new (registry.get('theme-picker'))();
  el.connectedCallback();
  const theme = el.find('theme');
  theme.value = 'beta';
  theme.listeners.change();
  assert.equal(rt.get().theme, 'beta');
  const mode = el.find('mode');
  mode.value = 'dark';
  mode.listeners.change();
  assert.equal(rt.get().mode, 'dark');
});

test('density attribute adds the density select', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'theme-picker', win);
  const el = new (registry.get('theme-picker'))();
  el.attrs.set('density', '');
  el.connectedCallback();
  const d = el.find('density');
  assert.ok(d);
  d.value = 'compact';
  d.listeners.change();
  assert.equal(rt.get().density, 'compact');
});

test('label attributes change the visible labels', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'theme-picker', win);
  const el = new (registry.get('theme-picker'))();
  el.attrs.set('label-theme', 'Look');
  el.connectedCallback();
  assert.equal(el.children[0].children[0].textContent, 'Look');
  assert.equal(el.children[1].children[0].textContent, 'Mode');
});

test('picker re-renders when a user theme is added', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'theme-picker', win);
  const el = new (registry.get('theme-picker'))();
  el.connectedCallback();
  rt.addUserTheme({ id: 'mine', label: 'Mine', vars: { light: { '--bg': '#111' } } });
  const theme = el.find('theme');
  assert.deepEqual(theme.options.map((o) => o.value), ['alpha', 'beta', 'mine']);
  assert.equal(theme.value, 'alpha', 'adding does not activate');
});

test('disconnecting unsubscribes from the runtime', () => {
  const { win, rt, registry } = setup();
  defineThemePicker(rt, 'theme-picker', win);
  const el = new (registry.get('theme-picker'))();
  el.connectedCallback();
  el.disconnectedCallback();
  const theme = el.find('theme');
  rt.setTheme('beta');
  assert.equal(theme.value, 'alpha', 'stale picker is not updated');
});
