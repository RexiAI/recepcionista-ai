# 016 — Cancel the booking of an abandoned voice turn

Spec 015 left a known limitation: when the caller interrupts (barge-in) a
voice turn that has already executed `book_slot`, the booking stays made in
the tenant's calendar although the caller never heard the confirmation. The
history keeps the tool exchange, but nothing undoes the calendar event, so
the caller may book again (double booking) or end up with a booking they
don't know about.

Wanted:

- A calendar port operation to cancel a booking by its provider reference,
  implemented for every calendar provider in the registry (Cal.com, Calendly,
  in-memory, staff calendar). Use each provider's documented cancel API
  (cite the docs); Calendly cancels via its scheduled-event cancellation
  endpoint. Swapping provider stays a YAML change only.
- When a voice turn is abandoned after a successful `book_slot` whose
  confirmation was never spoken, the booking is cancelled, and the history
  records that it was cancelled, so the next turn knows the slot is free
  again and can offer/book it.
- A booking whose confirmation was (even partially) spoken is NOT cancelled.
  If it's ambiguous, the conservative choice is: keep it and let the model
  confirm on the next turn — the specifier must pick and justify.
- A failed cancel is logged (without customer PII) and recorded in history
  so the model can tell the caller; the call never crashes.
- No new env vars unless needed; any new ones role-based.

Test with in-memory/fake calendars and recorded HTTP stubs; real providers
can't be exercised yet (no sandbox credentials) — add e2e tests that skip
naming the missing vars, consistent with spec 008.
