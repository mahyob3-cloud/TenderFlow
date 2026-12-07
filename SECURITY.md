# Security Policy

## Reporting a vulnerability

Please do not report security vulnerabilities in public issues. Contact the repository owner privately through GitHub to coordinate responsible disclosure. Include the affected version, impact and a reproducible description where possible.

## Current security posture

TenderFlow 0.5.0 is an early-stage application. Protected API routes require a bearer token configured through `TENDERFLOW_API_TOKEN`; the value must contain at least 32 characters. Protected routes fail closed if it is missing or too short.

The current implementation does not provide individual user accounts, role-based access control, token expiry or revocation, rate limiting, encrypted database files, attachment security, or a cryptographically tamper-evident audit ledger. Audit events are append-only through the application API, but users with direct database write access can alter the SQLite file.

## Safe use

- Do not commit API tokens, database files, confidential tenders, personal data or commercially sensitive information.
- Use HTTPS and a trusted reverse proxy for any remote deployment.
- Restrict operating-system access to the database and backups.
- Rotate the shared API token by updating the environment variable and restarting the service.
- Do not treat the shared token as individual user authentication.
- Review the deployment and threat model before using TenderFlow with sensitive or regulated procurement data.
