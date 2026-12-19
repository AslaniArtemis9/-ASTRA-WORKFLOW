# ASTRA WORKFLOW

**A modular, hybrid workflow framework for research, reasoning, engineering, and quality control.**

ASTRA does not alter an AI model's weights, hidden capabilities, or system permissions. It provides explicit operating protocols, structured records, deterministic local tools, and repeatable quality checks for use with an AI assistant and ordinary development tools.

## Architecture

- **CORE** — problem decomposition, assumptions, alternatives, constraints, and decisions.
- **KNOWLEDGE** — cross-disciplinary knowledge organization.
- **RESEARCH** — source registry, claim ledger, evidence synthesis, and research reports.
- **REASONING** — structured multi-criteria decisions, assumption flags, and sensitivity analysis.
- **ENGINEERING** — modular implementation, tests, debugging, and change records.
- **QUALITY** — validation, claim audits, uncertainty checks, and independent review.
- **CENTRAL MEMORY** — project registry, decisions, tasks, and research records.

## Implemented modules

| Module | Current capability |
|---|---|
| Research Engine (v0.4) | Register sources and claims, validate references, generate Markdown reports, and track metadata completeness. |
| Reasoning Engine (v0.5) | Validate decision cases, normalize criterion weights, score alternatives, account for maximize/minimize criteria, flag high-impact assumptions, and run weight-sensitivity scenarios. |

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

Validate the included example:

```bash
python TOOLS/reasoning_cli.py validate --input EXAMPLES/decision_case.example.json
```

Create a Markdown report and machine-readable result:

```bash
python TOOLS/reasoning_cli.py analyze \
  --input EXAMPLES/decision_case.example.json \
  --output decision-report.md \
  --json-output decision-result.json
```

## Documentation

- [Persian operating protocol](ENGINE/OPERATING_PROTOCOL_FA.md)
- [Research Engine protocol](ENGINE/RESEARCH/RESEARCH_PROTOCOL_FA.md)
- [Reasoning Engine guide](ENGINE/REASONING/README_FA.md)
- [Reasoning protocol](ENGINE/REASONING/REASONING_PROTOCOL_FA.md)
- [Decision data model](ENGINE/REASONING/DECISION_MODEL_FA.md)
- [Decision record template](MEMORY/DECISIONS/DECISION_RECORD_TEMPLATE.md)
- [Roadmap](NEXT_STEPS.md)
- [Security policy](SECURITY.md)

## Important interpretation limits

ASTRA is decision support, not an autonomous authority. Research metadata scores are not credibility scores. Reasoning scores are not probabilities, objective truth values, or forecasts. The weighted-sum method is compensatory; it does not automatically enforce hard constraints. Inputs, assumptions, safety implications, and real-world consequences require independent human review.

## Privacy and security

Do not commit passwords, API keys, access tokens, private messages, personal records, or confidential research data. Treat all content in this public repository as public.

## License

No license has been assigned. Unless a license is added, standard copyright applies and reuse is not automatically permitted.
