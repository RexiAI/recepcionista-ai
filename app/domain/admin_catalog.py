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
    users_title: str
    user_name: str
    user_phone: str
    add_user: str
    no_users: str
    user_link: str
    err_empty_name: str
    err_invalid_phone: str
    err_duplicate_phone: str
    user_page_title: str
    menu_body_label: str
    action_cita: str
    action_reserva: str
    action_otro: str
    action_hint: str
    save_menu: str
    menu_saved: str
    test_send: str
    test_sent: str
    test_not_sent: str
    err_menu_body: str
    err_menu_options: str
    err_menu_label: str
    calendly_title: str
    calendly_not_connected: str
    calendly_error: str
    calendly_choose: str
    calendly_selected: str
    err_calendly_choice: str

    def contact_label(self, mode: str) -> str:
        return {
            "ai_voice": self.contact_ai_voice,
            "whatsapp_followup": self.contact_whatsapp_followup,
        }[mode]

    def user_error(self, code: str) -> str:
        return {
            "empty_name": self.err_empty_name,
            "invalid_phone": self.err_invalid_phone,
            "duplicate_phone": self.err_duplicate_phone,
        }.get(code, self.err_generic)

    def menu_error(self, code: str) -> str:
        if code in ("empty_body", "body_too_long"):
            return self.err_menu_body
        if code in ("empty_label", "label_too_long", "duplicate_label"):
            return self.err_menu_label
        return self.err_menu_options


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
    users_title="Usuarios",
    user_name="Nombre",
    user_phone="Teléfono (formato internacional)",
    add_user="Crear usuario",
    no_users="Todavía no hay usuarios.",
    user_link="Enlace privado del usuario (se muestra una sola vez)",
    err_empty_name="El nombre no puede estar vacío.",
    err_invalid_phone="El teléfono no es válido: usa el formato internacional.",
    err_duplicate_phone="Ya hay un usuario con ese teléfono.",
    user_page_title="Menú del usuario",
    menu_body_label="Mensaje del menú",
    action_cita="Texto del botón de cita",
    action_reserva="Texto del botón de reserva",
    action_otro="Texto del botón de otro",
    action_hint="Deja un botón vacío para no mostrarlo (máximo 3, 20 caracteres cada uno).",
    save_menu="Guardar menú",
    menu_saved="Menú guardado.",
    test_send="Enviar prueba",
    test_sent="Menú enviado.",
    test_not_sent="No se pudo enviar el menú.",
    err_menu_body="El mensaje no puede estar vacío ni superar 1024 caracteres.",
    err_menu_options="Debe haber entre 1 y 3 botones distintos.",
    err_menu_label="Cada botón necesita un texto único de hasta 20 caracteres.",
    calendly_title="Calendario",
    calendly_not_connected="Calendario no conectado.",
    calendly_error="No se pudo consultar el calendario. Inténtalo de nuevo más tarde.",
    calendly_choose="Usar este tipo de evento",
    calendly_selected="Tipo de evento elegido.",
    err_calendly_choice="Ese tipo de evento no está disponible.",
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
    users_title="Users",
    user_name="Name",
    user_phone="Phone (international format)",
    add_user="Create user",
    no_users="No users yet.",
    user_link="The user's private link (shown only once)",
    err_empty_name="The name cannot be empty.",
    err_invalid_phone="The phone is not valid: use the international format.",
    err_duplicate_phone="A user with that phone already exists.",
    user_page_title="User menu",
    menu_body_label="Menu message",
    action_cita="Appointment button text",
    action_reserva="Booking button text",
    action_otro="Other button text",
    action_hint="Leave a button empty to hide it (at most 3, 20 characters each).",
    save_menu="Save menu",
    menu_saved="Menu saved.",
    test_send="Send test",
    test_sent="Menu sent.",
    test_not_sent="The menu could not be sent.",
    err_menu_body="The message cannot be empty or exceed 1024 characters.",
    err_menu_options="There must be between 1 and 3 distinct buttons.",
    err_menu_label="Each button needs a unique text of up to 20 characters.",
    calendly_title="Calendar",
    calendly_not_connected="Calendar not connected.",
    calendly_error="The calendar could not be reached. Please try again later.",
    calendly_choose="Use this event type",
    calendly_selected="Event type chosen.",
    err_calendly_choice="That event type is not available.",
)

SUPPORTED = {"es": ES, "en": EN}


def admin_strings(tenant_locale: str | None) -> AdminStrings:
    """``es`` when the tenant locale starts with ``es``, else ``en`` (also for no tenant)."""
    if tenant_locale and tenant_locale.split("-")[0].lower() == "es":
        return ES
    return EN
