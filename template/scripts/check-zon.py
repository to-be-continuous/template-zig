#!/usr/bin/env python3
"""Parse build.zig.zon into structured JSON for OPA/Conftest policy evaluation."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

TOKEN_RE = re.compile(
    r"""
    (?P<WS>\s+)
    | (?P<COMMENT>//[^\n]*)
    | (?P<LBRACE>\.\{)
    | (?P<RBRACE>\})
    | (?P<EQ>=)
    | (?P<COMMA>,)
    | (?P<STRING>"(?:\\.|[^"\\])*")
    | (?P<ENUM>\.@"[^"]+"|\.[A-Za-z_][A-Za-z0-9_]*)
    | (?P<HEX>0x[0-9a-fA-F_]+)
    | (?P<NUM>[0-9][0-9_]*)
    | (?P<IDENT>[A-Za-z_][A-Za-z0-9_]*)
    """,
    re.VERBOSE,
)


class ZonParseError(ValueError):
    """Raised when build.zig.zon cannot be tokenized or parsed."""


class ZonParser:
    """Minimal recursive-descent parser for Zig Object Notation (ZON)."""

    def __init__(self, source: str) -> None:
        self.tokens: list[tuple[str, str]] = []
        pos = 0
        while pos < len(source):
            match = TOKEN_RE.match(source, pos)
            if match is None:
                snippet = source[pos : pos + 24].replace("\n", "\\n")
                raise ZonParseError(f"Unexpected token at offset {pos}: {snippet!r}")
            kind = match.lastgroup
            if kind is None:
                raise ZonParseError(f"Empty token match at offset {pos}")
            if kind not in ("WS", "COMMENT"):
                self.tokens.append((kind, match.group(0)))
            pos = match.end()
        self.index = 0

    def peek(self, offset: int = 0) -> tuple[str, str] | None:
        idx = self.index + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return None

    def consume(self, expected: str | None = None) -> tuple[str, str]:
        tok = self.peek()
        if tok is None:
            raise ZonParseError(f"Unexpected EOF (expected {expected})")
        if expected is not None and tok[0] != expected:
            raise ZonParseError(f"Expected {expected}, got {tok[0]} ({tok[1]!r})")
        self.index += 1
        return tok

    def parse_value(self) -> Any:
        tok = self.peek()
        if tok is None:
            raise ZonParseError("Unexpected EOF while parsing value")
        kind, text = tok
        if kind == "LBRACE":
            return self.parse_container()
        if kind == "STRING":
            self.consume("STRING")
            return json.loads(text)
        if kind == "ENUM":
            self.consume("ENUM")
            raw = text[1:]
            if raw.startswith('@"') and raw.endswith('"'):
                return raw[2:-1]
            return raw
        if kind == "HEX":
            self.consume("HEX")
            return text.replace("_", "")
        if kind == "NUM":
            self.consume("NUM")
            return int(text.replace("_", ""), 10)
        if kind == "IDENT":
            self.consume("IDENT")
            if text == "true":
                return True
            if text == "false":
                return False
            if text == "null":
                return None
            return text
        raise ZonParseError(f"Unsupported ZON token {kind}: {text!r}")

    def parse_container(self) -> dict[str, Any] | list[Any]:
        self.consume("LBRACE")
        tok = self.peek()
        if tok is not None and tok[0] == "RBRACE":
            self.consume("RBRACE")
            return {}

        next_tok = self.peek(1)
        is_mapping = tok is not None and tok[0] == "ENUM" and next_tok is not None and next_tok[0] == "EQ"

        if is_mapping:
            mapping: dict[str, Any] = {}
            while True:
                cur = self.peek()
                if cur is None:
                    raise ZonParseError("Unterminated ZON struct")
                if cur[0] == "RBRACE":
                    self.consume("RBRACE")
                    return mapping
                _, key_raw = self.consume("ENUM")
                key = key_raw[1:]
                if key.startswith('@"') and key.endswith('"'):
                    key = key[2:-1]
                self.consume("EQ")
                mapping[key] = self.parse_value()
                sep = self.peek()
                if sep is not None and sep[0] == "COMMA":
                    self.consume("COMMA")
                elif sep is not None and sep[0] == "RBRACE":
                    continue
                else:
                    raise ZonParseError(f"Expected ',' or '}}' in ZON struct, got {sep}")

        items: list[Any] = []
        while True:
            cur = self.peek()
            if cur is None:
                raise ZonParseError("Unterminated ZON list")
            if cur[0] == "RBRACE":
                self.consume("RBRACE")
                return items
            items.append(self.parse_value())
            sep = self.peek()
            if sep is not None and sep[0] == "COMMA":
                self.consume("COMMA")
            elif sep is not None and sep[0] == "RBRACE":
                continue
            else:
                raise ZonParseError(f"Expected ',' or '}}' in ZON list, got {sep}")


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "build.zig.zon")
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        return 1

    parsed = ZonParser(path.read_text(encoding="utf-8")).parse_value()
    if not isinstance(parsed, dict):
        print("Root of build.zig.zon must be a struct.", file=sys.stderr)
        return 1

    raw_paths = parsed.get("paths", [])
    paths_list = list(raw_paths) if isinstance(raw_paths, list) else []
    raw_deps = parsed.get("dependencies", {})
    deps_dict = raw_deps if isinstance(raw_deps, dict) else {}

    fingerprint = parsed.get("fingerprint")
    output = {
        "kind": "build_zig_zon",
        "name": parsed.get("name"),
        "version": parsed.get("version"),
        "fingerprint": fingerprint if isinstance(fingerprint, str) else None,
        "has_fingerprint": isinstance(fingerprint, str) and len(fingerprint) > 0,
        "minimum_zig_version": parsed.get("minimum_zig_version"),
        "dependencies": deps_dict,
        "paths": paths_list,
    }
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
