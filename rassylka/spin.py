"""Substitutions «{Продаю|Предлагаю}»: every publication picks one option of each group.

Groups may be nested: «{Срочно|{Очень|Крайне} выгодно}». Braces without «|» and unmatched braces stay as
plain text, so ordinary text never changes by accident.
"""
from __future__ import annotations

import random

from .textfmt import visible_len

# parsed form: a sequence is a list of items; an item is a str (literal) or a list of sequences (a group)


def _parse(s: str, i: int = 0, depth: int = 0):
    """Returns (sequence, next index, stopped_at) where stopped_at is '|' or '}' inside a group, else ''."""
    seq: list = []
    buf: list[str] = []
    while i < len(s):
        c = s[i]
        if c == "{":
            group, j = _parse_group(s, i + 1, depth + 1)
            if group is None:  # not a substitution — keep the brace as text
                buf.append(c)
                i += 1
                continue
            if buf:
                seq.append("".join(buf))
                buf = []
            seq.append(group)
            i = j
            continue
        if depth and c in "|}":
            if buf:
                seq.append("".join(buf))
            return seq, i, c
        buf.append(c)
        i += 1
    if buf:
        seq.append("".join(buf))
    return seq, i, ""


def _parse_group(s: str, i: int, depth: int):
    """i points just after «{». Returns (options, index after «}») or (None, i) if it is not a substitution."""
    options = []
    while True:
        seq, j, stop = _parse(s, i, depth)
        if stop == "":
            return None, i  # no closing brace
        options.append(seq)
        if stop == "}":
            break
        i = j + 1
    if len(options) < 2:
        return None, i
    return options, j + 1


def parse(text: str) -> list:
    return _parse(text or "")[0]


def has_spin(text: str) -> bool:
    return any(isinstance(x, list) for x in parse(text))


def _render(seq, pick) -> str:
    out = []
    for item in seq:
        if isinstance(item, str):
            out.append(item)
        else:
            out.append(_render(pick(item), pick))
    return "".join(out)


def spin(text: str, rng: random.Random | None = None) -> str:
    """One random realisation of the text."""
    r = rng or random.Random()
    return _render(parse(text), lambda opts: r.choice(opts))


def longest(text: str) -> str:
    """The realisation with the longest option in every group — used to check Telegram's length limit."""
    def pick(opts):
        return max(opts, key=lambda o: visible_len(_render(o, pick)))
    return _render(parse(text), pick)


def count(text: str) -> int:
    """How many different texts the substitutions can produce."""
    def seq_count(seq):
        n = 1
        for item in seq:
            if isinstance(item, list):
                n *= sum(seq_count(o) for o in item)
        return n
    return seq_count(parse(text))


def _split_top(body: str) -> list[str]:
    """«а|{б|в}|г» → ["а", "{б|в}", "г"]: splits on «|» outside nested braces."""
    out, buf, depth = [], [], 0
    for c in body:
        if c == "{":
            depth += 1
        elif c == "}":
            depth = max(0, depth - 1)
        if c == "|" and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(c)
    out.append("".join(buf))
    return out


def group_at(text: str, pos: int) -> dict | None:
    """The innermost substitution around the cursor: {"start", "end" (exclusive), "options"} — for editing it."""
    text = text or ""
    best, stack = None, []
    for i, c in enumerate(text):
        if c == "{":
            stack.append(i)
        elif c == "}" and stack:
            start = stack.pop()
            if not (start < pos <= i):
                continue
            group, end = _parse_group(text, start + 1, 1)
            if group is None or end != i + 1:
                continue
            if best is None or i + 1 - start < best["end"] - best["start"]:
                best = {"start": start, "end": i + 1, "options": _split_top(text[start + 1:i])}
    return best


def make(options: list[str]) -> str:
    return "{" + "|".join(options) + "}"
