"""Robots allow/disallow matching, including API wildcard and end-anchor rules."""

import re
from urllib.parse import urlsplit


def allowed(text: str, url: str, agent: str = "ideagenerator") -> bool:
    groups: list[tuple[list[str], list[tuple[str, str]]]] = []
    agents: list[str] = []
    rules: list[tuple[str, str]] = []
    had_rule = False
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.casefold()
        if key == "user-agent":
            if had_rule:
                groups.append((agents, rules))
                agents, rules, had_rule = [], [], False
            agents.append(value.casefold())
        elif key in {"allow", "disallow"} and agents:
            had_rule = True
            if value:
                rules.append((key, value))
    groups.append((agents, rules))
    best = -1
    selected: list[tuple[str, str]] = []
    for names, entries in groups:
        match = max(
            (0 if name == "*" else len(name) for name in names if name == "*" or name in agent),
            default=-1,
        )
        if match > best:
            best, selected = match, entries.copy()
        elif match == best and match >= 0:
            selected.extend(entries)
    parts = urlsplit(url)
    path = parts.path + ("?" + parts.query if parts.query else "")
    matches = []
    for kind, pattern in selected:
        anchor = pattern.endswith("$")
        literal = pattern[:-1] if anchor else pattern
        regex = "^" + ".*".join(re.escape(part) for part in literal.split("*"))
        if re.search(regex + ("$" if anchor else ""), path):
            matches.append((len(literal.replace("*", "")), kind == "allow"))
    return max(matches, default=(0, True))[1]
