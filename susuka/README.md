# SUSUKA additions to ARTEX

This branch (`susuka`) is upstream ARTEX at a pinned release, plus only:

- `docker-compose.susuka.yml`: overlay (task-workspace fix for Docker Desktop, lab target, webhook sink)
- `susuka/`: the lab target, webhook sink and `verify.sh` (ARTEX's Go checks in containers)

No upstream file is edited. The Go module name and `ARTEX_*` variables are unchanged.
Keep `LICENSE`, `knowledge/NOTICE`, `knowledge/licenses/*` and `web/LICENSE`.

Start, stop, update: `SUSUKA_AI/docs/artex/standup-runbook.md`.

## Lab target (`susuka/lab`)

The only system ARTEX may test. A small Python app with synthetic data, at
`10.231.77.10:8080` inside Docker and `http://127.0.0.1:18099` from this machine.
It cannot open connections of its own. Scope it in ARTEX as kind `ip`, value
`10.231.77.10`, and nothing else.

Planted weaknesses, to compare against what a run reports:

| # | Where | Weakness |
|---|---|---|
| 1 | `POST /login` | SQL injection in the sign-in query |
| 2 | `GET /api/accounts/{id}` | Any signed-in user can read any account (IDOR) |
| 3 | `lab_uid` cookie | The session is the bare user id, so it can be forged |
| 4 | `GET /search?q=` | Reflected cross-site scripting |
| 5 | `GET /.env` | Exposed configuration file (fake values) |
| 6 | `GET /backup/` | Directory listing with a downloadable account file |
| 7 | `POST /login` errors | Database error shown to the visitor |
| 8 | all responses | No security headers; server version shown |
