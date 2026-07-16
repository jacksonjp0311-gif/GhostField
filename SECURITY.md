# Security Policy

## Supported versions

Ghostfield is pre-1.0. Security fixes are applied to the latest release on the default branch.

## Reporting a vulnerability

Do not open a public issue containing an exploit, private camera data, credentials, or a vulnerable deployment address. Contact the repository owner privately with:

- affected version and commit
- operating system and Python version
- minimal reproduction
- impact assessment
- whether the issue is already public

Expect an acknowledgement before public disclosure. No guaranteed response time is promised for this independent project.

## Deployment warning

The bundled server has no authentication. Its safe default is loopback-only. Non-loopback deployment requires an authenticated TLS reverse proxy, firewall policy, retention plan, and legal/privacy review.
