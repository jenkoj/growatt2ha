"""Growatt SPF Modbus RTU bridge with per-instance MQTT discovery."""

import json
import os
import re
import time
from decimal import Decimal
from queue import Queue, Empty
from threading import Event
from typing import Any

import paho.mqtt.client as mqtt
from loguru import logger
from pymodbus.client import ModbusSerialClient

env = os.getenv
MODEL = os.environ["GROWATT_MODEL"]
SERIAL = os.environ["GROWATT_SERIAL"]
NODE = env("GROWATT_ID", f"growatt_{SERIAL}")
if not SERIAL.strip() or not re.fullmatch(r"[a-zA-Z0-9_-]+", NODE):
    raise ValueError("Invalid serial or GROWATT_ID")
NAME = env("GROWATT_NAME", f"Growatt {MODEL}")
DEVICE_INFO = dict(
    identifiers=[env("HA_DEVICE_ID", f"growatt_inverter_{SERIAL}")],
    manufacturer="Growatt",
    model=MODEL,
    name=NAME,
)
ROOT = env("HA_DISCOVERY_PREFIX", "homeassistant")
PREFIX = env("MQTT_TOPIC_PREFIX", f"{ROOT}/sensor/{NODE}")
COMMAND = env("MQTT_COMMAND_TOPIC", f"{NODE}/command")
CLIENT = env("MQTT_CLIENT_ID", f"{NODE}_modbus_ha")
CONTROL_ID = os.environ.get("CONTROL_ID_PREFIX", NODE + "_")
SENSOR_ID = env("SENSOR_ID_PREFIX", NODE + "_")
SLAVE = int(env("MODBUS_SLAVE_ID", "1"))
INTERVAL = float(env("REFRESH_INTERVAL", "5"))
MPPTS = int(env("MPPT_COUNT", "1"))
if MPPTS not in (1, 2) or INTERVAL <= 0 or not 1 <= SLAVE <= 247:
    raise ValueError("Invalid MPPT count, poll interval or slave ID")
for topic in (ROOT, PREFIX, COMMAND):
    if not topic or any(c in topic for c in "+#") or topic.endswith("/"):
        raise ValueError(f"Invalid topic prefix {topic!r}")
WRITES = env("ENABLE_WRITES", "false").lower() == "true"
SIGNED = env("SIGNED_BATTERY_POWER", "true").lower() == "true"
SENSOR_CONFIGS = {
    "system_status": {"name": "System Status", "unit": None, "decimal": 1},
    "pv1_voltage": {
        "name": "PV1 Voltage",
        "unit": "V",
        "device_class": "voltage",
        "state_class": "measurement",
        "decimal": 1,
    },
    "pv2_voltage": {
        "name": "PV2 Voltage",
        "unit": "V",
        "device_class": "voltage",
        "state_class": "measurement",
        "decimal": 1,
    },
    "pv1_power": {
        "name": "PV1 Power",
        "unit": "W",
        "state_class": "measurement",
        "decimal": 1,
    },
    "pv2_power": {
        "name": "PV2 Power",
        "unit": "W",
        "state_class": "measurement",
        "decimal": 1,
    },
    "pv_power": {
        "name": "PV Power",
        "unit": "W",
        "state_class": "measurement",
        "decimal": 1,
    },
    "powerout": {
        "name": "Power Output",
        "unit": "W",
        "state_class": "measurement",
        "decimal": 1,
    },
    "powerout_apparent": {
        "name": "Apparent Power Output",
        "unit": "VA",
        "state_class": "measurement",
        "decimal": 1,
    },
    "ac_charge_power": {
        "name": "AC Charge Power",
        "unit": "W",
        "state_class": "measurement",
        "decimal": 1,
    },
    "battery_voltage": {
        "name": "Battery Voltage",
        "unit": "V",
        "device_class": "voltage",
        "state_class": "measurement",
        "decimal": 1,
    },
    "battery_soc": {
        "name": "Battery State of Charge",
        "unit": "%",
        "device_class": "battery",
        "state_class": "measurement",
        "decimal": 1,
    },
    "grid_volt": {
        "name": "Grid Voltage",
        "unit": "V",
        "device_class": "voltage",
        "state_class": "measurement",
        "decimal": 1,
    },
    "grid_freq": {
        "name": "Grid Frequency",
        "unit": "Hz",
        "state_class": "measurement",
        "decimal": 1,
    },
    "output_voltage": {
        "name": "Output Voltage",
        "unit": "V",
        "device_class": "voltage",
        "state_class": "measurement",
        "decimal": 1,
    },
    "output_freq": {
        "name": "Output Frequency",
        "unit": "Hz",
        "state_class": "measurement",
        "decimal": 1,
    },
    "inverter_temp": {
        "name": "Inverter Temperature",
        "unit": "°C",
        "device_class": "temperature",
        "state_class": "measurement",
        "decimal": 1,
    },
    "dcdc_temp": {
        "name": "DC-DC Temperature",
        "unit": "°C",
        "device_class": "temperature",
        "state_class": "measurement",
        "decimal": 1,
    },
    "load_percent": {
        "name": "Load Percentage",
        "unit": "%",
        "state_class": "measurement",
        "decimal": 1,
    },
    "buck1_temp": {
        "name": "Buck1 Temperature",
        "unit": "°C",
        "device_class": "temperature",
        "decimal": 1,
    },
    "buck2_temp": {
        "name": "Buck2 Temperature",
        "unit": "°C",
        "device_class": "temperature",
        "decimal": 1,
    },
    "output_current": {
        "name": "Output Current",
        "unit": "A",
        "device_class": "current",
        "decimal": 1,
    },
    "inverter_current": {
        "name": "Inverter Current",
        "unit": "A",
        "device_class": "current",
        "decimal": 1,
    },
    "ac_input_power": {
        "name": "AC Input Power",
        "unit": "W",
        "state_class": "measurement",
        "decimal": 1,
    },
    "fault_bit": {"name": "Fault Bit", "unit": None, "decimal": 1},
    "warning_bit": {"name": "Warning Bit", "unit": None, "decimal": 1},
    "warning_bit_high": {"name": "Warning Bit High", "unit": None, "decimal": 1},
    "warning_code": {"name": "Warning Code", "unit": None, "decimal": 1},
    "epv1_today": {
        "name": "PV1 Energy Today",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "epv1_total": {
        "name": "PV1 Energy Total",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "epv2_today": {
        "name": "PV2 Energy Today",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "epv2_total": {
        "name": "PV2 Energy Total",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "eac_charge_today": {
        "name": "AC Charge Energy Today",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "eac_charge_total": {
        "name": "AC Charge Energy Total",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "ebat_discharge_today": {
        "name": "Battery Discharge Energy Today",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "ebat_discharge_total": {
        "name": "Battery Discharge Energy Total",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "eac_discharge_today": {
        "name": "AC Discharge Energy Today",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "eac_discharge_total": {
        "name": "AC Discharge Energy Total",
        "unit": "kWh",
        "state_class": "total_increasing",
        "decimal": 1,
    },
    "ac_charge_current": {
        "name": "AC Charge Current",
        "unit": "A",
        "device_class": "current",
        "decimal": 1,
    },
    "ac_discharge_power": {"name": "AC Discharge Power", "unit": "W", "decimal": 1},
    "bat_discharge_power": {
        "name": "Battery Discharge Power",
        "unit": "W",
        "decimal": 1,
    },
    "battery_power": {"name": "Battery Power", "unit": "W", "decimal": 1},
}


def read_growatt(modbus_client: ModbusSerialClient) -> dict[str, float]:
    """Read input registers from Growatt inverter via Modbus."""
    result = modbus_client.read_input_registers(address=0, count=80, device_id=SLAVE)
    if result.isError():
        raise RuntimeError(f"Modbus read error: {result}")
    if len(result.registers) != 80:
        raise RuntimeError(f"Expected 80 input registers, got {len(result.registers)}")
    logger.debug("Modbus input read OK: slave={} address=0 count=80", SLAVE)
    r = result.registers
    values = {
        "system_status": r[0],
        "pv1_voltage": r[1] * 0.1,
        "pv2_voltage": r[2] * 0.1,
        "pv1_power": ((r[3] << 16) | r[4]) * 0.1,
        "pv2_power": ((r[5] << 16) | r[6]) * 0.1,
        "buck1_current": r[7] * 0.1,
        "buck2_current": r[8] * 0.1,
        "powerout": ((r[9] << 16) | r[10]) * 0.1,
        "powerout_apparent": ((r[11] << 16) | r[12]) * 0.1,
        "ac_charge_power": ((r[13] << 16) | r[14]) * 0.1,
        "ac_charge_va": ((r[15] << 16) | r[16]) * 0.1,
        "battery_voltage": r[17] * 0.01,
        "battery_soc": r[18],
        "bus_voltage": r[19] * 0.1,
        "grid_volt": r[20] * 0.1,
        "grid_freq": r[21] * 0.01,
        "output_voltage": r[22] * 0.1,
        "output_freq": r[23] * 0.01,
        "output_dc_voltage": r[24] * 0.1,
        "inverter_temp": r[25] * 0.1,
        "dcdc_temp": r[26] * 0.1,
        "load_percent": r[27] * 0.1,
        "bat_s_voltage": r[28] * 0.01,
        "bat_dsp_voltage": r[29] * 0.01,
        "time_total": ((r[30] << 16) | r[31]) * 0.5,  # seconds ×0.5
        "buck1_temp": r[32] * 0.1,
        "buck2_temp": r[33] * 0.1,
        "output_current": r[34] * 0.1,
        "inverter_current": r[35] * 0.1,
        "ac_input_power": ((r[36] << 16) | r[37]) * 0.1,
        "ac_input_va": ((r[38] << 16) | r[39]) * 0.1,
        "fault_bit": r[40],
        "warning_bit": r[41],
        "warning_bit_high": r[42],
        "warning_code": r[43],
        "device_type_code": r[44],
        "check_step": r[45],
        "production_mode": r[46],
        "constant_power_ok": r[47],
        "epv1_today": ((r[48] << 16) | r[49]) * 0.1,  # kWh
        "epv1_total": ((r[50] << 16) | r[51]) * 0.1,
        "epv2_today": ((r[52] << 16) | r[53]) * 0.1,
        "epv2_total": ((r[54] << 16) | r[55]) * 0.1,
        "eac_charge_today": ((r[56] << 16) | r[57]) * 0.1,
        "eac_charge_total": ((r[58] << 16) | r[59]) * 0.1,
        "ebat_discharge_today": ((r[60] << 16) | r[61]) * 0.1,
        "ebat_discharge_total": ((r[62] << 16) | r[63]) * 0.1,
        "eac_discharge_today": ((r[64] << 16) | r[65]) * 0.1,
        "eac_discharge_total": ((r[66] << 16) | r[67]) * 0.1,
        "ac_charge_current": r[68] * 0.1,
        "ac_discharge_power": ((r[69] << 16) | r[70]) * 0.1,
        "ac_discharge_va": ((r[71] << 16) | r[72]) * 0.1,
        "bat_discharge_power": ((r[73] << 16) | r[74]) * 0.1,
        "bat_discharge_va": ((r[75] << 16) | r[76]) * 0.1,
        "battery_power": ((r[77] << 16) | r[78]) * 0.1,  # signed int32
    }
    if SIGNED and r[77] >= 32768:
        values["battery_power"] = (((r[77] << 16) | r[78]) - 2**32) / 10
    values["pv_power"] = round(sum(values[f"pv{i}_power"] for i in range(1, MPPTS + 1)), 1)
    return values


WRITABLE_REGISTERS = {
    "output_enable": {
        "register": 0,
        "type": "holding",
        "name": "Output Enable",
        "device_type": "switch",
        "value_on": 0,
        "value_off": 256,
        "decimal": 1,
    },
    "output_source_priority": {
        "register": 1,
        "type": "holding",
        "name": "Output Source Priority",
        "device_type": "select",
        "options": ["battery-first", "pv-first", "grid-first", "pv-grid-first"],
        "values": [0, 1, 2, 3],
        "decimal": 1,
    },
    "charge_source_priority": {
        "register": 2,
        "type": "holding",
        "name": "Charge Source Priority",
        "device_type": "select",
        "options": ["pv-first", "pv-grid", "pv"],
        "values": [0, 1, 2],
        "decimal": 1,
    },
    "output_start": {
        "register": 3,
        "type": "holding",
        "name": "Output Start Hour",
        "device_type": "number",
        "unit": "h",
        "min": 0,
        "max": 23,
        "step": 1,
        "decimal": 1,
    },
    "output_end": {
        "register": 4,
        "type": "holding",
        "name": "Output End Hour",
        "device_type": "number",
        "unit": "h",
        "min": 0,
        "max": 23,
        "step": 1,
        "decimal": 1,
    },
    "charge_start": {
        "register": 5,
        "type": "holding",
        "name": "Charge Start Hour",
        "device_type": "number",
        "unit": "h",
        "min": 0,
        "max": 23,
        "step": 1,
        "decimal": 1,
    },
    "charge_end": {
        "register": 6,
        "type": "holding",
        "name": "Charge End Hour",
        "device_type": "number",
        "unit": "h",
        "min": 0,
        "max": 23,
        "step": 1,
        "decimal": 1,
    },
    "buzzer_enable": {
        "register": 22,
        "type": "holding",
        "name": "Buzzer Enable",
        "device_type": "switch",
        "value_on": 1,
        "value_off": 0,
        "decimal": 1,
    },
    "max_charge_current": {
        "register": 34,
        "type": "holding",
        "name": "Max Charge Current",
        "device_type": "number",
        "unit": "A",
        "min": 0,
        "max": 100,
        "step": 2,
        "decimal": 1,
    },
    "max_ac_charge_current": {
        "register": 38,
        "type": "holding",
        "name": "Max AC Charge Current",
        "device_type": "number",
        "unit": "A",
        "min": 0,
        "max": 10,
        "step": 2,
        "decimal": 1,
    },
    "battery_to_grid_point": {
        "register": 37,
        "type": "holding",
        "name": "Battery to Grid Percentage",
        "device_type": "number",
        "unit": "%",
        "min": 10,
        "max": 100.0,
        "step": 1,
        "decimal": 0.1,
    },
    "low_battery_cutoff_point": {
        "register": 82,
        "type": "holding",
        "name": "Low Battery Cutoff Percentage",
        "device_type": "number",
        "unit": "%",
        "min": 5,
        "max": 100,
        "step": 1,
        "decimal": 0.1,
    },
    "grid_to_battery_point": {
        "register": 95,
        "type": "holding",
        "name": "Grid to Battery Percentage",
        "device_type": "number",
        "unit": "%",
        "min": 5,
        "max": 100,
        "step": 1,
        "decimal": 0.1,
    },
}
for key, variable in [
    ("max_charge_current", "MAX_CHARGE_A"),
    ("max_ac_charge_current", "MAX_AC_CHARGE_A"),
]:
    cfg = WRITABLE_REGISTERS[key]
    cfg["max"] = int(env(variable, str(cfg["max"])))
commands: Queue[tuple[str, str]] = Queue()
discovery = Event()


def entities() -> dict[str, tuple[str, dict]]:
    """Build discovery topics and payloads keyed by register name."""
    items = {}
    for key, c in SENSOR_CONFIGS.items():
        if MPPTS == 1 and key.startswith(("pv2_", "epv2_")):
            continue
        # Keep the original retained discovery topic and unique ID on upgrades.
        uid = SENSOR_ID + (env("PV_DISCOVERY_KEY", key) if key == "pv_power" else key)
        path = f"{PREFIX}/{uid}"
        data = dict(
            unique_id=uid,
            name=c["name"],
            device=DEVICE_INFO,
            state_topic=path + "/state",
        )
        for field in ("unit", "device_class", "state_class"):
            if c.get(field):
                data["unit_of_measurement" if field == "unit" else field] = c[field]
        items[key] = (path + "/config", data)
    for key, c in WRITABLE_REGISTERS.items():
        kind = c["device_type"] if WRITES else "sensor"
        path = f"{COMMAND}/{key}"
        data = dict(
            unique_id=CONTROL_ID + key,
            name=c["name"],
            device=DEVICE_INFO,
            state_topic=path + "/state",
        )
        if WRITES:
            data["command_topic"] = path + "/set"
        if kind == "switch":
            data.update(payload_on=str(c["value_on"]), payload_off=str(c["value_off"]))
        elif kind == "number":
            data.update({k: c[k] for k in ("min", "max", "step")}, mode="box")
        elif kind == "select":
            data["options"] = c["options"]
        if c.get("unit"):
            data["unit_of_measurement"] = c["unit"]
        items[key] = (f"{ROOT}/{kind}/{NODE}/{key}/config", data)
    return items


def connected(
    client: mqtt.Client, userdata: Any, flags: Any, reason: Any, properties: Any
) -> None:
    """Refresh discovery and subscribe only to this inverter's commands."""
    if reason == 0:
        discovery.set()
        if WRITES:
            client.subscribe(COMMAND + "/+/set")


def receive(client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
    """Queue live commands for the serial polling thread."""
    key = msg.topic.split("/")[-2] if "/" in msg.topic else ""
    if (
        WRITES
        and not msg.retain
        and key in WRITABLE_REGISTERS
        and msg.topic == f"{COMMAND}/{key}/set"
    ):
        commands.put((key, msg.payload.decode(errors="replace").strip()))


def encode(key: str, payload: str) -> int:
    """Validate a control value and convert it to raw register units."""
    c = WRITABLE_REGISTERS[key]
    if c["device_type"] == "select":
        return c["values"][c["options"].index(payload)]
    if c["device_type"] == "switch":
        if payload not in (str(c["value_on"]), str(c["value_off"])):
            raise ValueError("Invalid switch value")
        return int(payload)
    val = Decimal(payload)
    if (
        not val.is_finite()
        or not c["min"] <= val <= c["max"]
        or (val - c["min"]) % c["step"]
    ):
        raise ValueError("Outside allowed range or step")
    return int(val / Decimal(str(c["decimal"])))


def poll(bus: ModbusSerialClient, client: mqtt.Client, items: dict) -> None:
    """Publish telemetry and read back control states from the inverter."""
    values = read_growatt(bus)
    if discovery.is_set():
        discovery.clear()
        for key, (topic, data) in items.items():
            if key in WRITABLE_REGISTERS:
                old = "sensor" if WRITES else WRITABLE_REGISTERS[key]["device_type"]
                client.publish(f"{ROOT}/{old}/{NODE}/{key}/config", "", retain=True)
            client.publish(topic, json.dumps(data), retain=True)
    for key, value in values.items():
        if key in items:
            client.publish(
                items[key][1]["state_topic"], str(round(value, 2)), retain=True
            )
    result = bus.read_holding_registers(address=0, count=96, device_id=SLAVE)
    if result.isError():
        raise RuntimeError(str(result))
    if len(result.registers) != 96:
        raise RuntimeError(f"Expected 96 holding registers, got {len(result.registers)}")
    logger.debug("Modbus holding read OK: slave={} address=0 count=96", SLAVE)
    for key, c in WRITABLE_REGISTERS.items():
        raw = result.registers[c["register"]]
        state = str(round(raw * c["decimal"], 2))
        if "options" in c and raw in c["values"]:
            state = c["options"][c["values"].index(raw)]
        client.publish(items[key][1]["state_topic"], state, retain=True)


def main() -> None:
    """Run a single serial connection per inverter."""
    import sys

    logger.remove()
    logger.add(sys.stderr, level=env("LOG_LEVEL", "INFO").upper())
    bus = ModbusSerialClient(
        port=env("MODBUS_PORT", "/dev/ttyUSB0"),
        baudrate=int(env("MODBUS_BAUDRATE", "9600")),
        timeout=2,
    )
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=CLIENT)
    client.on_connect = connected
    client.on_message = receive
    if env("MQTT_USERNAME"):
        client.username_pw_set(env("MQTT_USERNAME"), env("MQTT_PASSWORD"))
    items = entities()
    logger.info("Starting {} {} on {} writes={}", MODEL, SERIAL, NODE, WRITES)
    client.connect_async(env("MQTT_BROKER", "localhost"), int(env("MQTT_PORT", "1883")))
    client.loop_start()
    try:
        while True:
            try:
                if client.is_connected():
                    poll(bus, client, items)
                else:
                    logger.debug("Modbus poll skipped: MQTT disconnected")
                key, payload = commands.get(timeout=INTERVAL)
                if WRITES and client.is_connected():
                    result = bus.write_register(
                        WRITABLE_REGISTERS[key]["register"],
                        encode(key, payload),
                        device_id=SLAVE,
                    )
                    if result.isError():
                        raise RuntimeError(str(result))
            except Empty:
                continue
            except Exception as exc:
                logger.error("Bridge error: {}", exc)
                time.sleep(INTERVAL)
    finally:
        client.disconnect()
        client.loop_stop()
        bus.close()


if __name__ == "__main__":
    main()

