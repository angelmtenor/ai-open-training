# Security

This repository is a training course. The labs are meant to run on your own machine and are not
hardened for production unless a module says so.

- **Never commit secrets.** Keys go in a local `.env` file (gitignored); every lab ships a
  `.env.example`. The pre-commit hooks run `gitleaks` to catch mistakes.
- **Found a vulnerability or a leaked secret in this repo?** Please report it privately through
  GitHub's *Security → Report a vulnerability* instead of opening a public issue.
