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

# IonWings Feeder

[**Download the current installer ZIP**](https://github.com/Greekforce1821/ionwings-feeder/releases/latest/download/ionwings-feeder.zip) · [Release history and verification files](https://github.com/Greekforce1821/ionwings-feeder/releases)

Sign in with the GitHub account that accepted your invitation. This is the private distribution channel for authorized IonWings operators. Releases marked **rc** are candidates. Use the installer only on a fresh station. Existing stations follow the separate administrator-approved update process.

## First installation

1. Ask your IonWings administrator for your **Station UUID**, **Key UUID** and **Station Secret** privately. Never post credentials or receiver coordinates here.
2. On the latest release, download `ionwings-feeder.zip`, `SHA256SUMS`, `SHA256SUMS.sig` and `release-key.gpg`. Use the installer asset. GitHub's automatic source archives do not include the Agent.
3. Transfer these files to a new directory on your Raspberry Pi. Confirm the signing fingerprint with your administrator through an independent channel. From that directory verify the release before unpacking it.

```sh
gpg --show-keys --fingerprint release-key.gpg
gpgv --keyring "$PWD/release-key.gpg" SHA256SUMS.sig SHA256SUMS &&
grep '  ionwings-feeder.zip$' SHA256SUMS | sha256sum -c - &&
unzip ionwings-feeder.zip &&
cd ionwings-feeder &&
sha256sum -c SHA256SUMS
```

The expected primary key fingerprint is `0466 3A70 09D1 C055 6779 ABD2 020F FC6B BA24 3F70`. Stop on any error or mismatch. After successful verification, review the [installer guide](installer/README.md) and run the following from the extracted `ionwings-feeder` directory.

```sh
sudo bash install.sh
```

The wizard detects the decoder and asks for your three credentials, latitude, longitude and antenna altitude above mean sea level. The administrator assigns the station name. The versioned ZIP in each release contains identical files to the short download name.

## Maintaining releases

The [release manifest](release.toml) pins the signed Station Agent revision. [Maintainer instructions](MAINTAINING.md) cover checking upstream, building, signing and publishing. No installer is authorized to update a running station automatically.
