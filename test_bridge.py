"""Run in the bridge image with no devices or network."""
import os
os.environ.update(GROWATT_MODEL="test", GROWATT_SERIAL="test", ENABLE_WRITES="true",
                  SIGNED_BATTERY_POWER="true", CONTROL_ID_PREFIX="")
import modbus_to_ha as m

class Bus:
    registers = [0]*80

    def read_input_registers(self, **kwargs):
        return self

    def isError(self):
        return False

bus = Bus()
bus.registers[77:79] = [65535,65536-2410]
for count, key in [(1,"pv_power"),(2,"pvpowerout")]:
    m.MPPTS = count
    os.environ["PV_DISCOVERY_KEY"] = key
    discovery = m.entities()
    assert ("pv2_power" in discovery) == (count == 2)
    assert discovery["pv_power"][1]["unique_id"] == m.SENSOR_ID+key
    assert discovery["output_enable"][1]["unique_id"] == "output_enable"
    for first,second in [(0,0),(2134,1123),(234,0)]:
        bus.registers[4],bus.registers[6] = first,second
        values = m.read_growatt(bus)
        assert values["pv_power"] == (first+(second if count==2 else 0))/10
        assert values["battery_power"] == -241
print("PASS: PV aggregation, signed watts, legacy discovery and control IDs")