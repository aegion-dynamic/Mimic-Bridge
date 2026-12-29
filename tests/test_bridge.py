from mimic.bridge import I2CSlave, MimicBridge, SPISlave, _parse_reg_bytes, is_ok


class FakeSerial:
    """In-memory serial stub for zero-hardware unit tests."""

    def __init__(self, responses):
        self._responses = list(responses)
        self._rx = bytearray()
        self.written = []
        self.is_open = True

    @property
    def in_waiting(self):
        return len(self._rx)

    def reset_input_buffer(self):
        self._rx.clear()

    def write(self, data: bytes):
        self.written.append(data.decode("utf-8"))
        if self._responses:
            self._rx.extend(self._responses.pop(0).encode("utf-8"))

    def flush(self):
        pass

    def read(self, n: int) -> bytes:
        chunk = bytes(self._rx[:n])
        del self._rx[:n]
        return chunk

    def close(self):
        self.is_open = False


def make_bridge(responses):
    bridge = MimicBridge(port="FAKE0", timeout=0.2)
    bridge.ser = FakeSerial(responses)
    return bridge


def test_is_ok():
    assert is_ok(["OK: Ready"])
    assert not is_ok(["ERROR: Bad arg"])
    assert not is_ok(["LOOKUP value"])


def test_read_response_preserves_data_and_strips_prompt():
    bridge = make_bridge(["MIMIC Firmware v1.1.0 ready\r\n> "])
    assert bridge.execute("VERSION") == ["MIMIC Firmware v1.1.0 ready"]


def test_i2c_slave_uses_generic_reg_commands():
    bridge = make_bridge([
        "OK: I2C1 initialized as SLAVE at 0x68\r\n> ",
        "OK: I2C[1][0x75] = 0x68\r\n> ",
        "OK: Loaded 3 bytes into I2C[1] at 0x3B\r\n> ",
        "OK: I2C[1][0x3B]: 01 02 03\r\n> ",
    ])
    slave = I2CSlave(bridge, instance=1)
    assert slave.init(0x68)
    assert slave.set_register(0x75, 0x68)
    assert slave.set_registers(0x3B, [0x01, 0x02, 0x03])
    assert slave.get_registers(0x3B, 3) == [0x01, 0x02, 0x03]
    assert bridge.ser.written == [
        "I2C_INIT 1 SLAVE 0x68\r\n",
        "REG_SET I2C 1 0x75 0x68\r\n",
        "REG_DATA I2C 1 0x3B 010203\r\n",
        "REG_GET I2C 1 0x3B 3\r\n",
    ]


def test_spi_slave_chunks_large_writes():
    data = list(range(40))
    bridge = make_bridge([
        "OK: Loaded 32 bytes\r\n> ",
        "OK: Loaded 8 bytes\r\n> ",
    ])
    slave = SPISlave(bridge, instance=1)
    assert slave.set_registers(0x00, data)
    assert len(bridge.ser.written) == 2
    assert bridge.ser.written[0].startswith("REG_DATA SPI 1 0x00 ")
    assert bridge.ser.written[1].startswith("REG_DATA SPI 1 0x20 ")


def test_parse_reg_bytes_empty_on_error():
    assert _parse_reg_bytes(["ERROR: Invalid length"]) == []
