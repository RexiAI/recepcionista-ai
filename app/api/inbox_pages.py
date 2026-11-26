"""HTML of the web inbox. Every dynamic value is escaped; every label comes from the catalogue."""

from __future__ import annotations

from html import escape
from urllib.parse import quote

from app.domain.conversation import Conversation, LoggedMessage
from app.domain.inbox_catalog import InboxStrings

STYLE = (
    "body{font-family:system-ui,sans-serif;margin:0;padding:1rem;max-width:40rem}"
    "ul{list-style:none;padding:0}li{margin:.5rem 0}"
    ".tap{min-height:44px;min-width:44px;box-sizing:border-box;padding:.6rem 1rem;font-size:1rem}"
    "a.tap{display:inline-flex;align-items:center}textarea.tap{width:100%}"
    ".msg{margin:.5rem 0;padding:.5rem;border-radius:.5rem;background:#eee}"
    '.msg[data-direction="customer"]{background:#e3f2fd}'
    ".error{color:#b00020}"
)


def _page(strings: InboxStrings, body: str) -> str:
    return (
        f'<!doctype html><html lang="{strings.lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(strings.title)}</title><style>{STYLE}</style></head>"
        f"<body><h1>{escape(strings.title)}</h1>{body}</body></html>"
    )


def _link(href: str, label: str) -> str:
    return f'<a class="tap" href="{escape(href)}">{escape(label)}</a>'


def _languages(strings: InboxStrings, base: str) -> str:
    return _link(f"{base}?lang=es", strings.switch_to_es) + _link(
        f"{base}?lang=en", strings.switch_to_en
    )


def _suffix(strings: InboxStrings, explicit: bool) -> str:
    return f"?lang={strings.lang}" if explicit else ""


def digits(phone: str) -> str:
    return phone.removeprefix("+")


def render_list(
    strings: InboxStrings, token: str, conversations: list[Conversation], *, explicit: bool
) -> str:
    base = f"/v1/inbox/{quote(token)}"
    suffix = _suffix(strings, explicit)
    items = "".join(
        f"<li><span>{escape(c.phone)}</span> "
        f"{_link(f'{base}/c/{digits(c.phone)}{suffix}', strings.open_conversation)}</li>"
        for c in conversations
    )
    listing = f"<ul>{items}</ul>" if items else f"<p>{escape(strings.no_conversations)}</p>"
    heading = f"<h2>{escape(strings.conversations)}</h2>"
    return _page(strings, _languages(strings, base) + heading + listing)


def _message(strings: InboxStrings, message: LoggedMessage) -> str:
    return (
        f'<li class="msg" data-direction="{message.direction.value}">'
        f"<strong>{escape(strings.direction(message.direction))}</strong> "
        f"<time>{message.timestamp.isoformat()}</time><p>{escape(message.text)}</p></li>"
    )


def _forms(strings: InboxStrings, action: str, suffix: str, csrf: str) -> str:
    hidden = f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
    return (
        f'<form method="post" action="{escape(action)}/reply{suffix}">{hidden}'
        f'<label for="text">{escape(strings.reply_label)}</label>'
        '<textarea class="tap" id="text" name="text" rows="3"></textarea>'
        f'<button class="tap" type="submit">{escape(strings.send)}</button></form>'
        f'<form method="post" action="{escape(action)}/reset{suffix}">{hidden}'
        f'<button class="tap" type="submit">{escape(strings.resume_bot)}</button></form>'
    )


def render_conversation(
    strings: InboxStrings,
    token: str,
    conversation: Conversation,
    messages: list[LoggedMessage],
    csrf: str,
    *,
    error: str | None = None,
    explicit: bool = False,
) -> str:
    base = f"/v1/inbox/{quote(token)}"
    suffix = _suffix(strings, explicit)
    action = f"{base}/c/{digits(conversation.phone)}"
    lines = "".join(_message(strings, m) for m in messages)
    log = f"<ul>{lines}</ul>" if lines else f"<p>{escape(strings.no_messages)}</p>"
    notice = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    head = _link(base + suffix, strings.back) + f"<h2>{escape(conversation.phone)}</h2>"
    return _page(strings, head + notice + log + _forms(strings, action, suffix, csrf))
