# EMO robot: documents

| File | What it is |
|---|---|
| `EMO_SRS_and_Project_Plan.docx` | Software Requirements Specification and project plan (Word): requirements, what is done and left, budget, Gantt schedule, risks |
| `EMO_Study_Guide.docx` | Study guide for the team: how every part works, to explain the project to the professor |
| `RACI_Matrix.png` | RACI matrix: who is Responsible, Accountable, Consulted and Informed for each of the 21 tasks in 5 phases (statuses as of 25 Nov 2026) |
| `RTM.png` | Requirements Traceability Matrix: all 28 requirements traced to code, test case, status and team members, with team coverage |
| `Gantt_Chart.png` | Gantt chart of the remaining work, 16 Nov to 11 Dec 2026, by workstream and owner (today line at 25 Nov) |
| `docker gant chart.png` | The team's original Gantt chart from October |
| `PROJECT_SUMMARY.md` | Overview of the whole project: every folder, how requests travel, how to run the demo |
| `shopping_list.md` | Coupang links and quantities for every electronic part |
| `EMO_Cardboard_Cutting_Guide.pdf` / `.png` | One page for the team: how to cut `EMO_Cardboard_Robot.pdf` (what the lines mean, the cutting order, safety) and a checklist of all 51 pieces. The PNG is for phones |
| `EMO_Cardboard_Robot.pdf` | Real-size cardboard robot with all the parts: cover with build steps + 5 A4 cut sheets (51 pieces) for 3 mm cardboard, sizes in cm; print at 100 %. Made by `tools/3d_body/cardboard_robot.py` |

## Documents kept somewhere else

| Where | What it is |
|---|---|
| `../3D_PRINTING1/PRINT_GUIDE.pdf` | Print guide for the 3D printing person. It stays with the print files. |
| `../tools/3d_body/README.md` | Body assembly guide: screws, assembly order, joint movement |
| SRS online (always the newest): https://claude.ai/artifact/GoxnQW7Qax3QMNWovZFUHC | The live version of the SRS and study guide; the .docx files here are copies from 20 Nov 2026 |
| 3D assembly guide online: https://claude.ai/artifact/B7HCgKmBCuhPZSzemWfFLC | Rotate the finished robot, 10 assembly steps, every screw |

## Midterm presentation (25 Nov 2026)

| File | What it is |
|---|---|
| `EMO_Midterm_Presentation.pdf` | The midterm deck: context diagram, RACI, Gantt, architecture, website mockup, tested parts, the localhost demo and status. PDF for printing or sending |
| `EMO_Midterm_Presentation.pptx` | The midterm deck as PowerPoint: 20 slides with speaker notes, including Humagai Sushant's file structure, context diagram and message-flow slides (9-11). Each slide is a picture of the original design |
| `EMO_Midterm_Study_Guide.docx` | Study guide that follows the RACI: what RACI means, all 21 tasks, and for each member their R/A/C/I tasks, what to say on their slides, key facts and likely questions; plus the localhost demo steps |
| `EMO_Folder_Structure.pptx` | One PowerPoint slide with the project's folder tree: every folder and what it holds, with speaker notes |
| `EMO_Midterm_Presentation_Guide.docx` | How to present the deck: running order with timings, the words each person says on each slide, what to point at, hand-over lines, the live demo step by step with Plan B, likely questions and speaking tips |
| Midterm deck online: https://claude.ai/artifact/HZZd7Vanbm2oPcDKwUmimG | Editable deck with speaker notes; Share › Export gives PowerPoint |
| Study guide online: https://claude.ai/artifact/RD3DteRV8obatMKJNkRvMY | The live study guide; the .docx is a copy from 25 Nov 2026 |
| Presentation guide online: https://claude.ai/artifact/6T2GWVadjcYFNmQnYtCLUF | The live presenting guide; the .docx is a copy from 25 Nov 2026 |

The midterm demo runs on localhost: `docker compose up -d`, then
`powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1 -Local -Body`, then open http://localhost.
