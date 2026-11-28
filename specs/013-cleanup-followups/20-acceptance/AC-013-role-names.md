# AC-013 (Task 2): Role-based constant names

## AC-013-04 — telephony sample rate
Given `app/adapters/voice/selfhosted/media_pipeline.py`
When `TELEPHONY_SAMPLE_RATE` is imported
Then it equals 8000 and `TWILIO_SAMPLE_RATE` is not defined in the module

## AC-013-05 — signature prefix
Given `app/core/webhook_signatures.py`
When `SIGNATURE_PREFIX` is imported
Then it equals `"sha256="` and `META_PREFIX` is not defined in the module

## AC-013-06 — no vendor-named constants remain
Given `app` and `tests`
When grepped for `TWILIO_SAMPLE_RATE|META_PREFIX|\bTWILIO_TOKEN|CALCOM_(EVENT_TYPE|SLOTS_OK|BOOKING_OK)`
Then there are no matches

## AC-013-07 — provider identifiers kept
Given the tenant config schema and adapters
When a tenant configures `provider: calcom`
Then the calcom adapter is still selected
