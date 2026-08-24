"""Interactive M6 smoke test using SerialDeviceAdapter and firmware simulator."""

from medicine_dispenser.adapters.device import (
    FirmwareProtocolSimulator,
    FirmwareSimulatorControls,
    FirmwareSimulatorTransport,
    SerialDeviceAdapter,
)
from medicine_dispenser.domain.models import CarouselPose


def main() -> None:
    firmware = FirmwareProtocolSimulator()
    controls = FirmwareSimulatorControls(firmware)
    transport = FirmwareSimulatorTransport(firmware)
    device = SerialDeviceAdapter(transport=transport)
    controls.synchronize(CarouselPose.home(), ())

    print("STATUS before HOME:", device.get_status())
    print("HOME:", device.home())
    print("CW:", device.rotate_clockwise())
    print("CCW:", device.rotate_counter_clockwise())
    print("LIGHT ON:", device.light_on())
    print("LIGHT OFF:", device.light_off())
    print("FINAL STATUS:", device.get_status())


if __name__ == "__main__":
    main()
