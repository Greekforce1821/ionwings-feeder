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
<!-- Keep the latest download link stable so invited operators always receive the current signed package. -->

![IonWings Feeder - an airliner climbs over a coastal ADS-B receiver at dusk](docs/feeder.svg)

<p align="center">
  <a href="https://github.com/Greekforce1821/ionwings-feeder/releases/latest/download/ionwings-feeder.zip"><img src="docs/download.svg" width="31%" alt="Download installer ZIP"></a>
  <a href="docs/wizard.md"><img src="docs/terminal.svg" width="31%" alt="CLI walkthrough"></a>
  <a href="docs/operations.md"><img src="docs/support.svg" width="31%" alt="Station help"></a>
</p>

<p align="center">
  <strong>New station?</strong> <a href="#1-download-the-signed-package">Get the ZIP and verification files</a>
  &nbsp; · &nbsp; <a href="https://github.com/Greekforce1821/ionwings-feeder/releases/latest">Latest signed release</a>
</p>

## From your antenna to the network

Your Raspberry Pi can share the aircraft it hears with [IonWings Ground Station](https://station.ionwings.gr). The Agent reads `aircraft.json` from **readsb** or **dump1090-fa**, signs each upload and sends it over HTTPS. Your existing decoder and other feeders keep their settings.

![The decoder writes aircraft.json. The Station Agent on the Pi sends signed reports to IonWings network radar.](docs/signal.svg)

**Already feeding?** [Check your station](docs/operations.md#station-offline-or-authentication-failed) or [update your antenna position](docs/operations.md#moving-the-antenna). From the verified extracted folder, move an existing receiver with the following command. Press Enter to keep any unchanged measurement, then confirm with `SAVE` and `RESTART`.

```sh
sudo bash install.sh --location
```

## Set up a new station

| Have ready | What you need |
| --- | --- |
| Raspberry Pi | Raspberry Pi OS or Debian with systemd, internet access, sudo and 200 MiB free on both `/opt` and `/var/lib`. Python 3.11+ is required. [Older Debian and altinstall](docs/operations.md#older-debian-and-python-altinstall) |
| Decoder | Setup automatically checks that `aircraft.json` is readable and its timestamp advances twice. [Test the decoder](docs/operations.md#no-decoder-found) |
| Station access | **Station UUID**, **Key UUID** and **Station Secret**, issued privately by your administrator. |
| Antenna position | Latitude, longitude and altitude in metres above mean sea level, including the mounting height. |

### 1. Download the signed package

Anyone can download the installer without signing in. Feeding requires administrator approval and private station credentials. The [proprietary license](installer/LICENSE) still applies. Save these four files from the **same release** in a new directory on the Pi. GitHub's automatic source archives omit the Agent.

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

[![The real IonWings installer welcome prompt with START typed in the terminal](docs/terminal/welcome.png)](docs/wizard.md)

[See all eight terminal screens →](docs/wizard.md) · Captured from installer **v1.0.0-rc.5** with Agent **v0.1.4**. This build is a release candidate.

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
