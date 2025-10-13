"""Growatt SPF5000ES Modbus to Home Assistant MQTT Discovery."""

import os
import time
import json
from datetime import datetime
import paho.mqtt.client as mqtt
from pymodbus.client.sync import ModbusSerialClient


# MQTT Configuration
MQTT_BROKER = os.getenv('MQTT_BROKER', '10.10.40.141')
MQTT_PORT = int(os.getenv('MQTT_PORT', '1883'))
MQTT_TOPIC_PREFIX = os.getenv('MQTT_TOPIC_PREFIX', 'homeassistant/sensor/growatt')
MQTT_USERNAME = os.getenv('MQTT_USERNAME') or None
MQTT_PASSWORD = os.getenv('MQTT_PASSWORD') or None

# Modbus Configuration
MODBUS_SLAVE_ID = int(os.getenv('MODBUS_SLAVE_ID', '1'))
MODBUS_PORT = os.getenv('MODBUS_PORT', '/dev/ttyUSB0')

# Home Assistant Discovery Configuration
DEVICE_INFO = {
    "identifiers": ["growatt_inverter_ZRK0CK80FU"],
    "manufacturer": "Growatt",
    "model": "SPF5000ES",
    "name": "Growatt Inverter"
}

# Sensor configuration mapping
SENSOR_CONFIGS = {
    'pvstatus': {'name': 'PV Status', 'unit': None, 'decimal': 1},
    'fault_code': {'name': 'Fault Code', 'unit': None, 'decimal': 1},
    'warning_code': {'name': 'Warning Code', 'unit': None, 'decimal': 1},
    'pvpowerout': {'name': 'PV Power Output', 'unit': 'W', 'state_class': 'measurement', 'decimal': 0.1},
    'powerout': {'name': 'Power Output', 'unit': 'W', 'state_class': 'measurement', 'decimal': 0.1},
    'powerin': {'name': 'Power Input', 'unit': 'W', 'state_class': 'measurement', 'decimal': 0.1},
    'powerbat': {'name': 'Power Battery', 'unit': 'W', 'state_class': 'measurement', 'decimal': 0.1},
    'bat_charge_power': {'name': 'Battery Charge Power', 'unit': 'W', 'state_class': 'measurement', 'decimal': 0.1},
    'bat_charge_current': {'name': 'Battery Charge Current', 'unit': 'A', 'device_class': 'current', 'decimal': 0.1},
    'bat_discharge_power': {'name': 'Battery Discharge Power', 'unit': 'W', 'state_class': 'measurement', 'decimal': 0.1},
    'batterySoc': {'name': 'Battery State of Charge', 'unit': '%', 'device_class': 'battery', 'state_class': 'measurement', 'decimal': 1},
    'grid_volt': {'name': 'Grid Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 0.1},
    'line_freq': {'name': 'Grid Frequency', 'unit': 'Hz', 'state_class': 'measurement', 'decimal': 0.01},
    'invtemp': {'name': 'Inverter Temperature', 'unit': '°C', 'device_class': 'temperature', 'state_class': 'measurement', 'decimal': 0.1},
    'dcdctemp': {'name': 'DC-DC Temperature', 'unit': '°C', 'device_class': 'temperature', 'state_class': 'measurement', 'decimal':0.1},
    'loadpercent': {'name': 'Load Percentage', 'unit': '%', 'decimal': 0.1},
    'inverter_current': {'name': 'Inverter Current', 'unit': 'A', 'device_class': 'current', 'state_class': 'measurement', 'decimal': 0.1},
    'output_current': {'name': 'Output Current', 'unit': 'A', 'device_class': 'current', 'state_class': 'measurement', 'decimal': 0.1},
    'op_dc_voltage': {'name': 'Output DC Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 0.1},
    'pv1_voltage': {'name': 'PV1 Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 0.1},
    'constant_power_ok': {'name': 'Constant Power OK', 'unit': None, 'decimal': 1},
}


def create_ha_discovery_config(unique_id, name, unit=None, device_class=None, state_class=None):
    """Create Home Assistant MQTT discovery configuration"""
    config = {
        "unique_id": unique_id,
        "name": name,
        "state_topic": f"{MQTT_TOPIC_PREFIX}/{unique_id}/state",
        "device": DEVICE_INFO
    }
    
    if unit:
        config["unit_of_measurement"] = unit
    
    if device_class:
        config["device_class"] = device_class
    
    if state_class:
        config["state_class"] = state_class
    
    return config


def read_growatt(modbus_client) -> dict:
    """Read input registers from Growatt inverter via Modbus."""
    result = modbus_client.read_input_registers(address=0, count=80, unit=MODBUS_SLAVE_ID)
    if result.isError():
        raise RuntimeError(f"Modbus read error: {result}")

    r = result.registers

    values = {
        "pvstatus": r[0],
        "loadpercent": r[27],
        "batterySoc": r[18],
        "powerin": ((r[36] << 16) | r[37]) * 1,
        "constant_power_ok": r[47],
        "grid_volt": r[20] * 1,
        "line_freq": r[21] * 1,
        "powerout": ((r[9] << 16) | r[10]) * 1,
        "inverter_current": r[35] * 1,
        "output_current": r[34] * 1,
        "op_dc_voltage": r[24],
        "pv1_voltage": r[1],
        "pvpowerout": ((r[3] << 16) | r[4]),
        "bat_charge_power": ((r[69 - 64] << 16) | r[70 - 64]),
        "bat_charge_current": r[68 - 64],
        "bat_discharge_power": ((r[73 - 64] << 16) | r[74 - 64]),
        "powerbat": ((r[77 - 64] << 16) | r[78 - 64]),
        "invtemp": r[25],
        "dcdctemp": r[26],
        "fault_code": r[42],
        "warning_code": r[43],
    }

    # Round all numeric values
    values = {k: round(v, 2) if isinstance(v, (int, float)) else v for k, v in values.items()}

    return values


def publish_to_home_assistant(mqtt_client, values, discovery_sent):
    """Publish sensor values to Home Assistant via MQTT discovery."""
    timestamp = datetime.now().isoformat(timespec="seconds")
    
    for key, config in SENSOR_CONFIGS.items():
        if key in values:
            unique_id = f"growatt_{key}"
            
            # Publish discovery configuration (only once or when not retained)
            if not discovery_sent:
                discovery_config = create_ha_discovery_config(
                    unique_id,
                    config['name'],
                    unit=config.get('unit'),
                    device_class=config.get('device_class'),
                    state_class=config.get('state_class')
                )
                
                mqtt_client.publish(
                    f"{MQTT_TOPIC_PREFIX}/{unique_id}/config",
                    json.dumps(discovery_config),
                    retain=True
                )
            
            # Apply decimal multiplier and publish state
            value = values[key] * config['decimal']
            mqtt_client.publish(
                f"{MQTT_TOPIC_PREFIX}/{unique_id}/state",
                str(round(value, 2)),
                retain=True
            )
    
    print(f"Published {len(values)} sensors at {timestamp}")
    return True


def main():
    """Main loop - read Modbus and publish to Home Assistant."""
    # Initialize Modbus client
    modbus_client = ModbusSerialClient(
        method="rtu",
        port=MODBUS_PORT,
        baudrate=9600,
        parity="N",
        stopbits=1,
        bytesize=8,
        timeout=2,
    )
    
    # Initialize MQTT client
    mqtt_client = mqtt.Client(client_id="growatt_modbus_ha")
    
    # Set MQTT credentials if required
    if MQTT_USERNAME and MQTT_PASSWORD:
        mqtt_client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    
    # Connect to MQTT broker
    print(f"Connecting to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}...")
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_client.loop_start()
    
    # Connect to Modbus device
    print(f"Connecting to Modbus device at {MODBUS_PORT}...")
    if not modbus_client.connect():
        raise ConnectionError("Modbus connection failed")
    
    print("Starting Growatt Modbus to Home Assistant bridge...")
    discovery_sent = False
    
    try:
        while True:
            try:
                # Read data from Modbus
                values = read_growatt(modbus_client)
                
                # Publish to Home Assistant
                discovery_sent = publish_to_home_assistant(mqtt_client, values, discovery_sent)
                
                # Optional: print values for debugging
                print(f"Values: {json.dumps(values, indent=2)}")
                
            except Exception as e:
                print(f"Error in main loop: {e}")
                discovery_sent = False  # Retry discovery on next successful read
            
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        modbus_client.close()
        mqtt_client.loop_stop()
        mqtt_client.disconnect()
        print("Disconnected.")


if __name__ == "__main__":
    main()
