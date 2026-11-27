"""Every UI string of the tenant admin page, per language — templates hold no literal text."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AdminStrings:
    lang: str
    login_title: str
    sign_in_field: str
    sign_in: str
    sign_out: str
    login_failed: str
    locked: str
    settings_title: str
    max_options: str
    display_format: str
    display_format_hint: str
    staff_visible: str
    contact_mode: str
    contact_ai_voice: str
    contact_whatsapp_followup: str
    save: str
    restart_notice: str
    err_max_options: str
    err_display_format: str
    err_row_title: str
    err_staff: str
    err_contact_mode: str
    err_generic: str
    err_save_failed: str

    def contact_label(self, mode: str) -> str:
        return {
            "ai_voice": self.contact_ai_voice,
            "whatsapp_followup": self.contact_whatsapp_followup,
        }[mode]


ES = AdminStrings(
    lang="es",
    login_title="Acceso del negocio",
    sign_in_field="Contraseña",
    sign_in="Entrar",
    sign_out="Salir",
    login_failed="Contraseña incorrecta.",
    locked="Demasiados intentos. Inténtalo de nuevo en 15 minutos.",
    settings_title="Ajustes",
    max_options="Horarios a mostrar (1-10)",
    display_format="Formato del horario",
    display_format_hint="preset:es, preset:us, preset:iso, preset:mx_ar o una plantilla con {time}",
    staff_visible="Personal que se muestra",
    contact_mode="Modo de contacto",
    contact_ai_voice="Voz con IA",
    contact_whatsapp_followup="Seguimiento por WhatsApp",
    save="Guardar",
    restart_notice="Reinicio necesario para aplicar los cambios",
    err_max_options="El número de horarios debe estar entre 1 y 10.",
    err_display_format="El formato no es válido: usa un preset o una plantilla con {time}.",
    err_row_title="El horario no cabe en 24 caracteres. Usa un formato más corto.",
    err_staff="Debe haber al menos una persona visible.",
    err_contact_mode="Este modo de contacto no está disponible.",
    err_generic="Los ajustes no son válidos.",
    err_save_failed="No se pudieron guardar los ajustes. Inténtalo de nuevo.",
)

EN = AdminStrings(
    lang="en",
    login_title="Business sign-in",
    sign_in_field="Password",
    sign_in="Sign in",
    sign_out="Sign out",
    login_failed="Wrong password.",
    locked="Too many attempts. Try again in 15 minutes.",
    settings_title="Settings",
    max_options="Time options to show (1-10)",
    display_format="Time display format",
    display_format_hint="preset:es, preset:us, preset:iso, preset:mx_ar or a template with {time}",
    staff_visible="Staff shown",
    contact_mode="Contact mode",
    contact_ai_voice="AI voice",
    contact_whatsapp_followup="WhatsApp follow-up",
    save="Save",
    restart_notice="Restart required for changes to take effect",
    err_max_options="The number of options must be between 1 and 10.",
    err_display_format="The format is not valid: use a preset or a template with {time}.",
    err_row_title="The time text does not fit in 24 characters. Use a shorter format.",
    err_staff="At least one staff member must be visible.",
    err_contact_mode="This contact mode is not available.",
    err_generic="The settings are not valid.",
    err_save_failed="The settings could not be saved. Please try again.",
)

SUPPORTED = {"es": ES, "en": EN}


def admin_strings(tenant_locale: str | None) -> AdminStrings:
    """``es`` when the tenant locale starts with ``es``, else ``en`` (also for no tenant)."""
    if tenant_locale and tenant_locale.split("-")[0].lower() == "es":
        return ES
    return EN
