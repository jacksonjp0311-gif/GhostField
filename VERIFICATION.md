# Verification Report

Verification date: 2026-07-15

Executed against the packaged source in this repository:

```text
python -m compileall -q src tests                 PASS
ruff check .                                      PASS
pytest                                            PASS (5 tests)
python scripts/smoke_test.py                      PASS
installed CLI synthetic server health endpoint   PASS
installed CLI status endpoint                     PASS
installed CLI evidence-first query endpoint       PASS
wheel build                                       PASS
```

Synthetic smoke result at verification time:

```text
frames: 12
active_entities: 3
entities: 3
events: 9
```

The live server verification observed a running `synthetic-lab` source, generated named entities and transitions, and returned an evidence-backed answer from `/api/query`.

This report verifies the bootstrap implementation and test scenarios. It is not a certification of accuracy for arbitrary cameras, environments, detectors, or legal use cases.
