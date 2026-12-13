"""Config-driven stylesheet rewrites: point an app's literals at tokens.

A pipeline is a list of steps, applied in order. Each step is an object with one key:

  {"sized":   [[selector, property, value], ...]}
      In the rule whose selector is exactly `selector`, replace the first `property: <n>px`.
  {"replace": [[old, new], ...]}                     plain text replacement (every occurrence)
  {"regex":   [[pattern, replacement], ...]}         re.sub, backrefs like \\1 allowed
  {"map":     {"pattern": p, "key": 1, "values": {...}, "template": "var(--{value})"}}
      For each match of p whose group `key` is in values, replace the match with the
      template (match groups usable as \\1; {value} = values[key]); others stay.
  {"map_within": {"pattern": p, "group": 2, "inner": q, "values": {...}, "template": "..."}}
      Like map, but applied to each match of q inside group `group` of each match of p.
"""
import re


def _sized(css, rules):
    def sized(m):
        sel, body = m.group(1).strip(), m.group(2)
        for rule_sel, prop, var in rules:
            if rule_sel == sel:
                body = re.sub(rf"(?<![-\w]){re.escape(prop)}:\s*\d+px", lambda _m: f"{prop}: {var}", body, count=1)
        return f"{m.group(1)}{{{body}}}"
    return re.sub(r"^([^{}\n]+)\{([^}]*)\}", sized, css, flags=re.M)


def _map(spec):
    values, template, key = spec["values"], spec.get("template", "var(--{value})"), spec.get("key", 1)

    def sub(m):
        k = m.group(key)
        if k not in values:
            return m.group(0)
        return m.expand(template.replace("{value}", values[k].replace("\\", "\\\\")))
    return sub


def run(css, steps):
    for step in steps or []:
        if len(step) != 1:
            raise ValueError(f"rewrite step must have exactly one key: {step}")
        kind, arg = next(iter(step.items()))
        if kind == "sized":
            css = _sized(css, arg)
        elif kind == "replace":
            for old, new in arg:
                css = css.replace(old, new)
        elif kind == "regex":
            for pat, repl in arg:
                css = re.sub(pat, repl, css)
        elif kind == "map":
            css = re.sub(arg["pattern"], _map(arg), css)
        elif kind == "map_within":
            inner = _map({**arg, "key": arg.get("key", 1)})
            grp = arg.get("group", 2)

            def outer(m, grp=grp, inner=inner, q=arg["inner"]):
                start, end = m.span(grp)
                s0 = m.start(0)
                whole = m.group(0)
                return whole[:start - s0] + re.sub(q, inner, m.group(grp)) + whole[end - s0:]
            css = re.sub(arg["pattern"], outer, css)
        else:
            raise ValueError(f"unknown rewrite step {kind!r}")
    return css
