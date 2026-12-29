# Mimic-Bridge

Python serial bridge and CLI for controlling [Mimic-Firmware](https://github.com/aegion-dynamic/Mimic-Firmware) on the **STM32F411CEU6 (BlackPill)**.

## Installation

Requires Python 3.9+.

```bash
pip install -e .
```

To also run sensor simulations (`mimic simulate ...`), install [`mimic-sensors`](https://github.com/aegion-dynamic/Mimic-Sensors).

## CLI Usage

Connect your BlackPill `USART2` (`PA2` TX, `PA3` RX, common `GND`) via a 3.3V USB-to-TTL adapter at `115200 8N1`.

```bash
# Auto-detect board and open interactive terminal
mimic

# Specify port explicitly
mimic --port /dev/ttyUSB0   # Linux / macOS
mimic --port COM3           # Windows

# Run a sensor simulation (requires mimic-sensors)
mimic simulate mpu6050
mimic simulate bmp280 --protocol spi
mimic simulate bmp280 --protocol i2c
mimic simulate gps --instance 1
```

## Python API

```python
from mimic import MimicBridge, I2CSlave

with MimicBridge() as bridge:
    print(bridge.execute("VERSION"))
    bridge.execute("PIN_SET_OUT C13")
    bridge.execute("PIN_LOW C13")

    i2c = I2CSlave(bridge, instance=1)
    i2c.init(0x68)
    i2c.set_register(0x75, 0x68)
    print(i2c.get_registers(0x75, 1))
```

## Examples

- [examples/gpio_blink.py](examples/gpio_blink.py) — Blink `PC13` and adjust speed with `PB0`.
- [examples/button_wait.py](examples/button_wait.py) — Wait for a `PB0` pull-up button press.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT License — see [LICENSE](LICENSE).
