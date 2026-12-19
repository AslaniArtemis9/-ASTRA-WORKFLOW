# ASTRA WORKFLOW

**A modular, hybrid workflow framework for research, reasoning, engineering, and quality control.**

ASTRA does not alter an AI model's weights, hidden capabilities, or system permissions. It provides explicit operating protocols, structured records, deterministic local tools, and repeatable quality checks for use with an AI assistant and ordinary development tools.

## Architecture

- **CORE** — problem decomposition, assumptions, alternatives, constraints, and decisions.
- **KNOWLEDGE** — cross-disciplinary knowledge organization.
- **RESEARCH** — source registry, claim ledger, evidence synthesis, and research reports.
- **REASONING** — structured multi-criteria decisions, assumption flags, and sensitivity analysis.
- **ENGINEERING** — project, issue, and change registers with workspace validation.
- **CENTRAL MEMORY** — persistent local SQLite store for projects, decisions, notes, assumptions, research records, and tasks.
- **ORCHESTRATION** — allow-listed coordination of Research, Reasoning, Engineering, and Memory operations from JSON workflows.
- **QUALITY** — deterministic execution audits, required-engine coverage, integrity checks, and human-review enforcement.

## Implemented modules

| Module | Current capability |
|---|---|
| Research Engine (v0.4) | Register sources and claims, validate references, generate Markdown reports, and track metadata completeness. |
| Reasoning Engine (v0.5) | Validate decision cases, normalize criterion weights, score alternatives, account for maximize/minimize criteria, flag high-impact assumptions, and run weight-sensitivity scenarios. |
| Engineering Engine (v0.6) | Register projects, issues, and changes; validate record structure, unique identifiers, and project references; generate Markdown engineering reports. |
| Workflow Orchestrator (v0.7) | Run ordered, allow-listed operations across Research, Reasoning, Engineering, and Memory; validate manifests and paths; record per-step status, duration, failures, and output artifacts. |
| Central Memory Engine (v0.8) | Store projects, typed knowledge records, and tasks in SQLite; enforce primary/foreign keys and schema constraints; search records and validate database integrity. |
| Quality Gate (v0.9) | Audit workflow execution summaries, step states, required-engine coverage, duplicate IDs, timestamps, and human-review flags; produce PASS/WARN/FAIL reports. |
| Release utilities (v1.0) | Back up and restore SQLite memory with validation and explicit overwrite protection; diagnose Python runtime, required files, imports, workflow manifest, and initialized stores. |
| Hosted/MCP Adapter (v1.2.1) | Expose a bearer-authenticated REST API and stateless MCP Streamable HTTP endpoint with server discovery, identity metadata, health, validation, and allow-listed workflow execution tools. |

All Python tools use the standard library only. No third-party package is required.

## Hosted execution and MCP bridge (v1.2)

The optional service in [HOSTED_ADAPTER/README_FA.md](HOSTED_ADAPTER/README_FA.md) exposes the local workflow engines through a restricted REST API and an MCP Streamable HTTP endpoint at `/mcp`. It binds to localhost by default and requires bearer authentication. Remote deployment requires HTTPS, secret management, network controls, and an eligible MCP client/account. The source code does not deploy itself or connect ChatGPT automatically.

## Quick start

### Run the tests

```bash
python -m unittest discover -s TESTS -v
```

### Research Engine

```bash
python TOOLS/research_cli.py init --workspace ./astra_workspace
python TOOLS/research_cli.py add-source --workspace ./astra_workspace --input source.json
python TOOLS/research_cli.py add-claim --workspace ./astra_workspace --input claim.json
python TOOLS/research_cli.py report --workspace ./astra_workspace --output research-report.md
```

### Reasoning Engine

```bash
python TOOLS/reasoning_cli.py validate --input EXAMPLES/decision_case.example.json
python TOOLS/reasoning_cli.py analyze --input EXAMPLES/decision_case.example.json --output decision-report.md --json-output decision-result.json
```

### Engineering Engine

```bash
python TOOLS/engineering_cli.py --workspace ./astra_workspace init
python TOOLS/engineering_cli.py --workspace ./astra_workspace add-project --input EXAMPLES/engineering_project.example.json
python TOOLS/engineering_cli.py --workspace ./astra_workspace add-issue --input EXAMPLES/engineering_issue.example.json
python TOOLS/engineering_cli.py --workspace ./astra_workspace validate
python TOOLS/engineering_cli.py --workspace ./astra_workspace report --output engineering-report.md
```

The example issue belongs to the example project ID ASTRA-06. Add the example project before adding the example issue.

### Central Memory Engine

Initialize the local database, register a project, add knowledge records and tasks, search, validate, and generate a report:

```bash
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory init
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory add-project --input EXAMPLES/memory_project.example.json
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory add-record --input EXAMPLES/memory_record.example.json
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory add-task --input EXAMPLES/memory_task.example.json
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory search --query traceability
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory validate
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory report --output memory-report.md
```

The example project and record IDs are fixed. Use a fresh workspace or remove its database before repeating the example.

### Quality Gate

The workflow report contains an automatic quality audit. You can also run the gate independently:

```bash
python TOOLS/quality_cli.py --input EXAMPLES/workflow-run.json --output quality-report.md --json-output quality-result.json --require-engine research --require-engine reasoning --require-engine engineering --require-engine memory
```

Exit codes: 0 = PASS/WARN, 1 = FAIL, 2 = input/runtime error. PASS indicates that configured process checks passed; it does not prove that the underlying research or decisions are correct.

### Workflow Orchestrator

Validate and run the sample multi-engine workflow:

```bash
python TOOLS/workflow_cli.py validate --manifest EXAMPLES/workflow.example.json
python TOOLS/workflow_cli.py run --manifest EXAMPLES/workflow.example.json --report workflow-run.json
```

The manifest uses only registered engine operations; it cannot execute arbitrary shell commands. Input paths are relative to the manifest directory, while generated artifacts are written beneath the configured workspace. The sample workflow creates `EXAMPLES/astra_workspace`; use a fresh workspace or remove that generated directory before repeating the demo.

## v1.0 operational checks

Run the local installation diagnostic with `python TOOLS/doctor_cli.py`. It checks Python 3.11+, required repository files, module imports, workflow manifest integrity, and initialized data stores. Uninitialized stores are reported as warnings rather than failures.

Central Memory supports validated backup and guarded restore:

```bash
python TOOLS/memory_cli.py --workspace ./astra_workspace/memory backup --output ./astra-memory-backup.sqlite3
python TOOLS/memory_cli.py --workspace ./restored-memory restore --input ./astra-memory-backup.sqlite3
python TOOLS/memory_cli.py --workspace ./restored-memory validate
```

Replacing an existing database requires the explicit `--overwrite` option. Store backups outside this public repository.

## Hosted Execution Adapter (v1.1)

The optional single-tenant API adapter is documented in [HOSTED_ADAPTER/README_FA.md](HOSTED_ADAPTER/README_FA.md). It supports health checks, manifest validation, and authenticated execution of allow-listed workflows. It binds to localhost by default, uses a bearer token from the environment, limits request sizes and uploaded JSON inputs, and preserves one private workspace. Deploy behind a TLS reverse proxy before remote use. The [OpenAPI contract](HOSTED_ADAPTER/openapi.json) is a starting point for a later tool integration; it is not itself a live ChatGPT connection.

## Documentation

- [Persian getting-started guide](GETTING_STARTED_FA.md)
- [ChatGPT Project instructions](ASTRA_PROJECT_INSTRUCTIONS_FA.md)
- [Persian core engine](ENGINE/CORE_ENGINE_FA.md)
- [Persian operating protocol](ENGINE/OPERATING_PROTOCOL_FA.md)
- [Research Engine protocol](ENGINE/RESEARCH/RESEARCH_PROTOCOL_FA.md)
- [Reasoning Engine guide](ENGINE/REASONING/README_FA.md)
- [Reasoning protocol](ENGINE/REASONING/REASONING_PROTOCOL_FA.md)
- [Decision data model](ENGINE/REASONING/DECISION_MODEL_FA.md)
- [Engineering Engine protocol](ENGINE/ENGINEERING/ENGINEERING_PROTOCOL_FA.md)
- [Workflow Orchestrator protocol](ENGINE/WORKFLOW/WORKFLOW_ORCHESTRATOR_FA.md)
- [Central Memory protocol](ENGINE/MEMORY/CENTRAL_MEMORY_PROTOCOL_FA.md)
- [Quality Gate protocol](ENGINE/QUALITY/QUALITY_GATE_PROTOCOL_FA.md)
- [Decision record template](MEMORY/DECISIONS/DECISION_RECORD_TEMPLATE.md)
- [Roadmap](NEXT_STEPS.md)
- [Changelog](CHANGELOG.md)
- [Security policy](SECURITY.md)

## Important integration boundary

ASTRA is a modular Python workflow framework, not an autonomous agent and it does not change model weights. Adding files to a ChatGPT Project provides context and instructions; it does not execute this repository's Python code. Version 1.1 adds an optional authenticated HTTP adapter for allow-listed workflow execution. The adapter source is included, but this repository does not provide a deployed public endpoint or an automatic ChatGPT connection. Central Memory remains an explicit SQLite store and does not automatically ingest ChatGPT conversations.

## Important interpretation limits

ASTRA is decision support, not an autonomous authority. Research metadata scores are not credibility scores. Reasoning scores are not probabilities, objective truth values, or forecasts. The weighted-sum method is compensatory; it does not automatically enforce hard constraints. The Engineering Engine validates supplied records and references; it does not independently verify code quality, deployment, or issue resolution. The Workflow Orchestrator runs only its explicit allow-list and coordinates local Python modules; it is not a hosted service and does not connect ChatGPT automatically. The Quality Gate audits process metadata and execution structure only; it does not certify scientific validity, code correctness, or real-world suitability. Central Memory is an explicit local SQLite database, not the ChatGPT account memory system; it does not automatically read conversations. Inputs, assumptions, safety implications, and real-world consequences require independent human review.

## Privacy and security

Do not commit passwords, API keys, access tokens, private messages, personal records, or confidential research data. Treat all content in this public repository as public.

## License

No license has been assigned. Unless a license is added, standard copyright applies and reuse is not automatically permitted.
