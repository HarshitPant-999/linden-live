# Contributing to Linden Live

For a first change, use the example documents and a disposable VM. Keep private documents, machine identifiers and credentials out of screenshots, logs and test fixtures.

## Fast checks

After preparing the two app bundles as described in the [build guide](README.md#build-and-verify), run the following from the repository root.

```sh
python3 -m unittest discover -s tests -v
node tests/warren.mjs
```

Changes to session commands need tests for rejection, cancellation, approval and execution failure. Every command must have fixed arguments and an explicit effect description. Preserve the separation between document text and executable actions.

For integration changes, update the app commit pins together, review upstream notices and run the browser checks. When changing the kernel, package snapshot, bootloader or initramfs, compare both ISO builds and test both firmware paths. Include the firmware mode, architecture and exact failing step in bug reports. Redact logs before sharing them.

Report a suspected privacy issue privately through the maintainer's GitHub security reporting channel if enabled. Keep personal data and sensitive reproductions out of public issues.
