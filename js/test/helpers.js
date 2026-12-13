// Fakes for the runtime: root element, storage and matchMedia.
export function fakeRoot() {
  const attrs = new Map();
  const props = new Map();
  return {
    attrs,
    props,
    setAttribute: (k, v) => attrs.set(k, String(v)),
    getAttribute: (k) => (attrs.has(k) ? attrs.get(k) : null),
    removeAttribute: (k) => attrs.delete(k),
    style: {
      setProperty: (k, v) => props.set(k, v),
      removeProperty: (k) => props.delete(k),
      getPropertyValue: (k) => (props.has(k) ? props.get(k) : ''),
    },
  };
}

export function fakeMatchMedia(initial = false) {
  const state = { matches: initial, listeners: new Set(), queries: [] };
  const mql = {
    get matches() { return state.matches; },
    addEventListener: (type, fn) => { if (type === 'change') state.listeners.add(fn); },
    removeEventListener: (type, fn) => { if (type === 'change') state.listeners.delete(fn); },
  };
  const fn = (q) => { state.queries.push(q); return mql; };
  fn.state = state;
  fn.set = (v) => { state.matches = v; for (const l of [...state.listeners]) l({ matches: v }); };
  return fn;
}

export function fakeStorage(initial = {}) {
  const data = new Map(Object.entries(initial));
  return {
    data,
    get: (k) => (data.has(k) ? data.get(k) : null),
    set: (k, v) => { data.set(k, v); },
  };
}

export const MANIFEST = {
  version: 1,
  default: 'alpha',
  themes: [
    { id: 'alpha', label: 'Alpha', swatches: {} },
    { id: 'beta', label: 'Beta' },
  ],
  vars: ['--bg', '--tx', '--ac'],
};
