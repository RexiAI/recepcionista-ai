"""Every UI string of the web inbox, per language — templates hold no literal text."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.conversation import MessageDirection


@dataclass(frozen=True)
class InboxStrings:
    lang: str
    title: str
    conversations: str
    no_conversations: str
    no_messages: str
    open_conversation: str
    back: str
    reply_label: str
    send: str
    resume_bot: str
    empty_error: str
    send_failed: str
    customer: str
    owner_echo: str
    owner_reply: str
    switch_to_es: str
    switch_to_en: str

    def direction(self, direction: MessageDirection) -> str:
        return {
            MessageDirection.CUSTOMER: self.customer,
            MessageDirection.OWNER_ECHO: self.owner_echo,
            MessageDirection.OWNER_REPLY: self.owner_reply,
        }[direction]


ES = InboxStrings(
    lang="es",
    title="Bandeja de WhatsApp",
    conversations="Conversaciones",
    no_conversations="No hay conversaciones pendientes.",
    no_messages="Todavía no hay mensajes.",
    open_conversation="Abrir",
    back="Volver",
    reply_label="Tu respuesta",
    send="Enviar",
    resume_bot="Reactivar bot",
    empty_error="El mensaje no puede estar vacío.",
    send_failed="No se pudo enviar el mensaje. Es posible que haya pasado la ventana de 24 horas.",
    customer="Cliente",
    owner_echo="Tú (app)",
    owner_reply="Tú (bandeja)",
    switch_to_es="Español",
    switch_to_en="English",
)

EN = InboxStrings(
    lang="en",
    title="WhatsApp inbox",
    conversations="Conversations",
    no_conversations="No conversations waiting.",
    no_messages="No messages yet.",
    open_conversation="Open",
    back="Back",
    reply_label="Your reply",
    send="Send",
    resume_bot="Resume bot",
    empty_error="The message cannot be empty.",
    send_failed="The message could not be sent. The 24-hour window may have passed.",
    customer="Customer",
    owner_echo="You (app)",
    owner_reply="You (inbox)",
    switch_to_es="Español",
    switch_to_en="English",
)

SUPPORTED = {"es": ES, "en": EN}


def inbox_strings(requested: str | None, tenant_locale: str) -> InboxStrings:
    """``?lang=`` when it names a supported language, else the tenant locale (es* ⇒ ES)."""
    if requested in SUPPORTED:
        return SUPPORTED[requested]
    return ES if tenant_locale.split("-")[0].lower() == "es" else EN
