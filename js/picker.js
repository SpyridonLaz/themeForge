// <theme-picker>: drop-in theme, mode and density selectors for a theme runtime.
//
//   import { defineThemePicker } from '@spylaz/themeforge-runtime/picker';
//   defineThemePicker(runtime);            // then <theme-picker density></theme-picker>
// Attribute "density" adds the density selector. Labels can be changed with the
// attributes label-theme, label-mode, label-density.

export function defineThemePicker(runtime, tag = 'theme-picker', win = globalThis) {
  if (!win.customElements || win.customElements.get(tag)) return;
  const HTMLElementBase = win.HTMLElement;

  class ThemePicker extends HTMLElementBase {
    connectedCallback() {
      this.render();
      this.off = runtime.onChange(() => this.sync());
    }

    disconnectedCallback() { if (this.off) this.off(); }

    field(label, name, options) {
      const doc = this.ownerDocument;
      const wrap = doc.createElement('label');
      wrap.className = `theme-picker-${name}`;
      const span = doc.createElement('span');
      span.textContent = label;
      const sel = doc.createElement('select');
      sel.name = name;
      for (const [value, text] of options) {
        const o = doc.createElement('option');
        o.value = value;
        o.textContent = text;
        sel.append(o);
      }
      wrap.append(span, sel);
      return [wrap, sel];
    }

    render() {
      this.textContent = '';
      const [tw, ts] = this.field(this.getAttribute('label-theme') || 'Theme', 'theme',
        runtime.listThemes().map((t) => [t.id, t.label]));
      const [mw, ms] = this.field(this.getAttribute('label-mode') || 'Mode', 'mode',
        [['system', 'System'], ['light', 'Light'], ['dark', 'Dark']]);
      ts.addEventListener('change', () => runtime.setTheme(ts.value));
      ms.addEventListener('change', () => runtime.setMode(ms.value));
      this.append(tw, mw);
      this.sel = { theme: ts, mode: ms };
      if (this.hasAttribute('density')) {
        const [dw, ds] = this.field(this.getAttribute('label-density') || 'Density', 'density',
          [['compact', 'Compact'], ['comfortable', 'Comfortable'], ['spacious', 'Spacious']]);
        ds.addEventListener('change', () => runtime.setDensity(ds.value));
        this.append(dw);
        this.sel.density = ds;
      }
      this.sync();
    }

    sync() {
      if (!this.sel) return;
      const s = runtime.get();
      if (this.sel.theme.options.length !== runtime.listThemes().length) return this.render();
      this.sel.theme.value = s.theme;
      this.sel.mode.value = s.mode;
      if (this.sel.density) this.sel.density.value = s.density;
    }
  }

  win.customElements.define(tag, ThemePicker);
}
