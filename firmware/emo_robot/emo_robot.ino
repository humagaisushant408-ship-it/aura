// EMO robot program for the ESP32-S3 (the body).
//
// The ESP32 is the body's controller: it reads the senses, draws the eyes and
// handles quick reflexes. The thinking happens on the laptop (robot/robot_agent.py),
// which finds the robot on the Wi-Fi and connects to it.
//
//   robot -> laptop : camera pictures, touch, tilt, Wi-Fi strength
//   laptop -> robot : which face to show, camera speed, movements
//   voice (a second connection, AUDIO_PORT): the laptop sends speech for the
//   speaker and gets the microphone back, both 16 kHz mono 8-bit mu-law
//
// Eye colour shows the connection:
//   red     no wifi_secrets.h yet (copy wifi_secrets.example.h, fill it in, upload again)
//   orange  looking for Wi-Fi
//   blue    on Wi-Fi, waiting for the laptop
//   cyan    connected to the laptop
//
// Needs only the ESP32 board package for Arduino (3.x or newer): no extra libraries.
// Pins are in config.h, Wi-Fi names in wifi_secrets.h.

#include <Arduino.h>
#include <ESP_I2S.h>
#include <ESPmDNS.h>
#include <SPI.h>
#include <WiFi.h>
#include <WiFiUdp.h>
#include <Wire.h>
#include "esp_camera.h"
#include "config.h"

#if __has_include("wifi_secrets.h")
#include "wifi_secrets.h"
#define HAVE_SECRETS 1
#else
#include "wifi_secrets.example.h"
#define HAVE_SECRETS 0
#endif

#define FW_VERSION "emo_robot 1.1"
#define DISCOVERY_PORT 47777    // the laptop asks "EMO?" here; the robot answers
#define LINK_PORT 47778         // the laptop connects here
#define AUDIO_PORT 47779        // the laptop's voice connection (speaker in, microphone out)
#define TILT_LIMIT 45.0f        // degrees: past this the robot counts as tipped over

// The six faces (declared up here so Arduino can use them everywhere).
enum Face { NEUTRAL, HAPPY, CURIOUS, SURPRISED, SLEEPY, PROCESSING, FACE_COUNT };

// ============================================================== screen
SPIClass lcdSpi(FSPI);
const uint16_t BLACK = 0x0000, CYAN = 0x07FF, BLUE = 0x041F, ORANGE = 0xFD20, RED = 0xF800;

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
  pinMode(PIN_LCD_BL, OUTPUT);
  gpio_set_drive_capability((gpio_num_t)PIN_LCD_BL, GPIO_DRIVE_CAP_3);
  digitalWrite(PIN_LCD_BL, HIGH);
  pinMode(PIN_LCD_CS, OUTPUT);
  pinMode(PIN_LCD_DC, OUTPUT);
  digitalWrite(PIN_LCD_CS, HIGH);
  lcdSpi.begin(PIN_LCD_SCK, -1, PIN_LCD_MOSI, PIN_LCD_CS);
  lcdCmd(0x01); delay(150);
  lcdCmd(0x11); delay(120);
  const uint8_t colmod = 0x55; lcdCmd(0x3A, &colmod, 1);
  const uint8_t madctl = LCD_MADCTL; lcdCmd(0x36, &madctl, 1);
  lcdCmd(0x21);
  lcdCmd(0x13);
  lcdCmd(0x29); delay(20);
}

void lcdFill(int x, int y, int w, int h, uint16_t colour) {
  if (x < 0) { w += x; x = 0; }
  if (y < 0) { h += y; y = 0; }
  if (x + w > LCD_W) w = LCD_W - x;
  if (y + h > LCD_H) h = LCD_H - y;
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
  lcdSpi.transfer(0x2C);
  digitalWrite(PIN_LCD_DC, HIGH);
  for (int r = 0; r < h; r++) lcdSpi.writeBytes(line, 2 * w);
  digitalWrite(PIN_LCD_CS, HIGH);
  lcdSpi.endTransaction();
}

// The faces are drawn for a 240 x 320 screen; FACE_DX/DY centre them on whatever size it is.
#define FACE_DX ((LCD_W - 240) / 2)
#define FACE_DY ((LCD_H - 320) / 2)

void lcdCircle(int cx, int cy, int r, uint16_t colour) {
  cx += FACE_DX; cy += FACE_DY;
  for (int dy = -r; dy <= r; dy++) {
    int dx = (int)sqrtf(float(r * r - dy * dy));
    lcdFill(cx - dx, cy + dy, 2 * dx + 1, 1, colour);
  }
}

void lcdEye(int cx, int cy, int w, int h, uint16_t colour) {   // rounded block
  cx += FACE_DX; cy += FACE_DY;
  int r = min(w, h) / 4;
  lcdFill(cx - w / 2, cy - h / 2 + r, w, h - 2 * r, colour);
  for (int i = 0; i < r; i++) {
    int inset = r - (int)sqrtf(float(r * r - (r - i) * (r - i)));
    lcdFill(cx - w / 2 + inset, cy - h / 2 + i, w - 2 * inset, 1, colour);
    lcdFill(cx - w / 2 + inset, cy + h / 2 - 1 - i, w - 2 * inset, 1, colour);
  }
}

// ============================================================== faces
const char *FACE_NAMES[FACE_COUNT] = {"neutral", "happy", "curious", "surprised", "sleepy", "processing"};

Face face = NEUTRAL;          // the face the laptop asked for
uint16_t eyeColour = ORANGE;
uint32_t reflexUntil = 0;     // a touch reflex shows HAPPY until this time
uint32_t nextBlink = 0;
uint8_t dotStep = 0;
uint32_t nextDot = 0;

Face faceFromName(const char *name) {
  for (int i = 0; i < FACE_COUNT; i++)
    if (strcmp(name, FACE_NAMES[i]) == 0) return (Face)i;
  return NEUTRAL;
}

Face shownFace() { return millis() < reflexUntil ? HAPPY : face; }

void drawFace(Face f, bool blink = false) {
  const uint16_t c = eyeColour;
  lcdFill(0, 60 + FACE_DY, LCD_W, 220, BLACK);
  if (blink && f != SLEEPY) {
    lcdEye(70, 165, 60, 10, c);
    lcdEye(170, 165, 60, 10, c);
    return;
  }
  switch (f) {
    case NEUTRAL:
      lcdEye(70, 160, 60, 90, c); lcdEye(170, 160, 60, 90, c);
      break;
    case HAPPY:                                       // smiling eyes: arches
      lcdEye(70, 150, 64, 70, c); lcdEye(170, 150, 64, 70, c);
      lcdCircle(70, 200, 46, BLACK); lcdCircle(170, 200, 46, BLACK);
      break;
    case CURIOUS:                                     // one big eye, one small
      lcdEye(70, 160, 64, 100, c); lcdEye(170, 170, 56, 56, c);
      break;
    case SURPRISED:
      lcdCircle(70, 160, 40, c); lcdCircle(170, 160, 40, c);
      break;
    case SLEEPY:
      lcdEye(70, 180, 64, 14, c); lcdEye(170, 180, 64, 14, c);
      break;
    case PROCESSING:                                  // eyes up, dots below (animated in loop)
      lcdEye(80, 140, 52, 52, c); lcdEye(160, 140, 52, 52, c);
      break;
    default: break;
  }
}

void scheduleBlink() { nextBlink = millis() + 2500 + esp_random() % 3500; }

void faceTask() {
  Face f = shownFace();
  static Face lastShown = NEUTRAL;
  if (f != lastShown) { drawFace(f); lastShown = f; scheduleBlink(); }
  if (f == PROCESSING && millis() > nextDot) {        // three dots, one lit at a time
    nextDot = millis() + 300;
    dotStep = (dotStep + 1) % 3;
    for (int i = 0; i < 3; i++) lcdCircle(90 + 30 * i, 230, 7, i == dotStep ? eyeColour : 0x2104);
  }
  if (f != SLEEPY && f != PROCESSING && millis() > nextBlink) {
    drawFace(f, true);
    delay(110);
    drawFace(f);
    scheduleBlink();
  }
}

void setEyeColour(uint16_t c) {
  if (c == eyeColour) return;
  eyeColour = c;
  drawFace(shownFace());
}

// ============================================================== senses
bool cameraOk = false, mpuOk = false, soundOk = false;
float tilt = 0;
bool tipped = false;
uint32_t tippedSince = 0;                             // when it tipped (walking ignores short wobbles)
int touchNow = 0;
uint32_t touches = 0;

bool cameraBegin() {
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
  c.jpeg_quality = 14;
  c.fb_count = 2;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;
  return esp_camera_init(&c) == ESP_OK;
}

bool mpuBegin() {
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x6B); Wire.write(0x00);                 // wake up
  if (Wire.endTransmission() != 0) return false;
  delay(100);
  return true;
}

void readTilt() {
  Wire.beginTransmission(MPU6050_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(MPU6050_ADDR, 6) != 6) return;
  int16_t v[3];
  for (int i = 0; i < 3; i++) v[i] = (Wire.read() << 8) | Wire.read();
  float ax = v[0] / 16384.0f, ay = v[1] / 16384.0f, az = v[2] / 16384.0f;
  float g = sqrtf(ax * ax + ay * ay + az * az);
  if (g < 0.3f) return;
  // Tilt is measured from how the sensor sat when EMO started up (standing), so a
  // sensor glued at an angle still reads about 0 when EMO stands straight.
  static float rx = 0, ry = 0, rz = 0;
  if (rx == 0 && ry == 0 && rz == 0) { rx = ax / g; ry = ay / g; rz = az / g; }
  float dot = (ax * rx + ay * ry + az * rz) / g;
  tilt = acosf(fmaxf(-1.0f, fminf(1.0f, dot))) * 57.3f;
}

// ============================================================== legs: walking
// Six servos on the PCA9685 (channels in config.h). Walking runs a little at a time
// from loop(), so the face, camera and voice keep working while EMO walks.
static const int servoTrim[SERVO_COUNT] = SERVO_TRIM;
static const int servoChannel[SERVO_COUNT] = SERVO_CHANNELS;
bool pcaOk = false;
int walkDir = 0;                                      // +1 forward, -1 backward, 0 standing
uint32_t walkStart = 0, walkTotalMs = 0;

void pcaWrite(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(PCA9685_ADDR);
  Wire.write(reg);
  Wire.write(value);
  Wire.endTransmission();
}

bool pcaBegin() {
  Wire.beginTransmission(PCA9685_ADDR);
  if (Wire.endTransmission() != 0) return false;
  pcaWrite(0x00, 0x10);                               // sleep, so the clock can be set
  pcaWrite(0xFE, 121);                                // 25 MHz / (4096 * 122) = 50 Hz
  pcaWrite(0x00, 0x20);                               // wake, auto-increment
  delay(2);
  pcaWrite(0x00, 0xA0);                               // restart
  return true;
}

void servoAngle(int ch, float deg) {
  int d = constrain((int)lroundf(deg) + servoTrim[ch], 0, 180);
  uint16_t off = (uint32_t)(SERVO_MIN_US + (SERVO_MAX_US - SERVO_MIN_US) * d / 180) * 4096 / 20000;
  Wire.beginTransmission(PCA9685_ADDR);
  Wire.write(0x06 + 4 * servoChannel[ch]);            // ch = servo number; its board channel from config.h
  Wire.write(0); Wire.write(0);                       // on at 0
  Wire.write(off & 0xFF); Wire.write(off >> 8);
  Wire.endTransmission();
}

void standStraight() {
  for (int ch = 0; ch < SERVO_COUNT; ch++) { servoAngle(ch, 90); delay(60); }   // one at a time: smaller current spike
}

void startWalk(int dir, int steps) {
  if (!pcaOk) { sendEvent("move_ignored_no_servos"); return; }
  walkDir = dir;
  walkStart = millis();
  walkTotalMs = (uint32_t)(steps + 1) * WALK_PERIOD_MS;   // + half a cycle to lean in, half to settle
  Serial.printf("[legs] walking %s, %d steps\n", dir > 0 ? "forward" : "backward", steps);
  sendEvent(dir > 0 ? "walk_forward" : "walk_backward");
}

void stopWalk() {                                     // finish smoothly within one step
  uint32_t t = millis() - walkStart;
  if (walkDir && walkTotalMs > t + WALK_PERIOD_MS) walkTotalMs = t + WALK_PERIOD_MS;
}

void walkTask() {
  static uint32_t next = 0;
  if (!walkDir || millis() < next) return;
  next = millis() + 20;
  float t = millis() - walkStart, T = WALK_PERIOD_MS;
  bool fell = tipped && millis() - tippedSince > 700;  // a real fall, not a wobble from stepping
  if (t >= walkTotalMs || fell) {                     // done, or fell over: stand still
    walkDir = 0;
    standStraight();
    Serial.println(fell ? "[legs] stopped: tipped over" : "[legs] done");
    sendEvent(fell ? "walk_stopped_tipped" : "walk_done");
    return;
  }
  float ease = fminf(1.0f, fminf(t / T, (walkTotalMs - t) / T));   // 0 -> 1 -> 0
  float lean = ease;                                  // the sideways lean starts first...
  float swing = ease * ease;                          // ...the legs swing only once weight is shifted
  float ph = 2 * PI * t / T;
  float hip = swing * WALK_HIP_AMP * sinf(ph);
  // Ankles lead the hips (forward). Like a person, EMO rests on each foot a moment longer
  // (WALK_LEAN_HOLD < 1 flattens the top of the lean), so the free foot swings clear of the floor.
  float s = sinf(ph + walkDir * PI / 2);
  float ankle = lean * WALK_ANKLE_AMP * copysignf(powf(fabsf(s), WALK_LEAN_HOLD), s);
  servoAngle(0, 90 + hip);
  servoAngle(1, 90 + hip);
  servoAngle(2, 90 + ankle);
  servoAngle(3, 90 + ankle);
  servoAngle(4, 90 - swing * WALK_HEAD_TURN * sinf(ph));          // head turns against the hips
  servoAngle(5, 90 + lean * WALK_HEAD_NOD * sinf(2 * ph));        // and bobs with each step
}

// ============================================================== link to the laptop
WiFiUDP udp;
WiFiServer server(LINK_PORT);
WiFiServer audioServer(AUDIO_PORT);                   // the voice connection (see "voice" below)
WiFiClient laptop;
bool wifiUp = false, laptopUp = false;
int camFps = 0;                                       // the laptop sets this; 0 = no pictures

bool sendFrame(char type, const uint8_t *data, size_t len) {
  if (!laptopUp) return false;
  uint8_t hdr[5] = {(uint8_t)type, uint8_t(len), uint8_t(len >> 8), uint8_t(len >> 16), uint8_t(len >> 24)};
  bool ok = laptop.write(hdr, 5) == 5;
  size_t sent = 0;
  uint32_t stallStart = millis();
  while (ok && sent < len) {
    size_t n = laptop.write(data + sent, min(len - sent, (size_t)4096));
    if (n) { sent += n; stallStart = millis(); }
    else if (!laptop.connected() || millis() - stallStart > 2000) ok = false;
    else delay(1);
  }
  if (!ok) { laptop.stop(); }                         // half a message would confuse the laptop
  return ok;
}

bool sendJson(const char *json) { return sendFrame('J', (const uint8_t *)json, strlen(json)); }

void sendEvent(const char *event) {
  char buf[96];
  snprintf(buf, sizeof(buf), "{\"type\":\"event\",\"event\":\"%s\"}", event);
  sendJson(buf);
}

// Small JSON readers: the laptop only sends short, flat messages.
bool jsonStr(const char *json, const char *key, char *out, size_t outLen) {
  char pattern[32];
  snprintf(pattern, sizeof(pattern), "\"%s\"", key);
  const char *p = strstr(json, pattern);
  if (!p) return false;
  p = strchr(p + strlen(pattern), ':');
  if (!p) return false;
  while (*++p == ' ') {}
  if (*p != '"') return false;
  size_t i = 0;
  for (p++; *p && *p != '"' && i + 1 < outLen; p++) out[i++] = *p;
  out[i] = 0;
  return true;
}

float jsonNum(const char *json, const char *key, float fallback) {
  char pattern[32];
  snprintf(pattern, sizeof(pattern), "\"%s\"", key);
  const char *p = strstr(json, pattern);
  if (!p || !(p = strchr(p + strlen(pattern), ':'))) return fallback;
  return atof(p + 1);
}

void safeText(char *s) {                              // keep a Wi-Fi name safe inside JSON
  for (; *s; s++) if (*s == '"' || *s == '\\' || *s < 32) *s = '_';
}

void sendHello() {
  char ssid[40], buf[256];
  strlcpy(ssid, WiFi.SSID().c_str(), sizeof(ssid));
  safeText(ssid);
  snprintf(buf, sizeof(buf),
           "{\"type\":\"hello\",\"name\":\"%s\",\"fw\":\"%s\",\"ip\":\"%s\",\"ssid\":\"%s\","
           "\"camera\":%s,\"tilt_sensor\":%s,\"sound\":%s,\"audio_port\":%d}",
           ROBOT_NAME, FW_VERSION, WiFi.localIP().toString().c_str(), ssid,
           cameraOk ? "true" : "false", mpuOk ? "true" : "false", soundOk ? "true" : "false", AUDIO_PORT);
  sendJson(buf);
}

// Battery: GPIO 1 reads the middle of the 20k/10k divider, a third of the battery voltage.
// The divider sits after the robot switch, so with the switch OFF it reads 0 (no battery).
float batteryVolts() {
  uint32_t mv = 0;
  for (int i = 0; i < 16; i++) mv += analogReadMilliVolts(PIN_BATTERY);
  return mv / 16 / 1000.0f * BATTERY_DIVIDER;
}

void sendTelemetry() {
  char ssid[40], tiltText[16], batText[48], buf[448];
  strlcpy(ssid, WiFi.SSID().c_str(), sizeof(ssid));
  safeText(ssid);
  if (mpuOk) snprintf(tiltText, sizeof(tiltText), "%.1f", tilt); else strcpy(tiltText, "null");
  float v = batteryVolts();
  if (v > 3.0f) snprintf(batText, sizeof(batText), "\"battery_v\":%.2f,\"battery\":%d,", v,
                         constrain((int)((v - 6.4f) / (8.4f - 6.4f) * 100), 0, 100));
  else strcpy(batText, "\"battery_v\":null,");
  snprintf(buf, sizeof(buf),
           "{\"type\":\"telemetry\",\"rssi\":%d,\"ssid\":\"%s\",\"ip\":\"%s\",\"uptime_s\":%lu,%s"
           "\"free_kb\":%u,\"camera\":%s,\"cam_fps\":%d,\"tilt\":%s,\"tipped\":%s,\"touch\":%d,"
           "\"touches\":%lu,\"face\":\"%s\"}",
           (int)WiFi.RSSI(), ssid, WiFi.localIP().toString().c_str(), (unsigned long)(millis() / 1000), batText,
           (unsigned)(ESP.getFreeHeap() / 1024), cameraOk ? "true" : "false", camFps, tiltText,
           tipped ? "true" : "false", touchNow, (unsigned long)touches, FACE_NAMES[shownFace()]);
  sendJson(buf);
}

void handleMessage(char type, const char *msg) {
  if (type != 'J') return;
  char cmd[24] = "", text[24] = "";
  jsonStr(msg, "cmd", cmd, sizeof(cmd));
  if (strcmp(cmd, "face") == 0 && jsonStr(msg, "expression", text, sizeof(text))) {
    face = faceFromName(text);
    reflexUntil = 0;
    Serial.printf("[link] face -> %s\n", FACE_NAMES[face]);
    char buf[80];
    snprintf(buf, sizeof(buf), "{\"type\":\"face\",\"expression\":\"%s\"}", FACE_NAMES[face]);
    sendJson(buf);
  } else if (strcmp(cmd, "camera") == 0) {
    camFps = constrain((int)jsonNum(msg, "fps", 0), 0, 15);
    Serial.printf("[link] camera -> %d pictures a second\n", camFps);
  } else if (strcmp(cmd, "move") == 0) {
    jsonStr(msg, "direction", text, sizeof(text));
    Serial.printf("[link] move %s\n", text);
    if (strcmp(text, "forward") == 0) startWalk(1, WALK_STEPS);
    else if (strcmp(text, "backward") == 0) startWalk(-1, WALK_STEPS);
    else if (strcmp(text, "stop") == 0) stopWalk();
    else sendEvent("move_not_supported");
  } else if (strcmp(cmd, "ping") == 0) {
    sendJson("{\"type\":\"pong\"}");
  }
}

// Incoming messages: 1 byte type + 4 byte length (little-endian) + the message.
uint8_t rxHdr[5];
int rxHdrLen = 0;
uint32_t rxNeed = 0, rxLen = 0;
char rxBuf[1024];

void resetReader() { rxHdrLen = 0; rxNeed = rxLen = 0; }

void readLaptop() {
  while (laptopUp && laptop.available()) {
    if (rxHdrLen < 5) {
      rxHdr[rxHdrLen++] = laptop.read();
      if (rxHdrLen == 5) {
        rxNeed = rxHdr[1] | (rxHdr[2] << 8) | (rxHdr[3] << 16) | ((uint32_t)rxHdr[4] << 24);
        rxLen = 0;
        if (rxNeed >= sizeof(rxBuf)) { Serial.println("[link] message too big, reconnecting"); laptop.stop(); return; }
        if (rxNeed == 0) { rxBuf[0] = 0; handleMessage(rxHdr[0], rxBuf); resetReader(); }
      }
      continue;
    }
    int n = laptop.read((uint8_t *)rxBuf + rxLen, rxNeed - rxLen);
    if (n > 0) rxLen += n;
    if (rxLen == rxNeed) {
      rxBuf[rxLen] = 0;
      handleMessage(rxHdr[0], rxBuf);
      resetReader();
    }
  }
}

void onWifiUp() {
  wifiUp = true;
  Serial.printf("[wifi] connected to %s, address %s, signal %d dBm\n", WiFi.SSID().c_str(),
                WiFi.localIP().toString().c_str(), (int)WiFi.RSSI());
  MDNS.begin("emo");                                  // the robot is also reachable as emo.local
  MDNS.addService("emo", "tcp", LINK_PORT);
  udp.begin(DISCOVERY_PORT);
  server.begin();
  audioServer.begin();
  setEyeColour(BLUE);
}

void onWifiDown() {
  wifiUp = false;
  if (laptopUp) { laptop.stop(); laptopUp = false; }
  udp.stop();
  MDNS.end();
  Serial.println("[wifi] lost, looking again");
  setEyeColour(ORANGE);
}

void wifiTask() {
  static uint32_t lastTry = 0;
  bool connected = WiFi.status() == WL_CONNECTED;
  if (wifiUp && !connected) onWifiDown();
  if (wifiUp || millis() - lastTry < 4000) return;

  // Look around. Network 1 (home) wins whenever it is here; network 2 (phone hotspot) otherwise.
  const char *names[2] = {WIFI_1_NAME, WIFI_2_NAME};
  const char *passwords[2] = {WIFI_1_PASSWORD, WIFI_2_PASSWORD};
  int n = WiFi.scanNetworks();
  int best = -1, bestRssi = -1000;
  bool seen[2] = {false, false};
  for (int j = 0; j < n; j++)
    for (int i = 0; i < 2; i++)
      if (WiFi.SSID(j) == names[i]) {
        seen[i] = true;
        if (best < 0 || i < best || (i == best && WiFi.RSSI(j) > bestRssi)) { best = i; bestRssi = WiFi.RSSI(j); }
      }
  WiFi.scanDelete();
  Serial.printf("[wifi] %d networks around; network 1 %s, network 2 %s\n", n,
                seen[0] ? "seen" : "NOT seen", seen[1] ? "seen" : "NOT seen");
  if (best < 0) {
    Serial.println("[wifi] neither network is here: check the names in wifi_secrets.h (exact spelling)"
                   " and that the hotspot is on and set to 2.4 GHz");
    lastTry = millis();
    return;
  }
  Serial.printf("[wifi] joining network %d (signal %d dBm)...\n", best + 1, bestRssi);
  WiFi.begin(names[best], passwords[best]);
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 12000) { faceTask(); delay(50); }
  if (WiFi.status() == WL_CONNECTED) {
    onWifiUp();
  } else {
    Serial.printf("[wifi] could not join network %d (status %d): the password is probably wrong\n",
                  best + 1, (int)WiFi.status());
    WiFi.disconnect();
  }
  lastTry = millis();
}

void linkTask() {
  if (!wifiUp) return;
  if (udp.parsePacket()) {                            // "EMO?" from the laptop: say where we are
    char q[8] = {0};
    udp.read(q, sizeof(q) - 1);
    if (strncmp(q, "EMO?", 4) == 0) {
      char reply[80];
      snprintf(reply, sizeof(reply), "EMO %s %d %s", ROBOT_NAME, LINK_PORT, FW_VERSION);
      udp.beginPacket(udp.remoteIP(), udp.remotePort());
      udp.write((const uint8_t *)reply, strlen(reply));
      udp.endPacket();
    }
  }
  if (server.hasClient()) {
    WiFiClient c = server.accept();
    if (laptopUp) laptop.stop();                      // a new laptop connection replaces the old one
    laptop = c;
    laptop.setNoDelay(true);
    laptopUp = true;
    camFps = 0;
    resetReader();
    Serial.printf("[link] laptop connected from %s\n", laptop.remoteIP().toString().c_str());
    setEyeColour(CYAN);
    sendHello();
  }
  if (laptopUp && !laptop.connected()) {
    laptop.stop();
    laptopUp = false;
    camFps = 0;
    Serial.println("[link] laptop disconnected");
    setEyeColour(BLUE);
  }
  if (laptopUp) readLaptop();
}

// ============================================================== voice: microphone + speaker
// One I2S bus runs both: BCLK/WS are shared, DIN is the mic, DOUT the amplifier.
// While the laptop is connected to AUDIO_PORT:
//   mic     -> laptop : 16 kHz mono, 8-bit mu-law (the mic's left channel)
//   laptop  -> speaker: 16 kHz mono, 8-bit mu-law, played on both channels
// Mu-law (the telephone format) is half the size of 16-bit sound but still clear for
// speech, so it fits through the weaker Wi-Fi inside the head (16 KB/s each way).
// Two tasks, so the speaker never waits for the Wi-Fi (a speaker that runs dry clicks):
//   soundTask: every 16 ms one mic block in, one speaker block out, nothing else
//   netTask  : moves bytes between the Wi-Fi and two ring buffers
// Speech starts playing once 0.5 s of it has arrived (or the sentence has ended);
// if the buffer ever runs dry it waits for 0.5 s more instead of stuttering.
#define AUDIO_FRAMES 256
#define SPK_RING 65536                                // bytes = samples: 4 seconds of speech
#define MIC_RING 8192                                 // half a second of microphone
#define PREBUFFER 8000                                // 0.5 s
I2SClass i2s;
static uint8_t spkRing[SPK_RING], micRing[MIC_RING];
static volatile uint32_t spkHead = 0, spkTail = 0;    // netTask writes head, soundTask moves tail
static volatile uint32_t micHead = 0, micTail = 0;    // soundTask writes head, netTask moves tail
static volatile uint32_t lastSpeechMs = 0;            // when speech bytes last arrived
static volatile bool voiceUp = false, flushSpeaker = false;
static volatile uint32_t statDry = 0, statLate = 0, statMaxUs = 0, statRx = 0, statTx = 0;   // reported every 2 s
static int16_t ulawTable[256];

uint8_t linToUlaw(int32_t pcm) {
  const int32_t BIAS = 0x84, CLIP = 32635;
  uint8_t sign = 0;
  if (pcm < 0) { sign = 0x80; pcm = -pcm; }
  if (pcm > CLIP) pcm = CLIP;
  pcm += BIAS;
  int exponent = 7;
  for (int32_t mask = 0x4000; (pcm & mask) == 0 && exponent > 0; exponent--, mask >>= 1) {}
  int mantissa = (pcm >> (exponent + 3)) & 0x0F;
  return ~(sign | (exponent << 4) | mantissa);
}

int16_t ulawToLin(uint8_t u) {
  u = ~u;
  int32_t s = (((u & 0x0F) << 3) + 0x84) << ((u >> 4) & 7);
  s -= 0x84;
  return (u & 0x80) ? -s : s;
}

// Whole blocks only: a half-written block would shift every later sample by a few
// bytes, and the amplifier would play noise and beeps instead of words.
void readAll(uint8_t *p, size_t len) {
  for (size_t done = 0; done < len;) {
    size_t n = i2s.readBytes((char *)p + done, len - done);
    if (n) done += n; else delay(1);
  }
}

void writeAll(const uint8_t *p, size_t len) {
  for (size_t done = 0; done < len;) {
    size_t n = i2s.write(p + done, len - done);
    if (n) done += n; else delay(1);
  }
}

void soundTask(void *) {
  static int32_t frame[AUDIO_FRAMES * 2];             // left, right, left, right, ...
  bool playing = false;
  for (int i = 0; i < 256; i++) ulawTable[i] = ulawToLin(i);
  // Give the speaker a cushion first: 4 blocks (64 ms) of silence. Each step below reads
  // one block and writes one, so this cushion stays; without it a few ms of delay would
  // let the speaker run dry, and it would repeat its last piece of sound (a beep or click).
  memset(frame, 0, sizeof(frame));
  for (int i = 0; i < 4; i++) writeAll((const uint8_t *)frame, sizeof(frame));
  for (;;) {
    static uint32_t lastWriteUs = micros();
    readAll((uint8_t *)frame, sizeof(frame));         // waits ~16 ms: sets the pace
    uint32_t gapUs = micros() - lastWriteUs;          // time since the speaker last got a block
    if (gapUs > statMaxUs) statMaxUs = gapUs;
    if (gapUs > 40000) statLate++;                    // later than the 64 ms cushion allows
    const size_t got = AUDIO_FRAMES;

    if (voiceUp) {                                    // microphone -> ring (dropped if the ring is full)
      for (size_t i = 0; i < got && micHead - micTail < MIC_RING; i++) {
        micRing[micHead % MIC_RING] = linToUlaw(constrain((frame[2 * i] >> 16) * MIC_GAIN, -32768, 32767));
        micHead++;
      }
    }

    if (flushSpeaker) { spkTail = spkHead; playing = false; flushSpeaker = false; }
    uint32_t fill = spkHead - spkTail;
    if (!playing && (fill >= PREBUFFER || (fill > 0 && millis() - lastSpeechMs > 150))) playing = true;
    for (size_t i = 0; i < got; i++) {                // speaker: speech if playing, else silence
      int32_t s = 0;
      if (playing && spkHead != spkTail) {
        s = ulawTable[spkRing[spkTail % SPK_RING]];
        spkTail++;
      } else {
        if (playing) statDry++;
        playing = false;                              // ran dry: wait for more before going on
      }
      s = constrain((int32_t)(s * SPEAKER_VOLUME), -32768, 32767) << 16;
      frame[2 * i] = s;
      frame[2 * i + 1] = s;
    }
    writeAll((const uint8_t *)frame, sizeof(frame));
    lastWriteUs = micros();
  }
}

void netTask(void *) {
  WiFiClient client;
  for (;;) {
    if (wifiUp && audioServer.hasClient()) {          // a new voice connection replaces the old one
      WiFiClient c = audioServer.accept();
      if (voiceUp) client.stop();
      client = c;
      client.setNoDelay(true);
      micTail = micHead;
      flushSpeaker = true;
      voiceUp = true;
      Serial.printf("[voice] laptop voice connected from %s\n", client.remoteIP().toString().c_str());
    }
    if (voiceUp && (!wifiUp || !client.connected())) {
      client.stop();
      voiceUp = false;
      flushSpeaker = true;
      Serial.println("[voice] laptop voice disconnected");
    }
    if (!voiceUp) { delay(20); continue; }
    static uint32_t nextStat = 0;
    if (millis() >= nextStat) {
      nextStat = millis() + 2000;
      Serial.printf("[voice] dry %lu, late %lu, gap %lu us, speech waiting %lu, got %lu B/s, mic sent %lu B/s\n",
                    (unsigned long)statDry, (unsigned long)statLate, (unsigned long)statMaxUs,
                    (unsigned long)(spkHead - spkTail), (unsigned long)(statRx / 2), (unsigned long)(statTx / 2));
      statMaxUs = 0; statRx = 0; statTx = 0;
    }

    int avail = client.available();                   // laptop -> speaker ring
    while (avail > 0 && spkHead - spkTail < SPK_RING) {
      uint32_t at = spkHead % SPK_RING;
      size_t n = min((size_t)avail, (size_t)min(SPK_RING - (spkHead - spkTail), SPK_RING - at));
      int r = client.read(spkRing + at, n);
      if (r <= 0) break;
      spkHead += r;
      avail -= r;
      statRx += r;
      lastSpeechMs = millis();
    }

    if (spkHead != spkTail || millis() - lastSpeechMs < 300) micTail = micHead;   // speaking: the mic pauses,
                                                      // so the whole Wi-Fi link carries the voice
    uint32_t have = micHead - micTail;                // microphone ring -> laptop
    if (have >= 512) {
      uint32_t at = micTail % MIC_RING;
      size_t n = min((size_t)have, (size_t)(MIC_RING - at));
      size_t w = client.write(micRing + at, n);
      micTail += w;
      statTx += w;
    }
    delay(4);
  }
}

bool soundBegin() {
  i2s.setPins(PIN_I2S_BCLK, PIN_I2S_WS, PIN_I2S_DOUT, PIN_I2S_DIN);
  if (!i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO)) return false;
  xTaskCreatePinnedToCore(soundTask, "sound", 4096, nullptr, 5, nullptr, 1);   // highest: never late
  xTaskCreatePinnedToCore(netTask, "voice-net", 6144, nullptr, 2, nullptr, 1);
  return true;
}

// ============================================================== main
void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.printf("\n%s starting\n", FW_VERSION);
  lcdBegin();
  lcdFill(0, 0, LCD_W, LCD_H, BLACK);
  eyeColour = HAVE_SECRETS ? ORANGE : RED;
  drawFace(NEUTRAL);
  scheduleBlink();

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  pinMode(PIN_TOUCH, INPUT);
  analogSetPinAttenuation(PIN_BATTERY, ADC_11db);      // reads up to about 3.1 V
  for (int i = 0; i < 3 && !mpuOk; i++) { mpuOk = mpuBegin(); if (!mpuOk) delay(50); }   // before the camera
  cameraOk = cameraBegin();
  soundOk = soundBegin();
  pcaOk = pcaBegin();
  if (pcaOk) standStraight();
  Serial.printf("camera %s, tilt sensor %s, sound %s, servos %s\n", cameraOk ? "ok" : "MISSING",
                mpuOk ? "ok" : "not connected", soundOk ? "ok" : "FAILED", pcaOk ? "ok" : "not connected");

  if (!HAVE_SECRETS) {
    Serial.println("No wifi_secrets.h: copy wifi_secrets.example.h to wifi_secrets.h, fill it in, upload again.");
    return;                                           // red eyes, no Wi-Fi
  }
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);                               // faster replies, steadier pictures
  WiFi.setHostname("emo");
}

void loop() {
  faceTask();
  walkTask();
  if (!HAVE_SECRETS) { delay(20); return; }
  wifiTask();
  linkTask();

  static uint32_t nextSense = 0, nextTelemetry = 0, nextFrame = 0;
  uint32_t now = millis();
  if (now >= nextSense) {                             // touch and tilt, 10 times a second
    nextSense = now + 100;
    int t = digitalRead(PIN_TOUCH);
    if (t && !touchNow) {                             // reflex: smile at once, then tell the laptop
      touches++;
      reflexUntil = now + 1500;
      sendEvent("touch");
    }
    touchNow = t;
    if (mpuOk) {
      readTilt();
      bool nowTipped = tilt > TILT_LIMIT;
      if (nowTipped != tipped) { tipped = nowTipped; tippedSince = now; sendEvent(tipped ? "tipped" : "upright"); }
    }
  }
  if (laptopUp && now >= nextTelemetry) {
    nextTelemetry = now + 2000;
    sendTelemetry();
  }
  if (laptopUp && cameraOk && camFps > 0 && now >= nextFrame) {
    nextFrame = now + 1000 / camFps;
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb) {
      sendFrame('C', fb->buf, fb->len);
      esp_camera_fb_return(fb);
    }
  }
  delay(2);
}
