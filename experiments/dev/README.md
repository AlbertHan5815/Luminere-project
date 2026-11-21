# Development dialogues for gate v2

`d01.json` … `d05.json` are byte-for-byte copies of the five coding dialogues from the archived mixed-scenario pilot (`../archive/mixed_v3/dialogues/`). They are the only data used to design and tune the v2 gate rules.

The earlier pilot had already replayed and inspected these dialogues; its error examples came from d01. They are therefore not suitable as test data for v2, which is why they serve as development data. The programming-only test corpus (`../dialogues/p01.json` … `p20.json`) is never read while v2 is designed or tuned.

Every tuning grid point is logged in `tuning_log.csv`. The selected configuration is frozen in `../PREREGISTRATION.md` before any test replay.
