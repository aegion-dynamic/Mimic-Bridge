"""Wait until PB0 (internal pull-up) is pulled LOW."""

import time
from mimic import MimicBridge

with MimicBridge() as bridge:
    bridge.execute("PIN_SET_IN B0 UP")
    print("Waiting for PB0 to go LOW...")
    while True:
        if any("LOW" in line for line in bridge.execute("PIN_READ B0")):
            print("Button pressed!")
            break
        time.sleep(0.01)
