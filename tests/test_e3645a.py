"""Hardware tests for E3645A power supply driver."""

import pytest
import time
from e3645a import E3645A

PORT = "/dev/ttyUSB1"


@pytest.fixture(scope="module")
def psu():
    """Create E3645A instance connected to real hardware."""
    psu = E3645A(PORT)
    psu.reset()
    yield psu
    psu.output = False
    psu.close()


class TestConnection:
    def test_identify(self, psu):
        idn = psu.identify()
        assert "E3645A" in idn
        assert "Agilent" in idn

    def test_scpi_version(self, psu):
        version = psu.scpi_version
        assert "1996" in version or "1997" in version


class TestReset:
    def test_reset(self, psu):
        psu.voltage = 5.0
        psu.reset()
        time.sleep(0.3)
        assert psu.voltage == 0.0


class TestOutput:
    def test_output_off(self, psu):
        psu.output = False
        assert psu.output is False

    def test_output_on(self, psu):
        psu.output = True
        assert psu.output is True
        psu.output = False


class TestVoltage:
    def test_voltage_set_get(self, psu):
        psu.voltage = 12.5
        assert abs(psu.voltage - 12.5) < 0.01

    def test_voltage_min(self, psu):
        assert psu.voltage_min == 0.0

    def test_voltage_max(self, psu):
        assert psu.voltage_max > 30.0

    def test_voltage_step_set_get(self, psu):
        psu.voltage_step = 0.5
        assert abs(psu.voltage_step - 0.5) < 0.01

    def test_voltage_up_down(self, psu):
        psu.voltage = 10.0
        psu.voltage_step = 1.0
        psu.voltage_up()
        assert abs(psu.voltage - 11.0) < 0.01
        psu.voltage_down()
        assert abs(psu.voltage - 10.0) < 0.01

    def test_voltage_triggered(self, psu):
        psu.voltage_triggered = 20.0
        assert abs(psu.voltage_triggered - 20.0) < 0.01

    def test_voltage_range_low(self, psu):
        psu.voltage_range = "P35V"
        assert psu.voltage_range == "P35V"

    def test_voltage_range_high(self, psu):
        psu.voltage_range = "P60V"
        assert psu.voltage_range == "P60V"
        psu.voltage_range = "P35V"


class TestCurrent:
    def test_current_set_get(self, psu):
        psu.current = 1.5
        assert abs(psu.current - 1.5) < 0.01

    def test_current_min(self, psu):
        assert psu.current_min == 0.0

    def test_current_max(self, psu):
        assert psu.current_max > 1.0

    def test_current_step_set_get(self, psu):
        psu.current_step = 0.1
        assert abs(psu.current_step - 0.1) < 0.01

    def test_current_up_down(self, psu):
        psu.current = 1.0
        psu.current_step = 0.1
        psu.current_up()
        assert abs(psu.current - 1.1) < 0.01
        psu.current_down()
        assert abs(psu.current - 1.0) < 0.01

    def test_current_triggered(self, psu):
        psu.current_triggered = 2.0
        assert abs(psu.current_triggered - 2.0) < 0.01


class TestMeasurement:
    def test_measure_voltage(self, psu):
        psu.voltage = 0.0
        psu.output = False
        v = psu.measured_voltage
        assert isinstance(v, float)

    def test_measure_current(self, psu):
        psu.output = False
        i = psu.measured_current
        assert isinstance(i, float)


class TestOVP:
    def test_ovp_level_set_get(self, psu):
        psu.ovp_level = 40.0
        assert abs(psu.ovp_level - 40.0) < 0.1

    def test_ovp_state_on(self, psu):
        psu.ovp_state = True
        assert psu.ovp_state is True

    def test_ovp_state_off(self, psu):
        psu.ovp_state = False
        assert psu.ovp_state is False
        psu.ovp_state = True

    def test_ovp_tripped(self, psu):
        assert psu.ovp_tripped in [True, False]


class TestApply:
    def test_apply(self, psu):
        psu.apply(15.0, 1.0)
        v, c = psu.apply_settings
        assert abs(v - 15.0) < 0.01
        assert abs(c - 1.0) < 0.01


class TestTrigger:
    def test_trigger_source_bus(self, psu):
        psu.trigger_source = "BUS"
        assert psu.trigger_source == "BUS"

    def test_trigger_source_imm(self, psu):
        psu.trigger_source = "IMM"
        assert psu.trigger_source == "IMM"
        psu.trigger_source = "BUS"

    def test_trigger_delay(self, psu):
        psu.trigger_delay = 1.5
        assert abs(psu.trigger_delay - 1.5) < 0.01
        psu.trigger_delay = 0

    def test_initiate(self, psu):
        psu.trigger_source = "IMM"
        psu.initiate()  # Should not raise


class TestDisplay:
    def test_display_on_off(self, psu):
        psu.display = False
        assert psu.display is False
        psu.display = True
        assert psu.display is True

    def test_display_text(self, psu):
        psu.display_text = "TEST"
        assert "TEST" in psu.display_text
        psu.display_text_clear()


class TestStatus:
    def test_status_byte(self, psu):
        stb = psu.status_byte
        assert isinstance(stb, int)

    def test_standard_event_status(self, psu):
        esr = psu.standard_event_status
        assert isinstance(esr, int)

    def test_event_status_enable(self, psu):
        psu.event_status_enable = 32
        assert psu.event_status_enable == 32

    def test_service_request_enable(self, psu):
        psu.service_request_enable = 16
        assert psu.service_request_enable == 16

    def test_questionable_condition(self, psu):
        qc = psu.questionable_condition
        assert isinstance(qc, int)

    def test_questionable_event(self, psu):
        qe = psu.questionable_event
        assert isinstance(qe, int)

    def test_questionable_enable(self, psu):
        psu.questionable_enable = 3
        assert psu.questionable_enable == 3


class TestSystem:
    def test_error_none(self, psu):
        psu.clear_status()
        code, msg = psu.error
        assert code == 0

    def test_errors_empty(self, psu):
        psu.clear_status()
        assert psu.errors == []

    def test_beep(self, psu):
        psu.beep()  # Should not raise

    def test_self_test(self, psu):
        result = psu.self_test()
        assert result == 0


class TestSaveRecall:
    def test_save_recall(self, psu):
        psu.voltage = 25.0
        psu.current = 1.5
        psu.save(1)
        psu.voltage = 0.0
        psu.current = 2.2
        psu.recall(1)
        time.sleep(0.2)
        assert abs(psu.voltage - 25.0) < 0.1
        assert abs(psu.current - 1.5) < 0.1


class TestCalibration:
    def test_calibration_count(self, psu):
        count = psu.calibration_count
        assert isinstance(count, int)
        assert count >= 0

    def test_calibration_secure(self, psu):
        secure = psu.calibration_secure
        assert isinstance(secure, bool)

    def test_calibration_string(self, psu):
        s = psu.calibration_string
        assert isinstance(s, str)


class TestIEEE488:
    def test_operation_complete(self, psu):
        assert psu.operation_complete in [True, False]

    def test_wait(self, psu):
        psu.wait()  # Should not raise

    def test_clear_status(self, psu):
        psu.clear_status()  # Should not raise

    def test_trigger(self, psu):
        psu.trigger_source = "BUS"
        psu.initiate()
        psu.trigger()  # Should not raise
