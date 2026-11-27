# AC-012 (Task 1): Platform settings and error code renamed

## AC-012-01 — Messaging app secret read from the new env var
Given env `RECEPTIONIST_MESSAGING_APP_SECRET=from-env`
When `Settings(_env_file=None)` is built
Then `messaging_app_secret == "from-env"`

## AC-012-02 — Messaging verify token read from the new env var
Given env `RECEPTIONIST_MESSAGING_VERIFY_TOKEN=tok`
When `Settings(_env_file=None)` is built
Then `messaging_verify_token == "tok"`

## AC-012-03 — Old names are not read
Given env `RECEPTIONIST_META_APP_SECRET=x` and `RECEPTIONIST_META_VERIFY_TOKEN=y`, new names unset
When `Settings(_env_file=None)` is built
Then `messaging_app_secret is None` and `messaging_verify_token is None`
And no `Settings` field name contains `meta`

## AC-012-04 — Unconfigured app secret answers 503 MESSAGING_NOT_CONFIGURED
Given the app runs with no messaging app secret
When a POST hits `/v1/webhooks/meta`
Then the response is 503 with error code `MESSAGING_NOT_CONFIGURED`

## AC-012-05 — Unconfigured verify token answers 503 MESSAGING_NOT_CONFIGURED
Given the app runs with no messaging verify token
When a GET verification handshake hits `/v1/webhooks/meta`
Then the response is 503 with error code `MESSAGING_NOT_CONFIGURED`

## AC-012-06 — Old error code is gone from app code
Given the `app/` tree
When it is searched for `META_NOT_CONFIGURED`
Then there are no matches

## AC-012-07 — Deploy secrets list uses the new fields
Given `scripts/deploy_secrets.py` run against the example tenants
When its platform secret names are listed
Then they include `RECEPTIONIST_MESSAGING_APP_SECRET` and `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` and no `RECEPTIONIST_META_` name
