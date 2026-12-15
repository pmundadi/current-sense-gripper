"""Minimal INA219 driver (MicroPython). Only what the gripper needs.

The INA219 measures the voltage across a small shunt resistor in the servo's supply
line. Current = shunt voltage / shunt resistance (Ohm's law). We read the shunt voltage
register directly instead of using the chip's calibration/current registers: fewer
moving parts, and the math is one line you can check by hand.
"""

REG_CONFIG = 0x00
REG_SHUNT = 0x01        # signed 16-bit, 1 LSB = 10 uV
REG_BUS = 0x02          # bits 15..3 = bus voltage, 1 LSB = 4 mV
SHUNT_LSB_MV = 0.01
BUS_LSB_V = 0.004


class INA219:
    def __init__(self, i2c, addr, shunt_ohms, config):
        self.i2c = i2c
        self.addr = addr
        self.shunt_ohms = shunt_ohms
        self.i2c.writeto_mem(addr, REG_CONFIG, bytes([config >> 8, config & 0xFF]))

    def _read(self, reg):
        b = self.i2c.readfrom_mem(self.addr, reg, 2)
        return (b[0] << 8) | b[1]           # registers are big-endian

    def current_ma(self):
        v = self._read(REG_SHUNT)
        if v & 0x8000:                      # two's complement: negative = current flowing backwards
            v -= 65536
        return v * SHUNT_LSB_MV / self.shunt_ohms     # mV / ohm = mA. 0.1 ohm -> 0.1 mA per LSB

    def bus_volts(self):
        return (self._read(REG_BUS) >> 3) * BUS_LSB_V
