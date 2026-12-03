# Issues

Open limitations. Each one stops with exit 2 or is documented in the README; none of them loses data without saying so, except where noted.

- [ ] Inline elements other than `x` and `ph` (1.2) or `ph` (2.0) are rejected, so an XLIFF file that uses `g`, `pc`, or `sc`/`ec` cannot be converted at all.
- [ ] A 1.2 `<ph>` that holds native code (for example `<ph id="1">&lt;b&gt;</ph>`) is rejected with exit 2, so files from CAT tools that store code inside `<ph>` cannot be converted.
- [ ] Attributes other than `id`, `state`, and `source-language`/`target-language` are not kept. A `context-group`, `resname`, or placeholder `ctype`/`equiv` is lost on the round trip (documented in the README).
- [ ] Converting 1.2 to 2.0 copies `state` verbatim, so a 1.2 state such as `needs-translation` lands in a 2.0 file where only `initial`, `translated`, `reviewed`, and `final` are valid.
- [ ] 2.0 has no `<x>` element, so `{x:N}` tokens are written as `<ph id="N"/>` in 2.0 output and come back as `{ph:N}`.
- [ ] File boundaries are not kept: units from every `<file>` (1.2 or 2.0) are merged and written back into one `<file>`, and the 1.2 `original` names are replaced by `converted`. A 1.2 document whose files have different languages is rejected with exit 2.
- [ ] A unit with a `state` but no `target` is written as 1.2 with an empty `<target state="...">`, since 1.2 stores `state` on `<target>`. Read back, the target is `""` instead of absent (both count as missing).
- [ ] XLIFF 2.0 units with several segments or with `<ignorable>` are rejected with exit 2.
- [ ] XLIFF 2.1 files (`version="2.1"`, 2.0 namespace) are rejected with `only XLIFF 1.2 and 2.0 documents are supported`.
