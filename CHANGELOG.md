# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the package follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-02

### Changed

- The licence is now MPL-2.0. It was AGPL-3.0. Version 0.1.0 stays under the
  AGPL-3.0 it was published with.

Nothing about how Mercury counts or reports has changed.

## [0.1.0] - 2026-11-28

### Added

- `performance_monitor()`: counts the round trips of a `with` block and fails it
  on a repeated query, an exact duplicate, or a limit the test wrote.
- `MERCURY_PERFORMANCE_TESTING`, read from settings, the test file and the call.
- Round-trip cost from `round_trip_ms`.
- `manage.py mercury`, which runs only the performance tests.
- A Markdown report of the run, from `report_file` or `--output`.

This is a rebuild. It shares no code and no interface with the earlier
`django-mercury-performance` package.
