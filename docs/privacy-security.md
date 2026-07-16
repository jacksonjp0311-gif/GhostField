# Privacy and Security

Ghostfield processes camera data. Treat every deployment as a sensitive-data system even when it runs on a workbench.

## Default posture

- Bind to loopback only.
- Store data under a local runtime directory.
- Do not upload frames, events, or telemetry.
- Do not perform face recognition or biometric identification.
- Keep evidence snapshots optional.
- Make retention explicit.

## Deployment checklist

- Confirm that everyone who may be observed has appropriate notice and consent.
- Review local recording, workplace, tenancy, and biometric laws.
- Aim cameras only at the intended workspace.
- Use the minimum retention period required for the task.
- Protect the host account and runtime directory.
- Put authentication and TLS in front of any non-loopback deployment.
- Do not use the development server as an internet-facing surveillance service.
- Document who may query or export the event store.

## Threat model

Relevant threats include:

- unauthorized network access to the dashboard or API
- theft of the SQLite database or evidence directory
- malicious video files targeting media decoders
- poisoned or untrusted model files
- mistaken identity continuity
- misuse of observations for monitoring people
- denial of service through high-resolution or high-frame-rate input

## Model supply chain

When adding a model:

- verify its source and license
- record a checksum
- pin the model version
- isolate preprocessing and decoding logic
- test malformed inputs
- never execute arbitrary code from model repositories

## Incident response

Stop the process, preserve relevant logs, copy the database and evidence directory read-only, document the host and version, rotate any reverse-proxy credentials, and disclose security issues according to `SECURITY.md`.
