# AC-001: Multi-stage Dockerfile

## AC-001-01 — Image builds and is healthy
Given the repo at HEAD
When `docker build` runs and the container starts with a tenants dir containing example.yml
Then the container health status becomes "healthy" and GET /health returns 200

## AC-001-02 — Runs as non-root
Given the built image
When `id -u` runs inside the container
Then the output is not "0"

## AC-001-03 — Multi-stage, no build toolchain in final image
Given the Dockerfile
When its FROM lines are counted
Then there are at least 2, and the final image has no `uv` cache directory

## AC-001-04 — No real tenant files or secrets baked in
Given a working tree with tenants/acme.yml and a .env file
When the image is built
Then the image contains no acme.yml and no .env file

## AC-001-05 — Data path defaults
Given the built image
When its environment is inspected
Then RECEPTIONIST_TENANTS_DIR is "/data/tenants" and RECEPTIONIST_DATABASE_URL is "sqlite:////data/db/app.db"

## AC-001-06 — Healthcheck fails when app unhealthy
Given the container started with RECEPTIONIST_TENANTS_DIR pointing to a non-existent directory
When the healthcheck runs past its start period
Then the container is not reported "healthy"

## AC-009-01 — Python version from .python-version
Given .python-version contains "3.12"
When the image is built with --build-arg PYTHON_VERSION=$(cat .python-version)
Then `python --version` in the container starts with "Python 3.12"

## AC-009-02 — No literal Python version in Dockerfile
Given the Dockerfile
When its FROM lines are read
Then the Python base image tag references ${PYTHON_VERSION} and no "3.1x" literal appears outside the ARG default

## AC-009-03 — Below floor refused
Given PYTHON_VERSION=3.10
When the image is built
Then the build fails with a message naming 3.11
