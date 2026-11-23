# EMO robot: parts to buy on Coupang

Checked on Coupang on 2026-11-19. Prices change, and a link can go dead when a seller
removes the item. If that happens, search Coupang for the name in the "What" column.

**Servos: buy 180° only.** Many MG90S listings are the **360° (continuous rotation)** type.
Those spin forever and cannot hold a leg angle, so don't buy them.

| # | What | Qty | Price (₩) | Link |
|---|---|---|---|---|
| 1 | ESP32-S3 CAM board, WROOM N16R8, OV2640 camera | 1 | 13,190 | https://www.coupang.com/vp/products/9577602571 |
| 2 | 2.0" ST7789V LCD, 240×320, SPI | 1 | 11,690 | https://www.coupang.com/vp/products/9724777466 |
| 3 | INMP441 I2S microphone (pack of 2) | 1 pack | 12,000 | https://www.coupang.com/vp/products/9687958394 |
| 4 | MAX98357A I2S 3 W amplifier | 1 | 9,090 | https://www.coupang.com/vp/products/7206616397 |
| 5 | 28 mm round speaker, 8 Ω 2 W (pack of 2) | 1 pack | 9,090 | https://www.coupang.com/vp/products/9794103359 |
| 6 | MPU6050 GY-521 gyro/accelerometer (pins soldered) | 1 | 5,900 | https://www.coupang.com/vp/products/7440077974 |
| 7 | TTP223B touch sensor | 1 | 3,430 | https://www.coupang.com/vp/products/8808307748 |
| 8 | MG90S servo, metal gear, **180°** | 8 (6 + 2 spare) | 2,090 each | https://www.coupang.com/vp/products/8805412328 |
| 9 | PCA9685 16-channel servo driver | 1 | 7,600 | https://www.coupang.com/vp/products/7566101502 |
| 10 | 18650 battery 3000 mAh **with protection circuit** | 2 | 3,990 each | https://www.coupang.com/vp/products/1079000174 |
| 11 | 18650 2-slot holder with wires (series, 7.4 V) | 1 | 550 | https://www.coupang.com/vp/products/8417013372 |
| 12 | 2S 10 A BMS protection board | 1 | 2,800 | https://www.coupang.com/vp/products/8329399247 |
| 13 | 2S 8.4 V USB-C charger module, 2 A | 1 | 4,840 | https://www.coupang.com/vp/products/8540824746 |
| 14 | Mini560 PRO 5 V buck converter | 2 | 2,050 each | https://www.coupang.com/vp/products/7594850441 |
| 15 | SS-12D00 slide switch (power) | 2 | 300 each | https://www.coupang.com/vp/products/6287281446 |
| 16 | 1000 µF 16 V capacitor (pack of 5) | 1 pack | 1,000 | https://www.coupang.com/vp/products/1062887896 |
| 17 | Resistor kit, 30 values, 1/4 W | 1 | 2,860 | https://www.coupang.com/vp/products/8834994645 |
| 18 | Jumper wires female–female, 20 cm, 40 pcs | 1 | 1,500 | https://www.coupang.com/vp/products/9066475187 |
| 19 | Perfboard 6×8 cm, double-sided | 1 | 770 | https://www.coupang.com/vp/products/8417017556 |
| 20 | Silicone wire 22 AWG, red + black, 1 m | 1 | 990 | https://www.coupang.com/vp/products/8230958366 |
| 21 | Self-tapping screw kit M2/M2.5, 5–10 mm (1200 pcs) | 1 | 10,030 | https://www.coupang.com/vp/products/9795537524 |
| 22 | M2.5 bolts, nuts and brass standoffs set (180 pcs) | 1 | 12,560 | https://www.coupang.com/vp/products/7214838356 |

**Items total: about ₩139,300.** Shipping comes on top: many small sellers charge
₩2,700–3,000 and drop it above a minimum order, so expect roughly **₩160,000–180,000**
in total.

## Notes before you order

- **#1 ESP32-S3 CAM:** this is the WROOM N16R8 board (16 MB flash, 8 MB PSRAM). The firmware
  needs the PSRAM for the camera.
- **#8 servos:** read the option you pick before paying. It must say 180°, not 360°.
- **#10 batteries:** buy only cells "with protection circuit" (보호회로). Protected cells are a
  few mm longer, but they still fit the holder.
- **#11 holder:** connect it in **series** (red wire of one cell to black of the other), giving 7.4 V.
- **#17 resistors:** the battery monitor needs 20 kΩ + 10 kΩ. If the kit has no 20 kΩ,
  put two 10 kΩ in series.
- **Not on this list:** rubber pads for the feet. Any thin self-adhesive pads work
  (Daiso has them).
