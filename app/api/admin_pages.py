"""HTML of the tenant admin page: dynamic values escaped, every label from the catalogue."""

from __future__ import annotations

from html import escape

from app.core.tenant_config import TenantConfig
from app.domain.admin_catalog import AdminStrings
from app.domain.slot_format import PRESETS

STYLE = (
    "input,select,button,a,label{min-height:44px;min-width:44px;box-sizing:border-box;"
    "font-size:1rem}"
    "body{font-family:system-ui,sans-serif;margin:0;padding:1rem;max-width:40rem}"
    "a,label{display:inline-flex;align-items:center}"
    "input[type=text],input[type=number],input[type=password],select{width:100%;padding:.6rem}"
    "fieldset{border:0;padding:0;margin:1rem 0}.field{margin:1rem 0}"
    ".error{color:#b00020}.notice{background:#fff3cd;padding:.75rem;border-radius:.5rem}"
)
BASE = "/v1/admin"


def page(strings: AdminStrings, title: str, body: str) -> str:
    return (
        f'<!doctype html><html lang="{strings.lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head>"
        f"<body><h1>{escape(title)}</h1>{body}</body></html>"
    )


def render_login(strings: AdminStrings, error: str | None = None) -> str:
    notice = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    form = (
        # No action: the form posts back to the page's own URL, so the body is tenant-neutral.
        '<form method="post"><div class="field">'
        f'<label for="password">{escape(strings.sign_in_field)}</label>'
        '<input type="password" id="password" name="password" autocomplete="current-password">'
        f'</div><button type="submit">{escape(strings.sign_in)}</button></form>'
    )
    return page(strings, strings.login_title, notice + form)


def _field(label: str, control_id: str, control: str) -> str:
    return f'<div class="field"><label for="{control_id}">{escape(label)}</label>{control}</div>'


def _format_field(strings: AdminStrings, config: TenantConfig) -> str:
    value = escape(config.slots.display_format)
    presets = "".join(f'<option value="preset:{escape(p)}">' for p in PRESETS)
    control = (
        f'<input type="text" id="display_format" name="display_format" value="{value}" '
        f'list="format-presets" maxlength="100"><datalist id="format-presets">{presets}</datalist>'
        f"<small>{escape(strings.display_format_hint)}</small>"
    )
    return _field(strings.display_format, "display_format", control)


def _staff_field(strings: AdminStrings, config: TenantConfig) -> str:
    boxes = "".join(
        '<label><input type="checkbox" name="visible_staff" '
        f'value="{escape(m.provider_id)}"{" checked" if m.visible else ""}> '
        f"{escape(m.name)}</label>"
        for m in config.staff
    )
    return f"<fieldset><legend>{escape(strings.staff_visible)}</legend>{boxes}</fieldset>"


def voice_allowed(config: TenantConfig) -> bool:
    return config.voice is not None and config.plan.voice_minutes_per_month > 0


def _contact_field(strings: AdminStrings, config: TenantConfig) -> str:
    modes = ["whatsapp_followup", "ai_voice"] if voice_allowed(config) else [config.contact_mode]
    options = "".join(
        f'<option value="{m}"{" selected" if m == config.contact_mode else ""}>'
        f"{escape(strings.contact_label(m))}</option>"
        for m in modes
    )
    disabled = "" if voice_allowed(config) else " disabled"
    select = f'<select id="contact_mode" name="contact_mode"{disabled}>{options}</select>'
    return _field(strings.contact_mode, "contact_mode", select)


def render_settings(
    strings: AdminStrings,
    config: TenantConfig,
    csrf: str,
    *,
    restart: bool = False,
    error: tuple[str, str | None, str] | None = None,
    extra: str = "",
) -> str:
    """``error`` is ``(field, code, message)``; ``restart`` shows the restart notice."""
    tenant = config.tenant_id
    banner = (
        f'<p class="notice" role="status">{escape(strings.restart_notice)}</p>' if restart else ""
    )
    if error is not None:
        field, code, message = error
        attrs = f'data-field="{escape(field)}"' + (f' data-code="{escape(code)}"' if code else "")
        banner += f'<p class="error" role="alert" {attrs}>{escape(message)}</p>'
    max_input = (
        f'<input type="number" id="max_options" name="max_options" min="1" max="10" '
        f'value="{config.slots.max_options}">'
    )
    form = (
        f'<form method="post" action="{BASE}/{escape(tenant)}">'
        f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
        + _field(strings.max_options, "max_options", max_input)
        + _format_field(strings, config)
        + _staff_field(strings, config)
        + _contact_field(strings, config)
        + f'<button type="submit">{escape(strings.save)}</button></form>'
    )
    logout = (
        f'<form method="post" action="{BASE}/{escape(tenant)}/logout">'
        f'<button type="submit">{escape(strings.sign_out)}</button></form>'
    )
    return page(strings, strings.settings_title, banner + form + extra + logout)
