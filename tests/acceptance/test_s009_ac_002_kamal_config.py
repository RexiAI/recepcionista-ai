"""Acceptance tests for spec 009 AC-002-01 .. AC-002-04 and AC-009-04 .. AC-009-06."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from tests.support.deploy import ROOT, read_text, render_deploy_yml, run_secrets_script

ENV = {
    "REGISTRY_HOST": "registry.example.test",
    "REGISTRY_USER": "ci-user",
    "IMAGE_NAME": "acme/receptionist",
    "DEPLOY_HOST": "vps.example.test",
    "APP_DOMAIN": "api.example.test",
}


def rendered(tmp_path: Path, files: dict[str, str] | None = None) -> dict[str, Any]:
    directory = tmp_path / "tenants"
    directory.mkdir()
    for name, body in (files or {}).items():
        (directory / name).write_text(body, encoding="utf-8")
    return render_deploy_yml(ENV, directory)


def test_s009_ac_002_01_tls_and_healthcheck_configured(tmp_path: Path) -> None:
    proxy = rendered(tmp_path)["proxy"]

    assert proxy["ssl"] is True
    assert proxy["app_port"] == 8000
    assert proxy["healthcheck"]["path"] == "/health"


def test_s009_ac_002_02_tenant_and_db_volumes_mounted(tmp_path: Path) -> None:
    volumes = rendered(tmp_path)["volumes"]

    assert "/srv/recepcionista/tenants:/data/tenants:ro" in volumes
    assert "/srv/recepcionista/db:/data/db" in volumes


def test_s009_ac_002_03_host_domain_and_registry_are_env_lookups() -> None:
    text = read_text("config/deploy.yml")

    for name in ("DEPLOY_HOST", "APP_DOMAIN", "REGISTRY_HOST", "REGISTRY_USER"):
        assert f'<%= ENV["{name}"] %>' in text
    assert "REGISTRY_TOKEN" in text


def test_s009_ac_002_03_rendered_values_come_from_env(tmp_path: Path) -> None:
    config = rendered(tmp_path)

    assert config["servers"]["web"] == ["vps.example.test"]
    assert config["proxy"]["host"] == "api.example.test"
    assert config["registry"]["server"] == "registry.example.test"
    assert config["image"] == "registry.example.test/acme/receptionist"


def test_s009_ac_002_04_no_committed_secret_values_or_ip_literals() -> None:
    checker = ROOT / ".standards/scripts/check-no-hardcoded-secrets.sh"
    scan = subprocess.run([str(checker), str(ROOT)], capture_output=True, text=True, check=False)
    files = [ROOT / "config/deploy.yml", *(ROOT / ".kamal").rglob("*")]
    ipv4 = [
        f.name
        for f in files
        if f.is_file() and re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", f.read_text())
    ]

    assert scan.returncode == 0, scan.stdout + scan.stderr
    assert ipv4 == []


def test_s009_ac_009_04_secret_list_rendered_from_derivation_script(tmp_path: Path) -> None:
    acme = "tenant_id: acme\ncalendar:\n  api_key_env: CALENDAR_API_KEY_ACME\n"
    secrets = rendered(tmp_path, {"acme.yml": acme})["env"]["secret"]
    expected = run_secrets_script(tmp_path / "tenants").stdout.split()

    assert secrets == expected
    assert "CALENDAR_API_KEY_ACME" in secrets


def test_s009_ac_009_05_public_urls_derived_from_app_domain(tmp_path: Path) -> None:
    clear = rendered(tmp_path)["env"]["clear"]

    assert clear["RECEPTIONIST_PUBLIC_BASE_URL"] == "https://api.example.test"
    assert (
        clear["RECEPTIONIST_VOICE_MEDIA_STREAM_URL"]
        == "wss://api.example.test/v1/voice/media-stream"
    )


def test_s009_ac_009_06_proxy_does_not_cut_long_calls(tmp_path: Path) -> None:
    config = rendered(tmp_path)
    proxy = config["proxy"]
    timeouts = {k: v for k, v in proxy.items() if "timeout" in k}

    assert proxy["response_timeout"] >= 3600
    assert all(value >= 3600 for value in timeouts.values())
    assert config["drain_timeout"] >= 30


def test_s009_deploy_yml_binds_no_host_ports_and_runs_one_web_role(tmp_path: Path) -> None:
    config = rendered(tmp_path)

    assert "ports" not in config
    assert list(config["servers"]) == ["web"]


def test_s009_deploy_yml_has_no_vendor_or_ip_literals_for_hosting() -> None:
    text = read_text("config/deploy.yml").lower()

    assert not re.search(r"hetzner|ghcr|backblaze", text)


def test_s009_ac_005_02_proxy_redirects_http_to_https(tmp_path: Path) -> None:
    # Kamal docs (kamal-deploy.org/docs/configuration/proxy, "SSL redirect"): "By default,
    # kamal-proxy will redirect all HTTP requests to HTTPS when SSL is enabled"; the option is
    # also set explicitly so the behaviour never depends on the default.
    proxy = rendered(tmp_path)["proxy"]

    assert proxy["ssl"] is True
    assert proxy["ssl_redirect"] is True
