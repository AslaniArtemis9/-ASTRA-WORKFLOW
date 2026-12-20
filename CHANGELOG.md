## Reference pack 1.3.1 — current repository state and CI evidence
- Refresh the capability register baseline through PR #32 and main commit `d461724c75cc184011830114a9b5ec37c3843d64`.
- Record successful post-merge CI run `50669622502` on Python 3.11 and 3.12.
- Align the manifest, handbook, capability register, governance document, and Project guide to reference pack 1.3.1 while keeping software VERSION 1.2.1.
- Preserve the Project-file workflow as the primary ChatGPT usage path; no live deployment or direct ChatGPT connection is implied.

## Reference pack 1.3.0 — Crossref capability synchronization (in main; manual Project update pending)
- Refresh the capability register against the main repository state after PR #23.
- Record the optional Crossref DOI metadata lookup with its fixed-host, bounded-request, and scientific-validity limitations.
- Bump the manifest, handbook, governance document, and capability register to reference pack 1.3.0 while keeping software VERSION 1.2.1.
- Document the manual update of the three Project source documents; Project Instructions and the handoff template remain unchanged.

## Reference pack 1.2.0 — Capability and version synchronization (merged in PR #22)
- Refresh the capability register from the merged research retrieval, benchmark, and offline identifier-audit code.
- Align the manifest, handbook, governance document, and capability register to reference pack 1.2.0.
- Extend cross-document consistency checks to detect handbook pack-version drift.
- Document the required manual update for an existing ChatGPT Project.

## 1.5.1 — Optional Crossref DOI metadata lookup (merged in PR #23)
- Add a bounded, optional Crossref-only DOI metadata lookup on the fixed HTTPS API host.
- Identify the DOI registration agency before retrieving a Crossref work record; do not classify non-Crossref registration as invalid.
- Reject redirects, bound request timeout and JSON body size, and validate content type, response shape, and returned DOI.
- Add mock-only tests and CLI help validation; CI made no live Crossref requests.
- State explicitly that registry metadata does not establish peer review, scientific quality, or claim correctness.

## 1.4.2 — Labeled retrieval benchmark baseline (merged)
- Add a local labeled-set benchmark for Precision@k, Recall@k, AP@k, MAP@k, MRR, and hit rate.
- Validate benchmark labels against workspace source IDs and optional source filters.
- Add a small synthetic bilingual fixture for CI regression; it is not a general-purpose accuracy claim.
- Add tests for metric calculations, malformed labels, CLI thresholds, and fixture evaluation.
- Add the benchmark command as a required CI step on Python 3.11 and 3.12.

## 1.4.1 — BM25 field normalization and input validation (merged)
- Correct BM25 length normalization to use an independent average length for each searchable field.
- Validate workspace JSON shapes and claim references before indexing.
- Reject boolean and non-integer result limits and validate BM25 parameters.
- Add regression tests for expected field-normalization mathematics and malformed workspaces.

## 1.5.0 — Offline research identifier audit (merged)
- Add offline DOI/URL structural inspection and canonicalization for research source records.
- Reject unsupported URL schemes, embedded credentials, local/internal hostnames, and non-public IP addresses.
- Distinguish missing identifiers from malformed identifiers.
- Explicitly report that no network or DNS checks are performed; syntax validity is not source existence or scientific credibility.
- Add a Persian usage guide and regression tests.

## 1.4.0 — Research retrieval baseline (merged)
- Add deterministic offline BM25 retrieval over source metadata and linked research claims.
- Support source-type and verification-status filters, Persian character normalization, stable ranking, and JSON output.
- Document that lexical retrieval is not embedding-based semantic understanding.
- CI passed on Python 3.11 and 3.12; merged into main.

## 1.3.0 — Project reference pack governance (merged)
- Add a machine-readable manifest for the authoritative ChatGPT Project reference files.
- Add governance rules for pack versioning, precedence, updates, and session handoff.
- Add a local Project Pack Doctor to validate manifest structure, paths, versions, required files, and UTF-8 readability.
- Add unit tests and CI validation for the reference pack.
- Clarify that repository validation does not inspect or synchronize files already uploaded to a ChatGPT Project.

## 1.2.1 — MCP discovery and metadata compliance (merged)
- Implement the required `server/discover` RPC for the 2026-07-28 stateless protocol.
- Advertise supported protocol versions and the tools capability; include cache hints and server identity metadata.
- Stamp server identity metadata on tool, ping, discovery, and error responses.
- Add regression tests for discovery metadata and update the API contract and Doctor documentation.
- Reject client notifications unsupported by the current Streamable HTTP core protocol.
- Merged into `main`; post-merge CI succeeded. The PR validation reported 79 tests passing on Python 3.11 and 3.12.

## 1.2.0 — MCP Streamable HTTP bridge (merged)
- Add a stateless `/mcp` endpoint using MCP protocol version `2026-07-28` alongside the existing REST API.
- Expose three tools: service health, workflow validation, and allow-listed workflow execution.
- Require bearer authentication, validate MCP protocol and method/name headers against the JSON-RPC body, and reject untrusted browser origins.
- Mark workflow execution as a modifying/destructive tool; expose read-only hints for health and validation.
- Extend host adapter tests and Doctor/CI coverage for the MCP contract.
- Merged into `main`; deployment and destination-client verification remain external operational tasks.

## 1.1.0 — Hosted execution adapter (merged)
- Add bearer-authenticated HTTP endpoints for health, workflow validation, and allow-listed workflow execution.
- Bind to localhost by default; require an explicit acknowledgement for non-loopback binding and document TLS reverse-proxy requirements.
- Add request, step, upload, and artifact limits; isolate uploaded JSON inputs in temporary request directories.
- Preserve a private persistent workspace and serialize runs to avoid concurrent access conflicts.
- Add an OpenAPI 3.1 contract, Persian setup/security documentation, and HTTP integration tests.
- Merged into `main`; source code does not deploy itself or connect ChatGPT automatically.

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
