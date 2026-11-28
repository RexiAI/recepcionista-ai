"""Customer- and owner-facing texts: one catalogue per language, chosen by tenant locale."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Messages:
    """Every localized string the WhatsApp follow-up sends."""

    see_slots: str
    booking_link: str
    yes: str
    no: str
    count_on_you: str
    pick_slot: str
    list_button: str
    no_slots: str
    generic_error: str
    slot_taken: str
    confirmed: str
    where: str
    with_staff: str
    price: str
    when: str
    owner_booking: str
    owner_quota_exhausted: str
    menu_body: str
    menu_cita: str
    menu_reserva: str
    menu_otro: str
    handoff_notice: str
    owner_handoff: str
    voice_unknown_caller: str
    voice_booking_note: str


SPANISH = Messages(
    see_slots="Ver citas",
    booking_link="Reserva tu cita aquí: {booking_url}",
    yes="Sí",
    no="No",
    count_on_you="¿Contamos contigo?",
    pick_slot="Elige el horario que prefieras:",
    list_button="Ver citas",
    no_slots="Lo sentimos, no hay citas disponibles ahora mismo.",
    generic_error="Lo sentimos, algo ha fallado. Inténtalo de nuevo más tarde.",
    slot_taken="Esa cita ya no está disponible. Estas son otras opciones:",
    confirmed="¡Listo! Tu cita está confirmada: {when}.",
    where="Lugar",
    with_staff="Con",
    price="Precio",
    when="Cita",
    owner_booking="Nueva cita por WhatsApp: {customer} ({phone}), {when}, con {staff}.",
    owner_quota_exhausted=(
        "Has agotado los seguimientos de WhatsApp de este mes: "
        "ya no enviaremos mensajes a las llamadas perdidas."
    ),
    menu_body="¿En qué podemos ayudarte?",
    menu_cita="Cita",
    menu_reserva="Reserva",
    menu_otro="Otro",
    handoff_notice="El responsable te responderá en breve.",
    owner_handoff="Un cliente ({phone}) quiere hablar contigo por WhatsApp. Canal: {transport}.",
    voice_unknown_caller="Llamante sin identificar",
    voice_booking_note="Cita reservada por llamada con el asistente de voz.",
)

ENGLISH = Messages(
    see_slots="See slots",
    booking_link="Book your appointment here: {booking_url}",
    yes="Yes",
    no="No",
    count_on_you="Can we count on you?",
    pick_slot="Pick the time that suits you:",
    list_button="See slots",
    no_slots="Sorry, there are no available slots right now.",
    generic_error="Sorry, something went wrong. Please try again later.",
    slot_taken="That slot is no longer available. Here are other options:",
    confirmed="Done! Your appointment is confirmed: {when}.",
    where="Where",
    with_staff="With",
    price="Price",
    when="Appointment",
    owner_booking="New WhatsApp booking: {customer} ({phone}), {when}, with {staff}.",
    owner_quota_exhausted=(
        "You have used up this month's WhatsApp follow-ups: "
        "missed calls will no longer get a message."
    ),
    menu_body="How can we help you?",
    menu_cita="Appointment",
    menu_reserva="Booking",
    menu_otro="Other",
    handoff_notice="The owner will reply to you shortly.",
    owner_handoff="A customer ({phone}) wants to talk to you on WhatsApp. Channel: {transport}.",
    voice_unknown_caller="Unidentified caller",
    voice_booking_note="Appointment booked on a call with the voice assistant.",
)


def messages_for(locale: str) -> Messages:
    """Spanish for an ``es`` primary subtag, English for everything else."""
    return SPANISH if locale.split("-")[0].lower() == "es" else ENGLISH


def template_language(locale: str) -> str:
    """The Meta template language code: the locale with ``-`` replaced by ``_``."""
    return locale.replace("-", "_")
