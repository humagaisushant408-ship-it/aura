// EMO robot: every pin in one place (the same as emo_parts_test/config.h; keep the two the same).
//
// Board: ESP32-S3 WROOM CAM (N16R8, OV2640), the same layout as the Freenove
// ESP32-S3 WROOM and the ESP32-S3-EYE. Check the pin numbers printed on your
// board; if one differs, change it here only.
//
// Pins we must NOT use on this board:
//   4-13, 15-18  camera          35, 36, 37  PSRAM (octal)
//   19, 20       native USB      43, 44      serial (USB-UART port)
//   0            BOOT button     48          RGB LED
//   Only one 3V3 and one GND pin: share them through the breadboard rails.
#pragma once

// ---- Camera (fixed by the board) ----
#define CAM_PIN_PWDN   -1
#define CAM_PIN_RESET  -1
#define CAM_PIN_XCLK   15
#define CAM_PIN_SIOD    4
#define CAM_PIN_SIOC    5
#define CAM_PIN_D7     16   // Y9
#define CAM_PIN_D6     17   // Y8
#define CAM_PIN_D5     18   // Y7
#define CAM_PIN_D4     12   // Y6
#define CAM_PIN_D3     10   // Y5
#define CAM_PIN_D2      8   // Y4
#define CAM_PIN_D1      9   // Y3
#define CAM_PIN_D0     11   // Y2
#define CAM_PIN_VSYNC   6
#define CAM_PIN_HREF    7
#define CAM_PIN_PCLK   13

// ---- I2C bus: PCA9685 servo driver + MPU6050 tilt sensor ----
#define PIN_I2C_SDA     3   // not 2: GPIO2 has the board's IO2 LED, which would load the data line
#define PIN_I2C_SCL    42
#define PCA9685_ADDR 0x40
#define MPU6050_ADDR 0x68

// ---- 2.0" ST7789 screen (SPI). Screen RST and BL go to 3V3. ----
#define PIN_LCD_SCK    21
#define PIN_LCD_MOSI   47   // marked SDA on most screen boards
#define PIN_LCD_CS     14
#define PIN_LCD_DC      2   // the IO2 LED just flickers while the screen updates
#define PIN_LCD_BL     48   // backlight on (BLK); the board's "48" light may glow too, harmless
// The screen sits sideways in the face: landscape, so the two eyes are side by side.
// If the eyes come out upside down, change LCD_MADCTL to 0xA0.
#define LCD_MADCTL   0xA0   // 0x60 landscape, 0xA0 landscape turned round, 0x00 or 0xC0 portrait
#define LCD_W         320
#define LCD_H         240

// ---- Sound (I2S): the mic and the amplifier share the clock pins ----
#define PIN_I2S_BCLK   39   // mic SCK + amp BCLK
#define PIN_I2S_WS     40   // mic WS  + amp LRC
#define PIN_I2S_DOUT   38   // to amp DIN
#define PIN_I2S_DIN    41   // from mic SD
#define SAMPLE_RATE 16000
#define SPEAKER_VOLUME 1.0f // 0.0 silent .. 1.0 full; the laptop already sends speech at a good level
#define MIC_GAIN 4          // the mic is quiet: x4 makes normal talking about a third of full scale

// ---- Touch and battery ----
#define PIN_TOUCH      46   // TTP223 OUT (low when not touched, so the board still boots)
#define PIN_BATTERY     1   // middle of the 20k (to battery +) / 10k (to GND) divider
#define BATTERY_DIVIDER 3.0f

// ---- Servos on the PCA9685 ----
#define SERVO_COUNT 6
// channel:           0           1            2             3              4             5
#define SERVO_NAMES { "left hip", "right hip", "left ankle", "right ankle", "neck pan", "neck tilt" }
#define SERVO_MIN_US  500   // 0 degrees
#define SERVO_MAX_US 2500   // 180 degrees
#define SERVO_TEST_SWING 30 // the servo test moves only 90 +/- 30 degrees, safe on the frame
#define SERVO_TRIM { 0, 0, 0, 0, 6, 0 }   // degrees per servo, the same as firmware/emo_parts_test
// Which PCA9685 channel each servo is plugged into (servo order as SERVO_NAMES).
#define SERVO_CHANNELS { 4, 5, 6, 7, 8, 9 }   // the servos plug into channels 4-9 (moved from 0-5)

// ---- Walking (the laptop sends {"cmd":"move","direction":"forward"}) ----
// Like a person: lean onto one foot first, then swing the other leg forward,
// with a smooth start and stop. Tested forward walk: ankles lead the hips ("walk A").
#define WALK_HIP_AMP    34    // degrees each way: how far each leg swings
#define WALK_ANKLE_AMP  14    // degrees each way: the sideways lean that lifts the other foot
#define WALK_LEAN_HOLD 0.7f  // 1 = plain sway; lower = rests on each foot longer (more natural, feet lift clear)
#define WALK_PERIOD_MS 1300   // one full step cycle (left + right)
#define WALK_STEPS       23   // steps per "move forward": (23 + 1) x 1.3 s = about 31 s of walking
#define WALK_HEAD_TURN    8   // the head turns a little against the hips, like shoulders do
#define WALK_HEAD_NOD     4   // and bobs a little with each step
