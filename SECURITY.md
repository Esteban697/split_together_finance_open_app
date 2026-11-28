# Security policy

SplitTogether is a personal open-source project for private expense tracking. It stores group expense data and integration links; it never stores payment credentials.

## Reporting a vulnerability

Please use GitHub's **private vulnerability reporting** (Security tab → *Report a vulnerability*) instead of opening a public issue. Include steps to reproduce and the affected version or commit.

## Scope

In scope:

- Authentication and authorization flaws (group isolation, IDOR/BOLA)
- Split/balance calculation errors that could misstate what someone owes
- Secret exposure, injection, SSRF or unsafe file handling
- Telegram integration identity/linking flaws

Out of scope:

- Issues in third-party services (Firebase/Google Cloud, Neon, Telegram)
- Vulnerabilities requiring a compromised device or mailbox

## Expectations

- Settlement records describe transfers made outside the app; SplitTogether never moves money.
- Secrets belong in environment variables / a secret manager, never in the repository.
- Receipt images, when supported, are private and served through short-lived signed URLs.
