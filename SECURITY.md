# Security Policy

## Scope

ASTRA is not a security boundary. Version 1.1 includes an optional single-tenant HTTP adapter, but the repository does not operate a hosted endpoint, provide account-level access control, or encrypt workspace data at rest.

## Protect sensitive data

Do not commit credentials, API tokens, passwords, private correspondence, personal records, confidential research, local SQLite databases, or database backups. This repository is public; treat every committed file as public.

Local workspace, generated reports, SQLite databases, temporary files, and common backup artifacts are ignored by .gitignore. This is a convenience, not a guarantee. Review git status and inspect staged files before every commit.

## SQLite memory and backups

Central Memory stores project records, tasks, decisions, and notes in a local SQLite database. Backups contain the same information as the source database and must be protected accordingly. Store backups in a private location outside the public repository. Do not restore while another process is writing to the database. Restore refuses to replace an existing database unless the explicit --overwrite option is supplied.

## Incident handling

Rotate any secret accidentally published. Report security issues privately to the repository owner rather than posting exploit details publicly.

## Limitations

The allow-listed workflow runner avoids arbitrary shell-command execution through workflow manifests, but ASTRA is not a sandbox for untrusted Python code. Only run repository code you have reviewed and trust. Users remain responsible for reviewing generated output, securing their execution environment, and protecting their data.


## Hosted adapter

The adapter binds to loopback by default and requires an environment-provided bearer token of at least 32 characters. Do not expose its plain HTTP listener directly to the Internet. Remote deployment requires a TLS reverse proxy, firewall policy, secret manager, monitoring, and a private workspace outside the repository. The initial adapter is single-tenant and serializes workflow execution in one workspace; it is not a sandbox for untrusted Python code. Uploaded request files are limited JSON objects and are removed after the request, while engine data and generated outputs remain in the configured private workspace.
