# TermiCore 7.1.0 FINAL — Project Freeze

TermiCore 7.1.0 is the last planned official release of this project. The upstream project is declared **FROZEN**. No further official feature releases, maintenance releases or routine updates are planned.

## What final means

- This archive is the final official TermiCore release.
- The upstream project will not publish a planned follow-up version.
- The application remains usable as released, subject to compatibility with the host Linux distribution and Python runtime.
- Community members may maintain independent copies or forks; review applicable project permissions before redistributing modified copies.

## Final release identity

- Application: TermiCore
- Version: 7.1.0
- Release status: FINAL
- Project status: FROZEN
- Minimum Python: 3.9
- Runtime dependencies: Python standard library only

## Verify the release

```bash
sha256sum -c TermiCore-v7.1.0.sha256
python3 termicore.py --version
python3 termicore.py --about
python3 termicore.py --version-json
python3 -m unittest discover -s tests -v
```

## Important maintenance note

A frozen project does not receive future security fixes or compatibility updates. Review the source before deployment, keep backups and consider an independently maintained fork if future Linux or Python changes require updates.

Developed by Abduali.
