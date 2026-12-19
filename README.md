# ASTRA WORKFLOW

**A modular, hybrid workflow framework for research, reasoning, engineering, and quality control.**

ASTRA does not modify an AI model's weights, hidden capabilities, or system-level permissions. It provides explicit operating protocols, structured project records, evidence tracking, and repeatable quality checks that can be used with an AI assistant and ordinary local tools.

## Architecture

- **CORE** — problem decomposition, assumptions, alternatives, decisions.
- **KNOWLEDGE** — cross-disciplinary knowledge organization.
- **RESEARCH** — source registry, claim ledger, evidence synthesis, research reports.
- **ENGINEERING** — modular implementation, tests, debugging, documentation.
- **QUALITY** — claim audits, uncertainty checks, independent review.
- **CENTRAL MEMORY** — project registry, decisions, tasks, and research records.

## Repository status

- Baseline: v0.3.0 design files are being established in this repository.
- Research Engine: v0.4.0 initial implementation.
- Python runtime: standard library only; no third-party dependencies required.

## Quick start

```bash
python TOOLS/research_cli.py init --workspace ./astra_workspace
python TOOLS/research_cli.py add-source --workspace ./astra_workspace --input source.json
python TOOLS/research_cli.py add-claim --workspace ./astra_workspace --input claim.json
python TOOLS/research_cli.py report --workspace ./astra_workspace --output research-report.md
python -m unittest discover -s TESTS -v
```

See [the Persian operating protocol](ENGINE/OPERATING_PROTOCOL_FA.md) and [Research Engine guide](ENGINE/RESEARCH/RESEARCH_PROTOCOL_FA.md).

## Research integrity

ASTRA records evidence; it does not automatically prove that a source is true or authoritative. Scores are heuristic metadata-completeness indicators, not scientific validity ratings. URL reachability, peer-review status, and factual correctness must be checked independently and recorded transparently.

## Privacy and security

Do not commit passwords, API keys, access tokens, private messages, personal records, or other sensitive information. Treat public repository content as permanently public.

## License

No license has been assigned yet. Unless a license is added, standard copyright applies and reuse is not automatically permitted.
