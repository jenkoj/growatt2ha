# Growatt SPF5000ES to Home Assistant Bridge

A Docker container that reads data from **Growatt SPF5000ES** inverter via Modbus RTU (RS485) and publishes it to Home Assistant using MQTT Discovery. Also supports **bidirectional communication** - writing settings back to the inverter via MQTT commands.

> **Note**: This implementation is specifically designed for the **SPF5000ES** model, but can be adapted for other Growatt inverters by modifying the register mappings in the code.

## Features

- **Bidirectional Communication**: Read sensor data AND write settings via MQTT
- **Direct Modbus RTU** communication over RS485
- **Automatic Home Assistant MQTT Discovery** for sensors and controls
- **Configurable Logging** with Loguru (DEBUG, INFO, WARNING, ERROR levels)
- **Configurable Refresh Rate** (recommended: 1-2 seconds on Raspberry Pi)
- **Writable Parameters**:
  - Output and Charger Source Priority
  - AC and Battery Charging Current Limits
  - Bulk and Float Charging Voltages
  - Battery Type Selection
  - Power Saving Mode
- **Home Assistant Controls**: Automatic discovery of switches, number inputs, and select dropdowns
- **Production Ready**: Lightweight Docker container with proper error handling
- **Environment Variable Configuration**: No code changes needed for deployment

## Hardware Requirements

### Inverter Compatibility
- **Primary**: Growatt SPF5000ES (tested and verified)
- **Other Models**: any growatt inverter should be comptabile as long as config is updated

### RS485 Connection
- **USB to RS485 Converter** (tested with cheap AliExpress converters)
- **Wiring**: connect to terminals **7 and 8** on the inverter (NOT 1 and 2 as manual suggests)
  - Strip UTP, connect it to relvant port in inverter
  - Terminal 7: RS485 A
  - Terminal 8: RS485 B

converter:
<img src="https://github.com/user-attachments/assets/4c804ff8-b593-48bc-bc3c-733b636428cc" width="20%">

⚠️ **Important**: The official manual incorrectly states terminals 1 and 2 for RS485. Use terminals 7 and 8 instead.





### Tested Hardware
- **Raspberry Pi 3B+** (achieves 1-2 second refresh rates)
- **USB/RS485 Converter** from AliExpress

## Documentation & References

### Official Documentation
- **SPF5000ES Manual**: [PDF Link](https://autosolar.es/pdf/manual-spf-3500-5000.pdf) (Note: RS485 wiring info is incorrect)
- **Modbus Protocol**: [OffGrid Modbus Protocol V0.14](https://www.amosplanet.org/wp-content/uploads/2022/05/OffGrid-Modbus-RS485RS232-RTU-Protocol-V0.14-20210420.pdf)

### Inspiration & Credits
This project was inspired by and builds upon:
- [rodrigojfernandez/Growatt_SPF5000ES_HomeAssistant](https://github.com/rodrigojfernandez/Growatt_SPF5000ES_HomeAssistant) - Correct RS485 wiring info
- [Performance20/growatt2mqtt](https://github.com/Performance20/growatt2mqtt) - Original concept
- [nygma2004/growatt2mqtt](https://github.com/nygma2004/growatt2mqtt) - Additional inspiration

## Quick Start

### Using Docker Compose

Keep the checked-in Compose file as a template. Supply these required variables through your deployment system or shell before starting Compose.

| Variable | Purpose |
| --- | --- |
| `GROWATT_MODEL` | Inverter model |
| `GROWATT_SERIAL` | Stable serial number |
| `GROWATT_ID` | Unique MQTT node ID using letters, digits, underscores or hyphens |
| `MQTT_BROKER` | Broker hostname |

Set `GROWATT_NAME` for the display name and `MPPT_COUNT` to 1 or 2. Use separate Compose projects and unique node IDs for multiple inverters. Set `MODBUS_DEVICE` to the host serial path and `SERIAL_GID` to the numeric group that owns the device. Supply `MQTT_USERNAME` and `MQTT_PASSWORD` through your deployment system if needed.

```sh
docker compose config --quiet
docker compose build
docker run --rm -i --network none growatt2ha:0.0.5 python - < test_bridge.py
```

The test uses simulated registers without hardware or network access. To start the bridge after configuring the device, run `docker compose up -d`. Writes are disabled by default. Check register compatibility and current limits for your model before opting into `ENABLE_WRITES=true`.

### Upgrading to 0.0.5

The aggregate `pv_power` measurement sums the configured PV inputs from one poll. Individual readings remain available. Existing deployments that used `pvpowerout` should set `PV_DISCOVERY_KEY=pvpowerout` before upgrading to reuse the old retained discovery topic and unique ID. Home Assistant may keep the existing entity name. Preserve the node, device and topic IDs on upgrades. Only set an empty `CONTROL_ID_PREFIX` for legacy controllers that used unprefixed IDs.

### Running directly with Python

Install dependencies with `python3 -m pip install -r requirements.txt`. Set the same required variables and use `MODBUS_PORT` for the local serial device. Run `python3 modbus_to_ha.py`.

## Configuration

### Environment Variables

See `docker-compose.yml` for defaults. Optional MQTT and discovery overrides inherit the bridge defaults when unset. Signed battery power decoding is enabled by default. Incomplete register reads are rejected.

### Log Levels

- **DEBUG**: Detailed MQTT messages, raw register values, processing info
- **INFO**: Connection status, sensor counts, startup/shutdown messages  
- **WARNING**: Invalid values, unknown registers, minor issues
- **ERROR**: Connection failures, Modbus errors, critical issues

## Home Assistant Integration

### Automatic Discovery

The bridge automatically creates the following in Home Assistant:

#### Sensors (Read-Only)
- **System Status**: Current operating mode
- **Fault/Warning Codes**: Error diagnostics
- **PV Measurements**: Voltage, current, power from solar panels
- **Battery Metrics**: SoC, voltage, charge/discharge power and current
- **Grid Information**: Voltage, frequency, grid tie status
- **Power Flow**: Input/output power, AC charging power
- **Temperature**: Inverter and DC-DC converter temperatures
- **Various Currents**: Load, battery, charging currents

#### Controls (Read/Write)
- **Output Source Priority**: Solar-Battery-Grid / Solar-Grid-Battery / SBU
- **Charger Source Priority**: Solar-Grid / Solar-Only / Solar-Grid-Hybrid
- **AC Charging Current**: 2-60A limit adjustment
- **Battery Charging Current**: 10-120A limit adjustment  
- **Battery Voltage Thresholds**: Cut-off, bulk charge, float charge voltages
- **Battery Type**: User-defined settings
- **Power Saving Mode**: Enable/disable power saving

### MQTT Topics

#### Sensor Data (Published by bridge)
```
homeassistant/sensor/{node}/{node}_{sensor_name}/state
```

#### Commands (Subscribed by bridge)
```
{node}/command/{setting_name}/set
```

#### Discovery (Auto-published)
```
homeassistant/{device_type}/{node}/{unique_id}/config
```

## Monitoring & Troubleshooting

### Viewing Logs

Docker Compose:
```bash
docker-compose logs -f
```

Docker CLI:
```bash
docker logs -f growatt2ha
```

### Common Issues

**Serial port access issues:**

- Ensure the device path is correct: `ls -la /dev/ttyUSB*`
- Check the configured device path and serial group ID
- On Linux, add user to `dialout` group on host system
- Verify RS485 wiring to terminals **7 and 8** (not 1 and 2)

**MQTT connection issues:**

- Verify MQTT broker is accessible from container network
- Check credentials if authentication is enabled  
- Ensure firewall allows port 1883 (or your custom port)
- Test MQTT connectivity: `mosquitto_pub -h broker_ip -t test -m "hello"`

**Modbus communication issues:**

- Check baud rate settings (should be 9600 for SPF5000ES)
- Make sure that A nad B wired correctly
- Verify slave ID matches inverter configuration
- Ensure only one device is communicating with inverter at a time
- Try different refresh intervals (slower = more reliable)
- I noticed that inverter shuts down modbus protocol in case of malfunctions (invalid registers, baudrate, wiring, etc). In such case perform complete restart of the inverter to enable modbus again
**Performance optimization:**

- **Raspberry Pi**: Use `REFRESH_INTERVAL=1` or `2` for optimal performance
- **Other systems**: Start with `REFRESH_INTERVAL=5` and adjust as needed
- **Debug mode**: Set `LOG_LEVEL=DEBUG` to see detailed register reads

## Development & Customization

### Adapting for Other Inverters

To modify for other Growatt models:

1. **Update register mappings** in `SENSOR_CONFIGS` and `WRITABLE_REGISTERS`
2. **Modify Modbus addresses** according to your inverter's protocol documentation
3. **Adjust device info** in `DEVICE_INFO` section
4. **Test thoroughly** with your specific hardware

### Register Documentation

- **SPF5000ES Protocol**: See [Modbus Protocol PDF](https://www.amosplanet.org/wp-content/uploads/2022/05/OffGrid-Modbus-RS485RS232-RTU-Protocol-V0.14-20210420.pdf)
- **Register mapping**: Input registers (read-only) and Holding registers (read/write)
- **Data types**: 16-bit signed/unsigned integers with decimal scaling

## Screenshots
<img width="1448" height="938" alt="Screenshot 2025-10-31 at 20 33 36" src="https://github.com/user-attachments/assets/d1a97c5f-c985-4cd8-9d95-a26a1de4a4c3" />

<img width="1423" height="846" alt="Screenshot 2025-10-31 at 20 32 18" src="https://github.com/user-attachments/assets/3120c327-fdd9-48e4-99db-fc98cb49818c" />


## License

See LICENSE file.
