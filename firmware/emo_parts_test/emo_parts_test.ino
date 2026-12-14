// EMO parts test for the ESP32-S3 WROOM CAM.
//
// Upload once, open the Serial Monitor at 115200 baud, and type a key to test
// one part. Wire and test one part at a time on the breadboard; the wiring for
// each part is in firmware/README.md and the pins are in config.h.
//
// Needs only the ESP32 board package for Arduino (3.x or newer, tested with 4.0.0):
// no extra libraries.

#include <Arduino.h>
#include <SPI.h>
#include <WiFi.h>
#include <Wire.h>
#include <ESP_I2S.h>
#include "esp_camera.h"
#include "config.h"

static const char *servoNames[SERVO_COUNT] = SERVO_NAMES;

// --------------------------------------------------------------- helpers
// Waits for one key in the Serial Monitor and returns it (ignores Enter).
char readKey() {
  while (true) {
    while (!Serial.available()) delay(5);
    char c = Serial.read();
    if (c != '\r' && c != '\n' && c != ' ') return c;
  }
}

bool keyPressed() {
  bool any = false;
  while (Serial.available()) { Serial.read(); any = true; }
  return any;
}

void result(bool ok, const char *what) {
  Serial.printf("%s  %s\n", ok ? "[ OK ]" : "[FAIL]", what);
}

// --------------------------------------------------------------- 1 board
void testBoard() {
  Serial.println("\n== 1. Board ==");
  Serial.printf("Chip: %s rev %d, %d cores, %d MHz\n", ESP.getChipModel(), ESP.getChipRevision(),
                ESP.getChipCores(), ESP.getCpuFreqMHz());
  uint32_t flash = ESP.getFlashChipSize() / (1024 * 1024);
  uint32_t psram = ESP.getPsramSize() / (1024 * 1024);
  Serial.printf("Flash: %u MB   PSRAM: %u MB   free memory: %u KB\n", flash, psram, ESP.getFreeHeap() / 1024);
  result(flash >= 16, "flash is 16 MB (N16)");
  result(psram >= 8, "PSRAM is 8 MB (R8). If 0: Tools > PSRAM > OPI PSRAM, then upload again");
}

// --------------------------------------------------------------- 2 I2C scan
void testI2C() {
  Serial.println("\n== 2. I2C scan (servo driver + tilt sensor) ==");
  bool pca = false, mpu = false;
  int found = 0;
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      found++;
      const char *name = a == PCA9685_ADDR ? "PCA9685 servo driver"
                       : a == 0x70         ? "PCA9685 (all-call address, normal)"
                       : a == MPU6050_ADDR ? "MPU6050 tilt sensor"
                       : a == 0x69         ? "MPU6050 with AD0 high (pull AD0 to GND)"
                       : "unknown";
      Serial.printf("  found 0x%02X  %s\n", a, name);
      pca |= a == PCA9685_ADDR;
      mpu |= a == MPU6050_ADDR;
    }
  }
  if (!found) Serial.println("  nothing found: check SDA, SCL, 3V3 and GND");
  result(pca, "PCA9685 at 0x40");
  result(mpu, "MPU6050 at 0x68");
}

// --------------------------------------------------------------- 3 screen (ST7789, own small driver)
SPIClass lcdSpi(FSPI);
bool lcdReady = false;

void lcdCmd(uint8_t c, const uint8_t *data = nullptr, size_t n = 0) {
  lcdSpi.beginTransaction(SPISettings(40000000, MSBFIRST, SPI_MODE0));
  digitalWrite(PIN_LCD_CS, LOW);
  digitalWrite(PIN_LCD_DC, LOW);
  lcdSpi.transfer(c);
  if (n) {
    digitalWrite(PIN_LCD_DC, HIGH);
    lcdSpi.writeBytes(data, n);
  }
  digitalWrite(PIN_LCD_CS, HIGH);
  lcdSpi.endTransaction();
}

void lcdBegin() {
  if (lcdReady) return;
  pinMode(PIN_LCD_BL, OUTPUT);
  gpio_set_drive_capability((gpio_num_t)PIN_LCD_BL, GPIO_DRIVE_CAP_3);   // strongest, for the backlight
  digitalWrite(PIN_LCD_BL, HIGH);
  pinMode(PIN_LCD_CS, OUTPUT);
  pinMode(PIN_LCD_DC, OUTPUT);
  digitalWrite(PIN_LCD_CS, HIGH);
  lcdSpi.begin(PIN_LCD_SCK, -1, PIN_LCD_MOSI, PIN_LCD_CS);
  lcdCmd(0x01); delay(150);                         // software reset
  lcdCmd(0x11); delay(120);                         // sleep out
  const uint8_t colmod = 0x55; lcdCmd(0x3A, &colmod, 1);  // 16-bit colour
  const uint8_t madctl = 0x00; lcdCmd(0x36, &madctl, 1);  // portrait
  lcdCmd(0x21);                                     // colour inversion on (IPS panels)
  lcdCmd(0x13);                                     // normal mode
  lcdCmd(0x29); delay(20);                          // display on
  lcdReady = true;
}

void lcdFill(int x, int y, int w, int h, uint16_t colour) {
  if (w <= 0 || h <= 0) return;
  uint8_t ca[4] = {uint8_t(x >> 8), uint8_t(x), uint8_t((x + w - 1) >> 8), uint8_t(x + w - 1)};
  uint8_t ra[4] = {uint8_t(y >> 8), uint8_t(y), uint8_t((y + h - 1) >> 8), uint8_t(y + h - 1)};
  lcdCmd(0x2A, ca, 4);
  lcdCmd(0x2B, ra, 4);
  static uint8_t line[2 * LCD_W];
  for (int i = 0; i < w; i++) { line[2 * i] = colour >> 8; line[2 * i + 1] = colour & 0xFF; }
  lcdSpi.beginTransaction(SPISettings(40000000, MSBFIRST, SPI_MODE0));
  digitalWrite(PIN_LCD_CS, LOW);
  digitalWrite(PIN_LCD_DC, LOW);
  lcdSpi.transfer(0x2C);                            // write to screen memory
  digitalWrite(PIN_LCD_DC, HIGH);
  for (int r = 0; r < h; r++) lcdSpi.writeBytes(line, 2 * w);
  digitalWrite(PIN_LCD_CS, HIGH);
  lcdSpi.endTransaction();
}

void lcdEye(int cx, int cy, int w, int h, uint16_t colour) {   // rounded block, like EMO's eyes
  int r = min(w, h) / 4;
  lcdFill(cx - w / 2, cy - h / 2 + r, w, h - 2 * r, colour);
  for (int i = 0; i < r; i++) {
    int inset = r - (int)sqrtf(float(r * r - (r - i) * (r - i)));
    lcdFill(cx - w / 2 + inset, cy - h / 2 + i, w - 2 * inset, 1, colour);
    lcdFill(cx - w / 2 + inset, cy + h / 2 - 1 - i, w - 2 * inset, 1, colour);
  }
}

void lcdFace(int eyeH, int look = 0) {           // look: -1 left, 0 ahead, +1 right
  const uint16_t cyan = 0x07FF;
  lcdFill(0, 90, LCD_W, 140, 0x0000);
  lcdEye(70 + 25 * look, 160, 60, eyeH, cyan);
  lcdEye(170 + 25 * look, 160, 60, eyeH, cyan);
}

void testScreen() {
  Serial.println("\n== 3. Screen ==");
  lcdBegin();
  const uint16_t colours[] = {0xF800, 0x07E0, 0x001F, 0xFFFF};
  const char *names[] = {"red", "green", "blue", "white"};
  for (int i = 0; i < 4; i++) {
    Serial.printf("  whole screen %s\n", names[i]);
    lcdFill(0, 0, LCD_W, LCD_H, colours[i]);
    delay(600);
  }
  lcdFill(0, 0, LCD_W, LCD_H, 0x0000);
  Serial.println("  EMO eyes for 30 seconds: blinking and looking around (any key stops)");
  const int looks[] = {0, 0, -1, 0, 1, 0};
  uint32_t end = millis() + 30000;
  for (int i = 0; millis() < end && !keyPressed(); i++) {
    lcdFace(90, looks[i % 6]);
    delay(2200);
    lcdFace(12, looks[i % 6]);                     // blink
    delay(130);
  }
  lcdFace(90);
  Serial.println("  Did you see red, green, blue, white, then two blinking eyes?");
  Serial.println("  Colours swapped (red shows blue)? Tell us: one setting changes it.");
  Serial.println("  No light at all: check BLK on 48, VCC on 3V3, GND. Light but no picture: check SCL(21), SDA(47), CS(14), DC(2), RES on EN.");
}

// --------------------------------------------------------------- 4 camera
bool cameraReady = false;

void testCamera() {
  Serial.println("\n== 4. Camera ==");
  if (!cameraReady) {
    camera_config_t c = {};
    c.ledc_channel = LEDC_CHANNEL_0;
    c.ledc_timer = LEDC_TIMER_0;
    c.pin_d0 = CAM_PIN_D0; c.pin_d1 = CAM_PIN_D1; c.pin_d2 = CAM_PIN_D2; c.pin_d3 = CAM_PIN_D3;
    c.pin_d4 = CAM_PIN_D4; c.pin_d5 = CAM_PIN_D5; c.pin_d6 = CAM_PIN_D6; c.pin_d7 = CAM_PIN_D7;
    c.pin_xclk = CAM_PIN_XCLK; c.pin_pclk = CAM_PIN_PCLK;
    c.pin_vsync = CAM_PIN_VSYNC; c.pin_href = CAM_PIN_HREF;
    c.pin_sccb_sda = CAM_PIN_SIOD; c.pin_sccb_scl = CAM_PIN_SIOC;
    c.pin_pwdn = CAM_PIN_PWDN; c.pin_reset = CAM_PIN_RESET;
    c.xclk_freq_hz = 20000000;
    c.pixel_format = PIXFORMAT_JPEG;
    c.frame_size = FRAMESIZE_VGA;
    c.jpeg_quality = 12;
    c.fb_count = 1;
    c.fb_location = CAMERA_FB_IN_PSRAM;
    c.grab_mode = CAMERA_GRAB_LATEST;
    esp_err_t err = esp_camera_init(&c);
    if (err != ESP_OK) {
      Serial.printf("  camera start failed, error 0x%x\n", err);
      result(false, "camera. Check the ribbon cable is fully in and the latch closed; PSRAM must be on");
      return;
    }
    cameraReady = true;
    sensor_t *s = esp_camera_sensor_get();
    Serial.printf("  sensor id 0x%02X (0x26 = OV2640)\n", s->id.PID);
  }
  int good = 0;
  for (int i = 0; i < 5; i++) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb) {
      Serial.printf("  photo %d: %d x %d, %u bytes\n", i + 1, fb->width, fb->height, fb->len);
      good += fb->len > 1000;
      esp_camera_fb_return(fb);
    } else {
      Serial.printf("  photo %d: none\n", i + 1);
    }
    delay(200);
  }
  result(good == 5, "5 photos taken");
  Serial.println("  Cover the lens and run it again: the photos get much smaller (dark = less data).");
}

// --------------------------------------------------------------- 5 touch
void testTouch() {
  Serial.println("\n== 5. Touch sensor (10 seconds, touch it a few times) ==");
  pinMode(PIN_TOUCH, INPUT);
  int last = -1, touches = 0;
  uint32_t end = millis() + 10000;
  while (millis() < end) {
    int now = digitalRead(PIN_TOUCH);
    if (now != last) {
      Serial.println(now ? "  touched" : "  released");
      if (now && last == 0) touches++;
      last = now;
    }
    delay(20);
  }
  result(touches > 0, "touch seen");
}

// --------------------------------------------------------------- 6 tilt sensor (MPU6050, raw I2C)
bool mpuRead(int16_t v[7]) {
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(MPU6050_ADDR, 14) != 14) return false;
  for (int i = 0; i < 7; i++) v[i] = (Wire.read() << 8) | Wire.read();
  return true;
}

void testTilt() {
  Serial.println("\n== 6. Tilt sensor (10 seconds, tilt the board slowly) ==");
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x6B); Wire.write(0x00);              // wake up
  if (Wire.endTransmission() != 0) { result(false, "MPU6050 not answering. Run test 2 first"); return; }
  delay(100);                                       // first reading is 0 if read straight after waking
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x75);
  Wire.endTransmission(false);
  Wire.requestFrom(MPU6050_ADDR, 1);
  Serial.printf("  WHO_AM_I = 0x%02X (0x68 genuine; 0x70/0x72/0x98 are clones and work too)\n", Wire.read());
  float maxTilt = 0, minTilt = 180, gSum = 0;
  int reads = 0;
  uint32_t end = millis() + 10000;
  while (millis() < end) {
    int16_t v[7];
    if (!mpuRead(v)) { result(false, "read failed"); return; }
    float ax = v[0] / 16384.0f, ay = v[1] / 16384.0f, az = v[2] / 16384.0f;
    float g = sqrtf(ax * ax + ay * ay + az * az);
    float tilt = g > 0.1f ? acosf(fminf(1.0f, fabsf(az) / g)) * 57.3f : 0;
    maxTilt = fmaxf(maxTilt, tilt);
    minTilt = fminf(minTilt, tilt);
    gSum += g;
    reads++;
    Serial.printf("  x %+.2f g  y %+.2f g  z %+.2f g  |  tilt %4.1f deg %s\n", ax, ay, az, tilt,
                  tilt > 45 ? " <- robot would stop its legs here" : "");
    delay(250);
  }
  float gAvg = reads ? gSum / reads : 0;
  Serial.printf("  gravity measured: %.2f g (should be about 1.00)\n", gAvg);
  result(gAvg > 0.85f && gAvg < 1.15f, "sensor measures gravity correctly");
  result(maxTilt - minTilt > 20, "tilt changes when you tilt it (lying flat = about 0 deg)");
}

// --------------------------------------------------------------- 7 + 8 sound (I2S)
I2SClass i2s;
bool i2sReady = false;
bool i2sStereo = false;

bool soundBegin(bool stereo = false) {           // stereo for the mic test (listens on both channels)
  if (i2sReady && i2sStereo == stereo) return true;
  if (i2sReady) { i2s.end(); i2sReady = false; }
  i2s.setPins(PIN_I2S_BCLK, PIN_I2S_WS, PIN_I2S_DOUT, PIN_I2S_DIN);
  i2sReady = stereo ? i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO)
                    : i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO, I2S_STD_SLOT_LEFT);
  i2sStereo = stereo;
  if (!i2sReady) result(false, "sound (I2S) did not start");
  return i2sReady;
}

void testMic() {
  Serial.println("\n== 7. Microphone (5 seconds: stay quiet, then talk or clap) ==");
  if (!soundBegin(true)) return;
  static int32_t buf[1024];                        // left, right, left, right, ...
  float quiet = 1e9, loud = 0, loudR = 0;
  int32_t rawL = 0, rawR = 0;
  uint32_t end = millis() + 5000;
  while (millis() < end) {
    size_t n = i2s.readBytes((char *)buf, sizeof(buf)) / 8;   // frames
    if (!n) continue;
    double sumL = 0, sumR = 0;
    for (size_t i = 0; i < n; i++) {
      float l = (buf[2 * i] >> 8) / 8388608.0f, r = (buf[2 * i + 1] >> 8) / 8388608.0f;
      sumL += l * l; sumR += r * r;
    }
    rawL = buf[0]; rawR = buf[1];
    float level = sqrtf(sumL / n) * 1000, levelR = sqrtf(sumR / n) * 1000;   // 0..1000
    quiet = fminf(quiet, level);
    loud = fmaxf(loud, level);
    loudR = fmaxf(loudR, levelR);
    int bar = constrain((int)(fmaxf(level, levelR) / 5), 0, 50);
    Serial.printf("  left %6.1f  right %6.1f |", level, levelR);
    for (int i = 0; i < bar; i++) Serial.print('#');
    Serial.println();
    delay(100);
  }
  Serial.printf("  quietest %.1f, loudest %.1f (left); loudest %.1f (right); last raw 0x%08lX / 0x%08lX\n",
                quiet, loud, loudR, (unsigned long)rawL, (unsigned long)rawR);
  if (loudR > 0.5f && loud <= 0.5f)
    Serial.println("  Sound only on the RIGHT channel: the mic's L/R pin is not on GND. Check that wire.");
  if (loud <= 0.5f && loudR <= 0.5f)
    Serial.println("  No sound on either channel: check VDD (3V3), GND, SCK (39), WS (40), SD (41) and the solder joints.");
  result(loud > 0.5f, "mic gives sound on the left channel");
  result(loud > quiet * 3 && loud > 0.5f, "talking is clearly louder than silence");
}

void playTone(float hz, int ms, float volume) {   // the same sound on the left and right channel
  static int32_t buf[512];                          // left, right, left, right, ...
  int total = SAMPLE_RATE * ms / 1000;
  float phase = 0, step = 2 * PI * hz / SAMPLE_RATE;
  for (int done = 0; done < total; done += 256) {
    int n = min(256, total - done);
    for (int i = 0; i < n; i++) {
      int32_t s = (int32_t)(sinf(phase) * volume * 2147483647.0f);
      buf[2 * i] = s; buf[2 * i + 1] = s;
      phase += step;
      if (phase > 2 * PI) phase -= 2 * PI;
    }
    i2s.write((uint8_t *)buf, n * 8);
  }
}

void testSpeaker() {
  Serial.println("\n== 8. Speaker ==");
  if (!soundBegin(true)) return;                    // stereo: works whichever channel the amp plays
  Serial.println("  a beep (440 Hz, 1 second), then three rising notes");
  playTone(440, 1000, 0.3f);
  delay(200);
  playTone(523, 200, 0.3f); playTone(659, 200, 0.3f); playTone(784, 400, 0.3f);
  playTone(0, 100, 0);
  Serial.println("  Did you hear it? Silent: check DIN, BCLK, LRC, VIN to 5V, GND, speaker wires.");
}

// --------------------------------------------------------------- 9 battery
void testBattery() {
  Serial.println("\n== 9. Battery voltage ==");
  analogSetPinAttenuation(PIN_BATTERY, ADC_11db);
  uint32_t mv = 0;
  for (int i = 0; i < 16; i++) mv += analogReadMilliVolts(PIN_BATTERY);
  float pinV = mv / 16 / 1000.0f;
  float batV = pinV * BATTERY_DIVIDER;
  int pct = constrain((int)((batV - 6.4f) / (8.4f - 6.4f) * 100), 0, 100);
  Serial.printf("  pin %.2f V  ->  battery %.2f V  (about %d %%)\n", pinV, batV, pct);
  Serial.println("  Check with the multimeter on the battery: the two should be within 0.2 V.");
  result(batV > 6.0f && batV < 8.6f, "battery voltage in the normal range (6.4-8.4 V)");
}

// --------------------------------------------------------------- servos (PCA9685, raw I2C)
bool pcaReady = false;

void pcaWrite(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(PCA9685_ADDR);
  Wire.write(reg);
  Wire.write(value);
  Wire.endTransmission();
}

bool pcaBegin() {
  if (pcaReady) return true;
  Wire.beginTransmission(PCA9685_ADDR);
  if (Wire.endTransmission() != 0) { result(false, "PCA9685 not answering. Run test 2 first"); return false; }
  pcaWrite(0x00, 0x10);                             // sleep, so the clock can be set
  pcaWrite(0xFE, 121);                              // 25 MHz / (4096 * 122) = 50 Hz
  pcaWrite(0x00, 0x20);                             // wake, auto-increment
  delay(2);
  pcaWrite(0x00, 0xA0);                             // restart
  pcaReady = true;
  return true;
}

void servoPulse(int ch, int us) {                   // us = 0 turns the channel off
  uint16_t off = us ? (uint16_t)((uint32_t)us * 4096 / 20000) : 0;
  Wire.beginTransmission(PCA9685_ADDR);
  Wire.write(0x06 + 4 * ch);
  Wire.write(0); Wire.write(0);                     // on at 0
  Wire.write(off & 0xFF);
  Wire.write(us ? (off >> 8) : 0x10);               // 0x10 = full off
  Wire.endTransmission();
}

static int servoTrim[SERVO_COUNT] = SERVO_TRIM;
static const int servoDir[SERVO_COUNT] = SERVO_DIR;
static const int servoChannel[SERVO_COUNT] = SERVO_CHANNELS;

void servoAngle(int ch, int deg) {
  deg = constrain(90 + servoDir[ch] * (deg - 90) + servoTrim[ch], 0, 180);
  servoPulse(servoChannel[ch], SERVO_MIN_US + (SERVO_MAX_US - SERVO_MIN_US) * deg / 180);   // servo -> its board channel
}

void servosCentre() {
  Serial.println("\n== c. All servos to 90 degrees (do this before fitting any horn) ==");
  if (!pcaBegin()) return;
  for (int ch = 0; ch < SERVO_COUNT; ch++) {
    servoAngle(ch, 90);
    Serial.printf("  %d %s -> 90\n", ch, servoNames[ch]);
    delay(300);                                     // one at a time: smaller current spike
  }
  Serial.println("  Done. Servos hold 90 until you press o (off).");
}

void servosOff() {
  if (!pcaBegin()) return;
  for (int ch = 0; ch < 16; ch++) servoPulse(ch, 0);
  Serial.println("\n== o. All servos off (they go limp) ==");
}

void testServo() {
  Serial.println("\n== s. One servo ==");
  for (int ch = 0; ch < SERVO_COUNT; ch++) Serial.printf("  %d = %s\n", ch, servoNames[ch]);
  Serial.print("  Which channel (0-5)? ");
  char k = readKey();
  int ch = k - '0';
  if (ch < 0 || ch >= SERVO_COUNT) { Serial.println("\n  not a servo number"); return; }
  Serial.printf("%d\n", ch);
  if (!pcaBegin()) return;
  Serial.printf("  %s: 90 -> %d -> %d -> 90, three times. Any key stops it.\n", servoNames[ch],
                90 - SERVO_TEST_SWING, 90 + SERVO_TEST_SWING);
  for (int r = 0; r < 3 && !keyPressed(); r++) {
    for (int a = 90; a >= 90 - SERVO_TEST_SWING; a -= 2) { servoAngle(ch, a); delay(20); }
    for (int a = 90 - SERVO_TEST_SWING; a <= 90 + SERVO_TEST_SWING; a += 2) { servoAngle(ch, a); delay(20); }
    for (int a = 90 + SERVO_TEST_SWING; a >= 90; a -= 2) { servoAngle(ch, a); delay(20); }
  }
  servoAngle(ch, 90);
  Serial.println("  Smooth and quiet = good. Shaking or the ESP32 restarting = servo power problem:");
  Serial.println("  servos must run from the servo 5 V converter with the 1000 uF capacitor, GND shared.");
}

// p, channel, then + or - to nudge that servo 2 degrees at a time (trim finder).
// Any other key ends and prints the trim to put in SERVO_TRIM in config.h.
void trimServo() {
  Serial.println("\n== p. Trim one servo ==");
  Serial.print("  Which channel (0-5)? ");
  int ch = readKey() - '0';
  if (ch < 0 || ch >= SERVO_COUNT) { Serial.println("\n  not a servo number"); return; }
  Serial.printf("%d %s\n", ch, servoNames[ch]);
  if (!pcaBegin()) return;
  Serial.println("  + / - moves it 2 degrees. Any other key ends.");
  servoAngle(ch, 90);
  while (true) {
    char k = readKey();
    if (k == '+') servoTrim[ch] += 2;
    else if (k == '-') servoTrim[ch] -= 2;
    else break;
    servoTrim[ch] = constrain(servoTrim[ch], -40, 40);
    servoAngle(ch, 90);
    Serial.printf("  trim %d\n", servoTrim[ch]);
  }
  Serial.printf("  %s trim = %d (kept until the board restarts)\n", servoNames[ch], servoTrim[ch]);
}

// --------------------------------------------------------------- k walk
// Moves the hips and ankles as sine waves for some cycles, easing in and out.
// Returns false if a key stopped it.
bool oscillate(int hipAmp, int ankleAmp, int cycles, int lead = 1) {
  const float T = WALK_PERIOD_MS, total = T * cycles;
  uint32_t t0 = millis();
  while (millis() - t0 < total) {
    if (keyPressed()) return false;
    float t = millis() - t0;
    float ease = min(1.0f, min(t / T, (total - t) / T));   // grow over the first cycle, shrink over the last
    float ph = 2 * PI * t / T;
    int hip = lroundf(ease * hipAmp * sinf(ph));
    int ankle = lroundf(ease * ankleAmp * sinf(ph + lead * PI / 2));   // ankles lead (1) or follow (-1) the hips by 90
    servoAngle(0, 90 + hip);   servoAngle(1, 90 + hip);
    servoAngle(2, 90 + ankle); servoAngle(3, 90 + ankle);
    delay(20);
  }
  return true;
}

void walkTest() {
  Serial.println("\n== k. Walk test (hips + ankles) ==");
  if (!pcaBegin()) return;
  Serial.println("  EMO on the floor, a hand ready to catch it. Any key stops.");
  for (int ch = 0; ch < 4; ch++) { servoAngle(ch, 90); delay(200); }
  delay(1500);
  Serial.println("  1/3 rock side to side (ankles only), 2 times");
  bool ok = oscillate(0, WALK_ANKLE_AMP, 2);
  if (ok) { delay(2000); Serial.println("  2/3 walk A (ankles lead the hips), 6 steps"); ok = oscillate(WALK_HIP_AMP, WALK_ANKLE_AMP, 6, 1); }
  if (ok) { delay(3000); Serial.println("  3/3 walk B (ankles follow the hips), 6 steps"); ok = oscillate(WALK_HIP_AMP, WALK_ANKLE_AMP, 6, -1); }
  for (int ch = 0; ch < 4; ch++) servoAngle(ch, 90);
  Serial.println(ok ? "  Done, standing at 90." : "  Stopped, standing at 90.");
}

// --------------------------------------------------------------- w Wi-Fi
void testWifi() {
  Serial.println("\n== w. Wi-Fi scan ==");
  WiFi.mode(WIFI_STA);
  int n = WiFi.scanNetworks();
  for (int i = 0; i < n && i < 8; i++)
    Serial.printf("  %-28s %4d dBm\n", WiFi.SSID(i).c_str(), WiFi.RSSI(i));
  result(n > 0, "Wi-Fi radio works (networks found)");
  WiFi.scanDelete();
}

// --------------------------------------------------------------- menu
void menu() {
  Serial.println();
  Serial.println("================ EMO parts test ================");
  Serial.println(" 1 board        2 I2C scan     3 screen");
  Serial.println(" 4 camera       5 touch        6 tilt sensor");
  Serial.println(" 7 microphone   8 speaker      9 battery");
  Serial.println(" w Wi-Fi        s one servo    c servos to 90");
  Serial.println(" o servos off   p trim a servo  k walk test");
  Serial.println(" a run 1,2,4,9,w");
  Serial.println("================================================");
  Serial.print("Type a key: ");
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  menu();
}

void loop() {
  char k = readKey();
  Serial.println(k);
  switch (k) {
    case '1': testBoard(); break;
    case '2': testI2C(); break;
    case '3': testScreen(); break;
    case '4': testCamera(); break;
    case '5': testTouch(); break;
    case '6': testTilt(); break;
    case '7': testMic(); break;
    case '8': testSpeaker(); break;
    case '9': testBattery(); break;
    case 'w': case 'W': testWifi(); break;
    case 's': case 'S': testServo(); break;
    case 'c': case 'C': servosCentre(); break;
    case 'o': case 'O': servosOff(); break;
    case 'p': case 'P': trimServo(); break;
    case 'k': case 'K': walkTest(); break;
    case 'a': case 'A': testBoard(); testI2C(); testCamera(); testBattery(); testWifi(); break;
    default: break;
  }
  menu();
}
