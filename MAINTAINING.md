<!--
#
#                         __..----~~~~~~~~----..__
#                   _..-''    __..----------..__  ``-.._
#               _.-'     _.-''                ``-._   `-._
#            .-'     _.-'                          `-._   '-.
#           /__..---'                                  `---..__\
#
#
#       ___ ___  _  _ __        _____ _  _  ___ ___
#      |_ _/ _ \| \| |\ \      / /_ _| \| |/ __/ __|
#       | | (_) | .` | \ \ /\ / / | || .` | (_ \__ \
#      |___\___/|_|\_|  \_/\_/ |___|_|\_|\___|___/
#
#
#              BEYOND THE HORIZON. BEYOND THE DATA.
#                         THIS IS IONWINGS.
#
#                    https://ionwings.gr
#
#               Copyright (c) 2026 IonWings.
#                     All rights reserved.
#
-->
<!-- Keep publication steps in the order enforced by the release script so maintainers verify the source before signing. -->

[IonWings Feeder](README.md) / Maintainers

# Publishing an IonWings Feeder release

Every tracked file needs a plain purpose comment immediately after the IonWings signature. Use a hash comment in source and configuration, an XML comment in SVG and Markdown, and a PNG Comment text chunk immediately after Copyright in screenshots. The build checks these separately from the signature.

The release owner keeps the private Ground Station repository beside this checkout. Only maintainers need that repository. Use Python 3.11+, Git, GnuPG, shasum and GitHub CLI. The publisher requires a clean, GPG-signed main commit and a public destination with immutable releases enabled.

Run `python3 release.py check` after Ground Station changes. It fetches and verifies the signed main revision and exits nonzero if the Agent or deployment files differ. Review those differences. The wizard has its own fresh-install scripts and systemd service. Port relevant upstream changes explicitly. Check prompts, update policy, decoder paths, location bounds and administrator instructions when the upstream Agent changes.

1. Run `python3 release.py prepare VERSION` with the next installer version, such as a new release candidate. This updates the manifest, Agent pin, wizard and guide, then builds the package. Review all differences before signing.
2. Run `python3 release.py build`, then `python3 -B tests/test_terminal.py` and the upstream Agent test suite. Publishing repeats the terminal checks against the candidate ZIP. The package builder checks signatures, allowed inputs, version labels, possible embedded credentials, shell and Python syntax, archive integrity, internal checksums and non-installing help commands. Test changed installer behavior on an authorized disposable test system.
3. Commit reviewed files with `git commit -S` and push main. Never commit generated archives, private configuration, credentials or signing keys.
4. After release approval, run `python3 release.py publish`. The publisher signs the version tag and checksums, publishes the versioned and stable ZIP names, and verifies all downloaded assets. The latest link moves automatically. Do not reuse a version or replace a published package. Check for a draft before retrying an interrupted upload.
5. Check the latest release link without signing in and synchronize any version-specific instructions in the station application. Keep previous versions for recovery. Never distribute a station secret with the ZIP.

Branch and tag changes are restricted to repository administrators. Keep write access restricted to administrators, Actions disabled and the signing key outside GitHub. Verify signatures independently of GitHub permissions.

## Updating the terminal guide

Use the signed ZIP from the release being documented. Run each interactive prompt in a clean terminal without production credentials or location data. Capture the full prompt before entering a value. Never call the completion screen to simulate a successful installation.

Keep the version caption in [the walkthrough](docs/wizard.md) accurate. The current images use an 88-column, 24-row terminal. PNG files in `docs/terminal` carry the exact IonWings signature as a Copyright text chunk after IHDR. The banner, signal diagram and navigation graphics carry it as CDATA inside SVG metadata. Keep artwork self-contained and use a static default frame with motion enabled only when the viewer allows it. The release builder validates these headers and excludes the gallery from the ZIP.
