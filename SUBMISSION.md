# Draft submission: QNX BootCheck

**Status:** Prepared locally. Not registered, submitted, or awarded.

**Category:** Developer Tooling & Host Tools

**Tagline:** Explain QNX boot configuration mistakes before building an image.

## Inspiration

A boot configuration can look like a shell script without behaving like one. Small errors in kernel selection, command availability, or runtime-linker setup are harder to investigate after an image has already been deployed. We wanted a small, inspectable preflight check that makes those assumptions visible to an engineer.

## What it does

BootCheck reads a QNX 8.0 bootable-image buildfile without executing it. It emits line-numbered findings and an ordered command-resolution timeline. It distinguishes internal boot commands from external executables, resolves declared symbolic links, and checks availability at the moment each command is reached. It reports unsupported constructs as incomplete analysis rather than silently presenting a clean bill of health.

## How it was built

A dependency-free Python parser and analyzer, developed with OpenAI Codex assistance using public QNX documentation. The repository includes two original synthetic buildfiles and 25 automated tests, including 1,000 malformed-input cases. The runnable artifact is a host-side command-line tool; it does not run inside QNX.

## Demonstrated result

The defective fixture exposes six distinct diagnostic categories: an obsolete kernel name, unresolved executable declaration, missing runtime-linker path, foreground-shell risk, unsupported shell operators, and cyclic symlinks. The healthy fixture produces no findings from the implemented subset. Neither result is a claim of real target-boot success.

## Challenges and limitations

The important distinction is between an error and missing evidence. A command can be absent from the image declaration but available on a mounted filesystem, so that condition is a warning. The tool cannot infer dynamic linking from filenames alone. It also does not expand every buildfile grammar feature. The README records these limits and the exact validation environment.

## What is next

Validate the parser against licensed QNX `mkifs` output and representative BSP buildfiles, then add ELF dependency checks and more complete image-layout semantics. These features are not implemented or claimed in this version.

## Judge reproduction

```sh
python3 -m unittest discover -s tests -v
python3 bootcheck.py examples/broken.bld --lang en
python3 bootcheck.py examples/working.bld --lang en
```

Host tested: macOS, Python 3.14.7. Target format: QNX SDP 8.0 `mkifs` bootable-image buildfile. No cross-compiler is used because the deliverable is a host analysis tool.

## Remaining submission fields

- Public repository URL: pending account selection and publication.
- Public YouTube demonstration URL: pending recording and upload.
- Entrant profile and registration: pending authenticated Devpost session.
- AI-assisted submission eligibility: no explicit AI-use clause was located; disclose assistance and obtain organizer clarification if required.

Do not describe this draft as an accepted entry or a prize payment.
