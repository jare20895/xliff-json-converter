# Backlog

- [x] XLIFF 2.0 parsing and writing with `unit`/`segment` structure (single-segment units only).
- [ ] XLIFF 2.0 units with more than one `segment`, and `ignorable` elements (both rejected today).
- [ ] Map 1.2 states (for example `needs-translation`) to the four 2.0 states when converting 1.2 to 2.0.
- [ ] Support for `g`, `bpt`/`ept`, and `pc` inline elements with paired tokens, and 1.2 `<ph>` elements that hold native code.
- [x] Optional nested JSON output, grouping ids by their dotted prefix (`--nested`).
- [ ] Keep `context-group` and `resname` on the round trip.
- [x] Read every `<file>` in an XLIFF 1.2 document (files with different languages are rejected).
- [ ] Keep file boundaries and `original` names on the round trip.
- [x] Reject XLIFF 2.0 `<ignorable>` instead of dropping it (preserving it is still open, above).
- [ ] Accept XLIFF 2.1.
- [ ] Optional export to a plain key-to-string locale JSON (i18next/react-intl style).
- [ ] A JSON form of the conversion report (the plan's `--format json`).
- [ ] Switch to lxml if namespaced attribute handling becomes a problem; the plan named lxml, but v0.1.0 uses the standard library.
