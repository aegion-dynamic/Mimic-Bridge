"""Blink the BlackPill onboard LED (PC13) and speed up on button press (PB0)."""

import time
from mimic import MimicBridge

with MimicBridge() as bridge:
    bridge.execute("PIN_SET_OUT C13")
    bridge.execute("PIN_SET_IN B0 UP")

    delay = 1.0
    last_toggle = time.time()
    last_high = True

    print("Blinking PC13. Pull PB0 LOW to speed up. Press Ctrl+C to stop.")
    try:
        while True:
            resp = bridge.execute("PIN_READ B0")
            is_high = not any("LOW" in line for line in resp)

            if last_high and not is_high:
                delay = max(0.05, delay * 0.95)
                print(f"Button pressed — new delay: {delay:.3f}s")
            last_high = is_high

            if time.time() - last_toggle >= delay:
                bridge.execute("PIN_TOGGLE C13")
                last_toggle = time.time()

            time.sleep(0.01)
    except KeyboardInterrupt:
        print("\nStopped.")
