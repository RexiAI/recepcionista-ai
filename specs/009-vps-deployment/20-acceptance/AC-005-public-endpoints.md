# AC-005: Public HTTPS endpoints

## AC-005-01 — Health over HTTPS
Given a deployed app at $APP_DOMAIN
When scripts/smoke-deploy.sh https://$APP_DOMAIN runs
Then GET /health returns 200 and the script exits 0

## AC-005-02 — HTTP redirects to HTTPS
Given the deployed app
When GET http://$APP_DOMAIN/health is requested
Then the response is a 301/308 redirect to the https URL

## AC-005-03 — Unsigned webhook rejected in production
Given the deployed app
When an unsigned POST hits /v1/webhooks/twilio/voice and /v1/webhooks/meta
Then each status is 401, 403 or 503, never 2xx

## AC-005-04 — Smoke fails on bad health
Given a base URL whose /health returns 503
When smoke-deploy.sh runs
Then it exits non-zero

## AC-009-12 — WebSocket upgrade through the proxy
Given the deployed app
When a client opens wss://$APP_DOMAIN/v1/voice/media-stream with valid handshake auth
Then the response is HTTP 101 and the connection is open

## AC-009-13 — Idle media stream survives
Given an open media-stream WebSocket through the proxy
When no frames are sent for 120 s
Then the connection is still open and a subsequent frame is delivered to the app

## AC-009-14 — Unauthenticated upgrade rejected by the app, not the proxy
Given the deployed app
When a client opens the media stream without handshake auth
Then the rejection comes from the app (403 or WebSocket close with the app's code), not a proxy 404/502/504

## AC-009-15 — Smoke covers WebSocket
Given a base URL whose proxy refuses WebSocket upgrades on /v1/voice/media-stream
When smoke-deploy.sh runs
Then it exits non-zero
