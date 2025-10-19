"""Growatt SPF5000ES Modbus to Home Assistant MQTT Discovery."""

import os
import time
import json
from datetime import datetime
import paho.mqtt.client as mqtt
from pymodbus.client import ModbusSerialClient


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
    'system_status': {'name': 'System Status', 'unit': None, 'decimal': 1},

    # PV measurements
    'pv1_voltage': {'name': 'PV1 Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 1},
    # 'pv2_voltage': {'name': 'PV2 Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 1},
    'pv1_power': {'name': 'PV1 Power', 'unit': 'W', 'state_class': 'measurement', 'decimal': 1},
    # 'pv2_power': {'name': 'PV2 Power', 'unit': 'W', 'state_class': 'measurement', 'decimal': 1},
    'pvpowerout': {'name': 'PV Power Output', 'unit': 'W', 'state_class': 'measurement', 'decimal': 1},

    # Buck converters
    # 'buck1_current': {'name': 'Buck1 Current', 'unit': 'A', 'device_class': 'current', 'state_class': 'measurement', 'decimal': 1},
    # 'buck2_current': {'name': 'Buck2 Current', 'unit': 'A', 'device_class': 'current', 'state_class': 'measurement', 'decimal': 1},

    # AC/DC power
    'powerout': {'name': 'Power Output', 'unit': 'W', 'state_class': 'measurement', 'decimal': 1},
    'powerout_apparent': {'name': 'Apparent Power Output', 'unit': 'VA', 'state_class': 'measurement', 'decimal': 1},
    'ac_charge_power': {'name': 'AC Charge Power', 'unit': 'W', 'state_class': 'measurement', 'decimal': 1},
    # 'ac_charge_va': {'name': 'AC Charge Apparent Power', 'unit': 'VA', 'state_class': 'measurement', 'decimal': 1},

    # Battery and bus
    'battery_voltage': {'name': 'Battery Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 1},
    'battery_soc': {'name': 'Battery State of Charge', 'unit': '%', 'device_class': 'battery', 'state_class': 'measurement', 'decimal': 1},
    # 'bus_voltage': {'name': 'Bus Voltage', 'unit': 'V', 'device_class': 'voltage', 'decimal': 1},

    # Grid and output
    'grid_volt': {'name': 'Grid Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 1},
    'grid_freq': {'name': 'Grid Frequency', 'unit': 'Hz', 'state_class': 'measurement', 'decimal': 1},
    'output_voltage': {'name': 'Output Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 1},
    'output_freq': {'name': 'Output Frequency', 'unit': 'Hz', 'state_class': 'measurement', 'decimal': 1},

    # Temperatures
    # 'output_dc_voltage': {'name': 'Output DC Voltage', 'unit': 'V', 'device_class': 'voltage', 'state_class': 'measurement', 'decimal': 1},
    'inverter_temp': {'name': 'Inverter Temperature', 'unit': '°C', 'device_class': 'temperature', 'state_class': 'measurement', 'decimal': 1},
    'dcdc_temp': {'name': 'DC-DC Temperature', 'unit': '°C', 'device_class': 'temperature', 'state_class': 'measurement', 'decimal': 1},

    # Load and battery voltages
    'load_percent': {'name': 'Load Percentage', 'unit': '%', 'state_class': 'measurement', 'decimal': 1},
    # 'bat_s_voltage': {'name': 'Battery S Voltage', 'unit': 'V', 'decimal': 1},
    # 'bat_dsp_voltage': {'name': 'Battery DSP Voltage', 'unit': 'V', 'decimal': 1},

    # Work time
    # 'time_total': {'name': 'Total Work Time', 'unit': 's', 'decimal': 1},

    # Currents and temps
    'buck1_temp': {'name': 'Buck1 Temperature', 'unit': '°C', 'device_class': 'temperature', 'decimal': 1},
    'buck2_temp': {'name': 'Buck2 Temperature', 'unit': '°C', 'device_class': 'temperature', 'decimal': 1},
    'output_current': {'name': 'Output Current', 'unit': 'A', 'device_class': 'current', 'decimal': 1},
    'inverter_current': {'name': 'Inverter Current', 'unit': 'A', 'device_class': 'current', 'decimal': 1},

    # AC input
    'ac_input_power': {'name': 'AC Input Power', 'unit': 'W', 'state_class': 'measurement', 'decimal': 1},
    # 'ac_input_va': {'name': 'AC Input Apparent Power', 'unit': 'VA', 'state_class': 'measurement', 'decimal': 1},

    # Faults and warnings
    'fault_bit': {'name': 'Fault Bit', 'unit': None, 'decimal': 1},
    'warning_bit': {'name': 'Warning Bit', 'unit': None, 'decimal': 1},
    'warning_bit_high': {'name': 'Warning Bit High', 'unit': None, 'decimal': 1},
    'warning_code': {'name': 'Warning Code', 'unit': None, 'decimal': 1},

    # Device info and flags
    # 'device_type_code': {'name': 'Device Type Code', 'unit': None, 'decimal': 1},
    # 'check_step': {'name': 'Check Step', 'unit': None, 'decimal': 1},
    # 'production_mode': {'name': 'Production Line Mode', 'unit': None, 'decimal': 1},
    # 'constant_power_ok': {'name': 'Constant Power OK', 'unit': None, 'decimal': 1},

    # Energy counters
    'epv1_today': {'name': 'PV1 Energy Today', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    'epv1_total': {'name': 'PV1 Energy Total', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    # 'epv2_today': {'name': 'PV2 Energy Today', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    # 'epv2_total': {'name': 'PV2 Energy Total', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    'eac_charge_today': {'name': 'AC Charge Energy Today', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    'eac_charge_total': {'name': 'AC Charge Energy Total', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    'ebat_discharge_today': {'name': 'Battery Discharge Energy Today', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    'ebat_discharge_total': {'name': 'Battery Discharge Energy Total', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    'eac_discharge_today': {'name': 'AC Discharge Energy Today', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    'eac_discharge_total': {'name': 'AC Discharge Energy Total', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},

    # Charge/discharge
    'ac_charge_current': {'name': 'AC Charge Current', 'unit': 'A', 'device_class': 'current', 'decimal': 1},
    'ac_discharge_power': {'name': 'AC Discharge Power', 'unit': 'W', 'decimal': 1},
    # 'ac_discharge_va': {'name': 'AC Discharge Apparent Power', 'unit': 'VA', 'decimal': 1},
    'bat_discharge_power': {'name': 'Battery Discharge Power', 'unit': 'W', 'decimal': 1},
    # 'bat_discharge_va': {'name': 'Battery Discharge Apparent Power', 'unit': 'VA', 'decimal': 1},
    'battery_power': {'name': 'Battery Power', 'unit': 'W', 'decimal': 1},

    # Misc
    # 'slave_exist_count': {'name': 'Slave Exist Count', 'unit': None, 'decimal': 1},
    # 'battery_overcharge': {'name': 'Battery Overcharge Flag', 'unit': None, 'decimal': 1},
    # 'mppt_fan_speed': {'name': 'MPPT Fan Speed', 'unit': '%', 'decimal': 1},
    # 'inverter_fan_speed': {'name': 'Inverter Fan Speed', 'unit': '%', 'decimal': 1},
    # 'total_charge_current': {'name': 'Total Charge Current', 'unit': 'A', 'decimal': 1},
    # 'eop_discharge_today': {'name': 'Output Discharge Energy Today', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    # 'eop_discharge_total': {'name': 'Output Discharge Energy Total', 'unit': 'kWh', 'state_class': 'total_increasing', 'decimal': 1},
    # 'parallel_charge_current': {'name': 'Parallel Charge Current', 'unit': 'A', 'decimal': 1},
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
    result = modbus_client.read_input_registers(address=0, count=80, device_id=MODBUS_SLAVE_ID)
    if result.isError():
        raise RuntimeError(f"Modbus read error: {result}")

    r = result.registers

    # values = {
    #     "pvstatus": r[0],
    #     "pv1_voltage": r[1],
    #     "pvpowerout": ((r[3] << 16) | r[4]),
    #     "buck1_current": r[7],
    #     "powerout": ((r[9] << 16) | r[10]),
    #     # "powerout_apparent": ((r[11] << 16) | r[12]),
    #     "ac_charge_power": ((r[13] << 16) | r[14]),
    #     "battery_voltage": r[17] * 0.1,
    #     "battery_soc": r[18],
    #     "grid_volt": r[20],
    #     "grid_freq": r[21],
    #     "output_voltage": r[22],
    #     "output_freq": r[23],
    #     "inverter_temp": r[25],
    #     "dcdc_temp": r[26],
    #     "load_percent": r[27],
    #     # "inverter_current": r[35],
    #     # "output_current": r[34],
    #     "powerin": ((r[36] << 16) | r[37]) * 1,
    #     "fault_bit": r[40],
    #     "warning_bit": r[41],
    #     "warning_code": r[43],
    #     "constant_power_ok": r[47],
    #     "bat_charge_power": ((r[69 - 64] << 16) | r[70 - 64]),
    #     "bat_charge_current": r[68 - 64],
    #     "bat_discharge_power": ((r[73 - 64] << 16) | r[74 - 64]),
    #     "powerbat": ((r[77 - 64] << 16) | r[78 - 64]),

    # }
    values = {
        # 00–02
        "system_status": r[0],
        "pv1_voltage": r[1] * 0.1,
        "pv2_voltage": r[2] * 0.1,

        # 03–06 PV power
        "pv1_power": ((r[3] << 16) | r[4]) * 0.1,
        "pv2_power": ((r[5] << 16) | r[6]) * 0.1,

        # 07–08 Buck converters
        "buck1_current": r[7] * 0.1,
        "buck2_current": r[8] * 0.1,

        # 09–10 Output active power
        "powerout": ((r[9] << 16) | r[10]) * 0.1,

        # 11–12 Output apparent power
        "powerout_apparent": ((r[11] << 16) | r[12]) * 0.1,

        # 13–16 AC charge power
        "ac_charge_power": ((r[13] << 16) | r[14]) * 0.1,
        "ac_charge_va": ((r[15] << 16) | r[16]) * 0.1,

        # 17–19 Battery and bus
        "battery_voltage": r[17] * 0.01,
        "battery_soc": r[18],
        "bus_voltage": r[19] * 0.1,

        # 20–23 Grid and output
        "grid_volt": r[20] * 0.1,
        "grid_freq": r[21] * 0.01,
        "output_voltage": r[22] * 0.1,
        "output_freq": r[23] * 0.01,

        # 24–26 DC, inverter, and DC-DC temps
        "output_dc_voltage": r[24] * 0.1,
        "inverter_temp": r[25] * 0.1,
        "dcdc_temp": r[26] * 0.1,

        # 27–29 Load and battery voltages (DSP)
        "load_percent": r[27] * 0.1,
        "bat_s_voltage": r[28] * 0.01,
        "bat_dsp_voltage": r[29] * 0.01,

        # 30–31 Total run time
        "time_total": ((r[30] << 16) | r[31]) * 0.5,  # seconds ×0.5

        # 32–35 Temperatures and currents
        "buck1_temp": r[32] * 0.1,
        "buck2_temp": r[33] * 0.1,
        "output_current": r[34] * 0.1,
        "inverter_current": r[35] * 0.1,

        # 36–39 AC input power
        "ac_input_power": ((r[36] << 16) | r[37]) * 0.1,
        "ac_input_va": ((r[38] << 16) | r[39]) * 0.1,

        # 40–43 Fault/warning
        "fault_bit": r[40],
        "warning_bit": r[41],
        "warning_bit_high": r[42],
        "warning_code": r[43],

        # 44–47 Device and test flags
        "device_type_code": r[44],
        "check_step": r[45],
        "production_mode": r[46],
        "constant_power_ok": r[47],

        # 48–67 Energy counters
        "epv1_today": ((r[48] << 16) | r[49]) * 0.1,     # kWh
        "epv1_total": ((r[50] << 16) | r[51]) * 0.1,
        "epv2_today": ((r[52] << 16) | r[53]) * 0.1,
        "epv2_total": ((r[54] << 16) | r[55]) * 0.1,
        "eac_charge_today": ((r[56] << 16) | r[57]) * 0.1,
        "eac_charge_total": ((r[58] << 16) | r[59]) * 0.1,
        "ebat_discharge_today": ((r[60] << 16) | r[61]) * 0.1,
        "ebat_discharge_total": ((r[62] << 16) | r[63]) * 0.1,
        "eac_discharge_today": ((r[64] << 16) | r[65]) * 0.1,
        "eac_discharge_total": ((r[66] << 16) | r[67]) * 0.1,

        # 68–76 Battery charge/discharge
        "ac_charge_current": r[68] * 0.1,
        "ac_discharge_power": ((r[69] << 16) | r[70]) * 0.1,
        "ac_discharge_va": ((r[71] << 16) | r[72]) * 0.1,
        "bat_discharge_power": ((r[73] << 16) | r[74]) * 0.1,
        "bat_discharge_va": ((r[75] << 16) | r[76]) * 0.1,
        "battery_power": ((r[77] << 16) | r[78]) * 0.1,  # signed int32

        # 79–82 Misc
        # "slave_exist_count": r[79],
        # "battery_overcharge": r[80],
        # "mppt_fan_speed": r[81],
        # "inverter_fan_speed": r[82],

        # 83–88 Total charge/discharge energy
        # "total_charge_current": r[83] * 0.1,
        # "eop_discharge_today": ((r[85] << 16) | r[86]) * 0.1,
        # "eop_discharge_total": ((r[87] << 16) | r[88]) * 0.1,

        # 90 Parallel systems
        #"parallel_charge_current": r[90] * 0.1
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
