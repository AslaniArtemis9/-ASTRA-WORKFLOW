## 1.1.0 — Hosted execution adapter (development branch)
- Add bearer-authenticated HTTP endpoints for health, workflow validation, and allow-listed workflow execution.
- Bind to localhost by default; require an explicit acknowledgement for non-loopback binding and document TLS reverse-proxy requirements.
- Add request, step, upload, and artifact limits; isolate uploaded JSON inputs in temporary request directories.
- Preserve a private persistent workspace and serialize runs to avoid concurrent access conflicts.
- Add an OpenAPI 3.1 contract, Persian setup/security guide, and HTTP integration tests.
- Source implementation is present in this branch; CI and deployment validation are pending.

# Changelog

## 1.0.0 — Operational local workflow release
- Add deterministic workflow Quality Gate with PASS/WARN/FAIL results.
- Add local Central Memory backup and guarded restore.
- Add Doctor diagnostics for Python runtime, required files, module imports, workflow manifest, and initialized stores.
- Add Persian getting-started guide and ChatGPT Project integration boundaries.
- Add generated-data ignore rules and final regression checks.
- CI validated 55 unit tests, reasoning input validation, the four-engine integration workflow, Quality Gate audit, and Doctor on Python 3.11 and 3.12.

## 0.9.0
- Add deterministic workflow execution audits and CI quality gate.

## 0.8.0
- Add local SQLite Central Memory and integrate it with the workflow orchestrator.

## 0.7.0
- Add allow-listed four-engine workflow orchestration.

## 0.6.0
- Add Engineering Engine for projects, issues, and changes.
