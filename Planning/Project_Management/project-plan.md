# EMO Companion Robot — Project Plan

**Plan baseline:** 16 Nov 2026 SRS/project plan  
**Planning update prepared:** 24 Nov 2026 (status must be confirmed by team)

## 1. Goal and delivery
Prepare a functioning EMO companion robot demonstration in the second week of December 2026. The web/cloud control center is the existing foundation; remaining work is primarily physical robot integration, acceptance testing and demo preparation.

## 2. Work packages

| ID | Work package / task | Owner(s) from baseline | Priority | Baseline due | Status in baseline |
|---|---|---|---|---|---|
| WP-01 | Purchase and confirm robot components | Tamang Suzit, Rai Ninam | P0 | 18 Nov | Not started; verify now |
| WP-02 | Rotate admin/JWT/robot secrets and review admin account | Adhikari Sanchita | P0 | 20 Nov | Not started; verify now |
| WP-03 | Build Docker images and run full Compose stack | Tamang Bishal | P0 | 21 Nov | Not started; verify now |
| WP-04 | ESP32-S3 Wi-Fi and WebSocket link | Rai Ninam | P0 | 24 Nov | Not started in baseline |
| WP-05 | Six-expression display and blinking | Rai Ninam, Sainju Neha | P0 | 26 Nov | Not started in baseline |
| WP-06 | Host-agent integration for frames, battery, touch/tilt and commands | Humagai Sushant | P0 | 26 Nov | Not started in baseline |
| WP-07 | Vision model and object-description test; check GPU memory | Humagai Sushant | P1 | 28 Nov | Not started in baseline |
| WP-08 | Head servos, touch/IMU reflexes, tip-over freeze | Rai Ninam | P0 | 30 Nov | Not started in baseline |
| WP-09 | Merge voice loop into agent; avoid camera contention | Humagai Sushant | P0 | 30 Nov | Marked Done in baseline; verify |
| WP-10 | Enrol two people and greeting recognition | Adhikari Sanchita, Humagai Sushant | P1 | 2 Dec | In progress in baseline |
| WP-11 | Physical shell (3D print/cardboard) | Rai Ninam, Tamang Suzit | P1 | 3 Dec | Not started in baseline |
| WP-12 | Azure HTTPS/WSS hosting (optional for local demo) | Tamang Bishal | P2 | 5 Dec | Not started in baseline |
| WP-13 | Ten full demo runs; script and backup video | Tamang Suzit | P0 | 6 Dec | Not started in baseline |
| WP-14 | Final report and presentation | Tamang Suzit, Sainju Neha | P0 | 8 Dec | Not started in baseline |
| WP-15 | Four-servo shuffle gait | Rai Ninam | P0 in baseline | 3 Dec | Not started in baseline |

**Status caveat:** Baseline status and dates were copied from the project source. Owners should update these against actual progress at the next team meeting.

## 3. Milestones

| Milestone | Target | Definition of done |
|---|---|---|
| M1 — Cloud stack confirmed | 24 Nov | Compose stack build/start, health endpoints and auth smoke tests pass; secrets reviewed |
| M2 — Board link | 26 Nov | ESP32 joins Wi-Fi and communicates with agent using agreed messages |
| M3 — Face & agent I/O | 26 Nov | Expression commands, blinking, camera/telemetry path and command acknowledgements demonstrated |
| M4 — Safety and sensors | 30 Nov | Touch/tilt response and motor stop on tilt demonstrated; head controls work |
| M5 — AI capabilities | 2 Dec | Voice flow integrated; vision and face-recognition targets tested or documented with fallback |
| M6 — Body assembled | 3 Dec | Body supports screen, camera and servos; gait tested safely or fallback selected |
| M7 — Feature freeze | 6 Dec | No new features; ten rehearsal runs, fault checklist and backup video complete |
| M8 — Delivery | 8–11 Dec | Report, presentation and final demo preparation complete |

## 4. Team coordination
- Keep one owner responsible for each work package and identify a backup where hardware or deployment is a bottleneck.
- Use issues/tasks with IDs corresponding to work packages; report blockers daily during the final integration period.
- Agree on the ESP32-to-host JSON contract before parallel firmware/agent development.
- Test components with `--simulate` or the laptop-as-robot setup while hardware is unavailable.
- Merge and test changes in a shared integration branch; keep secrets out of Git.

## 5. Demo acceptance checklist
- [ ] Login, role checks and admin controls work; no default secrets remain.
- [ ] Dashboard health and robot connection status are accurate.
- [ ] Camera stream, chat, telemetry and command activity log work.
- [ ] Six face expressions and idle blinking work on the display.
- [ ] Voice interaction is demonstrated or fallback is ready.
- [ ] At least two-person recognition is tested if included.
- [ ] Camera vision description is tested if included.
- [ ] Touch and tilt reactions are demonstrated.
- [ ] Tip-over motor stop and power safety are demonstrated.
- [ ] Head motion and gait are tested in a safe, controlled setup.
- [ ] Ten consecutive end-to-end demo runs complete without reboot.
- [ ] Backup video, demo script, charger/spares and local-network fallback are ready.

## 6. Budget and procurement
The source baseline estimates approximately **₩136,000** in core parts against a **₩200,000** cap, leaving approximately ₩64,000 for shipping, spares and contingency. Confirm actual purchase status and prices before procurement. Protect lithium cells, use the BMS/charger and appropriate power rails, and do not test movement on an unsecured robot.
