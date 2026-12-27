# Contributing to Cloudflare_IP_Scanner

Contributions are welcome. Keep changes focused, preserve existing CLI flags and behavior unless discussed first, and ensure commits are signed with GPG when possible.

## Development setup

Prerequisites: Python 3.10+.

```bash
pip install -r requirements.txt
```

## Verify changes

Run the repository checks before opening a pull request:

```bash
python -m unittest discover -s tests -v
```

## Pull request guidelines

1. Create a feature or fix branch from the default branch.
2. Keep each pull request scoped to one clear change.
3. Update `README.md` or relevant documentation when behavior or flags change.
4. Never commit credentials, tokens, private keys, or personal data.
