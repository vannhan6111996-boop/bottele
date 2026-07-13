"""Parse/unparse Telegram HTML including Premium custom emoji (<tg-emoji>)."""
from __future__ import annotations

from collections import deque
from html import escape
from html.parser import HTMLParser
from typing import Iterable

from telethon.extensions import html as telethon_html
from telethon.helpers import add_surrogate, del_surrogate, strip_text, within_surrogate
from telethon.tl.types import MessageEntityCustomEmoji, TypeMessageEntity


class _TelegramHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text = ""
        self.entities: list[TypeMessageEntity] = []
        self._building_entities: dict = {}
        self._open_tags: deque[str] = deque()
        self._open_tags_meta: deque[object | None] = deque()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open_tags.appendleft(tag)
        self._open_tags_meta.appendleft(None)
        attrs_dict = dict(attrs)
        entity_type = None
        args: dict = {}

        if tag in ("strong", "b"):
            from telethon.tl.types import MessageEntityBold

            entity_type = MessageEntityBold
        elif tag in ("em", "i"):
            from telethon.tl.types import MessageEntityItalic

            entity_type = MessageEntityItalic
        elif tag == "u":
            from telethon.tl.types import MessageEntityUnderline

            entity_type = MessageEntityUnderline
        elif tag in ("del", "s"):
            from telethon.tl.types import MessageEntityStrike

            entity_type = MessageEntityStrike
        elif tag == "code":
            from telethon.tl.types import MessageEntityCode, MessageEntityPre

            try:
                pre = self._building_entities["pre"]
                try:
                    pre.language = attrs_dict["class"][len("language-") :]
                except (KeyError, TypeError):
                    pass
            except KeyError:
                entity_type = MessageEntityCode
        elif tag == "pre":
            from telethon.tl.types import MessageEntityPre

            entity_type = MessageEntityPre
            args["language"] = ""
        elif tag == "blockquote":
            from telethon.tl.types import MessageEntityBlockquote

            entity_type = MessageEntityBlockquote
        elif tag == "a":
            from telethon.tl.types import MessageEntityEmail, MessageEntityTextUrl, MessageEntityUrl

            try:
                url = attrs_dict["href"]
            except KeyError:
                return
            if url.startswith("mailto:"):
                url = url[len("mailto:") :]
                entity_type = MessageEntityEmail
            elif self.get_starttag_text() == url:
                entity_type = MessageEntityUrl
            else:
                entity_type = MessageEntityTextUrl
                args["url"] = del_surrogate(url)
                url = None
            self._open_tags_meta.popleft()
            self._open_tags_meta.appendleft(url)
        elif tag == "tg-emoji":
            try:
                args["document_id"] = int(attrs_dict["emoji-id"])
            except (KeyError, TypeError, ValueError):
                return
            entity_type = MessageEntityCustomEmoji

        if entity_type and tag not in self._building_entities:
            self._building_entities[tag] = entity_type(
                offset=len(self.text),
                length=0,
                **args,
            )

    def handle_data(self, text: str) -> None:
        previous_tag = self._open_tags[0] if self._open_tags else ""
        if previous_tag == "a":
            url = self._open_tags_meta[0]
            if url:
                text = str(url)

        for entity in self._building_entities.values():
            entity.length += len(text)
        self.text += text

    def handle_endtag(self, tag: str) -> None:
        try:
            self._open_tags.popleft()
            self._open_tags_meta.popleft()
        except IndexError:
            pass
        entity = self._building_entities.pop(tag, None)
        if entity:
            self.entities.append(entity)


def parse_telegram_html(html: str) -> tuple[str, list[TypeMessageEntity]]:
    if not html:
        return "", []
    if "<tg-emoji" not in html:
        return telethon_html.parse(html)

    parser = _TelegramHTMLParser()
    parser.feed(add_surrogate(html))
    text = strip_text(parser.text, parser.entities)
    parser.entities.reverse()
    parser.entities.sort(key=lambda entity: entity.offset)
    return del_surrogate(text), parser.entities


def unparse_telegram_html(text: str, entities: Iterable[TypeMessageEntity]) -> str:
    if not text:
        return text
    if not entities:
        return escape(text)
    if not any(isinstance(e, MessageEntityCustomEmoji) for e in entities):
        return telethon_html.unparse(text, entities)

    from telethon.tl.types import (
        MessageEntityBlockquote,
        MessageEntityBold,
        MessageEntityCode,
        MessageEntityEmail,
        MessageEntityItalic,
        MessageEntityMentionName,
        MessageEntityPre,
        MessageEntityStrike,
        MessageEntityTextUrl,
        MessageEntityUnderline,
        MessageEntityUrl,
    )

    formatters = {
        MessageEntityBold: ("<b>", "</b>"),
        MessageEntityItalic: ("<i>", "</i>"),
        MessageEntityCode: ("<code>", "</code>"),
        MessageEntityUnderline: ("<u>", "</u>"),
        MessageEntityStrike: ("<s>", "</s>"),
        MessageEntityBlockquote: ("<blockquote>", "</blockquote>"),
        MessageEntityPre: lambda e, _: (
            f'<pre><code class="language-{e.language}">',
            "</code></pre>",
        ),
        MessageEntityEmail: lambda _, t: (f'<a href="mailto:{escape(t)}">', "</a>"),
        MessageEntityUrl: lambda _, t: (f'<a href="{escape(t)}">', "</a>"),
        MessageEntityTextUrl: lambda e, _: (f'<a href="{escape(e.url)}">', "</a>"),
        MessageEntityMentionName: lambda e, _: (f'<a href="tg://user?id={e.user_id}">', "</a>"),
        MessageEntityCustomEmoji: lambda e, _: (f'<tg-emoji emoji-id="{e.document_id}">', "</tg-emoji>"),
    }

    text_sur = add_surrogate(text)
    insert_at: list[tuple[int, int, str]] = []
    for i, entity in enumerate(entities):
        start = entity.offset
        end = entity.offset + entity.length
        formatter = formatters.get(type(entity))
        if not formatter:
            continue
        if callable(formatter):
            formatter = formatter(entity, text_sur[start:end])
        insert_at.append((start, i, formatter[0]))
        insert_at.append((end, -i, formatter[1]))

    insert_at.sort(key=lambda t: (t[0], t[1]))
    next_escape_bound = len(text_sur)
    while insert_at:
        at, _, what = insert_at.pop()
        while within_surrogate(text_sur, at):
            at += 1
        text_sur = text_sur[:at] + what + escape(text_sur[at:next_escape_bound]) + text_sur[next_escape_bound:]
        next_escape_bound = at

    text_sur = escape(text_sur[:next_escape_bound]) + text_sur[next_escape_bound:]
    return del_surrogate(text_sur)


def uses_telegram_html(text: str) -> bool:
    t = text or ""
    return "<tg-emoji" in t or any(tag in t for tag in ("<b>", "<i>", "<u>", "<s>", "<a href", "<code>", "<pre>", "<blockquote>"))
