# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import segno

def url_to_qrcode_print(url: str | None) -> None:
    if url is None:
        print("Could not detect a LAN IP. Restart and bind explicitly to the host's actual LAN IPv4 address.")
        return
    print("Control URL:")
    print(url)
    qr = segno.make(url)
    qr.terminal(compact=True)
