from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from catalog.models import Brand, Category, Coupon, InventoryHistory, Product
from storefront.models import SiteBanner, SiteSettings

CATEGORIES_DATA = [
    ('Arduino Boards', 'bi-cpu', 'Official-style & compatible UNO, Nano, Mega & Pro Mini boards'),
    ('ESP32 Boards', 'bi-wifi', 'Dual-core Wi-Fi + Bluetooth SoCs & ESP32-CAM modules'),
    ('Raspberry Pi', 'bi-motherboard', 'SBCs, Compute Modules, HATs & Raspberry Pi Pico'),
    ('Sensors', 'bi-thermometer-half', 'Environmental, ultrasonic, gas, IR, motion & biometric sensors'),
    ('RFID Modules', 'bi-upc-scan', 'RC522, PN532 NFC readers, smart cards & key fobs'),
    ('Displays', 'bi-display', 'OLED, TFT LCD, 16x2 character LCD, e-Paper & LED matrices'),
    ('Motors and Drivers', 'bi-gear-wide-connected', 'DC gear, stepper, servo motors & L298N/A4988 drivers'),
    ('Robotics', 'bi-robot', 'Robot chassis kits, wheels, grippers, IMUs & controllers'),
    ('Batteries and Power Supply', 'bi-battery-charging', 'Li-Ion, LiPo, SMPS, buck/boost converters & chargers'),
    ('Resistors', 'bi-sliders', 'Metal film, carbon film, SMD resistors & resistor packs'),
    ('Capacitors', 'bi-lightning-charge', 'Electrolytic, ceramic disc, film & tantalum capacitors'),
    ('Diodes', 'bi-triangle', 'Rectifier, Schottky, Zener, fast-recovery & bridge diodes'),
    ('Transistors', 'bi-diagram-3', 'NPN/PNP BJTs, MOSFETs, Darlington arrays & power stages'),
    ('ICs', 'bi-grid-3x3', 'Op-amps, timers, logic gates, shift registers & drivers'),
    ('Voltage Regulators', 'bi-speedometer2', '78xx, LM317, AMS1117 linear & DC-DC regulators'),
    ('Relays', 'bi-toggle-on', '1/2/4/8-channel opto-isolated relays & solid-state modules'),
    ('Breadboards', 'bi-layout-wtf', 'Solderless breadboards, perfboards & prototyping PCBs'),
    ('Jumper Wires', 'bi-bezier2', 'Male-Male, Male-Female, Female-Female & ribbon jumpers'),
    ('Connectors', 'bi-plug', 'JST, Dupoint, screw terminals, USB-C, DC jacks & headers'),
    ('Soldering Equipment', 'bi-fire', 'Soldering irons, stations, flux, solder wire & desolder pumps'),
    ('Tools', 'bi-tools', 'Multimeters, strippers, tweezers, calipers & logic analyzers'),
    ('IoT Modules', 'bi-broadcast-pin', 'LoRa, GSM/GPRS, GPS, Zigbee, Bluetooth & CAN modules'),
    ('Development Kits', 'bi-box-seam', 'Beginner Arduino, ESP32 IoT & robotics starter project kits'),
    ('Electronic Accessories', 'bi-usb-symbol', 'Enclosures, heatsinks, buzzers, switches, cables & fasteners'),
]

BRANDS_LIST = [
    'Espressif', 'Arduino Compatible', 'Raspberry Pi', 'ST Micro', 'Texas Instruments',
    'Microchip', 'Infineon', 'NXP', 'Bosch Sensortec', 'Pololu',
    'DFRobot-Style', 'Mean Well', 'Fluke-Class', 'Proskit-Style', 'PIYUSH Demo Series',
]

# Base templates per category so we can generate 681+ genuinely distinct, technical demonstration SKUs
CATEGORY_CATALOG_SPECS = {
    'Arduino Boards': (
        ['UNO R3 ATmega328P', 'Nano V3 CH340', 'Mega 2560 R3', 'Pro Mini 5V 16MHz', 'Leonardo ATmega32U4', 'UNO R4 Minima Style', 'Nano Every Compatible', 'DUE 32-bit ARM'],
        ['With USB Cable', 'Unsoldered Headers', 'Pre-Soldered Headers', 'Type-C Revision'],
        (199, 2499), '8471', 'showcase-boards.jpg',
        {'Microcontroller': 'ATmega / ARM', 'Logic Level': '5V / 3.3V', 'Clock': '16MHz - 48MHz'},
    ),
    'ESP32 Boards': (
        ['ESP32-WROOM-32 DevKit', 'ESP32-S3-DevKitC', 'ESP32-C3 SuperMini', 'ESP32-CAM AI-Thinker', 'ESP32-C6 Matter Ready', 'NodeMCU ESP8266 V2', 'WeMos D1 Mini', 'ESP32 OLED Integrated'],
        ['30-Pin', '38-Pin', 'CP2102 Bridge', 'CH9102 USB-C'],
        (179, 1499), '8517', 'showcase-boards.jpg',
        {'Wireless': 'Wi-Fi 802.11 b/g/n + BLE', 'Supply': '5V USB / 3.3V Logic', 'Flash': '4MB - 16MB'},
    ),
    'Raspberry Pi': (
        ['Pi Pico RP2040', 'Pi Pico W Wi-Fi', 'Pi Zero 2 W Case Kit', 'Pi Camera V2 Ribbon', 'Pi 5 Active Cooler', 'Pi PoE+ HAT Style', 'Pi GPIO Breakout', 'Pi Official-Spec 27W PSU'],
        ['Standard', 'With Headers', 'Starter Pack', 'Rev 2'],
        (249, 4999), '8471', 'showcase-boards.jpg',
        {'Architecture': 'RP2040 / BCM Series', 'Interface': 'GPIO / CSI / SPI / I2C', 'Power': '5V DC'},
    ),
    'Sensors': (
        ['HC-SR04 Ultrasonic', 'DHT22 Temp/Humidity', 'BME280 Pressure', 'PIR HC-SR501 Motion', 'MQ-2 Gas Sensor', 'VL53L0X ToF Laser', 'ACS712 30A Current', 'MPU6050 6-Axis IMU', 'DS18B20 Waterproof', 'BH1750 Light Lux'],
        ['Module', 'Breakout Board', 'Pack of 2'],
        (45, 899), '9031', 'showcase-sensors.jpg',
        {'Operating Voltage': '3.3V - 5V DC', 'Output': 'Digital / Analog / I2C', 'Mounting': 'M3 Holes'},
    ),
    'RFID Modules': (
        ['RC522 13.56MHz Reader', 'PN532 NFC Module', 'EM-18 125kHz Reader', 'RDM6300 UART RFID', 'MIFARE S50 Keyfob', 'MIFARE 1K White Card', 'UID Rewritable Tag'],
        ['Single', 'Pack of 5', 'Pack of 10', 'SPI/I2C Kit'],
        (39, 999), '8543', 'showcase-sensors.jpg',
        {'Frequency': '13.56MHz / 125kHz', 'Range': '2cm - 5cm', 'Interface': 'SPI / I2C / UART'},
    ),
    'Displays': (
        ['0.96" OLED I2C White', '0.96" OLED Dual-Color', '1.3" SH1106 OLED', '16x2 LCD Blue I2C', '20x4 LCD Green Backlight', '2.4" TFT ILI9341 SPI', '3.5" TFT Touch Screen', 'MAX7219 8x8 Matrix'],
        ['Bare', 'With I2C Backpack', 'Soldered Pins', 'Touch Variant'],
        (119, 1899), '8528', 'showcase-sensors.jpg',
        {'Interface': 'I2C / SPI', 'Voltage': '3.3V - 5V', 'Driver IC': 'SSD1306 / HD44780 / ILI9341'},
    ),
    'Motors and Drivers': (
        ['SG90 9g Micro Servo', 'MG996R Metal Gear Servo', 'BO Gear Motor 150RPM', 'NEMA 17 Stepper 4.2kg', '28BYJ-48 + ULN2003', 'L298N Dual H-Bridge', 'DRV8825 Stepper Driver', 'TB6612FNG Driver', '775 High Torque DC'],
        ['Standard', 'With Bracket', 'Pack of 2', 'High Torque'],
        (69, 1499), '8501', 'showcase-sensors.jpg',
        {'Voltage': '5V - 24V DC', 'Type': 'Brush / Stepper / Servo', 'Control': 'PWM / Dir+Step'},
    ),
    'Robotics': (
        ['2WD Acrylic Chassis', '4WD Aluminum Rover', '65mm Rubber Wheel', 'Omni Mecanum Wheel Set', 'Caster Ball Wheel', 'Robotic Gripper Claw', 'Pan-Tilt Servo Bracket', 'Line Follower 5-Ch Array'],
        ['Basic Kit', 'With Encoders', 'Heavy Duty', 'Pair'],
        (79, 2999), '8479', 'showcase-sensors.jpg',
        {'Material': 'Acrylic / Anodized Aluminum', 'Compatibility': 'Arduino / ESP32 / RPi', 'Drive': 'DC Gear / Servo'},
    ),
    'Batteries and Power Supply': (
        ['18650 3.7V Holder 2S', 'TP4056 USB-C Charger', 'LM2596 Buck Converter', 'MT3608 Boost Module', 'XL4015 5A CC/CV Buck', '12V 2A SMPS Adapter', '5V 3A USB-C Adapter', 'MB102 Breadboard PSU'],
        ['With Protection', 'Voltmeter Display', 'Pack of 2', 'Standard'],
        (35, 1199), '8504', 'showcase-boards.jpg',
        {'Input': '5V - 36V', 'Protection': 'Short-circuit & Thermal', 'Efficiency': 'Up to 92%'},
    ),
    'Resistors': (
        ['100Ω 1/4W Metal Film', '220Ω 1/4W Metal Film', '330Ω 1/4W Metal Film', '1kΩ 1/4W Metal Film', '4.7kΩ 1/4W Metal Film', '10kΩ 1/4W Metal Film', '100kΩ 1/4W Metal Film', '10kΩ Trimpot 3296W', '10kΩ Potentiometer WH148'],
        ['Pack of 25', 'Pack of 50', 'Pack of 100', '1% Tolerance'],
        (15, 299), '8533', 'showcase-boards.jpg',
        {'Power Rating': '0.25W / 0.5W', 'Tolerance': '±1% Metal Film', 'Package': 'Axial THT'},
    ),
    'Capacitors': (
        ['100nF 50V Ceramic 104', '22pF 50V Ceramic Disc', '10µF 50V Electrolytic', '100µF 25V Electrolytic', '470µF 35V Electrolytic', '1000µF 25V Low-ESR', '1µF 63V Polyester Film', '47µF 16V Tantalum'],
        ['Pack of 10', 'Pack of 25', 'Pack of 50'],
        (19, 349), '8532', 'showcase-boards.jpg',
        {'Temp Rating': '105°C', 'Dielectric': 'Ceramic / Aluminum Electrolytic', 'Mount': 'Radial THT'},
    ),
    'Diodes': (
        ['1N4007 1A 1000V', '1N4148 Fast Switching', '1N5819 Schottky 1A', '1N5822 Schottky 3A', '5.1V 1W Zener Diode', 'KBPC5010 Bridge 50A', 'SS34 SMD Schottky', 'UF4007 Ultrafast'],
        ['Pack of 10', 'Pack of 20', 'Pack of 50'],
        (15, 249), '8541', 'showcase-boards.jpg',
        {'Package': 'DO-41 / DO-201AD / SMA', 'Type': 'Rectifier / Schottky / Zener', 'RoHS': 'Yes'},
    ),
    'Transistors': (
        ['BC547 NPN General', 'BC557 PNP General', '2N2222A NPN Switch', 'TIP122 Darlington NPN', 'IRFZ44N N-MOSFET 49A', 'IRF540N Power MOSFET', 'IRLML2502 Logic FET', '2N3904 NPN Amplifier'],
        ['Pack of 5', 'Pack of 10', 'Pack of 20'],
        (19, 399), '8541', 'showcase-boards.jpg',
        {'Package': 'TO-92 / TO-220 / SOT-23', 'Application': 'Switching & Amplification', 'Category': 'BJT / MOSFET'},
    ),
    'ICs': (
        ['NE555 Timer IC', 'LM358 Dual Op-Amp', 'LM393 Dual Comparator', '74HC595 Shift Register', 'CD4017 Decade Counter', 'ULN2003A Driver Array', 'MCP23017 I2C Expander', 'ADS1115 16-bit ADC', 'PCF8574 I2C Expander'],
        ['DIP-8/16 Pack of 2', 'DIP Pack of 5', 'With IC Socket', 'Breakout Module'],
        (25, 499), '8542', 'showcase-boards.jpg',
        {'Package': 'DIP / SOIC', 'Supply': '3.3V - 18V', 'RoHS': 'Compliant'},
    ),
    'Voltage Regulators': (
        ['LM7805 5V 1.5A', 'LM7809 9V 1.5A', 'LM7812 12V 1.5A', 'LM317T Adjustable', 'AMS1117-3.3 SOT-223', 'AMS1117-5.0 SOT-223', 'HT7333 Low-Quiescent', 'L7905 -5V Negative'],
        ['Pack of 2', 'Pack of 5', 'Pack of 10'],
        (22, 299), '8542', 'showcase-boards.jpg',
        {'Package': 'TO-220 / SOT-223', 'Protection': 'Thermal Overload', 'Dropout': 'Low-Drop / Standard'},
    ),
    'Relays': (
        ['5V 1-Channel Relay', '5V 2-Channel Relay', '5V 4-Channel Relay', '5V 8-Channel Relay', '12V 1-Channel Relay', 'SSR G3MB-202P 2-Ch', 'HL-52S Opto Relay'],
        ['High/Low Trigger', 'Opto-Isolated', 'DIN Rail Ready', 'Pack of 2'],
        (45, 799), '8536', 'showcase-sensors.jpg',
        {'Contact Rating': '10A 250VAC / 30VDC', 'Isolation': 'Optocoupler', 'Indicator': 'Power + Channel LED'},
    ),
    'Breadboards': (
        ['MB-102 830-Point', '400-Point Half Size', '170-Point Mini Color', '5x7cm Double-Sided PCB', '4x6cm Green Perfboard', '7x9cm Universal Board', 'SOP8 to DIP8 Adapter'],
        ['Single', 'Pack of 2', 'Pack of 5', 'Blue / Green'],
        (29, 499), '8534', 'showcase-sensors.jpg',
        {'Pitch': '2.54mm Standard', 'Material': 'ABS / FR-4 Fiberglass', 'Reusable': 'Spring Clip / Plated'},
    ),
    'Jumper Wires': (
        ['M-M Jumper Ribbon 20cm', 'M-F Jumper Ribbon 20cm', 'F-F Jumper Ribbon 20cm', 'M-M Jumper 10cm', 'M-F Jumper 30cm', 'Solid-Core Hookup Wire', 'Silicone 22AWG Wire'],
        ['40-Pin Strip', '120-Pin Combo Pack', '5 Meter Roll'],
        (49, 449), '8544', 'showcase-sensors.jpg',
        {'Conductor': 'Copper / Copper-Clad', 'Pitch': '2.54mm DuPont', 'Colors': 'Assorted 10-Color'},
    ),
    'Connectors': (
        ['JST-XH 2.54mm Set', 'JST-SM 2/3/4 Pin Kit', '40-Pin Male Header', '40-Pin Female Header', '2-Pin Screw Terminal', '3-Pin Screw Terminal', 'DC Barrel Jack 5.5x2.1', 'USB-C 16-Pin Breakout'],
        ['Pack of 5', 'Pack of 10', 'Assortment Box', 'Right Angle'],
        (25, 699), '8536', 'showcase-boards.jpg',
        {'Current Rating': '2A - 10A', 'Pitch': '2.54mm / 5.08mm', 'Plating': 'Tin / Gold Flash'},
    ),
    'Soldering Equipment': (
        ['60W Adjustable Iron', 'Digital Solder Station', 'Rosin Flux Paste 50g', '60/40 Solder Wire 100g', 'Copper Desolder Wick', 'Aluminum Desolder Pump', 'Brass Tip Cleaner', 'Silicone Solder Mat'],
        ['Standard', 'With 5 Tips', 'Lead-Free Spec', 'Kit'],
        (79, 2899), '8515', 'showcase-boards.jpg',
        {'Power': '60W Temperature Controlled', 'Range': '200°C - 450°C', 'ESD Safe': 'Yes'},
    ),
    'Tools': (
        ['Digital Multimeter DT830D', 'Auto-Range Multimeter', 'Precision ESD Tweezers', 'Wire Stripper Cutter', 'Flush Side Nipper', 'USB Logic Analyzer 8Ch', 'Helping Hands Stand', 'Digital Vernier Caliper'],
        ['Standard', 'Pro Kit', 'With Probes', 'Compact'],
        (99, 2499), '9030', 'showcase-sensors.jpg',
        {'Grade': 'Maker / Lab', 'Warranty': 'Demo Spec', 'Material': 'Hardened Steel / ABS'},
    ),
    'IoT Modules': (
        ['SX1278 LoRa 433MHz', 'RFM95W LoRa 868MHz', 'SIM800L GSM GPRS', 'NEO-6M GPS Module', 'HC-05 Bluetooth Classic', 'NRF24L01+ PA/LNA', 'MCP2515 CAN Bus', 'W5500 Ethernet SPI'],
        ['With Antenna', 'Breakout Module', 'SMA Version'],
        (119, 1799), '8517', 'showcase-boards.jpg',
        {'Protocol': 'LoRa / BLE / GSM / GPS / CAN', 'Interface': 'UART / SPI', 'Voltage': '3.3V - 5V'},
    ),
    'Development Kits': (
        ['Arduino Beginner Kit', 'ESP32 Smart Home Kit', '37-in-1 Sensor Kit', 'Line Follower Robot Kit', 'IoT Weather Station Kit', 'Obstacle Avoidance Kit', 'RFID Access Control Kit'],
        ['Essential', 'Advanced', 'With Carrying Case'],
        (599, 3999), '9023', 'showcase-sensors.jpg',
        {'Skill Level': 'Beginner to Intermediate', 'Docs': 'Pinout & Sample Guide', 'Type': 'Educational Kit'},
    ),
    'Electronic Accessories': (
        ['Active Piezo Buzzer 5V', 'Passive Buzzer Module', 'Tactile Push Switch', 'TO-220 Heatsink Kit', '5mm LED Assortment', 'ABS Project Enclosure', 'M3 Brass Standoff Kit', 'USB-C Braided Data Cable'],
        ['Pack of 10', 'Pack of 25', 'Assorted Box', 'Single'],
        (25, 599), '8548', 'showcase-sensors.jpg',
        {'Category': 'Hardware & Enclosure', 'Material': 'ABS / Brass / Aluminum', 'RoHS': 'Yes'},
    ),
}


class Command(BaseCommand):
    help = 'Seed 24 categories, brands, site banners, sample coupon, and 681+ clearly labeled demonstration products.'

    def add_arguments(self, parser):
        parser.add_argument('--target', type=int, default=690, help='Minimum total demonstration products to create (default: 690)')
        parser.add_argument('--reset-demo', action='store_true', help='Remove existing is_demo=True products before seeding')

    def handle(self, *args, **options):
        target = max(681, options['target'])
        if options['reset_demo']:
            deleted, _ = Product.objects.filter(is_demo=True).delete()
            self.stdout.write(f'Removed {deleted} existing demo products.')

        site = SiteSettings.get_solo()
        self.stdout.write(f'Site settings ready for {site.brand_name}.')

        if not SiteBanner.objects.exists():
            SiteBanner.objects.create(
                title='Build Smarter Embedded & IoT Systems',
                subtitle='Explore microcontrollers, precision sensors, robotics hardware, and curated starter kits engineered for Indian makers and students.',
                badge_text='PIYUSH ELECTRONICS • ORIGINAL CATALOGUE',
                cta_label='Explore 680+ Products',
                cta_url='/products/',
                image_static='img/hero-electronics.jpg',
                sort_order=1,
                is_active=True,
            )

        categories = {}
        for idx, (name, icon, desc) in enumerate(CATEGORIES_DATA, start=1):
            cat, _ = Category.objects.get_or_create(
                name=name,
                defaults={'icon_class': icon, 'description': desc, 'sort_order': idx},
            )
            categories[name] = cat

        brands = []
        for bname in BRANDS_LIST:
            b, _ = Brand.objects.get_or_create(name=bname)
            brands.append(b)

        Coupon.objects.get_or_create(
            code='MAKER10',
            defaults={
                'description': 'Demo coupon: 10% off orders above ₹500 (max ₹250)',
                'discount_type': Coupon.DISCOUNT_PERCENT,
                'value': Decimal('10.00'),
                'min_order_amount': Decimal('500.00'),
                'max_discount': Decimal('250.00'),
                'is_active': True,
            },
        )
        Coupon.objects.get_or_create(
            code='FIRST100',
            defaults={
                'description': 'Demo coupon: ₹100 flat discount on orders above ₹999',
                'discount_type': Coupon.DISCOUNT_FIXED,
                'value': Decimal('100.00'),
                'min_order_amount': Decimal('999.00'),
                'is_active': True,
            },
        )

        existing_skus = set(Product.objects.values_list('sku', flat=True))
        created = 0
        seq = 1

        with transaction.atomic():
            cat_names = list(CATEGORY_CATALOG_SPECS.keys())
            # Pass 1: create base × variant combinations deterministically until we reach >= target
            for cat_idx, cat_name in enumerate(cat_names):
                cat = categories[cat_name]
                base_items, variants, (p_min, p_max), hsn, static_img, base_specs = CATEGORY_CATALOG_SPECS[cat_name]
                for i, base_name in enumerate(base_items):
                    for j, variant in enumerate(variants):
                        sku = f'PE-{cat_idx + 1:02d}-{i + 1:02d}{j + 1:01d}'
                        if sku in existing_skus:
                            seq += 1
                            continue
                        name = f'{base_name} ({variant})'
                        # Deterministic spread across price range
                        ratio = ((i * len(variants) + j) % 12) / 11.0
                        price_val = int(round(p_min + (p_max - p_min) * ratio))
                        mrp_val = int(round(price_val * (1.12 + ((seq % 5) * 0.05))))
                        if mrp_val <= price_val:
                            mrp_val = price_val + 15

                        # Deterministic stock including some low-stock & out-of-stock demos
                        if seq % 29 == 0:
                            stock_qty = 0
                        elif seq % 11 == 0:
                            stock_qty = (seq % 6) + 2
                        else:
                            stock_qty = 18 + ((seq * 7) % 110)

                        brand = brands[(cat_idx + i + j) % len(brands)]
                        specs = dict(base_specs)
                        specs['Variant'] = variant
                        specs['SKU'] = sku
                        specs['Listing Type'] = 'Demonstration Catalogue Entry'

                        prod = Product.objects.create(
                            name=name,
                            sku=sku,
                            category=cat,
                            brand=brand,
                            short_description=f'[DEMO] {name} — {cat.description[:140]}',
                            description=(
                                f'Demonstration product entry for testing PIYUSH ELECTRONICS catalogue, search, '
                                f'filtering, cart, and order workflows.\n\n'
                                f'{name} belongs to the {cat_name} category. Verify live inventory and technical '
                                f'datasheet before production procurement. No fake customer reviews are attached.'
                            ),
                            specifications=specs,
                            price=Decimal(f'{price_val:.2f}'),
                            mrp=Decimal(f'{mrp_val:.2f}'),
                            hsn_code=hsn,
                            stock_qty=stock_qty,
                            low_stock_threshold=10,
                            sold_count=0,
                            image_static=static_img,
                            is_active=True,
                            is_featured=(seq % 17 == 0),
                            is_bestseller=(seq % 13 == 0),
                            is_new_arrival=(seq % 9 == 0),
                            is_special_offer=(mrp_val - price_val) / mrp_val >= 0.22,
                            is_demo=True,
                            rating_avg=Decimal('0.00'),
                            review_count=0,
                            meta_title=f'{name} | PIYUSH ELECTRONICS',
                            meta_description=f'Buy {name} (SKU: {sku}) at PIYUSH ELECTRONICS. Demonstration catalogue listing in INR.',
                        )
                        InventoryHistory.objects.create(
                            product=prod,
                            change_qty=stock_qty,
                            previous_qty=0,
                            new_qty=stock_qty,
                            reason=InventoryHistory.REASON_INITIAL,
                            reference='DEMO-SEED',
                            note='Initial demonstration catalogue stock',
                        )
                        existing_skus.add(sku)
                        created += 1
                        seq += 1

            # Ensure total >= target even if base combos are slightly under
            total_now = Product.objects.count()
            extra_idx = 1
            while total_now < target:
                cat_name = cat_names[extra_idx % len(cat_names)]
                cat = categories[cat_name]
                base_items, variants, (p_min, p_max), hsn, static_img, base_specs = CATEGORY_CATALOG_SPECS[cat_name]
                base_name = base_items[extra_idx % len(base_items)]
                sku = f'PE-EX-{extra_idx:04d}'
                extra_idx += 1
                if sku in existing_skus:
                    continue
                price_val = min(p_max, p_min + (extra_idx * 17) % max(10, p_max - p_min))
                mrp_val = int(round(price_val * 1.2))
                name = f'{base_name} Lab Edition #{extra_idx}'
                stock_qty = 0 if (extra_idx % 25 == 0) else (6 if extra_idx % 10 == 0 else 42)
                prod = Product.objects.create(
                    name=name,
                    sku=sku,
                    category=cat,
                    brand=brands[extra_idx % len(brands)],
                    short_description=f'[DEMO] {name} for prototyping and lab validation.',
                    description=f'Demonstration catalogue product ({sku}) under {cat_name}. Clearly labeled for testing.',
                    specifications={**base_specs, 'Edition': f'Lab #{extra_idx}', 'Listing Type': 'Demonstration Entry'},
                    price=Decimal(f'{price_val:.2f}'),
                    mrp=Decimal(f'{mrp_val:.2f}'),
                    hsn_code=hsn,
                    stock_qty=stock_qty,
                    low_stock_threshold=10,
                    image_static=static_img,
                    is_active=True,
                    is_new_arrival=(extra_idx % 3 == 0),
                    is_special_offer=(extra_idx % 4 == 0),
                    is_demo=True,
                )
                InventoryHistory.objects.create(
                    product=prod,
                    change_qty=stock_qty,
                    previous_qty=0,
                    new_qty=stock_qty,
                    reason=InventoryHistory.REASON_INITIAL,
                    reference='DEMO-SEED',
                    note='Initial demonstration catalogue stock',
                )
                existing_skus.add(sku)
                created += 1
                total_now += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Done! Created {created} new demo products. Total products in DB: {Product.objects.count()} across {Category.objects.count()} categories.'
            )
        )
