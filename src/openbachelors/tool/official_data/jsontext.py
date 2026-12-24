"""Edit a JSON file in place: untouched text stays byte-identical, new values copy the layout of their siblings."""

import json
import os
import re
from difflib import unified_diff
from json.decoder import scanstring


_SPACE = re.compile(r"[ \t\r\n]*")
_DECODER = json.JSONDecoder()
# Without a sibling to copy, a value is one line when it nests no object and fits this width.
_INLINE_WIDTH = 100


class Node:
    def __init__(self, start, kind):
        self.start, self.end, self.kind = start, start, kind
        self.members = []  # (key or None, start of the member text, Node)


def _skip(text, position):
    return _SPACE.match(text, position).end()


def _parse(text, position):
    opening = text[position]
    if opening not in "{[":
        value, end = _DECODER.raw_decode(text, position)
        node = Node(position, type(value))
        node.end = end
        return node
    node = Node(position, dict if opening == "{" else list)
    closing = "}" if opening == "{" else "]"
    position = _skip(text, position + 1)
    while text[position] != closing:
        start, key = position, None
        if opening == "{":
            key, position = scanstring(text, position + 1)
            position = _skip(text, _skip(text, position) + 1)
        child = _parse(text, position)
        node.members.append((key, start, child))
        position = _skip(text, child.end)
        if text[position] == ",":
            position = _skip(text, position + 1)
    node.end = position + 1
    return node


def _scalar(value):
    return json.dumps(value, ensure_ascii=False)


class Document:
    def __init__(self, path, empty=None):
        """`empty` is the text to start a missing file from; without it the file must exist."""
        self.path = path
        self.new = empty is not None and not path.exists()
        self.text = self.original = empty if self.new else path.read_bytes().decode("utf-8")
        json.loads(self.text)
        self.newline = "\r\n" if "\r\n" in self.text else "\n"
        indented = re.search(r"\n( +|\t+)", self.text)
        self.unit = indented[1] if indented else "  "

    @property
    def data(self):
        return json.loads(self.text)

    @property
    def changed(self):
        return self.text != self.original

    def node(self, path):
        node = _parse(self.text, _skip(self.text, 0))
        for step in path:
            if isinstance(step, int):
                node = node.members[step][2]
            else:
                node = next(child for key, _, child in node.members if key == step)
        return node

    def _render(self, value, template, depth):
        if not isinstance(value, (dict, list)) or not value:
            return _scalar(value)
        entries = list(value.items()) if isinstance(value, dict) else [(None, item) for item in value]
        usable = template is not None and template.kind is type(value) and template.members
        if usable:
            multiline = "\n" in self.text[template.start:template.end]
        else:
            nested = any(
                isinstance(item, dict) and item
                or isinstance(item, list) and any(isinstance(inner, (dict, list)) for inner in item)
                for _, item in entries)
            multiline = nested or len(_scalar(value)) > _INLINE_WIDTH
        pieces = []
        for index, (key, item) in enumerate(entries):
            child = self._template(template, key, index, item) if usable else None
            rendered = self._render(item, child, depth + 1)
            pieces.append(rendered if key is None else f"{_scalar(key)}: {rendered}")
        opening, closing = ("{", "}") if isinstance(value, dict) else ("[", "]")
        if not multiline:
            return opening + ", ".join(pieces) + closing
        pad = self.newline + self.unit * (depth + 1)
        return opening + pad + ("," + pad).join(pieces) + self.newline + self.unit * depth + closing

    @staticmethod
    def _template(template, key, index, value):
        members = template.members
        if key is not None:
            for name, _, child in members:
                if name == key:
                    return child
        elif index < len(members) and members[index][2].kind is type(value):
            return members[index][2]
        return next((child for _, _, child in reversed(members) if child.kind is type(value)), None)

    def _splice(self, start, end, replacement):
        self.text = self.text[:start] + replacement + self.text[end:]

    def replace(self, path, value):
        node = self.node(path)
        self._splice(node.start, node.end, self._render(value, node, len(path)))

    def _insert(self, node, depth, at, entries, template, sibling=True):
        """Splice (key, value) entries into `node` before member `at`."""
        multiline = not node.members or "\n" in self.text[node.start:node.end]
        pad = self.newline + self.unit * (depth + 1) if multiline else ""
        separator = "," + (pad or " ")
        pieces = []
        for key, value in entries:
            child = template
            if child is None and sibling and node.members:
                child = self._template(node, key, len(node.members), value)
            rendered = self._render(value, child, depth + 1)
            pieces.append(rendered if key is None else f"{_scalar(key)}: {rendered}")
        joined = separator.join(pieces)
        if not node.members:
            closing = self.newline + self.unit * depth
            self._splice(node.start + 1, node.end - 1, pad + joined + closing)
        elif at >= len(node.members):
            end = node.members[-1][2].end
            self._splice(end, end, separator + joined)
        else:
            start = node.members[at][1]
            self._splice(start, start, joined + separator)

    def append(self, path, entries, template=None, sibling=True):
        """Add entries at the end; `entries` are values for an array, (key, value) pairs for an object."""
        if not entries:
            return
        node = self.node(path)
        if node.kind is list:
            entries = [(None, value) for value in entries]
        self._insert(node, len(path), len(node.members), entries, template, sibling)

    def fill_lines(self, values):
        """Fill an empty top-level array, one value per line."""
        lines = ("," + self.newline).join(self.unit + _scalar(value) for value in values)
        self.text = f"[{self.newline}{lines}{self.newline}]{self.newline}"

    def insert_sorted(self, path, mapping):
        """Add new keys to an object whose keys are sorted."""
        node = self.node(path)
        keys = [key for key, _, _ in node.members]
        places = {}
        for key in sorted(mapping):
            places.setdefault(sum(existing < key for existing in keys), []).append((key, mapping[key]))
        # From the end, so the offsets of the earlier members stay valid.
        for at in sorted(places, reverse=True):
            self._insert(node, len(path), at, places[at], None)
            # The closing bracket moved; member offsets before `at` did not.
            node.end = self.node(path).end

    def delete(self, path, index):
        node = self.node(path)
        members = node.members
        if len(members) == 1:
            self._splice(node.start + 1, node.end - 1, "")
        elif index < len(members) - 1:
            self._splice(members[index][1], members[index + 1][1], "")
        else:
            self._splice(members[index - 1][2].end, members[index][2].end, "")

    def diff(self, label):
        before, source = ([], "/dev/null") if self.new else (self.original.splitlines(), f"a/{label}")
        lines = unified_diff(before, self.text.splitlines(), source, f"b/{label}", lineterm="", n=2)
        return "\n".join(lines)

    def save(self):
        json.loads(self.text)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_bytes(self.text.encode("utf-8"))
        os.replace(temporary, self.path)
