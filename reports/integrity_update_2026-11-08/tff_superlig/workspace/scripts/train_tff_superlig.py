"""Train the Süper Lig model from the separately audited TFF source."""

import json

from fetch_tff_1lig import SUPER_OUT
from train_tff_1lig import train_tff


if __name__ == "__main__":
    print(json.dumps(train_tff(SUPER_OUT, "Süper Lig", "tff_superlig"),
                     ensure_ascii=False, indent=2))
