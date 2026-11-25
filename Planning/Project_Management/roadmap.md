# EMO Companion Robot — Roadmap

**Project:** EMO Companion Robot / EMO Robot OS  
**Baseline source:** Repository project summary and `EMO_SRS_and_Project_Plan.docx` (dated 16 Nov 2026)  
**Target demonstration:** Second week of December 2026 

## Vision
Deliver a desk companion robot with a six-expression face, voice interaction, vision, recognition of enrolled people, touch/tilt reactions, head movement and a simple walking gait. A web control center provides authenticated monitoring and remote commands. AI inference is intended to run on the team's GPU host, rather than paid cloud AI services.

## Roadmap phases

| Phase | Target window (baseline) | Outcome | Exit criteria |
|---|---|---|---|
| 1. Cloud platform & dashboard | Completed by 16 Nov | Gateway, auth, AI/translation, robot hub, web dashboard, database, deployment topology | Dashboard functions and service health verified; robot-agent simulation end-to-end |
| 2. Security & deployment readiness | 20–24 Nov | Build/test Docker stack; rotate secrets; review account/admin configuration | Services start cleanly; default secrets replaced; health checks pass |
| 3. ESP32 link & face | 24–26 Nov | Wi-Fi/WebSocket firmware link; display six expressions and idle blinking | ESP32 connects; commands are acknowledged; expressions/blink demonstrated |
| 4. Robot-agent integration | 24–30 Nov | Agent translates ESP32 telemetry/events/frames and cloud commands; head/reflex controls | Telemetry and command flow tested; touch/tilt handling and motor safety verified |
| 5. Voice, vision & recognition | 26 Nov–2 Dec | Voice loop integrated; object description; recognition of at least two enrolled people | Voice acceptance test; vision test set; recognition target met or fallback documented |
| 6. Physical body & locomotion | 30 Nov–3 Dec | Assemble body; head servos; four-servo shuffle gait | Assembly secured; head moves; gait and tip-over stop tested, or gait fallback adopted |
| 7. Feature freeze & demo readiness | 4–6 Dec | Freeze features; run full integration rehearsals; record backup demo | Ten consecutive demo runs without reboot; backup video and checklist ready |
| 8. Final delivery | 7–11 Dec | Final report, presentation, demo rehearsal and handover | Deliverables reviewed and demo-ready |

> Dates are inherited from the project plan baseline. As this roadmap is being prepared on 24 Nov 2026, earlier dates should be marked complete, delayed, or re-baselined in the team's tracker rather than assumed to be met.

## Priorities
- **P0 / must:** Secure deployable platform; ESP32 link; six-expression face; agent integration; touch/tilt safety; demo reliability; report.
- **P1 / should:** Vision description; face recognition; body shell and walking, where time and hardware allow.
- **P2 / stretch:** Azure-hosted public/cloud demo if local-network demo is reliable and resources allow.

## Scope boundaries
**Included:** dashboard, login/roles, camera/telemetry/chat/commands, translation, robot agent, local AI, ESP32 face/reflexes/head and basic shuffle gait.  
**Excluded:** SLAM/room navigation, self-balancing walking, mobile app, paid cloud AI APIs, custom PCB.

## Dependencies and decision gates
1. Parts availability and confirmed purchase list.
2. ESP32-S3 firmware and host-agent message contract agreed.
3. Servo power rail and safety checks before movement tests.
4. Voice and vision model resource fit on the host GPU.
5. One camera-owning process: merge voice loop into the robot agent or avoid running both camera consumers concurrently.
6. Feature freeze before final rehearsal; keep laptop-as-robot simulation as a fallback.
