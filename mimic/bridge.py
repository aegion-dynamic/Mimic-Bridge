import logging
import time
from typing import List, Optional

import serial
import serial.tools.list_ports

logger = logging.getLogger("Mimic")


def is_ok(response: List[str]) -> bool:
    """Return True if any response line begins with OK."""
    return any(line.upper().startswith("OK") for line in response)


class MimicBridge:
    """Synchronous serial bridge for the Mimic STM32 firmware."""

    def __init__(
        self,
        port: Optional[str] = None,
        baud: int = 115200,
        timeout: float = 1.0,
    ):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.ser: Optional[serial.Serial] = None

    def __enter__(self) -> "MimicBridge":
        if not self.connect():
            raise RuntimeError("No Mimic board found. Check your serial connection.")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.disconnect()

    @staticmethod
    def discover_ports() -> List[str]:
        """List all available serial ports."""
        return [p.device for p in serial.tools.list_ports.comports()]

    def connect(self) -> bool:
        """Connect to the specified port or auto-detect a Mimic board."""
        ports_to_try = [self.port] if self.port else self.discover_ports()

        for port in ports_to_try:
            ser = None
            try:
                logger.info("Checking %s...", port)
                ser = serial.Serial(port, self.baud, timeout=self.timeout)
                ser.reset_input_buffer()
                self.ser = ser

                # Wake up prompt and flush any stale boot text
                ser.write(b"\r\n")
                ser.flush()
                self.read_response()

                response = self.execute("VERSION")
                if any("MIMIC" in line.upper() for line in response):
                    self.port = port
                    logger.info("Connected to Mimic on %s", port)
                    return True

                ser.close()
                self.ser = None
            except Exception:
                if ser is not None:
                    try:
                        ser.close()
                    except Exception:
                        pass
                self.ser = None

        logger.error("No Mimic board found. Check your serial connection.")
        return False

    def disconnect(self) -> None:
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.ser = None

    def send_command(self, cmd: str) -> None:
        if not self.ser or not self.ser.is_open:
            raise RuntimeError("Not connected to Mimic board.")
        self.ser.write(f"{cmd}\r\n".encode("utf-8"))
        self.ser.flush()

    def read_response(self) -> List[str]:
        if not self.ser or not self.ser.is_open:
            return []

        start_time = time.time()
        buffer = ""
        while time.time() - start_time < self.timeout:
            waiting = self.ser.in_waiting
            if waiting:
                chunk = self.ser.read(waiting).decode("utf-8", errors="ignore")
                buffer += chunk
                if buffer.endswith("> ") or buffer.endswith("\n>") or buffer == ">":
                    if buffer.endswith("> "):
                        buffer = buffer[:-2]
                    else:
                        buffer = buffer[:-1]
                    break
            else:
                time.sleep(0.001)

        return [line.strip() for line in buffer.splitlines() if line.strip()]

    def execute(self, cmd: str) -> List[str]:
        self.send_command(cmd)
        return self.read_response()


def _parse_reg_bytes(response: List[str]) -> List[int]:
    """Parse hex bytes returned by REG_GET."""
    for line in response:
        if line.upper().startswith("OK:") and ":" in line:
            # Format: "OK: I2C[1][0x3B]: AA BB CC"
            hex_part = line.rsplit(":", 1)[1].strip()
            if not hex_part:
                return []
            return [int(tok, 16) for tok in hex_part.split()]
    return []


class _ShadowRegisterSlave:
    """Shared helper for per-bus, per-instance 256-byte shadow register maps."""

    BUS_NAME: str = ""
    CHUNK_SIZE: int = 32

    def __init__(self, bridge: MimicBridge, instance: int = 1):
        self.bridge = bridge
        self.instance = instance

    def set_register(self, reg: int, val: int) -> bool:
        """Write a single byte to the firmware shadow register map."""
        reg &= 0xFF
        val &= 0xFF
        resp = self.bridge.execute(f"REG_SET {self.BUS_NAME} {self.instance} 0x{reg:02X} 0x{val:02X}")
        return is_ok(resp)

    def set_registers(self, start_reg: int, data: List[int]) -> bool:
        """Write a block of bytes to the firmware shadow register map."""
        if not data:
            return True
        offset = 0
        while offset < len(data):
            chunk = data[offset : offset + self.CHUNK_SIZE]
            reg = (start_reg + offset) & 0xFF
            hex_str = "".join(f"{b & 0xFF:02X}" for b in chunk)
            resp = self.bridge.execute(f"REG_DATA {self.BUS_NAME} {self.instance} 0x{reg:02X} {hex_str}")
            if not is_ok(resp):
                return False
            offset += len(chunk)
        return True

    def get_registers(self, start_reg: int, length: int = 1) -> List[int]:
        """Read bytes from the firmware shadow register map."""
        start_reg &= 0xFF
        resp = self.bridge.execute(f"REG_GET {self.BUS_NAME} {self.instance} 0x{start_reg:02X} {length}")
        return _parse_reg_bytes(resp)


class I2CSlave(_ShadowRegisterSlave):
    """I2C slave helper backed by the firmware shadow register map (instances 1-3)."""

    BUS_NAME = "I2C"

    def init(self, address: int) -> bool:
        if not (1 <= address <= 0x7F):
            raise ValueError(f"Invalid 7-bit I2C address: 0x{address:02X} (expected 0x01-0x7F)")
        resp = self.bridge.execute(f"I2C_INIT {self.instance} SLAVE 0x{address:02X}")
        return is_ok(resp)


class SPISlave(_ShadowRegisterSlave):
    """SPI slave helper backed by the firmware shadow register map (SPI1 only)."""

    BUS_NAME = "SPI"

    def init(self, speed: int = 1000000, cpol: int = 0, cpha: int = 0) -> bool:
        resp = self.bridge.execute(f"SPI_INIT {self.instance} SLAVE {speed} {cpol} {cpha}")
        return is_ok(resp)
