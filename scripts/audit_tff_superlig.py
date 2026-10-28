"""Verify TFF Süper Lig snapshots using the same source audit as 1. Lig."""

import json

from audit_tff_1lig import audit
from fetch_tff_1lig import SUPER_OUT, SUPER_SEASONS


if __name__ == "__main__":
    print(json.dumps(audit(SUPER_OUT, SUPER_SEASONS, "Süper Lig"),
                     ensure_ascii=False, indent=2))
