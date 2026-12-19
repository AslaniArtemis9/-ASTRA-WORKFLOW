# ASTRA WORKFLOW

**A modular, hybrid workflow framework for research, reasoning, engineering, and quality control.**

ASTRA does not alter an AI model's weights, hidden capabilities, or system permissions. It provides explicit operating protocols, structured records, deterministic local tools, and repeatable quality checks for use with an AI assistant and ordinary development tools.

## Architecture

- **CORE** — problem decomposition, assumptions, alternatives, constraints, and decisions.
- **KNOWLEDGE** — cross-disciplinary knowledge organization.
- **RESEARCH** — source registry, claim ledger, evidence synthesis, and research reports.
- **REASONING** — structured multi-criteria decisions, assumption flags, and sensitivity analysis.
- **ENGINEERING** — project, issue, and change registers with workspace validation.
- **QUALITY** — validation, claim audits, uncertainty checks, and independent review.
- **CENTRAL MEMORY** — project registry, decisions, tasks, and research records.

## Implemented modules

| Module | Current capability |
|---|---|
| Research Engine (v0.4) | Register sources and claims, validate references, generate Markdown reports, and track metadata completeness. |
| Reasoning Engine (v0.5) | Validate decision cases, normalize criterion weights, score alternatives, account for maximize/minimize criteria, flag high-impact assumptions, and run weight-sensitivity scenarios. |
| Engineering Engine (v0.6) | Register projects, issues, and changes; validate record structure, unique identifiers, and project references; generate Markdown engineering reports. |

All Python tools use the standard library only. No third-party package is required.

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

## Documentation

- [Persian core engine](ENGINE/CORE_ENGINE_FA.md)
- [Persian operating protocol](ENGINE/OPERATING_PROTOCOL_FA.md)
- [Research Engine protocol](ENGINE/RESEARCH/RESEARCH_PROTOCOL_FA.md)
- [Reasoning Engine guide](ENGINE/REASONING/README_FA.md)
- [Reasoning protocol](ENGINE/REASONING/REASONING_PROTOCOL_FA.md)
- [Decision data model](ENGINE/REASONING/DECISION_MODEL_FA.md)
- [Engineering Engine protocol](ENGINE/ENGINEERING/ENGINEERING_PROTOCOL_FA.md)
- [Decision record template](MEMORY/DECISIONS/DECISION_RECORD_TEMPLATE.md)
- [Roadmap](NEXT_STEPS.md)
- [Security policy](SECURITY.md)

## Important interpretation limits

ASTRA is decision support, not an autonomous authority. Research metadata scores are not credibility scores. Reasoning scores are not probabilities, objective truth values, or forecasts. The weighted-sum method is compensatory; it does not automatically enforce hard constraints. The Engineering Engine validates supplied records and references; it does not independently verify code quality, deployment, or issue resolution. Inputs, assumptions, safety implications, and real-world consequences require independent human review.

## Privacy and security

Do not commit passwords, API keys, access tokens, private messages, personal records, or confidential research data. Treat all content in this public repository as public.

## License

No license has been assigned. Unless a license is added, standard copyright applies and reuse is not automatically permitted.
