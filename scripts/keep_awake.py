"""
Background keep-awake utility for Windows.
Uses SetThreadExecutionState with ES_CONTINUOUS, ES_SYSTEM_REQUIRED, and ES_AWAYMODE_REQUIRED
to ensure Windows never enters Modern Standby or sleep during odds collection windows.
"""

import ctypes
import time
import sys

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
ES_AWAYMODE_REQUIRED = 0x00000040

FLAGS = ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED | ES_AWAYMODE_REQUIRED

def main():
    print("[KEEP_AWAKE] System and display sleep prevention activated.")
    sys.stdout.flush()
    while True:
        ctypes.windll.kernel32.SetThreadExecutionState(FLAGS)
        time.sleep(30)

if __name__ == "__main__":
    main()
