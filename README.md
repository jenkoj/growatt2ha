# Growatt to Home Assistant Bridge

A Docker container that reads data from Growatt SPF5000ES inverter via Modbus RTU (RS485) and publishes it to Home Assistant using MQTT Discovery. Also supports writing settings back to the inverter via MQTT commands.

## Features

- **Bidirectional Communication**: Read sensor data AND write settings via MQTT
- Direct Modbus RTU communication with Growatt inverter
- Automatic Home Assistant MQTT discovery for sensors
- Automatic Home Assistant control discovery (switches, numbers, selects)
- All sensors configured with proper units and device classes
- Writable parameters: charging priorities, current limits, voltage thresholds, etc.
- Runs as a lightweight Docker container
- Configurable via environment variables

## Quick Start

### Using Docker Compose (Recommended)

1. Edit `docker-compose.yml` to match your configuration:
   - Update `/dev/ttyUSB0` to your RS485 device
   - Set your MQTT broker IP/hostname
   - Add MQTT credentials if needed

2. Run:
```bash
docker-compose up -d
```

### Using Docker CLI

Build the image:
```bash
docker build -t growatt2ha .
```

Run the container:
```bash
docker run -d \
  --name growatt2ha \
  --device /dev/ttyUSB0:/dev/ttyUSB0 \
  --privileged \
  -e MQTT_BROKER=10.10.40.141 \
  -e MQTT_PORT=1883 \
  -e MODBUS_PORT=/dev/ttyUSB0 \
  --restart unless-stopped \
  growatt2ha
```

## Configuration

Environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `MQTT_BROKER` | `10.10.40.141` | MQTT broker hostname/IP |
| `MQTT_PORT` | `1883` | MQTT broker port |
| `MQTT_USERNAME` | - | MQTT username (optional) |
| `MQTT_PASSWORD` | - | MQTT password (optional) |
| `MQTT_TOPIC_PREFIX` | `homeassistant/sensor/growatt` | MQTT topic prefix |
| `MODBUS_PORT` | `/dev/ttyUSB0` | RS485 serial port |
| `MODBUS_SLAVE_ID` | `1` | Modbus slave ID |

## Sensors

The following sensors are automatically created in Home Assistant:

- PV Status
- Fault Code / Warning Code
- PV Power Output
- Power Input/Output
- Battery Power, Voltage, SoC
- Battery Charge/Discharge Power & Current
- Grid Voltage & Frequency
- Inverter & DC-DC Temperature
- Various current and voltage readings

## Requirements

- Growatt inverter with RS485 port
- USB to RS485 adapter
- MQTT broker (e.g., Mosquitto)
- Home Assistant with MQTT integration

## Logs

View logs:
```bash
docker-compose logs -f
```

Or:
```bash
docker logs -f growatt2ha
```

## Troubleshooting

**Serial port access issues:**
- Ensure the device path is correct (`ls -la /dev/ttyUSB*`)
- Check that the container has `privileged: true` or proper device access
- On Linux, add user to `dialout` group on host

**MQTT connection issues:**
- Verify MQTT broker is accessible from container
- Check credentials if authentication is enabled
- Ensure firewall allows port 1883

## License

See LICENSE file.