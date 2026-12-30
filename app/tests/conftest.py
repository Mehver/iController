# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import sys

from ._paths import CORE, CORE_UI

sys.path[:0] = [str(root) for root in (CORE, CORE_UI) if str(root) not in sys.path]
