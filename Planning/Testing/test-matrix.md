# EMO Companion Robot — Test Matrix

This matrix is derived from the project's SRS functional requirements and the implementation/testing notes in the repository. Test execution results are intentionally left as **Not run / verify** unless the source documents explicitly report prior verification.

| Test ID | Req ID | Test scenario / steps | Expected result / acceptance | Test type | Status |
|---|---|---|---|---|---|
| TC-01 | FR-1 | Send commands for all six face emotions; observe idle behavior | Six expressions render; idle blink every 3–6 seconds | Hardware/functional | Not run / verify |
| TC-02 | FR-2 | Trigger voice conversation via wake word or head pat; ask ten questions | At least 8/10 sensible spoken answers; target round-trip ≤3 s | Integration | In progress / verify |
| TC-03 | FR-3 | Enrol at least two people; test ten approaches | Correct greeting/name on at least 8/10 approaches | AI/acceptance | In progress / verify |
| TC-04 | FR-4 | Present five common objects and ask what is seen | Correct description/name for at least 4/5 objects | AI/acceptance | Not run / verify |
| TC-05 | FR-5 | Command forward movement and 90° turn; test head tracking | Moves ~30 cm forward and turns 90°; head tracks person within 1 s | Hardware | Not run / verify |
| TC-06 | FR-6 | Pat/touch sensor and pick-up/tilt event | Visible response within 0.5 s | Hardware | Not run / verify |
| TC-07 | FR-7 | Low-battery simulation, host disconnect and tilt beyond threshold | Warns on low battery; offline face on host loss; motors freeze when tipped | Safety | Not run / verify |
| TC-08 | FR-8 | Register, login; try invalid password; verify session expiry | Registration defaults to customer; invalid login rejected; session lasts 24 h | Security/functional | Reported Done; regression |
| TC-09 | FR-9 | Admin promotes/demotes user; try self-demotion and removing last admin | Role changes immediate; self-demotion prevented; at least one admin remains | Security | Reported Done; regression |
| TC-10 | FR-10 | Stream robot camera; switch to own webcam; snapshot/fullscreen; check local network | Camera works; target 8 fps at 640×480 | UI/integration | Reported Done; regression |
| TC-11 | FR-11 | Observe vitals and chart over five minutes | Vitals update every 2 s; five-minute chart/history displayed | UI/integration | Reported Done; regression |
| TC-12 | FR-12 | Send chat from dashboard; open multiple dashboards | Reply within 3 s after model load; chat visible on open dashboards | Integration/performance | Reported Done; regression |
| TC-13 | FR-13 | Send expression and movement commands | Robot confirms command in activity log | Integration | Reported Done; regression |
| TC-14 | FR-14 | Check status panel against host/robot state | Online/camera/AI/GPU/uptime reflects actual status within 2 s | UI/integration | Reported Done; regression |
| TC-15 | FR-15 | Translate test sentences EN↔NE↔KO | Sentence translation works in each supported direction | Functional | Reported Done; regression |
| TC-16 | FR-16 | Connect robot agent with valid token; restart server; try invalid token | Valid token connects and reconnects within 30 s; invalid token rejected | Security/integration | Reported Done; regression |
| TC-17 | NFR-1 | Measure voice end-of-speech to first spoken word | ≤3 s | Performance | Not measured |
| TC-18 | NFR-2 | Measure touch/tilt reflex latency on board | ≤100 ms | Performance/safety | Not measured |
| TC-19 | NFR-3 | Measure face animation FPS | ≥20 fps | Performance | Not measured |
| TC-20 | NFR-4 | Measure chat after model is loaded | ≤3 s | Performance | Reported 0.4–0.8 s; retest |
| TC-21 | NFR-5 | Measure stream FPS and frame size | ≥8 fps, 640×480 | Performance | Reported 8 fps; regression |
| TC-22 | NFR-6 | Observe telemetry freshness/history | Every 2 s; 5 min history | Performance | Reported met; regression |
| TC-23 | NFR-7 | Run robot in mixed-use mode and time runtime | ≥45 min | Endurance | Not measured |
| TC-24 | NFR-8 | Verify final purchased parts cost | ≤₩200,000 | Budget | Estimate only; verify |
| TC-25 | NFR-9 | Review AI processing, account access and camera visibility | AI runs on own GPU; camera visible only to signed-in users | Privacy | Reported met; audit |
| TC-26 | NFR-10 | Review password hashing, JWT, robot token, role checks and secrets | bcrypt, 24 h JWT, separate robot token; admin checks from DB; secrets changed | Security | Reported met except secret rotation; verify |
| TC-27 | NFR-11 | Run ten full demo cycles; disconnect/reconnect robot and dashboard | Ten runs without reboot; automatic reconnect | Reliability | Not measured for ten runs |
| TC-28 | NFR-12 | Check dashboard at desktop and 375 px viewport | Responsive usability at phone width and desktop | UI | Reported met; regression |
| TC-29 | Architecture | Start all six containers; check gateway/downstream health; DB readiness | Stack starts; health reports downstream statuses; DB healthcheck succeeds | Integration | Verify after build |
| TC-30 | Architecture/security | Verify only proxy ports published; inspect `.env` and repository secrets | Only intended ports exposed; secret values not committed | Security/configuration | Verify |
| TC-31 | Robot/firmware | Verify JSON message types: hello, telemetry, event, frame; host commands expr/head/stream/move | Message contract is consistent; malformed/unknown messages handled safely | Protocol | Not run |
| TC-32 | Safety | Move servos under load; inspect power; simulate loss of host/Wi-Fi and tilt | No dangerous movement; safe stop/offline behavior; no brownout reset | Hardware/safety | Not run |

## Test evidence to record
For each test, add date, tester, build/commit, hardware/model configuration, measured result, screenshot/log/video, defects and retest result. A status of “reported done” in the baseline is not a substitute for a current regression test.
