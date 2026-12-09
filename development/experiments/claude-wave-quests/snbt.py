"""Read FTB Quests SNBT for offline analysis.

This reader covers the subset FTB Library writes for quest files: compounds,
lists, typed arrays, quoted strings, bare words and numbers with an optional
type suffix. It is used only to analyse the quest graph. Generated files are
validated with the locked FTB Library parser (development/tools/fixtures).
"""
import re

NUMBER = re.compile(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?[bBsSlLfFdD]?$")
BARE = re.compile(r"[A-Za-z0-9_.+\-:/]+")
KEY = re.compile(r"[A-Za-z0-9_.+\-]+")


class SnbtError(ValueError):
    pass


class _Reader:
    def __init__(self, text):
        self.text = text
        self.pos = 0

    def skip(self):
        text, pos = self.text, self.pos
        while pos < len(text):
            char = text[pos]
            if char in " \t\r\n,":
                pos += 1
            elif char == "/" and text.startswith("//", pos):
                pos = text.find("\n", pos)
                pos = len(text) if pos < 0 else pos
            else:
                break
        self.pos = pos

    def peek(self):
        self.skip()
        if self.pos >= len(self.text):
            raise SnbtError("Unexpected end of SNBT")
        return self.text[self.pos]

    def expect(self, char):
        if self.peek() != char:
            raise SnbtError(f"Expected {char!r} at {self.pos}")
        self.pos += 1

    def string(self):
        quote = self.text[self.pos]
        self.pos += 1
        out = []
        while True:
            char = self.text[self.pos]
            if char == "\\":
                out.append(self.text[self.pos + 1])
                self.pos += 2
            elif char == quote:
                self.pos += 1
                return "".join(out)
            else:
                out.append(char)
                self.pos += 1

    def word(self, pattern=BARE):
        match = pattern.match(self.text, self.pos)
        if not match:
            raise SnbtError(f"Unexpected character {self.text[self.pos]!r} at {self.pos}")
        self.pos = match.end()
        return match.group()

    def value(self):
        char = self.peek()
        if char == "{":
            return self.compound()
        if char == "[":
            return self.list()
        if char in "\"'":
            return self.string()
        word = self.word()
        if word in ("true", "false"):
            return word == "true"
        if NUMBER.match(word):
            body = word.rstrip("bBsSlLfFdD") if not word[-1].isdigit() else word
            return float(body) if any(c in body for c in ".eE") else int(body)
        return word

    def compound(self):
        self.expect("{")
        result = {}
        while self.peek() != "}":
            key = self.string() if self.peek() in "\"'" else self.word(KEY)
            self.expect(":")
            result[key] = self.value()
        self.pos += 1
        return result

    def list(self):
        self.expect("[")
        self.skip()
        # Typed arrays such as [I; 1, 2] keep their values only.
        if re.match(r"[BIL];", self.text[self.pos:self.pos + 2]):
            self.pos += 2
        result = []
        while self.peek() != "]":
            result.append(self.value())
        self.pos += 1
        return result


def loads(text):
    reader = _Reader(text.lstrip("﻿"))
    value = reader.value()
    reader.skip()
    if reader.pos != len(reader.text):
        raise SnbtError(f"Trailing data at {reader.pos}")
    return value
