// @spylaz/themeforge-runtime: switch ThemeForge themes at runtime. No dependencies.
//
// Load the generated themes.css (themeforge export runtime), then:
//   import { createThemeRuntime } from '@spylaz/themeforge-runtime';
//   const rt = createThemeRuntime({ manifest });          // manifest = themes.json contents
//   rt.setTheme('deep-teal'); rt.setMode('system'); rt.setDensity('compact');
//
// The runtime only sets data-theme / data-mode / data-density on the root element.
// User themes (imported editor exports) are applied as inline custom properties on the
// root element, limited to the variables the manifest lists, so they can't inject CSS.

const MODES = ['light', 'dark', 'system'];
const DENSITIES = ['compact', 'comfortable', 'spacious'];
const ID_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
const VAR_RE = /^--[A-Za-z0-9-]{1,80}$/;
// A custom property value from a user theme: no declaration/rule breaks, no resource loads.
const SAFE_VALUE_RE = /^[^;{}<>\\]{0,200}$/;
const UNSAFE_VALUE_RE = /url\s*\(|image-set\s*\(|@import|expression\s*\(|javascript:/i;

export function memoryStorage() {
  const m = new Map();
  return { get: (k) => (m.has(k) ? m.get(k) : null), set: (k, v) => { m.set(k, v); } };
}

export function localStorageAdapter(win = globalThis) {
  try {
    const ls = win.localStorage;
    const probe = '__theme_runtime_probe__';
    ls.setItem(probe, '1');
    ls.removeItem(probe);
    return { get: (k) => ls.getItem(k), set: (k, v) => ls.setItem(k, v) };
  } catch {
    return memoryStorage();
  }
}

export function isSafeValue(v) {
  return typeof v === 'string' && SAFE_VALUE_RE.test(v) && !UNSAFE_VALUE_RE.test(v) && v.trim() !== '';
}

// Parse an editor export (*.tokens.css) or any CSS with a :root block and an optional
// [data-theme="dark"] block into { light: {--var: value}, dark: {...} }.
export function parseThemeCss(text) {
  const out = { light: {}, dark: {} };
  const clean = String(text).replace(/\/\*[\s\S]*?\*\//g, '');
  for (const m of clean.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
    const sel = m[1].trim();
    const target = sel.startsWith(':root') ? out.light : sel === '[data-theme="dark"]' ? out.dark : null;
    if (!target) continue;
    for (const d of m[2].matchAll(/(--[\w-]+)\s*:\s*([^;]*)(?:;|$)/g)) target[d[1]] = d[2].trim();
  }
  return out;
}

export function createThemeRuntime(options = {}) {
  const {
    manifest = { themes: [], vars: [] },
    root = globalThis.document?.documentElement,
    storage = localStorageAdapter(),
    storageKey = 'theme-runtime',
    matchMedia = globalThis.matchMedia?.bind(globalThis),
  } = options;
  if (!root) throw new Error('theme-runtime: no root element');

  const builtIn = new Map((manifest.themes || []).filter((t) => ID_RE.test(t.id)).map((t) => [t.id, t]));
  const allowedVars = new Set((manifest.vars || []).filter((v) => VAR_RE.test(v)));
  const userThemes = new Map();
  let dormant = []; // stored user themes this manifest can't load: kept, so an update can't delete them
  const listeners = new Set();
  const fallbackTheme = builtIn.has(manifest.default) ? manifest.default : builtIn.keys().next().value;
  const defaults = {
    theme: options.defaults?.theme ?? fallbackTheme,
    mode: options.defaults?.mode ?? 'system',
    density: options.defaults?.density ?? 'comfortable',
  };

  let state = { ...defaults };
  let appliedInline = [];
  const mql = matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;

  function readStored() {
    try {
      const raw = storage.get(storageKey);
      if (!raw) return;
      const s = JSON.parse(raw);
      for (const t of Array.isArray(s.userThemes) ? s.userThemes : []) {
        try { addUserTheme(t, { silent: true }); } catch { if (t && typeof t === 'object') dormant.push(t); }
      }
      if (hasTheme(s.theme)) state.theme = s.theme;
      if (MODES.includes(s.mode)) state.mode = s.mode;
      if (DENSITIES.includes(s.density)) state.density = s.density;
    } catch { /* corrupt storage: keep defaults */ }
  }

  function persist() {
    try {
      storage.set(storageKey, JSON.stringify({
        theme: state.theme, mode: state.mode, density: state.density, userThemes: [...userThemes.values(), ...dormant.filter((d) => !userThemes.has(d.id))],
      }));
    } catch { /* storage full or blocked: state still applies for this session */ }
  }

  const hasTheme = (id) => builtIn.has(id) || userThemes.has(id);
  const resolvedMode = () => (state.mode === 'system' ? (mql?.matches ? 'dark' : 'light') : state.mode);

  function apply() {
    const user = userThemes.get(state.theme);
    const baseId = user ? user.base : state.theme;
    const mode = resolvedMode();
    if (baseId) root.setAttribute('data-theme', baseId); else root.removeAttribute('data-theme');
    root.setAttribute('data-mode', mode);
    root.setAttribute('data-density', state.density);
    for (const v of appliedInline) root.style.removeProperty(v);
    appliedInline = [];
    if (user) {
      const vars = { ...user.vars.light, ...(mode === 'dark' ? user.vars.dark : {}) };
      for (const [k, v] of Object.entries(vars)) {
        root.style.setProperty(k, v);
        appliedInline.push(k);
      }
    }
    const snapshot = get();
    for (const fn of listeners) {
      try { fn(snapshot); } catch (e) { console.error('theme-runtime listener failed', e); }
    }
  }

  function get() {
    return { theme: state.theme, mode: state.mode, resolvedMode: resolvedMode(), density: state.density };
  }

  function listThemes() {
    return [
      ...[...builtIn.values()].map((t) => ({ id: t.id, label: t.label || t.id, description: t.description || '', swatches: t.swatches || {}, user: false })),
      ...[...userThemes.values()].map((t) => ({ id: t.id, label: t.label, description: '', swatches: {}, user: true, base: t.base })),
    ];
  }

  function setTheme(id) {
    if (!hasTheme(id)) throw new Error(`theme-runtime: unknown theme ${JSON.stringify(id)}`);
    state.theme = id; persist(); apply();
  }

  function setMode(mode) {
    if (!MODES.includes(mode)) throw new Error(`theme-runtime: mode must be one of ${MODES.join(', ')}`);
    state.mode = mode; persist(); apply();
  }

  function setDensity(density) {
    if (!DENSITIES.includes(density)) throw new Error(`theme-runtime: density must be one of ${DENSITIES.join(', ')}`);
    state.density = density; persist(); apply();
  }

  function sanitizeVars(obj, rejected) {
    const out = {};
    for (const [k, v] of Object.entries(obj || {})) {
      const val = typeof v === 'string' ? v.trim() : v;
      if (VAR_RE.test(k) && allowedVars.has(k) && isSafeValue(val)) out[k] = val;
      else rejected.push(k);
    }
    return out;
  }

  // def: { id, label?, base?, vars: { light: {...}, dark: {...} } } or { id, label?, base?, css: '<editor export>' }
  function addUserTheme(def, { silent = false } = {}) {
    if (!def || typeof def !== 'object') throw new Error('theme-runtime: user theme must be an object');
    const id = String(def.id || '');
    if (!ID_RE.test(id)) throw new Error('theme-runtime: user theme id must be lower-case letters, digits and dashes');
    if (builtIn.has(id)) throw new Error(`theme-runtime: ${id} is a built-in theme`);
    const base = def.base ?? fallbackTheme;
    if (!builtIn.has(base)) throw new Error(`theme-runtime: unknown base theme ${JSON.stringify(base)}`);
    const src = def.css != null ? parseThemeCss(def.css) : def.vars || {};
    const rejected = [];
    const vars = { light: sanitizeVars(src.light, rejected), dark: sanitizeVars(src.dark, rejected) };
    if (!Object.keys(vars.light).length && !Object.keys(vars.dark).length) {
      throw new Error('theme-runtime: user theme sets none of this app\'s variables');
    }
    const label = String(def.label || id).slice(0, 80);
    userThemes.set(id, { id, label, base, vars });
    dormant = dormant.filter((d) => d.id !== id);
    if (!silent) { persist(); apply(); }
    return { id, accepted: Object.keys(vars.light).length + Object.keys(vars.dark).length, rejected };
  }

  function removeUserTheme(id) {
    const hadDormant = dormant.some((d) => d.id === id);
    dormant = dormant.filter((d) => d.id !== id);
    if (!userThemes.delete(id)) { if (hadDormant) persist(); return hadDormant; }
    if (state.theme === id) state.theme = defaults.theme;
    persist(); apply();
    return true;
  }

  function onChange(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  }

  const onSystemChange = () => { if (state.mode === 'system') apply(); };
  if (mql) {
    if (mql.addEventListener) mql.addEventListener('change', onSystemChange);
    else if (mql.addListener) mql.addListener(onSystemChange);
  }

  function destroy() {
    if (mql) {
      if (mql.removeEventListener) mql.removeEventListener('change', onSystemChange);
      else if (mql.removeListener) mql.removeListener(onSystemChange);
    }
    listeners.clear();
  }

  readStored();
  if (!hasTheme(state.theme)) state.theme = fallbackTheme;
  apply();

  return { get, listThemes, setTheme, setMode, setDensity, addUserTheme, removeUserTheme, onChange, destroy };
}
