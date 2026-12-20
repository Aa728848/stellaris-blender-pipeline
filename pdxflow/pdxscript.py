"""Small, lossless-enough reader for the Clausewitz script subset used by .gfx/.asset files."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Iterator, Union

@dataclass
class Node:
    key: str | None
    value: str | list['Node']
    operator: str | None = None
    line: int = 1

@dataclass
class ParseIssue:
    line: int
    message: str

@dataclass
class Script:
    nodes: list[Node]
    issues: list[ParseIssue] = field(default_factory=list)

    def blocks(self, key: str) -> list[Node]:
        return [n for n in self.nodes if n.key == key and isinstance(n.value, list)]

def children(node: Node, key: str | None = None) -> list[Node]:
    if not isinstance(node.value, list):
        return []
    return [n for n in node.value if key is None or n.key == key]

def scalar(node: Node, key: str, default: str | None = None) -> str | None:
    for n in children(node, key):
        if isinstance(n.value, str):
            return n.value
    return default

def numbers(node: Node, key: str) -> list[float]:
    for n in children(node, key):
        if isinstance(n.value, list):
            out = []
            for item in n.value:
                if item.key is None and isinstance(item.value, str):
                    try: out.append(float(item.value))
                    except ValueError: pass
            return out
    return []

def walk(nodes: list[Node]) -> Iterator[Node]:
    for n in nodes:
        yield n
        if isinstance(n.value, list):
            yield from walk(n.value)

def tokenize(text: str) -> list[tuple[str, str, int]]:
    tokens: list[tuple[str, str, int]] = []
    i, line, n = 0, 1, len(text)
    while i < n:
        c = text[i]
        if c == '\n': line += 1; i += 1; continue
        if c.isspace() or c == '\ufeff': i += 1; continue
        if c == '#':
            while i < n and text[i] != '\n': i += 1
            continue
        if c in '{}': tokens.append(('brace', c, line)); i += 1; continue
        if c == '"':
            start_line = line; i += 1; buf = []
            while i < n and text[i] != '"':
                if text[i] == '\\' and i + 1 < n: i += 1
                if text[i] == '\n': line += 1
                buf.append(text[i]); i += 1
            if i >= n: raise ValueError(f'unterminated string at line {start_line}')
            i += 1; tokens.append(('string', ''.join(buf), start_line)); continue
        op = next((op for op in ('?=', '!=', '<=', '>=', '==', '<>') if text.startswith(op, i)), None)
        if op: tokens.append(('op', op, line)); i += len(op); continue
        if c in '=<>': tokens.append(('op', c, line)); i += 1; continue
        start = i
        while i < n and not text[i].isspace() and text[i] not in '{}#=<>!\"': i += 1
        if i == start: i += 1; continue
        tokens.append(('word', text[start:i], line))
    return tokens

def parse_script(text: str) -> Script:
    tokens = tokenize(text); pos = 0; issues: list[ParseIssue] = []
    def block(depth: int = 0) -> list[Node]:
        nonlocal pos
        out: list[Node] = []
        while pos < len(tokens):
            kind, val, line = tokens[pos]
            if kind == 'brace' and val == '}': pos += 1; return out
            if kind == 'op':
                issues.append(ParseIssue(line, f'unexpected operator {val}')); pos += 1; continue
            pos += 1
            if pos < len(tokens) and tokens[pos][0] == 'op':
                op = tokens[pos][1]; pos += 1
                if pos >= len(tokens): issues.append(ParseIssue(line, f'missing value after {val} {op}')); break
                vk, vv, vl = tokens[pos]
                if vk == 'brace' and vv == '{': pos += 1; value: str | list[Node] = block(depth + 1)
                elif vk == 'brace' and vv == '}': issues.append(ParseIssue(vl, f'missing value for {val}')); pos += 1; value = ''
                else: pos += 1; value = vv
                out.append(Node(val, value, op, line))
            else: out.append(Node(None, val, None, line))
        if depth: issues.append(ParseIssue(tokens[-1][2] if tokens else 1, 'unterminated block'))
        return out
    nodes = block()
    return Script(nodes, issues)

def load_script(path: str) -> Script:
    with open(path, 'r', encoding='utf-8-sig', errors='replace') as fh:
        return parse_script(fh.read())