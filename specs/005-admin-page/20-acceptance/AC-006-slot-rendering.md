# AC-006: Spec 006/007 slot rendering via format_slot

Scenario IDs scoped to spec 005 (test file prefix `test_s005_`).

## AC-006-01 — Slot list row titles use format_slot
Given tenant timezone `Europe/Madrid`, `display_format: preset:es`, staff `Luis` free 2026-12-02 09:00 local
When the slot offer list is sent
Then the row title is `Luis 09:00 02/12/2026`
And the row description is `Luis`

## AC-006-02 — Custom template used in rows
Given `display_format: "{weekday} {time} {staff}"`, locale `es-ES`, staff `Ana` free 2026-12-02 10:00 local
When the slot offer list is sent
Then the row title is `miércoles 10:00 Ana`

## AC-006-03 — Booking confirmation uses format_slot
Given `display_format: preset:us`, locale `en-US`, staff `Ana`, chosen slot 2026-12-02 10:00 local
When the confirmation prompt is sent
Then the prompt text contains `Ana 10:00 AM 12/02/2026`

## AC-006-04 — Hidden staff not offered
Given staff `Luis` visible and `Ana` hidden, both with free slots
When the slot offer list is sent
Then no row has description `Ana`
