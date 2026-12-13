# Glossary

| Term | Meaning |
|---|---|
| Token | A named design value in W3C DTCG format (`$value`, `$type`) |
| Primitive / semantic / component tier | Raw values → roles that alias them → per-component values that alias roles |
| Layer | A `*.tokens.json` file merged on top of the previous ones (baseline, structure, direction, refinements, colour sets) |
| Direction | A layer that restyles the app (e.g. crisp, warm-graphite, deep-teal) |
| Theme | An ordered list of layers, named in `theme.config.json` → `themes` |
| Mode | light/dark (`$extensions.theme-builder.modes`) and density (compact/comfortable/spacious) |
| Structure layer | Tokens for shape, type, depth and indicators, so directions can change more than colour |
| Proposed | A token the tool invented rather than found in the app |
| Consumer | An app that uses theme-builder through its `theme-builder/theme.config.json` |
| Exporter | Writes a theme in one stack's format (CSS, egui, XAML, QSS…) |
