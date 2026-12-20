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

![IonWings Feeder - ADS-B receiver software for Raspberry Pi](docs/feeder.svg)

<p align="center">
  <a href="https://github.com/Greekforce1821/ionwings-feeder/releases/latest/download/ionwings-feeder.zip"><strong>Download installer ZIP</strong></a>
  &nbsp; · &nbsp; <a href="https://github.com/Greekforce1821/ionwings-feeder/releases/latest">Signed release</a>
  &nbsp; · &nbsp; <a href="docs/wizard.md">Terminal walkthrough</a>
  &nbsp; · &nbsp; <a href="docs/operations.md">Station help</a>
</p>

## Connect your receiver to IonWings

Already running **readsb** or **dump1090-fa**? The IonWings Agent reads your decoder's local aircraft data and sends signed observations to [IonWings Ground Station](https://station.ionwings.gr). Your existing decoder and third-party feeders keep their own configuration.

**First installation** · Start with the [four release files](#1-download-the-signed-package).

**Already feeding** · Go straight to [diagnostics, location changes and updates](docs/operations.md).

[![The real IonWings installer welcome prompt with START typed in the terminal](docs/terminal/welcome.png)](docs/wizard.md)

[See all eight terminal screens →](docs/wizard.md) · Captured from installer **v1.0.0-rc.4** with Agent **v0.1.4**. This build is a release candidate.

### Before you start

| Have ready | What you need |
| --- | --- |
| Raspberry Pi | Raspberry Pi OS or Debian with systemd, internet access, sudo and 200 MiB free on both `/opt` and `/var/lib`. Python 3.11+ must be available. |
| Decoder | An existing, readable `aircraft.json` that updates continuously. |
| Station access | **Station UUID**, **Key UUID** and **Station Secret**, issued privately by your administrator. |
| Antenna position | Latitude, longitude and altitude in metres above mean sea level, including the mounting height. |

### 1. Download the signed package

Sign in with the GitHub account that accepted the invitation. Save these four files from the **same release** in a new directory on the Pi. GitHub's automatic source archives omit the Agent.

| File | Purpose |
| --- | --- |
| [**ionwings-feeder.zip**](https://github.com/Greekforce1821/ionwings-feeder/releases/latest/download/ionwings-feeder.zip) | Installer and Station Agent |
| [SHA256SUMS](https://github.com/Greekforce1821/ionwings-feeder/releases/latest/download/SHA256SUMS) | Checksums for both ZIP names |
| [SHA256SUMS.sig](https://github.com/Greekforce1821/ionwings-feeder/releases/latest/download/SHA256SUMS.sig) | Signature of the checksum file |
| [release-key.gpg](https://github.com/Greekforce1821/ionwings-feeder/releases/latest/download/release-key.gpg) | Public signing key |

<details>
<summary><strong>Downloaded on your Mac or Linux computer?</strong> Transfer all four files over SSH.</summary>

From the directory containing the downloads, replace `USER` and `PI_HOST` with your own SSH login and hostname. Choose a new directory name if this one exists.

```sh
ssh USER@PI_HOST 'mkdir -m 700 ~/ionwings-setup' &&
scp ionwings-feeder.zip SHA256SUMS SHA256SUMS.sig release-key.gpg USER@PI_HOST:ionwings-setup/
```

Connect with `ssh USER@PI_HOST`, then run `cd ~/ionwings-setup` on the Pi.

</details>

### 2. Verify before installing

From the download directory on the Pi, inspect the public key.

```sh
gpg --show-keys --fingerprint release-key.gpg
```

Confirm the primary fingerprint with your administrator through a separate trusted channel.

```text
0466 3A70 09D1 C055 6779 ABD2 020F FC6B BA24 3F70
```

If it matches, verify the signature, ZIP and extracted files in order.

```sh
gpgv --keyring "$PWD/release-key.gpg" SHA256SUMS.sig SHA256SUMS &&
grep '  ionwings-feeder\.zip$' SHA256SUMS | sha256sum -c - &&
unzip ionwings-feeder.zip &&
cd ionwings-feeder &&
grep -v '^#' SHA256SUMS | sha256sum -c -
```

Stop if any check fails. [Verification help](docs/operations.md#download-or-verification-failed)

### 3. Run the wizard

From the extracted `ionwings-feeder` directory, review the [installation guide](installer/README.md), then start the wizard in an interactive terminal.

```sh
sudo bash install.sh
```

Enter `START` to begin. Follow the [eight prompts](docs/wizard.md), check the decoder directory and type `INSTALL` only when ready to activate. The installer checks dependencies, tests authentication and enables the service at boot.

> [!IMPORTANT]
> Enter your Station Secret only in the masked prompt. Never paste credentials into a shell command, GitHub post, screenshot or support message.

### 4. Confirm your first transmission

```sh
systemctl is-active ionwings-station-agent.service
systemctl is-enabled ionwings-station-agent.service
sudo bash diagnostics.sh
```

Look for `active`, `enabled`, a readable decoder and a recent successful transmission. Ask your administrator to confirm that the correct station is receiving fresh data. A quiet sky can produce a valid report with zero aircraft.

---

[Station help](docs/operations.md) · [Security and privacy](SECURITY.md) · [Release history](https://github.com/Greekforce1821/ionwings-feeder/releases) · [Maintainers](MAINTAINING.md) · [License](installer/LICENSE)

**IonWings** · Beyond the horizon. Beyond the data.
