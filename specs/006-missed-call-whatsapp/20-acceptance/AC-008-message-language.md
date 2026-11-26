# AC-008: Customer message language

## AC-008-01 — Spanish locale
Given tenant locale "es-MX"
When the follow-up template, slot list and confirmation are sent
Then the button labels are "Ver citas", "Sí", "No" and the confirmation ends with "¿Contamos contigo?"
And the template language code is "es_MX"

## AC-008-02 — English locale
Given tenant locale "en-US"
When the follow-up template, slot list and confirmation are sent
Then the button labels are "See slots", "Yes", "No" and the confirmation ends with "Can we count on you?"
And the template language code is "en_US"

## AC-008-03 — non-es, non-en locale falls back to English
Given tenant locale "pt-BR"
When the confirmation is sent
Then it ends with "Can we count on you?"

## AC-008-04 — apologies localized
Given tenant locale "en-GB" and no available slots
When the customer taps "See slots"
Then the apology text is the English catalogue entry
