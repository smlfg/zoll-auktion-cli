from __future__ import annotations

import re
from html.parser import HTMLParser

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}

BLOCK_TAGS = {
    "address",
    "article",
    "aside",
    "blockquote",
    "br",
    "dd",
    "div",
    "dl",
    "dt",
    "fieldset",
    "figcaption",
    "figure",
    "footer",
    "form",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "nav",
    "ol",
    "p",
    "section",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "tr",
    "ul",
}

WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u202f", " ")
    return WHITESPACE_RE.sub(" ", text).strip()


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: dict[str, str] | None = None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children: list[Node | str] = []
        self.parent: Node | None = None

    @property
    def id(self) -> str:
        return self.attrs.get("id", "")

    @property
    def classes(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    def text(self) -> str:
        parts: list[str] = []
        self._collect(parts)
        return normalize_text("".join(parts))

    def _collect(self, parts: list[str]) -> None:
        if self.tag in BLOCK_TAGS:
            parts.append(" ")
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            else:
                child._collect(parts)
        if self.tag in BLOCK_TAGS:
            parts.append(" ")

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()

    def find_all(
        self,
        tag: str | None = None,
        *,
        cls: str | None = None,
        id: str | None = None,
        attr: str | None = None,
        value: str | None = None,
    ) -> list[Node]:
        found: list[Node] = []
        for node in self.walk():
            if node is self and tag is None and cls is None and id is None and attr is None:
                continue
            if tag is not None and node.tag != tag:
                continue
            if cls is not None and cls not in node.classes:
                continue
            if id is not None and node.id != id:
                continue
            if attr is not None and node.attrs.get(attr) != value:
                continue
            found.append(node)
        return found

    def find(
        self,
        tag: str | None = None,
        *,
        cls: str | None = None,
        id: str | None = None,
        attr: str | None = None,
        value: str | None = None,
    ) -> Node | None:
        matches = self.find_all(tag, cls=cls, id=id, attr=attr, value=value)
        return matches[0] if matches else None

    def ancestors(self):
        node = self.parent
        while node is not None:
            yield node
            node = node.parent

    def next_element_sibling(self) -> Node | None:
        if self.parent is None:
            return None
        seen = False
        for child in self.parent.children:
            if child is self:
                seen = True
                continue
            if seen and isinstance(child, Node):
                return child
        return None


class _TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document")
        self.stack: list[Node] = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {str(k): str(v or "") for k, v in attrs})
        node.parent = self.stack[-1]
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {str(k): str(v or "") for k, v in attrs})
        node.parent = self.stack[-1]
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse_html(html: str) -> Node:
    builder = _TreeBuilder()
    builder.feed(html)
    builder.close()
    return builder.root
