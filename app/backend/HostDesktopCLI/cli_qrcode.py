# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import segno

def url_to_qrcode_print(url: str | None) -> None:
    if url is None:
        print('Could not detect a LAN IP. Restart and bind explicitly to the host\'s actual LAN IPv4 address to pair.')
        return
    print("Private pairing link (do not share):")
    print(url)
    qr = segno.make(url)
    qr.terminal(compact=True)
