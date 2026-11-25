# EMO Companion Robot — Risk Matrix

**Assessment context:** risks and fallback approaches drawn from the project plan and repository notes. Likelihood/impact are planning judgments and should be reviewed by the team.

| Risk ID | Risk | Likelihood | Impact | Rating | Mitigation / response | Fallback / contingency | Owner |
|---|---|---|---|---|---|---|---|
| R-01 | Robot parts arrive late or are unavailable | High | High | Critical | Confirm procurement immediately; prefer local vendors and track delivery | Demonstrate control center with laptop acting as robot | Project lead / hardware |
| R-02 | ESP32 firmware or integration not ready by feature freeze | High | High | Critical | Prioritize Wi-Fi/WebSocket link, display/face and telemetry before optional features | Dashboard face preview or simulated robot | Firmware / robot-agent owners |
| R-03 | Servo torque insufficient or body too heavy | Medium | High | High | Keep mass low; test bare frame and servos before full assembly | Head/face demo without walking | Hardware owner |
| R-04 | Wi-Fi/network unreliable at venue | Medium | High | High | Test venue; prepare own router/hotspot and static network plan | Run on one laptop/local network | DevOps owner |
| R-05 | Translator depends on internet service | Medium | Medium | Medium | Test connectivity before demo | Skip translation; it is not core robot requirement | AI/platform owner |
| R-06 | Chat, vision and speech models exceed host GPU memory | Medium | High | High | Measure GPU memory; sequence model use; optimize model settings | Skip camera question/vision; retain basic chat | AI owner |
| R-07 | Insufficient disk space for Docker builds/model downloads | Medium | Medium | Medium | Check free space; clean unused Docker data; relocate model files | Skip optional vision model | DevOps/AI owner |
| R-08 | Servo power spikes reset ESP32 or damage components | Medium | High | High | Separate servo and logic rails; buck converter; common ground; capacitor; verify current draw | Power servos separately or omit movement | Hardware owner |
| R-09 | Camera contention between voice assistant and robot agent | High (baseline) | Medium | High | Integrate voice loop into agent so one process owns camera | Run only one camera-consuming program | Robot-agent owner |
| R-10 | Default or weak credentials/secrets exposed during hosting | Low (baseline) | High | High | Rotate admin password, JWT key and robot token; inspect repository and configuration | Restrict demo to local network until corrected | Security owner |
| R-11 | Battery or charging safety incident | Low | Very high | High | Protected cells, BMS, correct charger, inspect wiring; never charge unattended | Use known-safe USB power source if appropriate; disable battery operation | Hardware owner |
| R-12 | Cloud deployment fails or is unavailable on demo day | Medium | Medium | Medium | Validate production Compose, HTTPS/WSS and health; rehearse deployment | Local host/local network demo | DevOps owner |
| R-13 | Robot does not complete 10 consecutive demo runs | Medium | High | High | Feature freeze; repeat rehearsals; log failures; simplify fragile paths | Backup video and laptop/simulated demo | Whole team / demo lead |
| R-14 | Recognition or vision accuracy falls below acceptance target | Medium | Medium | Medium | Test with controlled lighting, enrolled faces and common objects; tune or document | Present only reliably working features | AI owner |
| R-15 | Schedule slips due to parallel work or unclear interface | High | High | Critical | Daily blocker check; explicit owners; agree message contract; integrate early | Reduce scope to core demo requirements | Project lead |

## Rating convention
- **Critical:** Immediate attention; mitigation and fallback decisions should be tracked daily.
- **High:** Owner and mitigation required; monitor at each team check-in.
- **Medium:** Monitor and prepare fallback.

## Risk review cadence
Review all critical/high risks at each integration meeting through feature freeze. Update likelihood, impact, owner, response and status as evidence changes. Record any accepted risk and its demo fallback.
