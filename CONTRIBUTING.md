# Contributing

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
pytest
ruff check .
```

## Contribution principles

- Preserve honest capability boundaries.
- Add tests for state transitions and identity behavior.
- Keep model weights out of normal pull requests.
- Document model licenses and checksums.
- Do not add cloud telemetry by default.
- Treat privacy and retention changes as security-relevant.
- Keep detector-specific logic behind the detector contract.

## Pull requests

Include the motivation, observable behavior, tests, and any schema or privacy implications. UI changes should include a screenshot. Detector changes should include evaluation results, not only a successful demo.
