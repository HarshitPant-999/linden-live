# Linden Live

**An offline Debian desktop for reading, finding evidence and comparing ideas.**

Linden Live is an experimental x86-64 live system. Its GTK desktop opens directly into a local assistant. It runs from memory, with Xfwm4 for window management, Thunar for files and Xfce Terminal for a shell.

**0.1 alpha · VM testing only · unsigned · no installer.** The session has no persistence. Powering off discards notes, settings, reading progress and research trails. Keep the original copies of your documents.

## A five-minute tour

1. In **Assistant**, ask *How do trees cool a city?* Open **Library** and compare the answer with the citations in `Field-notes.md`.
2. Select **Summarize** to pull out up to three representative passages in document order. Create a note of your own, then ask about it.
3. Ask *Keep the screen awake*. Read the proposed effect and exact command. Cancel is the default. **Allow once** applies just that change. Ask *Enable screen saver* to restore the five-minute timer.
4. In **Still Reader**, open *The Last Ferry* or choose a local book. In **Warren**, explore the example research trail or start one about neighbourhood shade. New searches use the live document library. Compare branches and record a decision.
5. Press **Alt+Tab** to switch windows. **System** shows session information and all available setting changes.

| Request | Effect |
| --- | --- |
| System status | Shows memory, processor count and uptime |
| Turn on night light / Restore colours | Changes display gamma if supported by the driver |
| Keep screen awake / Enable screen saver | Changes the X screen saver timeout |
| Use left handed mouse / Reset mouse | Changes the pointer button map |

The assistant recognizes a limited set of phrases and paraphrases. Actions have fixed argument lists, run as the live user and require individual confirmation. The assistant has no shell interpreter or package installation capability. The separate terminal provides ordinary user access.

## How the assistant works

A bundled English [Potion 8M](https://huggingface.co/minishlab/potion-base-8M) embedding model from Still Reader represents passages and queries as 256-dimensional vectors. Ranking combines semantic similarity with keyword matches. Summaries select source passages close to the document's average vector while penalizing repetition. This is an extractive assistant. It quotes text and cites files, and has no generative chat model or remote inference service.

The index covers visible, regular UTF-8 TXT, Markdown and text-layer PDF files directly in the live user's Documents folder. Use **Library → Import** to copy a file or **Refresh** after adding files in Thunar. The desktop skips symlinks. Limits are 80 files, 8 MiB per file, the first 40 PDF pages, 120,000 bytes of extracted text, 240 passages per file and 2,400 passages overall. Scanned pages need their own text layer. Search may miss information outside these limits.

## Run in a disposable VM

A passing [Linden Live ISO workflow](https://github.com/HarshitPant-999/linden-live/actions/workflows/live.yml) produces the `linden-live-amd64` artifact. Extract the ISO and checksum together. For a local build, the files are in `out/`. Run the following from the directory containing the ISO.

```sh
sha256sum -c linden-live-amd64.iso.sha256
qemu-system-x86_64 -m 3072 -smp 2 -boot d -cdrom linden-live-amd64.iso -nic none -vga std
```

Use an x86-64 VM with at least 3 GiB RAM, BIOS or UEFI with Secure Boot disabled, standard VGA, no network adapter and no virtual hard disk. Select **Offline desktop**. The default entry logs startup to the serial console. **Diagnostics** shows verbose boot messages on the display. Hardware support is intentionally limited to selected virtual devices.

For an optional read-only library, append the following QEMU argument with the path of a dedicated folder containing only files you want to share.

```sh
-virtfs local,path=/absolute/path/to/reading,mount_tag=linden-docs,security_model=none,readonly=on
```

In GRUB, press **e** and append `linden.share=1` to the line beginning with `linux`. Boot with **Ctrl+X**. The folder appears at `/media/Library`. Any process in that VM may read the shared folder. Only documents copied into Documents enter the search index.

## Privacy boundaries

- The startup script brings up loopback only. It does not mount host disks, copy host user profiles or provision cloud credentials.
- Still Reader and Warren run in Firefox on separate loopback origins. Warren's document interface checks host and origin. The hosted Warren backend, external source scan and ChatGPT integration are absent from this edition.
- This is a single-user session. Local applications share a user identity. The loopback checks do not protect against other code running as that user. Use trusted documents and a disposable, disconnected VM. Host swap, crash dumps and VM snapshots can retain guest memory.
- The image has no security update service. Rebuild against reviewed inputs before testing newer components. The checksum checks file integrity. It does not authenticate the publisher.

## Build and verify

Build on a Linux amd64 host with Git, Node.js 24.19.0, npm, Python 3.11 or later, Docker, Chrome, curl, QEMU and OVMF. Build-time downloads require internet access. The live session requires none.

```sh
./build/fetch-apps.sh
./integrations/prepare.sh
./ci/test-apps.sh
./ci/container.sh
python3 ci/boot.py
python3 ci/boot.py --uefi
```

The [workflow](.github/workflows/live.yml) runs on main, pull requests, version tags and manual dispatch. It pins both app commits and their lockfiles, checks the model hashes, rebuilds the two app bundles and compares their file hashes. The build container uses a Debian Bookworm image digest and [Debian archive snapshots](https://snapshot.debian.org/) dated 2026-12-20. Package signature checks remain enabled.

The assembly scripts order the initramfs entries, normalize timestamps and ownership, generate an EFI filesystem and write BIOS and UEFI GRUB boot entries. CI assembles two images using the same installed toolchain and requires a byte-for-byte match. This checks repeatability in one environment. Reproducibility across independent hosts still needs verification.

CI checks the boot catalogue and file manifest, then runs a diskless QEMU guest in each firmware mode. The readiness signal requires a mapped GTK window and a successful document search as UID 1000. Serial logs and screenshots are separate from the verified image artifact. A local image built against different installed Debian packages or Firefox will have a different checksum.

## Project layout

| Path | Purpose |
| --- | --- |
| [desktop](desktop/) | GTK session, permission controls, search engine and local app servers |
| [integrations](integrations/) | Pinned Still Reader build and Warren session adapter |
| [build](build/) | Live init, Debian runtime selection, initramfs, EFI and ISO assembly |
| [ci](ci/) | Container setup, browser checks, media inspection and boot tests |
| [tests](tests/) | Search, local HTTP, approval and research trail tests |

See [Contributing](CONTRIBUTING.md) for the test loop and [Third-party software](THIRD_PARTY.md) for component licenses. The [MIT license](LICENSE) covers original Linden code.
