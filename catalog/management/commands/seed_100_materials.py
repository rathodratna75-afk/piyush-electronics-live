from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from catalog.models import Brand, Category, InventoryHistory, Product
from storefront.models import SiteBanner, SiteSettings

CATEGORIES = [
    ('Arduino Boards', 'bi-cpu', 'UNO, Nano, Mega & Pro Mini microcontroller boards'),
    ('ESP32 Boards', 'bi-wifi', 'Wi-Fi + Bluetooth ESP32 & ESP8266 development boards'),
    ('Raspberry Pi', 'bi-motherboard', 'Raspberry Pi Pico & SBC accessories'),
    ('Sensors', 'bi-thermometer-half', 'Ultrasonic, temperature, motion, gas & IMU sensors'),
    ('RFID Modules', 'bi-upc-scan', 'RFID/NFC readers, smart cards & key fobs'),
    ('Displays', 'bi-display', 'OLED, character LCD, TFT & LED matrix displays'),
    ('Motors and Drivers', 'bi-gear-wide-connected', 'Servo, DC gear, stepper motors & H-bridge drivers'),
    ('Robotics', 'bi-robot', 'Chassis kits, wheels, brackets & line-follower arrays'),
    ('Batteries and Power Supply', 'bi-battery-charging', 'Li-ion chargers, buck/boost converters & adapters'),
    ('Resistors', 'bi-sliders', 'Metal film resistors, trimpots & potentiometers'),
    ('Capacitors', 'bi-lightning-charge', 'Electrolytic & ceramic capacitor packs'),
    ('Diodes', 'bi-triangle', 'Rectifier, Schottky, Zener & bridge diodes'),
    ('Transistors', 'bi-diagram-3', 'NPN/PNP BJTs & power MOSFETs'),
    ('ICs', 'bi-grid-3x3', 'Timer, op-amp, logic, shift register & driver ICs'),
    ('Voltage Regulators', 'bi-speedometer2', 'Linear & low-dropout voltage regulators'),
    ('Relays', 'bi-toggle-on', 'Opto-isolated relay modules & SSRs'),
    ('Breadboards', 'bi-layout-wtf', 'Solderless breadboards & prototyping perfboards'),
    ('Jumper Wires', 'bi-bezier2', 'DuPont jumper ribbons & hookup wire'),
    ('Connectors', 'bi-plug', 'Headers, JST kits, screw terminals & DC jacks'),
    ('Soldering Equipment', 'bi-fire', 'Soldering irons, solder wire, flux & desoldering tools'),
    ('Tools', 'bi-tools', 'Multimeters, tweezers, cutters & wire strippers'),
    ('IoT Modules', 'bi-broadcast-pin', 'LoRa, GPS, GSM, Bluetooth & wireless transceivers'),
    ('Development Kits', 'bi-box-seam', 'Starter kits for Arduino, ESP32 & robotics'),
    ('Electronic Accessories', 'bi-usb-symbol', 'LEDs, buzzers, switches, heatsinks & enclosures'),
]

# Format: (sku, name, category, brand, base_price_inr, mrp_inr, hsn, stock, img_static, specs_dict, flags)
# Prices are representative base INR amounts; 14% GST is configured globally and applied cleanly at checkout/invoice.
IMG_BOARDS = 'img/showcase-boards.jpg'
IMG_SENSORS = 'img/showcase-sensors.jpg'
IMG_PASSIVES = 'img/products-passives.jpg'
IMG_MOTORS = 'img/products-motors.jpg'
IMG_PROTO = 'img/products-prototyping.jpg'
IMG_TOOLS = 'img/products-tools.jpg'

MATERIALS_100 = [
    # 1-8 Arduino Boards
    ('PE-001', 'Arduino UNO R3 Compatible Board (ATmega328P + USB Cable)', 'Arduino Boards', 'Arduino Compatible', 380, 499, '8471', 35, IMG_BOARDS, {'MCU': 'ATmega328P', 'Operating Voltage': '5V', 'Digital I/O': '14'}, 'fb'),
    ('PE-002', 'Arduino Nano V3.0 (CH340) Un-soldered Headers', 'Arduino Boards', 'Arduino Compatible', 220, 299, '8471', 45, IMG_BOARDS, {'MCU': 'ATmega328P', 'USB Chip': 'CH340G', 'Voltage': '5V'}, 'bn'),
    ('PE-003', 'Arduino Nano V3.0 USB-C Pre-Soldered', 'Arduino Boards', 'Arduino Compatible', 265, 349, '8471', 40, IMG_BOARDS, {'MCU': 'ATmega328P', 'Connector': 'USB Type-C', 'Voltage': '5V'}, 'n'),
    ('PE-004', 'Arduino Mega 2560 R3 Compatible Board with Cable', 'Arduino Boards', 'Arduino Compatible', 1150, 1499, '8471', 15, IMG_BOARDS, {'MCU': 'ATmega2560', 'Digital I/O': '54', 'Analog': '16'}, 'f'),
    ('PE-005', 'Arduino Pro Mini 5V 16MHz (ATmega328P)', 'Arduino Boards', 'Arduino Compatible', 165, 229, '8471', 50, IMG_BOARDS, {'Clock': '16MHz', 'Voltage': '5V', 'Size': 'Compact'}, ''),
    ('PE-006', 'Arduino Leonardo R3 Compatible (ATmega32U4)', 'Arduino Boards', 'Arduino Compatible', 560, 749, '8471', 18, IMG_BOARDS, {'MCU': 'ATmega32U4', 'Native USB': 'HID Ready'}, ''),
    ('PE-007', 'Arduino UNO CNC Shield V3 Expansion Board', 'Arduino Boards', 'Arduino Compatible', 195, 279, '8471', 25, IMG_BOARDS, {'Axes': '4-Axis (X/Y/Z/A)', 'Drivers': 'A4988 / DRV8825'}, ''),
    ('PE-008', 'Arduino Nano Sensor Shield I/O Expansion Board', 'Arduino Boards', 'Arduino Compatible', 120, 179, '8471', 40, IMG_BOARDS, {'Compatibility': 'Nano V3', 'Power Jack': 'DC 6-12V'}, ''),

    # 9-15 ESP32 & ESP8266 Boards
    ('PE-009', 'ESP32-WROOM-32 DevKit V1 (30-Pin Wi-Fi + BLE)', 'ESP32 Boards', 'Espressif', 340, 449, '8517', 40, IMG_BOARDS, {'Wireless': 'Wi-Fi + BLE 4.2', 'Pins': '30-Pin', 'Logic': '3.3V'}, 'fb'),
    ('PE-010', 'ESP32-WROOM-32 DevKitC (38-Pin CP2102)', 'ESP32 Boards', 'Espressif', 390, 499, '8517', 30, IMG_BOARDS, {'USB Bridge': 'CP2102', 'Pins': '38-Pin', 'Flash': '4MB'}, 'n'),
    ('PE-011', 'ESP32-S3 DevKitC-1 Dual USB-C (WROOM-1 N8R2)', 'ESP32 Boards', 'Espressif', 690, 899, '8517', 20, IMG_BOARDS, {'Core': 'Dual-Core LX7', 'USB': 'Dual Type-C', 'PSRAM': '2MB'}, 'fn'),
    ('PE-012', 'ESP32-C3 SuperMini Wi-Fi BLE USB-C Board', 'ESP32 Boards', 'Espressif', 260, 349, '8517', 35, IMG_BOARDS, {'Core': 'RISC-V 160MHz', 'Connector': 'USB-C'}, 'no'),
    ('PE-013', 'ESP32-CAM Wi-Fi + Bluetooth Camera Module (OV2640)', 'ESP32 Boards', 'Espressif', 495, 649, '8517', 25, IMG_BOARDS, {'Camera': '2MP OV2640', 'SD Slot': 'MicroSD'}, 'b'),
    ('PE-014', 'NodeMCU ESP8266 CP2102 Wi-Fi Dev Board', 'ESP32 Boards', 'Espressif', 215, 299, '8517', 50, IMG_BOARDS, {'Chip': 'ESP-12E', 'USB': 'CP2102', 'Logic': '3.3V'}, 'bo'),
    ('PE-015', 'WeMos D1 Mini ESP8266 4MB Lua/Arduino Board', 'ESP32 Boards', 'Espressif', 190, 259, '8517', 40, IMG_BOARDS, {'Flash': '4MB', 'Form': 'Compact Mini'}, ''),

    # 16-18 Raspberry Pi
    ('PE-016', 'Raspberry Pi Pico (RP2040 Dual-Core ARM)', 'Raspberry Pi', 'Raspberry Pi', 340, 449, '8471', 30, IMG_BOARDS, {'Chip': 'RP2040', 'RAM': '264KB', 'Flash': '2MB'}, 'b'),
    ('PE-017', 'Raspberry Pi Pico W (Wi-Fi RP2040)', 'Raspberry Pi', 'Raspberry Pi', 520, 650, '8471', 25, IMG_BOARDS, {'Wireless': '802.11n Wi-Fi', 'Chip': 'RP2040'}, 'fn'),
    ('PE-018', 'Raspberry Pi GPIO 40-Pin Expansion Breakout Board', 'Raspberry Pi', 'Raspberry Pi', 180, 249, '8471', 30, IMG_BOARDS, {'Pins': '40-Pin T-Type', 'Pitch': '2.54mm'}, ''),

    # 19-34 Sensors
    ('PE-019', 'HC-SR04 Ultrasonic Distance Sensor Module', 'Sensors', 'PIYUSH Select', 68, 99, '9031', 80, IMG_SENSORS, {'Range': '2cm - 400cm', 'Voltage': '5V DC'}, 'fb'),
    ('PE-020', 'DHT11 Temperature & Humidity Sensor Module', 'Sensors', 'PIYUSH Select', 75, 110, '9031', 70, IMG_SENSORS, {'Voltage': '3.3V - 5V', 'Range': '0-50°C'}, 'b'),
    ('PE-021', 'DHT22 (AM2302) Precision Temp & Humidity Sensor', 'Sensors', 'PIYUSH Select', 195, 269, '9031', 45, IMG_SENSORS, {'Accuracy': '±0.5°C', 'Voltage': '3.3V - 5V'}, 'f'),
    ('PE-022', 'BME280 Barometric Pressure Temp & Humidity Module', 'Sensors', 'Bosch Sensortec', 290, 399, '9031', 30, IMG_SENSORS, {'Interface': 'I2C / SPI', 'Voltage': '3.3V'}, 'n'),
    ('PE-023', 'PIR HC-SR501 Motion Detection Sensor', 'Sensors', 'PIYUSH Select', 85, 129, '9031', 65, IMG_SENSORS, {'Angle': '110° Cone', 'Voltage': '5V - 20V'}, 'b'),
    ('PE-024', 'IR Proximity Obstacle Avoidance Sensor Module', 'Sensors', 'PIYUSH Select', 38, 60, '9031', 100, IMG_SENSORS, {'Range': '2cm - 30cm', 'Output': 'Digital'}, 'o'),
    ('PE-025', 'LDR Light Sensor Module (Digital + Analog)', 'Sensors', 'PIYUSH Select', 42, 65, '9031', 75, IMG_SENSORS, {'Output': 'DO / AO', 'Voltage': '3.3V - 5V'}, ''),
    ('PE-026', 'MQ-2 Smoke & LPG Gas Sensor Module', 'Sensors', 'PIYUSH Select', 98, 149, '9031', 50, IMG_SENSORS, {'Detects': 'LPG / Smoke / CH4', 'Voltage': '5V'}, 'b'),
    ('PE-027', 'MQ-135 Air Quality Gas Sensor Module', 'Sensors', 'PIYUSH Select', 110, 159, '9031', 45, IMG_SENSORS, {'Detects': 'NH3 / CO2 / Benzene', 'Voltage': '5V'}, ''),
    ('PE-028', 'Soil Moisture Sensor Module (With Probe)', 'Sensors', 'PIYUSH Select', 55, 89, '9031', 70, IMG_SENSORS, {'Output': 'Analog + Digital', 'Voltage': '3.3V - 5V'}, ''),
    ('PE-029', 'MPU6050 3-Axis Gyroscope + Accelerometer Module', 'Sensors', 'ST Micro', 135, 189, '9031', 45, IMG_SENSORS, {'Interface': 'I2C', 'Axes': '6-DOF'}, 'f'),
    ('PE-030', 'DS18B20 Waterproof Temperature Sensor Probe (1m)', 'Sensors', 'PIYUSH Select', 95, 139, '9031', 50, IMG_SENSORS, {'Cable': '1 Meter', 'Protocol': '1-Wire'}, ''),
    ('PE-031', 'ACS712 20A Hall-Effect Current Sensor Module', 'Sensors', 'PIYUSH Select', 115, 169, '9031', 35, IMG_SENSORS, {'Range': '±20A', 'Sensitivity': '100mV/A'}, ''),
    ('PE-032', 'Sound Detection Microphone Sensor Module', 'Sensors', 'PIYUSH Select', 48, 79, '9031', 60, IMG_SENSORS, {'Output': 'Digital Trigger', 'Voltage': '5V'}, ''),
    ('PE-033', 'SW-420 Vibration Sensor Module', 'Sensors', 'PIYUSH Select', 45, 75, '9031', 60, IMG_SENSORS, {'Output': 'Digital LM393', 'Voltage': '3.3V - 5V'}, ''),
    ('PE-034', 'Rain & Water Level Detection Sensor Module', 'Sensors', 'PIYUSH Select', 45, 75, '9031', 65, IMG_SENSORS, {'Output': 'Analog + Digital', 'Voltage': '5V'}, ''),

    # 35-37 RFID Modules
    ('PE-035', 'RC522 13.56MHz RFID Reader Kit (Card + Keyfob)', 'RFID Modules', 'NXP', 120, 179, '8543', 55, IMG_SENSORS, {'Frequency': '13.56MHz', 'Interface': 'SPI'}, 'fb'),
    ('PE-036', 'PN532 NFC / RFID Reader Writer Module V3', 'RFID Modules', 'NXP', 360, 469, '8543', 20, IMG_SENSORS, {'Modes': 'I2C / SPI / HSU', 'Frequency': '13.56MHz'}, ''),
    ('PE-037', 'EM-18 125kHz RFID Reader Module (TTL Output)', 'RFID Modules', 'PIYUSH Select', 240, 329, '8543', 25, IMG_SENSORS, {'Frequency': '125kHz', 'Output': 'UART / Wiegand'}, ''),

    # 38-44 Displays
    ('PE-038', '0.96" I2C OLED Display 128x64 (White, SSD1306)', 'Displays', 'PIYUSH Select', 165, 229, '8528', 50, IMG_SENSORS, {'Resolution': '128x64', 'Interface': 'I2C'}, 'fb'),
    ('PE-039', '0.96" I2C OLED Display 128x64 (Blue/Yellow)', 'Displays', 'PIYUSH Select', 175, 249, '8528', 40, IMG_SENSORS, {'Resolution': '128x64', 'Driver': 'SSD1306'}, 'n'),
    ('PE-040', '1.3" I2C OLED Display 128x64 (SH1106)', 'Displays', 'PIYUSH Select', 260, 349, '8528', 30, IMG_SENSORS, {'Size': '1.3 Inch', 'Interface': 'I2C'}, ''),
    ('PE-041', '16x2 Character LCD Blue Backlight + I2C Backpack', 'Displays', 'PIYUSH Select', 155, 219, '8528', 60, IMG_SENSORS, {'Rows/Cols': '16x2', 'Interface': 'I2C PCF8574'}, 'b'),
    ('PE-042', '20x4 Character LCD Blue Backlight + I2C Module', 'Displays', 'PIYUSH Select', 320, 429, '8528', 25, IMG_SENSORS, {'Rows/Cols': '20x4', 'Voltage': '5V'}, ''),
    ('PE-043', 'MAX7219 8x8 Red Dot Matrix LED Display (4-in-1)', 'Displays', 'PIYUSH Select', 195, 269, '8528', 35, IMG_SENSORS, {'Pixels': '32x8', 'Interface': 'SPI'}, ''),
    ('PE-044', 'TM1637 4-Digit 7-Segment LED Display Module', 'Displays', 'PIYUSH Select', 75, 115, '8528', 50, IMG_SENSORS, {'Digits': '4-Digit Clock', 'Voltage': '5V'}, ''),

    # 45-53 Motors and Drivers
    ('PE-045', 'SG90 9g Micro Servo Motor (180°)', 'Motors and Drivers', 'PIYUSH Select', 92, 139, '8501', 90, IMG_MOTORS, {'Torque': '1.8 kg-cm', 'Voltage': '4.8V - 6V'}, 'fb'),
    ('PE-046', 'MG996R High-Torque Metal Gear Servo Motor', 'Motors and Drivers', 'PIYUSH Select', 285, 399, '8501', 35, IMG_MOTORS, {'Torque': '11 kg-cm', 'Gears': 'Metal'}, 'f'),
    ('PE-047', 'BO Dual-Shaft DC Gear Motor (150 RPM)', 'Motors and Drivers', 'PIYUSH Select', 58, 89, '8501', 100, IMG_MOTORS, {'Voltage': '3V - 12V', 'Speed': '150 RPM'}, 'b'),
    ('PE-048', '28BYJ-48 5V Stepper Motor + ULN2003 Driver', 'Motors and Drivers', 'PIYUSH Select', 135, 189, '8501', 45, IMG_MOTORS, {'Voltage': '5V DC', 'Driver': 'ULN2003'}, ''),
    ('PE-049', 'NEMA 17 Bipolar Stepper Motor (4.2 kg-cm)', 'Motors and Drivers', 'PIYUSH Select', 680, 899, '8501', 18, IMG_MOTORS, {'Step Angle': '1.8°', 'Current': '1.5A'}, ''),
    ('PE-050', 'L298N Dual H-Bridge Motor Driver Module', 'Motors and Drivers', 'ST Micro', 130, 189, '8542', 60, IMG_MOTORS, {'Current': '2A / Channel', 'Voltage': '5V - 35V'}, 'fb'),
    ('PE-051', 'L293D Motor Driver Shield for Arduino UNO', 'Motors and Drivers', 'Texas Instruments', 155, 219, '8542', 35, IMG_MOTORS, {'Motors': 'Up to 4 DC / 2 Stepper'}, ''),
    ('PE-052', 'A4988 Stepper Motor Driver with Heatsink', 'Motors and Drivers', 'Pololu-Style', 95, 139, '8542', 50, IMG_MOTORS, {'Microstep': 'Up to 1/16', 'Current': '2A Max'}, ''),
    ('PE-053', 'TB6612FNG Dual DC Motor Driver Module', 'Motors and Drivers', 'PIYUSH Select', 165, 229, '8542', 30, IMG_MOTORS, {'Efficiency': 'MOSFET H-Bridge', 'Current': '1.2A'}, 'n'),

    # 54-57 Robotics
    ('PE-054', '2WD Smart Robot Car Acrylic Chassis Kit', 'Robotics', 'PIYUSH Select', 360, 499, '8479', 25, IMG_MOTORS, {'Includes': 'Motors, Wheels, Caster'}, 'fo'),
    ('PE-055', '4WD Aluminum Smart Robot Car Chassis Kit', 'Robotics', 'PIYUSH Select', 790, 1099, '8479', 15, IMG_MOTORS, {'Drive': '4-Wheel Drive', 'Material': 'Acrylic/Alloy'}, ''),
    ('PE-056', '65mm BO Motor Rubber Wheel (Yellow/Black)', 'Robotics', 'PIYUSH Select', 28, 45, '8479', 120, IMG_MOTORS, {'Diameter': '65mm', 'Mount': 'BO Shaft'}, ''),
    ('PE-057', '5-Channel IR Line Follower Tracking Array', 'Robotics', 'PIYUSH Select', 180, 249, '8479', 30, IMG_MOTORS, {'Channels': '5 IR Sensors', 'Voltage': '5V'}, ''),

    # 58-65 Batteries and Power Supply
    ('PE-058', 'TP4056 1A Li-Ion Battery Charger (USB-C + Protection)', 'Batteries and Power Supply', 'PIYUSH Select', 35, 59, '8504', 120, IMG_PROTO, {'Input': '5V USB-C', 'Charge': '1A 4.2V'}, 'bo'),
    ('PE-059', 'LM2596 DC-DC Adjustable Buck Converter (3A)', 'Batteries and Power Supply', 'Texas Instruments', 68, 99, '8504', 85, IMG_PROTO, {'Input': '4V - 40V', 'Output': '1.25V - 37V'}, 'b'),
    ('PE-060', 'MT3608 2A DC-DC Step-Up Boost Converter', 'Batteries and Power Supply', 'PIYUSH Select', 45, 75, '8504', 90, IMG_PROTO, {'Max Output': '28V', 'Current': '2A'}, ''),
    ('PE-061', 'MB102 Breadboard Power Supply Module (3.3V / 5V)', 'Batteries and Power Supply', 'PIYUSH Select', 68, 99, '8504', 65, IMG_PROTO, {'Output': '3.3V & 5V Dual', 'Input': '6.5-12V DC'}, ''),
    ('PE-062', '12V 2A DC Power Supply Adapter (5.5x2.1mm)', 'Batteries and Power Supply', 'PIYUSH Select', 185, 259, '8504', 40, IMG_PROTO, {'Output': '12V 2A', 'Plug': '5.5x2.1mm'}, ''),
    ('PE-063', '5V 3A USB-C Regulated Power Adapter', 'Batteries and Power Supply', 'PIYUSH Select', 290, 399, '8504', 35, IMG_PROTO, {'Output': '5V 3A', 'Connector': 'USB-C'}, ''),
    ('PE-064', '18650 2-Cell Battery Holder with Wires', 'Batteries and Power Supply', 'PIYUSH Select', 48, 79, '8504', 75, IMG_PROTO, {'Cells': '2x 18650', 'Config': 'Series 7.4V'}, ''),
    ('PE-065', '9V Battery Snap Connector with DC Barrel Plug', 'Batteries and Power Supply', 'PIYUSH Select', 22, 39, '8504', 120, IMG_PROTO, {'Plug': '5.5x2.1mm', 'For': 'Arduino UNO/Mega'}, ''),

    # 66-71 Resistors
    ('PE-066', '220Ω 1/4W Metal Film Resistor (Pack of 50)', 'Resistors', 'PIYUSH Select', 25, 45, '8533', 150, IMG_PASSIVES, {'Value': '220 Ohm', 'Power': '0.25W ±1%'}, ''),
    ('PE-067', '1kΩ 1/4W Metal Film Resistor (Pack of 50)', 'Resistors', 'PIYUSH Select', 25, 45, '8533', 150, IMG_PASSIVES, {'Value': '1 kOhm', 'Power': '0.25W ±1%'}, ''),
    ('PE-068', '10kΩ 1/4W Metal Film Resistor (Pack of 50)', 'Resistors', 'PIYUSH Select', 25, 45, '8533', 150, IMG_PASSIVES, {'Value': '10 kOhm', 'Power': '0.25W ±1%'}, ''),
    ('PE-069', 'Assorted 1/4W Resistor Kit (30 Values, 600 Pcs)', 'Resistors', 'PIYUSH Select', 165, 229, '8533', 45, IMG_PASSIVES, {'Pieces': '600', 'Tolerance': '±1% Metal Film'}, 'fo'),
    ('PE-070', '10kΩ WH148 Rotary Potentiometer with Knob', 'Resistors', 'PIYUSH Select', 28, 49, '8533', 90, IMG_PASSIVES, {'Resistance': '10kΩ Linear', 'Shaft': '6mm'}, ''),
    ('PE-071', '10kΩ Preset Trimpot Potentiometer (Pack of 5)', 'Resistors', 'PIYUSH Select', 35, 59, '8533', 80, IMG_PASSIVES, {'Type': 'RM065', 'Value': '10kΩ'}, ''),

    # 72-75 Capacitors
    ('PE-072', '100nF (104) 50V Ceramic Capacitor (Pack of 50)', 'Capacitors', 'PIYUSH Select', 32, 55, '8532', 120, IMG_PASSIVES, {'Value': '0.1µF', 'Voltage': '50V'}, ''),
    ('PE-073', '10µF 50V Electrolytic Capacitor (Pack of 25)', 'Capacitors', 'PIYUSH Select', 35, 59, '8532', 100, IMG_PASSIVES, {'Value': '10µF', 'Temp': '105°C'}, ''),
    ('PE-074', '1000µF 25V Electrolytic Capacitor (Pack of 10)', 'Capacitors', 'PIYUSH Select', 58, 89, '8532', 80, IMG_PASSIVES, {'Value': '1000µF', 'Voltage': '25V'}, ''),
    ('PE-075', 'Electrolytic Capacitor Assortment Kit (120 Pcs)', 'Capacitors', 'PIYUSH Select', 145, 199, '8532', 40, IMG_PASSIVES, {'Values': '12 Common Values', 'Pieces': '120'}, ''),

    # 76-78 Diodes & Transistors
    ('PE-076', '1N4007 1A 1000V Rectifier Diode (Pack of 25)', 'Diodes', 'PIYUSH Select', 25, 45, '8541', 140, IMG_PASSIVES, {'Current': '1A', 'Voltage': '1000V'}, ''),
    ('PE-077', 'BC547 NPN General Purpose Transistor (Pack of 20)', 'Transistors', 'PIYUSH Select', 32, 55, '8541', 120, IMG_PASSIVES, {'Type': 'NPN', 'Package': 'TO-92'}, ''),
    ('PE-078', 'IRFZ44N N-Channel Power MOSFET 49A (Pack of 5)', 'Transistors', 'Infineon', 75, 115, '8541', 65, IMG_PASSIVES, {'Current': '49A', 'Package': 'TO-220'}, ''),

    # 79-82 ICs & Voltage Regulators
    ('PE-079', 'NE555 Timer IC DIP-8 (Pack of 5)', 'ICs', 'Texas Instruments', 42, 69, '8542', 100, IMG_PASSIVES, {'Package': 'DIP-8', 'Supply': '4.5V - 16V'}, ''),
    ('PE-080', 'LM358 Dual Op-Amp IC DIP-8 (Pack of 5)', 'ICs', 'Texas Instruments', 48, 75, '8542', 90, IMG_PASSIVES, {'Channels': '2', 'Package': 'DIP-8'}, ''),
    ('PE-081', '74HC595 8-Bit Shift Register IC (Pack of 5)', 'ICs', 'NXP', 55, 85, '8542', 75, IMG_PASSIVES, {'Package': 'DIP-16', 'Bits': '8-Bit'}, ''),
    ('PE-082', 'LM7805 5V 1.5A Linear Voltage Regulator (Pack of 5)', 'Voltage Regulators', 'ST Micro', 52, 85, '8542', 95, IMG_PASSIVES, {'Output': '5V 1.5A', 'Package': 'TO-220'}, ''),

    # 83-85 Relays
    ('PE-083', '5V 1-Channel Opto-Isolated Relay Module', 'Relays', 'PIYUSH Select', 52, 85, '8536', 85, IMG_SENSORS, {'Rating': '10A 250VAC', 'Channels': '1'}, 'b'),
    ('PE-084', '5V 2-Channel Opto-Isolated Relay Module', 'Relays', 'PIYUSH Select', 88, 129, '8536', 60, IMG_SENSORS, {'Rating': '10A 250VAC', 'Channels': '2'}, ''),
    ('PE-085', '5V 4-Channel Opto-Isolated Relay Module', 'Relays', 'PIYUSH Select', 148, 219, '8536', 45, IMG_SENSORS, {'Rating': '10A 250VAC', 'Channels': '4'}, 'f'),

    # 86-90 Breadboards, Jumper Wires & Connectors
    ('PE-086', 'MB-102 830-Point Solderless Breadboard', 'Breadboards', 'PIYUSH Select', 82, 129, '8534', 90, IMG_PROTO, {'Points': '830', 'Pitch': '2.54mm'}, 'fb'),
    ('PE-087', '400-Point Half-Size Solderless Breadboard', 'Breadboards', 'PIYUSH Select', 48, 79, '8534', 100, IMG_PROTO, {'Points': '400', 'Adhesive': 'Yes'}, ''),
    ('PE-088', '5x7cm Double-Sided Green Prototype PCB (Pack of 5)', 'Breadboards', 'PIYUSH Select', 85, 129, '8534', 70, IMG_PROTO, {'Material': 'FR-4', 'Pitch': '2.54mm'}, ''),
    ('PE-089', '120-Pin DuPont Jumper Wire Combo (M-M / M-F / F-F)', 'Jumper Wires', 'PIYUSH Select', 135, 199, '8544', 85, IMG_PROTO, {'Length': '20cm', 'Types': '3×40-Pin'}, 'bo'),
    ('PE-090', '40-Pin Male + Female Berg Strip Header Kit (Pack of 10)', 'Connectors', 'PIYUSH Select', 58, 95, '8536', 80, IMG_PROTO, {'Pitch': '2.54mm', 'Breakable': 'Yes'}, ''),

    # 91-95 Soldering Equipment & Tools
    ('PE-091', '60W Adjustable Temperature Soldering Iron Kit', 'Soldering Equipment', 'PIYUSH Select', 395, 549, '8515', 30, IMG_TOOLS, {'Power': '60W', 'Range': '200-450°C'}, 'fo'),
    ('PE-092', '60/40 Rosin Core Solder Wire 100g (0.8mm)', 'Soldering Equipment', 'PIYUSH Select', 240, 329, '8311', 40, IMG_TOOLS, {'Weight': '100g', 'Diameter': '0.8mm'}, ''),
    ('PE-093', 'Aluminum Desoldering Pump (Solder Sucker)', 'Soldering Equipment', 'PIYUSH Select', 85, 129, '8515', 45, IMG_TOOLS, {'Body': 'Metal Vacuum', 'Tip': 'Heat Resistant'}, ''),
    ('PE-094', 'DT830D Digital Multimeter with Probes', 'Tools', 'PIYUSH Select', 210, 299, '9030', 40, IMG_TOOLS, {'Measures': 'V / A / Ω / Continuity', 'Display': 'LCD'}, 'fb'),
    ('PE-095', 'Precision Flush Wire Cutter & ESD Tweezers Set', 'Tools', 'PIYUSH Select', 155, 229, '8203', 45, IMG_TOOLS, {'Includes': 'Side Nipper + Tweezer'}, ''),

    # 96-100 IoT, Dev Kits & Accessories
    ('PE-096', 'HC-05 Bluetooth Classic Serial Module', 'IoT Modules', 'PIYUSH Select', 235, 329, '8517', 40, IMG_BOARDS, {'Protocol': 'BT 2.0 SPP', 'Interface': 'UART'}, 'b'),
    ('PE-097', 'NEO-6M GPS Receiver Module with Ceramic Antenna', 'IoT Modules', 'PIYUSH Select', 285, 399, '8517', 25, IMG_BOARDS, {'Interface': 'UART 9600', 'Voltage': '3.3V - 5V'}, 'n'),
    ('PE-098', 'SX1278 LoRa 433MHz Wireless Transceiver Module', 'IoT Modules', 'PIYUSH Select', 320, 449, '8517', 22, IMG_BOARDS, {'Frequency': '433MHz', 'Interface': 'SPI'}, ''),
    ('PE-099', '37-in-1 Ultimate Sensor Module Kit for Arduino/ESP32', 'Development Kits', 'PIYUSH Select', 890, 1299, '9023', 18, IMG_SENSORS, {'Modules': '37 Sensors', 'Box': 'Storage Case'}, 'fo'),
    ('PE-100', '5mm LED Assortment (100 Pcs) + Active Buzzer + Tactile Switches', 'Electronic Accessories', 'PIYUSH Select', 95, 149, '8548', 90, IMG_PROTO, {'LEDs': '5 Colors', 'Includes': 'Buzzer & Push Buttons'}, 'b'),
]


class Command(BaseCommand):
    help = 'Seed 100 essential electronics materials with original studio images and 14% GST enabled (idempotent).'

    def handle(self, *args, **options):
        site = SiteSettings.get_solo()
        site.gst_enabled = True
        site.gst_rate = Decimal('14.00')
        if not site.support_phone:
            site.support_phone = '+91 9284916868'
        if not site.whatsapp_number:
            site.whatsapp_number = '919284916868'
        site.announcement_bar_text = 'Welcome to PIYUSH ELECTRONICS • 14% GST Billing • Call / WhatsApp: +91 9284916868'
        site.announcement_bar_active = True
        site.save()

        if not SiteBanner.objects.exists():
            SiteBanner.objects.create(
                title='Build Smarter Embedded & IoT Systems',
                subtitle='Essential microcontrollers, sensors, robotics modules, and prototyping tools — transparent pricing with 14% GST.',
                badge_text='PIYUSH ELECTRONICS • OFFICIAL STORE',
                cta_label='Browse Catalogue',
                cta_url='/products/',
                image_static='img/hero-electronics.jpg',
                sort_order=1,
                is_active=True,
            )

        cats = {}
        for idx, (cname, icon, desc) in enumerate(CATEGORIES, start=1):
            c, _ = Category.objects.get_or_create(
                name=cname,
                defaults={'icon_class': icon, 'description': desc, 'sort_order': idx},
            )
            cats[cname] = c

        brands = {}
        created_cnt = 0
        with transaction.atomic():
            for sku, name, cat_name, brand_name, price, mrp, hsn, stock, img_static, specs, flags in MATERIALS_100:
                if brand_name not in brands:
                    brands[brand_name], _ = Brand.objects.get_or_create(name=brand_name)
                if Product.objects.filter(sku=sku).exists():
                    continue
                prod = Product.objects.create(
                    sku=sku,
                    name=name,
                    category=cats[cat_name],
                    brand=brands[brand_name],
                    short_description=f'{name} — essential {cat_name.lower()} component (+14% GST).',
                    description=(
                        f'{name} for students, makers, embedded developers, and electronics projects. '
                        f'Base price shown in INR; 14% GST (CGST 7% + SGST 7% within {site.business_state} or '
                        f'IGST 14% inter-state) is calculated automatically at checkout and printed on your GST invoice.'
                    ),
                    specifications={**specs, 'HSN Code': hsn, 'GST Rate': '14%'},
                    price=Decimal(f'{price:.2f}'),
                    mrp=Decimal(f'{mrp:.2f}'),
                    hsn_code=hsn,
                    gst_rate=Decimal('14.00'),
                    stock_qty=stock,
                    low_stock_threshold=10,
                    image_static=img_static,
                    is_active=True,
                    is_featured=('f' in flags),
                    is_bestseller=('b' in flags),
                    is_new_arrival=('n' in flags),
                    is_special_offer=('o' in flags),
                    is_demo=False,
                    meta_title=f'{name} | PIYUSH ELECTRONICS',
                    meta_description=f'Buy {name} at PIYUSH ELECTRONICS. Price in INR + 14% GST.',
                )
                InventoryHistory.objects.create(
                    product=prod,
                    change_qty=stock,
                    previous_qty=0,
                    new_qty=stock,
                    reason=InventoryHistory.REASON_INITIAL,
                    reference='INIT-100',
                    note='Initial stock loaded via seed_100_materials',
                )
                created_cnt += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Done! Added {created_cnt} new materials (total products: {Product.objects.count()}). GST enabled at {site.gst_rate}%.'
            )
        )
