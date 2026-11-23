// EMO robot: Wi-Fi networks.
//
// 1. Copy this file and name the copy  wifi_secrets.h  (in the same folder).
// 2. In the copy, type your two Wi-Fi names and passwords between the quotes.
// 3. Upload the robot program again.
//
// wifi_secrets.h is never uploaded to GitHub, so your passwords stay private.
// The robot joins whichever of the two networks is available. The laptop must
// be on the SAME network as the robot. Both must be 2.4 GHz networks: the ESP32
// cannot see 5 GHz ones (names ending in _5G).
#pragma once

#define WIFI_1_NAME     "home Wi-Fi name here"        // the Wi-Fi you use at home (2.4 GHz)
#define WIFI_1_PASSWORD "home Wi-Fi password here"

#define WIFI_2_NAME     "phone hotspot name here"     // your phone hotspot (set it to 2.4 GHz)
#define WIFI_2_PASSWORD "phone hotspot password here"

#define ROBOT_NAME "EMO-01"
