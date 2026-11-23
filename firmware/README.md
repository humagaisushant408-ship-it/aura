# EMO parts test: a beginner's guide

This guide tests every electronic part of EMO **one at a time on a breadboard**, before
anything goes into the cardboard prototype or the 3D-printed body. Do the steps in order.
Each step says what to connect, what to type, what you should see, and what to check if
it doesn't work.

The test program is `emo_parts_test/emo_parts_test.ino`. You upload it to the ESP32-S3
**once**. After that you only change the wires and type a key in the Serial Monitor.

## The 5 golden rules

1. **Unplug the USB cable before you change any wire.** Plug it back in only after you have checked the wires.
2. **3V3 and 5V are different.** Each table says which one to use. Never connect 5V to a pin that should get 3V3.
3. **Every GND goes to GND.** All parts share one ground.
4. **Servos never take power from the ESP32 or the USB cable.** They wait for the power board (step 12).
5. **If something gets hot or smells, unplug at once.** Then check the wires against the table.

## What you need now

- The ESP32-S3 CAM board and a USB-C **data** cable (some cables only charge)
- The laptop with the Arduino IDE (already installed)
- A breadboard and the female–female jumper wires
- The parts you are testing

**Loose pins:** some small boards come with their pins loose in the bag. A part like that
can't be tested until its pins are soldered, so leave it for when the soldering iron arrives.
Pins pushed in without solder give random results.

**Breadboard tip:** the ESP32-S3 CAM board is wide. If it covers both sides of the
breadboard, don't put it on the breadboard. Connect female–female jumpers straight to its
pins, and use the breadboard only to share 3V3, 5V and GND between parts. Use the two long
rails at the edge: red = 3V3, blue = GND. Your board has only **one** 3V3 pin and **one** GND pin,
so every part takes its 3V3 and GND from those rails.

---

## Step 1 · Install the ESP32 support in Arduino (once)

1. Open **Arduino IDE**.
2. **File › Preferences**. In **Additional boards manager URLs** paste
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json` and click **OK**.
3. **Tools › Board › Boards Manager**, search **esp32**, and install **esp32 by Espressif
   Systems**, version **3.x or newer** (tested with 4.0.0). It takes a few minutes.
   Already done on the team laptop on 22 Nov 2026: the board shows up as **USB Serial Device (COM10)**.

## Step 2 · Open the test program

**File › Open** and choose `firmware/emo_parts_test/emo_parts_test.ino` in the project
folder. Two tabs open: `emo_parts_test` and `config.h`. `config.h` holds every pin number.

## Step 3 · Set the board

In the **Tools** menu:

| Setting | Choose |
|---|---|
| Board | esp32 › **ESP32S3 Dev Module** |
| Flash Size | **16MB (128Mb)** |
| PSRAM | **OPI PSRAM** |
| Partition Scheme | **16M Flash (3MB APP/9.9MB FATFS)** |
| USB CDC On Boot | **Disabled** if you use the port marked **COM / UART**; **Enabled** if your board has only one USB port |
| Port | the COM port that appears when you plug the board in |

**Which USB port:** many of these boards have two USB-C ports. Use the one marked **COM**
or **UART**.

## Step 4 · Upload and check the board (nothing else connected)

1. Plug in the USB cable. Click **Upload** (the → arrow) and wait for "Done uploading".
2. Open **Tools › Serial Monitor**. At the bottom right, choose **115200 baud**.
3. Press the board's **RST** button. The menu appears:

```
================ EMO parts test ================
 1 board        2 I2C scan     3 screen
 4 camera       5 touch        6 tilt sensor
 ...
```

4. Type **1** in the box at the top and press Enter. Then type **w**.

**You should see:**

- `[ OK ] flash is 16 MB`
- `[ OK ] PSRAM is 8 MB`
- a list of Wi-Fi networks

**If it doesn't work:**

| Problem | What to do |
|---|---|
| Upload fails with "No serial data received" or "Failed to connect" | Hold **BOOT**, press **RST**, release **BOOT**, then upload again |
| Nothing shows in the Serial Monitor | Check 115200 baud and press RST. On the one-port board, set USB CDC On Boot to **Enabled** and upload again |
| `[FAIL] PSRAM` | Tools › PSRAM › **OPI PSRAM**, then upload again |

## Step 5 · Camera (it's already on the board)

Check the camera's ribbon cable is pushed all the way in and the black latch is closed.
Type **4**.

**You should see:**

- `sensor id 0x26`
- 5 photos, each 640 × 480 and several thousand bytes
- `[ OK ] 5 photos taken`

Cover the lens and type **4** again: the photo sizes drop a lot.

**If it fails:** unplug, re-seat the ribbon cable, and check that PSRAM passes in step 4.

## Step 6 · Tilt sensor (MPU6050)

| MPU6050 pin | Goes to ESP32-S3 |
|---|---|
| VCC | **3V3** |
| GND | GND |
| SCL | GPIO **42** |
| SDA | GPIO **3** |
| AD0 | GND |
| XDA, XCL, INT | nothing |

Type **2**. You should see `found 0x68 MPU6050`.

Then type **6** and tilt the board slowly for 10 seconds.

**You should see:**

- Lying flat: `z +1.00 g`, tilt about 0°
- On its side: tilt about 90°, with "robot would stop its legs here" past 45°

**If it fails:** if test 2 finds nothing, check that SDA and SCL aren't swapped. If it
finds `0x69`, connect AD0 to GND.

## Step 7 · Servo driver (PCA9685), without servos

Leave the MPU6050 connected. The two parts share SDA and SCL: use one breadboard row for
SDA and one for SCL.

| PCA9685 pin | Goes to ESP32-S3 |
|---|---|
| VCC | **3V3** (this is only its logic power) |
| GND | GND |
| SCL | GPIO **42** (same row as the MPU6050's SCL) |
| SDA | GPIO **3** (same row as the MPU6050's SDA) |
| OE | GND |
| V+ (the big screw terminal) | **nothing yet**: the servo power comes in step 12 |

Type **2**.

**You should see:**

- `0x40 PCA9685`
- `0x70` (normal)
- `0x68 MPU6050`
- two `[ OK ]` lines

## Step 8 · Screen (2.0" ST7789)

| Screen pin | Goes to ESP32-S3 |
|---|---|
| VCC | **3V3** |
| GND | GND |
| SCL | GPIO **21** |
| SDA | GPIO **47** |
| RES (RST) | **EN** (top row, next to 3V3). EN is high while the board runs, and the RST button then resets the screen too |
| DC | GPIO **2** (the board's IO2 light flickers while the screen draws: normal) |
| CS | GPIO **14** |
| BLK (BL) | GPIO **48**: the program switches the backlight on (the board's "48" light may glow too) |

This way the screen needs only one 3V3 wire, so it can be tested with female–female wires and no breadboard.

Type **3**.

**You should see:** the whole screen goes red, green, blue and white, then two cyan EMO
eyes blink 3 times.

**If it doesn't work:**

| Problem | What to do |
|---|---|
| The screen stays black (no light at all) | Check BLK on 48, VCC on 3V3 and GND |
| The screen lights up but stays white or shows nothing | Check SCL, SDA, DC and CS, and that RES is on EN |
| Colours are swapped or look inverted | Tell me what you see; it's one setting in the code |
| The picture is shifted or cut off | Tell me; it's an offset setting |

## Step 9 · Touch sensor (TTP223)

| TTP223 pin | Goes to ESP32-S3 |
|---|---|
| VCC | **3V3** |
| GND | GND |
| I/O (OUT, SIG) | GPIO **46** |

Type **5** and touch the pad a few times within 10 seconds.

**You should see:** `touched` / `released` each time, then `[ OK ] touch seen`.

**If it fails:** check the I/O wire. Some boards turn on their own small LED when touched,
which shows the sensor itself works.

## Step 10 · Microphone (INMP441)

| INMP441 pin | Goes to ESP32-S3 |
|---|---|
| VDD | **3V3** |
| GND | GND |
| L/R | **GND** (selects the left channel) |
| WS | GPIO **40** |
| SCK | GPIO **39** |
| SD | GPIO **41** |

Type **7**. Stay quiet for 2 seconds, then talk or clap.

**You should see:** a row of `#` for each reading. It's short when you're quiet and
long when you talk. Then 2 `[ OK ]` lines.

**If it fails:** if every reading is 0, check SD and that L/R is on GND. If the level
never changes, check SCK and WS.

## Step 11 · Speaker (MAX98357A + 28 mm speaker)

The amplifier shares SCK and WS with the microphone. Put each one in its own breadboard
row, connected to GPIO 39 and GPIO 40.

| MAX98357A pin | Goes to |
|---|---|
| VIN | **5V** pin of the ESP32-S3 |
| GND | GND |
| BCLK | GPIO **39** (same row as the mic's SCK) |
| LRC | GPIO **40** (same row as the mic's WS) |
| DIN | GPIO **38** |
| GAIN, SD | nothing |
| + and − (screw terminal) | the speaker's two wires |

Type **8**.

**You should hear:** a 1-second beep, then three rising notes.

**If it's silent:** check DIN, VIN on **5V** and the speaker wires. If it buzzes or
crackles, shorten the wires.

**Now test everything together:** with all parts connected, run **1, 2, 3, 4, 5, 6, 7, 8**
once more. Every part should still pass. If one fails only now, two wires are probably in
the same row by mistake.

---

## Step 12 · Power board, battery and servos (after the tools arrive)

This step needs the soldering iron and the multimeter.

1. **Solder the power board:**
   1. 18650 holder in **series**
   2. BMS
   3. power switch
   4. both Mini560 5V converters
   5. USB-C charger to the BMS
2. **Check with the multimeter before you connect anything:**
   - Battery side: **7.4–8.4 V**
   - Each converter's output: **5.0 V**
3. **Battery reading:** a **20 kΩ** resistor from battery + to a breadboard row, then
   **10 kΩ** from that row to GND, and a wire from that row to GPIO **1**. Battery − also
   goes to GND. Type **9**. The voltage should match the multimeter within 0.2 V.
4. **Servo power:**
   - The **servo** converter's 5V goes to the PCA9685 **V+** screw terminal.
   - Its GND goes to the PCA9685 **GND** terminal.
   - Put the **1000 µF capacitor** across V+ and GND. Its long leg or + side goes to V+;
     the side with the stripe is −.
   - All GNDs connect together.
5. **First servo:** plug one servo into channel **0**:

   | Servo wire | PCA9685 pin |
   |---|---|
   | brown | GND |
   | red | V+ |
   | orange | PWM |

   Type **s**, then **0**. The servo swings gently: 60° → 120° → 90°.
6. **All six servos** on channels 0–5:

   | Channel | Servo |
   |---|---|
   | 0 | left hip |
   | 1 | right hip |
   | 2 | left ankle |
   | 3 | right ankle |
   | 4 | neck pan |
   | 5 | neck tilt |

   Type **c**: each servo goes to 90°, one after the other. **Leave them at 90°.** That is
   the position for fitting the horns in the 3D body. Type **o** to switch them off.

**If the ESP32 restarts or the servos shake:** the servos are drawing too much current
through the wrong path. They must get power only from the servo converter, with the
capacitor in place and the GNDs shared.

---

## Pin map (the same as `config.h`)

| GPIO | Part | GPIO | Part |
|---|---|---|---|
| 1 | battery reading | 38 | amplifier DIN |
| 2 | screen DC | 39 | I2S clock (mic SCK, amp BCLK) |
| 3 | I2C SDA (MPU6050, PCA9685) | 40 | I2S word select (mic WS, amp LRC) |
| 14 | screen CS | 41 | mic SD |
| 21 | screen SCL (clock) | 42 | I2C SCL (MPU6050, PCA9685) |
| 46 | touch sensor | 47 | screen SDA (data) |
| 48 | screen backlight (BLK) | EN | screen RES |

The camera uses GPIO 4–13 and 15–18, and the board's memory uses 35–37. Don't connect anything to those pins.

## What comes after these tests

When every step passes, the parts go into the cardboard prototype. When the 3D-printed
body is ready, they move into it with exactly the same wiring. The real robot firmware
(face, walking, the link to the laptop and cloud) then replaces this test program.
