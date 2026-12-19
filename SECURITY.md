# Security Policy

## Scope

ASTRA is a local workflow framework. It is not a security boundary and does not provide hosted execution, account-level access control, or encryption at rest.

## Protect sensitive data

Do not commit credentials, API tokens, passwords, private correspondence, personal records, confidential research, local SQLite databases, or database backups. This repository is public; treat every committed file as public.

Local workspace, generated reports, SQLite databases, temporary files, and common backup artifacts are ignored by .gitignore. This is a convenience, not a guarantee. Review git status and inspect staged files before every commit.

## SQLite memory and backups

Central Memory stores project records, tasks, decisions, and notes in a local SQLite database. Backups contain the same information as the source database and must be protected accordingly. Store backups in a private location outside the public repository. Do not restore while another process is writing to the database. Restore refuses to replace an existing database unless the explicit --overwrite option is supplied.

## Incident handling

Rotate any secret accidentally published. Report security issues privately to the repository owner rather than posting exploit details publicly.

## Limitations

The allow-listed workflow runner avoids arbitrary shell-command execution through workflow manifests, but ASTRA is not a sandbox for untrusted Python code. Only run repository code you have reviewed and trust. Users remain responsible for reviewing generated output, securing their execution environment, and protecting their data.
