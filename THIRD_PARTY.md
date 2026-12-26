# Third-party software

The Linden license covers the original work in this repository. Components assembled into an ISO retain their own licenses and attribution requirements.

| Component | Source and notices |
| --- | --- |
| Still Reader | [Pinned source](https://github.com/HarshitPant-999/Still-Reader/tree/951ac9094dd418997457fe0d27ab8f7ce17d290b) · MIT for original code. See the app's LICENSE, THIRD_PARTY.md and individual data, font, PDF and OCR notices. |
| Warren | [Pinned source](https://github.com/HarshitPant-999/Warren-MCP/tree/1094543ff20d314ed111e68d8f3b100126700810) · MIT for original code. The offline build adapts the canvas, storage and research code. Its license.txt, notices.txt, type directory and icon notices travel with the application. |
| Potion | [Minish Lab potion-base-8M](https://huggingface.co/minishlab/potion-base-8M) · MIT. Still packages a quantized copy and the vocabulary. The license is in still/assets/model-license.txt. |
| Debian | [Debian sources](https://sources.debian.org/) and [Debian Snapshot](https://snapshot.debian.org/). Linux, GRUB, BusyBox, X.Org, GTK, Xfce, Python, Poppler, Firefox ESR, fonts, libraries and their dependencies have individual licenses. |

CI records the installed build environment's binary and source package versions in `debian-packages.tsv`. The image file list is `root.manifest`. Upstream application dependencies are pinned by the package lockfiles at the commits above. The assembly copies selected Debian copyright files into the guest. The manifests are inventories and do not constitute a complete corresponding source archive.

Before distributing binary releases, review the complete component inventory, include the required notices and corresponding sources for the binaries actually shipped, and review upstream branding terms. This alpha has no stable binary release.
