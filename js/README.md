# @spylaz/themeforge-runtime

1. List the shipped themes in `theme.config.json` → `runtime.themes` (ids: lower-case, digits, dashes) and give them `theme_labels`.
2. `themeforge export runtime` writes `themes.css` and `themes.json` into `runtime.out_dir`.
3. Load `themes.css` after the app stylesheet. Selectors are `:root[data-theme=id]`, `…[data-mode="dark"]` and `…[data-density=…]`, so they beat a plain `:root`.
4. In the app:

```js
import { createThemeRuntime } from '@spylaz/themeforge-runtime';
import { defineThemePicker } from '@spylaz/themeforge-runtime/picker';
const rt = createThemeRuntime({ manifest });       // manifest = themes.json
defineThemePicker(rt);                             // <theme-picker density></theme-picker>
rt.onChange(({ theme, resolvedMode }) => { /* repaint canvases, terminals, native title bar */ });
```

- Modes: `light`, `dark`, `system` (follows `prefers-color-scheme` live). Densities: `compact`, `comfortable`, `spacious`.
- Persistence: `localStorage` by default. Pass `storage: { get(key), set(key, value) }` to save elsewhere (e.g. an Electron settings file via IPC).
- User themes: `rt.addUserTheme({ id, label, base, css })` takes an editor export (`*.tokens.css`). Only variables listed in `themes.json → vars` are applied, as inline custom properties; values with `url(`, `@import`, `;`, braces or angle brackets are rejected.
- If the app had its own light/dark toggle (e.g. a `.light` class), replace it with `rt.setMode` so there is one source of truth.
- Non-web apps: read `themes.json` swatches for menus, and use `themeforge export json` per theme for the values.
