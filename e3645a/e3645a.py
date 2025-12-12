"""Agilent E3645A Power Supply RS-232 Control Module."""

import serial
import time
from typing import Optional, Literal


class E3645A:
    """
    Control class for Agilent E3645A DC Power Supply via RS-232.

    Voltage ranges:
        - LOW (P35V): 0-35V @ 2.2A
        - HIGH (P60V): 0-60V @ 1.3A
    """

    VOLTAGE_RANGE_LOW = "P35V"
    VOLTAGE_RANGE_HIGH = "P60V"
    VOLTAGE_MAX_LOW = 35.0
    VOLTAGE_MAX_HIGH = 60.0
    CURRENT_MAX_LOW = 2.2
    CURRENT_MAX_HIGH = 1.3
    VOLTAGE_STEP_MIN = 0.00114

    def __init__(
        self,
        port: str,
        baudrate: int = 9600,
        parity: Literal["N", "E", "O"] = "N",
        timeout: float = 2.0
    ):
        """
        Initialize connection to E3645A.

        Args:
            port: Serial port (e.g., '/dev/ttyUSB0' or 'COM1')
            baudrate: 300, 600, 1200, 2400, 4800, or 9600 (default)
            parity: 'N' (None/8 data bits), 'E' (Even/7), 'O' (Odd/7)
            timeout: Read timeout in seconds
        """
        databits = 8 if parity == "N" else 7
        self._serial = serial.Serial(
            port=port,
            baudrate=baudrate,
            bytesize=databits,
            parity=parity,
            stopbits=serial.STOPBITS_TWO,
            timeout=timeout,
            dsrdtr=True
        )
        self._serial.dtr = True
        time.sleep(0.2)
        self._serial.reset_input_buffer()
        self._serial.reset_output_buffer()
        self.remote()

    def close(self):
        """Close the serial connection."""
        if self._serial.is_open:
            self.local()
            self._serial.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    # -------------------------------------------------------------------------
    # Low-level communication
    # -------------------------------------------------------------------------

    def _write(self, command: str):
        """Send a command and wait for completion."""
        self._serial.reset_input_buffer()
        self._serial.write(f"{command};*OPC?\n".encode())
        self._serial.readline()  # Wait for "1"

    def _read(self) -> str:
        """Read response from the power supply."""
        return self._serial.readline().decode().strip()

    def _query(self, command: str) -> str:
        """Send a query command and return the response."""
        self._serial.reset_input_buffer()
        self._serial.write(f"{command}\n".encode())
        return self._read()

    def clear(self):
        """Send device clear (Ctrl-C) to abort operations."""
        self._serial.write(b"\x03")

    # -------------------------------------------------------------------------
    # RS-232 specific commands
    # -------------------------------------------------------------------------

    def remote(self):
        """Set power supply to remote mode. Required before sending commands."""
        self._write("SYST:REM")

    def local(self):
        """Return power supply to local (front panel) mode."""
        self._write("SYST:LOC")

    def remote_lock(self):
        """Lock out front panel controls (remote with local lockout)."""
        self._write("SYST:RWL")

    # -------------------------------------------------------------------------
    # IEEE-488 Common Commands
    # -------------------------------------------------------------------------

    def reset(self):
        """Reset the power supply to power-on state (*RST)."""
        self._write("*RST")

    def clear_status(self):
        """Clear status registers and error queue (*CLS)."""
        self._write("*CLS")

    def identify(self) -> str:
        """Query identification string (*IDN?)."""
        return self._query("*IDN?")

    def self_test(self) -> int:
        """Run self-test (*TST?). Returns 0 if passed, non-zero if failed."""
        return int(self._query("*TST?"))

    def wait(self):
        """Wait for pending operations to complete (*WAI)."""
        self._write("*WAI")

    def trigger(self):
        """Send software trigger (*TRG)."""
        self._write("*TRG")

    def save(self, location: int):
        """Save current state to memory location (1-5)."""
        if location not in range(1, 6):
            raise ValueError("Location must be 1-5")
        self._write(f"*SAV {location}")

    def recall(self, location: int):
        """Recall state from memory location (1-5)."""
        if location not in range(1, 6):
            raise ValueError("Location must be 1-5")
        self._write(f"*RCL {location}")

    @property
    def operation_complete(self) -> bool:
        """Query if operation is complete (*OPC?)."""
        return self._query("*OPC?") == "1"

    @operation_complete.setter
    def operation_complete(self, _):
        """Set OPC bit when operations complete (*OPC)."""
        self._write("*OPC")

    # -------------------------------------------------------------------------
    # Status Register Properties
    # -------------------------------------------------------------------------

    @property
    def standard_event_status(self) -> int:
        """Standard Event Status Register (*ESR?)."""
        return int(self._query("*ESR?"))

    @property
    def event_status_enable(self) -> int:
        """Standard Event Status Enable Register (*ESE?)."""
        return int(self._query("*ESE?"))

    @event_status_enable.setter
    def event_status_enable(self, mask: int):
        self._write(f"*ESE {mask}")

    @property
    def service_request_enable(self) -> int:
        """Service Request Enable Register (*SRE?)."""
        return int(self._query("*SRE?"))

    @service_request_enable.setter
    def service_request_enable(self, mask: int):
        self._write(f"*SRE {mask}")

    @property
    def status_byte(self) -> int:
        """Status Byte Register (*STB?)."""
        return int(self._query("*STB?"))

    @property
    def power_on_status_clear(self) -> bool:
        """Power-On Status Clear flag (*PSC?)."""
        return self._query("*PSC?") == "1"

    @power_on_status_clear.setter
    def power_on_status_clear(self, enable: bool):
        self._write(f"*PSC {1 if enable else 0}")

    @property
    def questionable_condition(self) -> int:
        """Questionable Condition Register."""
        return int(self._query("STAT:QUES:COND?"))

    @property
    def questionable_event(self) -> int:
        """Questionable Event Register."""
        return int(self._query("STAT:QUES?"))

    @property
    def questionable_enable(self) -> int:
        """Questionable Status Enable Register."""
        return int(self._query("STAT:QUES:ENAB?"))

    @questionable_enable.setter
    def questionable_enable(self, mask: int):
        self._write(f"STAT:QUES:ENAB {mask}")

    # -------------------------------------------------------------------------
    # Apply Command
    # -------------------------------------------------------------------------

    def apply(self, voltage: Optional[float] = None, current: Optional[float] = None):
        """Set voltage and current simultaneously (APPLy command)."""
        v = str(voltage) if voltage is not None else "DEF"
        c = str(current) if current is not None else "DEF"
        self._write(f"APPL {v},{c}")

    @property
    def apply_settings(self) -> tuple:
        """Query current APPLy settings. Returns (voltage, current)."""
        response = self._query("APPL?")
        response = response.strip('"')
        parts = response.split(",")
        return float(parts[0]), float(parts[1])

    # -------------------------------------------------------------------------
    # Output Control
    # -------------------------------------------------------------------------

    @property
    def output(self) -> bool:
        """Output state."""
        return self._query("OUTP?") == "1"

    @output.setter
    def output(self, enable: bool):
        self._write(f"OUTP {'ON' if enable else 'OFF'}")

    @property
    def output_relay(self) -> bool:
        """TTL relay control signals on RS-232 pins 1 and 9."""
        return self._query("OUTP:REL?") == "1"

    @output_relay.setter
    def output_relay(self, enable: bool):
        self._write(f"OUTP:REL {'ON' if enable else 'OFF'}")

    # -------------------------------------------------------------------------
    # Voltage
    # -------------------------------------------------------------------------

    @property
    def voltage(self) -> float:
        """Programmed voltage (V)."""
        return float(self._query("VOLT?"))

    @voltage.setter
    def voltage(self, value: float):
        self._write(f"VOLT {value}")

    @property
    def voltage_min(self) -> float:
        """Minimum programmable voltage."""
        return float(self._query("VOLT? MIN"))

    @property
    def voltage_max(self) -> float:
        """Maximum programmable voltage (range-dependent)."""
        return float(self._query("VOLT? MAX"))

    def voltage_up(self):
        """Increase voltage by step size."""
        self._write("VOLT UP")

    def voltage_down(self):
        """Decrease voltage by step size."""
        self._write("VOLT DOWN")

    @property
    def voltage_step(self) -> float:
        """Voltage step size for UP/DOWN commands."""
        return float(self._query("VOLT:STEP?"))

    @voltage_step.setter
    def voltage_step(self, step: float):
        self._write(f"VOLT:STEP {step}")

    @property
    def voltage_triggered(self) -> float:
        """Pending triggered voltage level."""
        return float(self._query("VOLT:TRIG?"))

    @voltage_triggered.setter
    def voltage_triggered(self, value: float):
        self._write(f"VOLT:TRIG {value}")

    @property
    def voltage_range(self) -> str:
        """Voltage range ('P35V' or 'P60V')."""
        return self._query("VOLT:RANG?")

    @voltage_range.setter
    def voltage_range(self, range_: Literal["P35V", "P60V", "LOW", "HIGH"]):
        self._write(f"VOLT:RANG {range_}")

    # -------------------------------------------------------------------------
    # Overvoltage Protection (OVP)
    # -------------------------------------------------------------------------

    @property
    def ovp_level(self) -> float:
        """Overvoltage protection trip level."""
        return float(self._query("VOLT:PROT?"))

    @ovp_level.setter
    def ovp_level(self, voltage: float):
        self._write(f"VOLT:PROT {voltage}")

    @property
    def ovp_state(self) -> bool:
        """Overvoltage protection enabled state."""
        return self._query("VOLT:PROT:STAT?") == "1"

    @ovp_state.setter
    def ovp_state(self, enable: bool):
        self._write(f"VOLT:PROT:STAT {'ON' if enable else 'OFF'}")

    @property
    def ovp_tripped(self) -> bool:
        """True if OVP circuit has tripped."""
        return self._query("VOLT:PROT:TRIP?") == "1"

    def ovp_clear(self):
        """Clear OVP trip condition (lower voltage first)."""
        self._write("VOLT:PROT:CLE")

    # -------------------------------------------------------------------------
    # Current
    # -------------------------------------------------------------------------

    @property
    def current(self) -> float:
        """Programmed current limit (A)."""
        return float(self._query("CURR?"))

    @current.setter
    def current(self, value: float):
        self._write(f"CURR {value}")

    @property
    def current_min(self) -> float:
        """Minimum programmable current."""
        return float(self._query("CURR? MIN"))

    @property
    def current_max(self) -> float:
        """Maximum programmable current (range-dependent)."""
        return float(self._query("CURR? MAX"))

    def current_up(self):
        """Increase current by step size."""
        self._write("CURR UP")

    def current_down(self):
        """Decrease current by step size."""
        self._write("CURR DOWN")

    @property
    def current_step(self) -> float:
        """Current step size for UP/DOWN commands."""
        return float(self._query("CURR:STEP?"))

    @current_step.setter
    def current_step(self, step: float):
        self._write(f"CURR:STEP {step}")

    @property
    def current_triggered(self) -> float:
        """Pending triggered current level."""
        return float(self._query("CURR:TRIG?"))

    @current_triggered.setter
    def current_triggered(self, value: float):
        self._write(f"CURR:TRIG {value}")

    # -------------------------------------------------------------------------
    # Measurements
    # -------------------------------------------------------------------------

    @property
    def measured_voltage(self) -> float:
        """Actual output voltage (V)."""
        return float(self._query("MEAS:VOLT?"))

    @property
    def measured_current(self) -> float:
        """Actual output current (A)."""
        return float(self._query("MEAS:CURR?"))

    # -------------------------------------------------------------------------
    # Trigger
    # -------------------------------------------------------------------------

    def initiate(self):
        """Initiate trigger system."""
        self._write("INIT")

    @property
    def trigger_source(self) -> str:
        """Trigger source ('BUS' or 'IMM')."""
        return self._query("TRIG:SOUR?")

    @trigger_source.setter
    def trigger_source(self, source: Literal["BUS", "IMM"]):
        self._write(f"TRIG:SOUR {source}")

    @property
    def trigger_delay(self) -> float:
        """Trigger delay in seconds (0-3600)."""
        return float(self._query("TRIG:DEL?"))

    @trigger_delay.setter
    def trigger_delay(self, seconds: float):
        self._write(f"TRIG:DEL {seconds}")

    # -------------------------------------------------------------------------
    # Display
    # -------------------------------------------------------------------------

    @property
    def display(self) -> bool:
        """Front panel display state."""
        return self._query("DISP?") == "1"

    @display.setter
    def display(self, enable: bool):
        self._write(f"DISP {'ON' if enable else 'OFF'}")

    @property
    def display_text(self) -> str:
        """Custom display text."""
        return self._query("DISP:TEXT?").strip('"')

    @display_text.setter
    def display_text(self, text: str):
        self._write(f'DISP:TEXT "{text}"')

    def display_text_clear(self):
        """Clear custom display text."""
        self._write("DISP:TEXT:CLE")

    # -------------------------------------------------------------------------
    # System
    # -------------------------------------------------------------------------

    def beep(self):
        """Issue a single beep."""
        self._write("SYST:BEEP")

    @property
    def error(self) -> tuple:
        """Query and clear one error from queue. Returns (code, message)."""
        response = self._query("SYST:ERR?")
        parts = response.split(",", 1)
        code = int(parts[0])
        msg = parts[1].strip('"') if len(parts) > 1 else ""
        return code, msg

    @property
    def errors(self) -> list:
        """Read all errors from the queue. Returns list of (code, message)."""
        errors = []
        while True:
            code, msg = self.error
            if code == 0:
                break
            errors.append((code, msg))
        return errors

    @property
    def scpi_version(self) -> str:
        """SCPI version (e.g., '1996.0')."""
        return self._query("SYST:VERS?")

    # -------------------------------------------------------------------------
    # Calibration
    # -------------------------------------------------------------------------

    @property
    def calibration_count(self) -> int:
        """Number of times the supply has been calibrated."""
        return int(self._query("CAL:COUN?"))

    @property
    def calibration_secure(self) -> bool:
        """Calibration security state."""
        return self._query("CAL:SEC:STAT?") == "1"

    def set_calibration_secure(self, enable: bool, code: str):
        """Enable or disable calibration security with code (max 11 chars)."""
        self._write(f"CAL:SEC:STAT {'ON' if enable else 'OFF'},{code}")

    def set_calibration_code(self, new_code: str):
        """Set new calibration security code (max 11 chars)."""
        self._write(f"CAL:SEC:CODE {new_code}")

    @property
    def calibration_string(self) -> str:
        """Calibration message string."""
        return self._query("CAL:STR?").strip('"')

    @calibration_string.setter
    def calibration_string(self, text: str):
        self._write(f'CAL:STR "{text}"')

    def set_calibration_voltage_level(self, level: Literal["MIN", "MID", "MAX"]):
        """Set voltage calibration point."""
        self._write(f"CAL:VOLT:LEV {level}")

    def set_calibration_voltage(self, value: float):
        """Set voltage calibration value."""
        self._write(f"CAL:VOLT {value}")

    def set_calibration_current_level(self, level: Literal["MIN", "MID", "MAX"]):
        """Set current calibration point."""
        self._write(f"CAL:CURR:LEV {level}")

    def set_calibration_current(self, value: float):
        """Set current calibration value."""
        self._write(f"CAL:CURR {value}")

    def calibrate_ovp(self):
        """Calibrate overvoltage protection."""
        self._write("CAL:VOLT:PROT")
