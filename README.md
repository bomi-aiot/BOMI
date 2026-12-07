**English** | [한국어](README.ko.md)

# BOMI

> An AIoT care robot that remembers daily life, checks in first, and moves to your side when it matters

BOMI is an **AIoT-based, personalized care robot** that supports the daily lives of people who live alone or need care. It connects in-home sensors, a mobile robot, conversational AI and a guardian dashboard to look in on the user, and passes daily records and warning signs on to their guardian.

## At a glance

- **What it is:** A real, working care robot (Jetson Orin Nano, LiDAR, camera, four motors) that combines smart-home sensors, autonomous driving with person tracking, and an LLM voice conversation runtime, plus a web dashboard for guardians.
- **The problem it solves:** When an older adult lives alone, warning signs often go unnoticed until the next visitor arrives, and a stationary AI speaker only works if the user walks up to it and speaks first. BOMI turns household signals (the front door opening, temperature and humidity) into a trigger: the robot drives to the user, starts the conversation itself, and sends the conversation and daily records to the guardian dashboard.
- **Demo:** Every scenario has a demo video with sound [below](#-demo-scenarios): "Hey BOMI" call, welcome-home greeting, medication reminder, temperature/humidity check-in, following the user, and emergency alerts to the guardian.
- **Tech stack:** Python LangGraph conversation runtime (openWakeWord, RTZR STT, Gemini LLM, Typecast TTS) · ROS 2 Humble + Nav2 + SLAM Toolbox, YOLO11n + ByteTrack · Spring Boot 3.4 (Java 17) · React 19 + Three.js · PostgreSQL 17, Qdrant · MQTT (Mosquitto, Zigbee2MQTT) on Raspberry Pi 5. [Full table](#-tech-stack).
- **My role:** [@thisis-joe](https://github.com/thisis-joe) (우동균) worked on **Backend · Chat AI** in a 7-person team and is the top contributor to this repository (226 commits on GitHub).
- **Project period:** 2026-07-06 to 2026-08-14, SSAFY (Samsung Software & AI Academy for Youth) 15th cohort.

<table>
  <tr>
    <td align="center"><img src="docs/assets/보미 로봇 외형 실제.png" width="260" alt="The real BOMI care robot with its pink character shell and front display"></td>
    <td align="center"><img src="docs/assets/display/bomi-display-states.png" width="420" alt="BOMI front display states: idle, driving, following, listening, thinking, speaking, connection error"></td>
  </tr>
  <tr>
    <td align="center">The robot</td>
    <td align="center">Front display states</td>
  </tr>
</table>

## ✨ Project overview

| Item | Details |
| --- | --- |
| Development period | 2026-07-06 to 2026-08-14 |
| Team size | 7 |
| Primary users | Older adults living alone, and their guardians |
| Core experience | Detect a household signal → move to the user → talk → record and notify the guardian |
| Components | Smart-home sensors · mobile robot · AI voice conversation · guardian web dashboard |

### Key features

- **Proactive care**: Detects household signals such as the front door and temperature/humidity, and checks in on the user without being asked.
- **User-centered movement**: Combines autonomous driving with person detection and tracking to move to the right place or to the user.
- **Personalized voice conversation**: Chains a wake word, STT, an LLM and TTS to hold conversations and record what matters.
- **Daily-life management**: Gives reminders about medication times and environmental changes, and keeps records of homecomings, conversations and care.
- **Guardian connection**: The dashboard shows the robot and occupancy status, medication, schedules and care records, and sends alerts about warning signs.

### What makes BOMI different

Unlike AI speakers that wait to be called and stationary sensors that stop at detecting a state,
BOMI uses household signals as triggers for action. When a sensor event occurs, it generates a
scenario that fits the situation; the robot moves to the user, starts the conversation, records
the result and passes it on to the guardian.

| | AI speaker | Stationary home sensor | BOMI |
| --- | :---: | :---: | :---: |
| Moves to the user | — | — | O |
| Starts the conversation | Limited | — | O |
| Links household signals to actions | Limited | Detection only | Detect → move → talk |
| Care records for the guardian | Limited | Mostly sensor logs | Conversation, medication, schedule and care records |

## 📑 Contents

1. [🤖 Robot exterior](#-robot-exterior)
2. [💡 Why we built it](#-why-we-built-it)
3. [🎬 Demo scenarios](#-demo-scenarios)
4. [💻 Web pages](#-web-pages)
5. [🧩 System architecture](#-system-architecture)
6. [🔧 Tech stack](#-tech-stack)
7. [🚀 Getting started](#-getting-started)
8. [📁 Repository layout](#-repository-layout)
9. [📚 Documentation](#-documentation)
10. [👥 Team](#-team)
11. [🤝 Collaboration rules](#-collaboration-rules)
12. [🔒 Security](#-security)
13. [📜 Terms of use](#-terms-of-use)

## 🤖 Robot exterior

| Internal structure without the shell | With the shell |
| :---: | :---: |
| <img src="docs/assets/보미 로봇 내부.png" width="600" alt="BOMI internal structure showing the LiDAR, camera, Jetson and motor drive"> | <img src="docs/assets/보미 로봇 외형 실제.png" width="420" alt="The real BOMI care robot with its pink character shell and front display"> |

Inside the shell, the robot has four tiers: power and drive, compute and I/O, camera and microphone, and LiDAR. Even with the shell on, the LiDAR on top and the front camera perceive the surroundings and the user.

### Status display

<p align="center">
  <img src="docs/assets/display/bomi-display-states.png" width="800" alt="BOMI front display showing the idle, driving, following, listening, thinking, speaking and connection error states">
</p>

The front display is a full-screen PySide6 UI that shows the robot's current state (idle,
driving, following, voice conversation, error and so on) at a glance. The image above combines
the per-state screens rendered at 800×480 from the actual display UI code.

## 💡 Why we built it

Warning signs in older adults who live alone often go unnoticed until the next visitor arrives.
A stationary AI speaker works only when the user walks up to it and speaks. With BOMI, household
signals picked up by the front-door and temperature/humidity sensors trigger the robot to move to
the user and start a conversation, and the conversation and daily records are sent to the
guardian dashboard.

How the product direction was decided is documented in [Care robot design](<docs/design/돌봄봇 설계.md>) (Korean),
and key terms such as the silence ladder and T1–T4, along with the reasoning behind design decisions, are in [Concepts and design decisions](<docs/carebot/개념과 설계 판단.md>) (Korean).

<!-- Add the demo video in the format below once it is uploaded.
[![BOMI demo video](https://img.youtube.com/vi/VIDEO_ID/maxresdefault.jpg)](https://youtu.be/VIDEO_ID)
-->

## 🎬 Demo scenarios

The four scenarios differ only in their trigger; they share the same structure: "detect → move → talk → record → return."

| Scenario | Trigger | Flow |
| --- | --- | --- |
| "Hey BOMI" call | The robot recognizes its wake word | Short first reply → publishes a command to go find the person (`FOLLOW_START`) → main conversation. It does not drive to fixed coordinates; rotating search and approach driving sit behind a safety kill switch and are off by default |
| Welcome home | Door-open event from the front-door sensor | Move to the entrance → arrive → welcome-home conversation → return to the home position |
| Medication reminder | Scheduled medication time from the backend scheduler (1-minute polling) | Move to the living room → arrive → medication conversation → return to the home position |
| Temperature/humidity alert | The temperature/humidity sensor reaches a threshold (30 °C or 80%) | Move to the living room → arrive → check-in conversation → return to the home position |

> 🔊 The demo videos below include sound (the conversations are in Korean).

### "Hey BOMI" call
https://github.com/user-attachments/assets/70dae8e7-7df1-4af9-909a-50f85d4beb19

Call out "Bomi-ya" and the robot moves toward the sound.

### Welcome home
https://github.com/user-attachments/assets/b3370b72-ec84-431c-820e-700f7dc8fc24

When the front door opens, BOMI detects it and comes out to greet you first.

```mermaid
flowchart LR
    accTitle: Welcome-home scenario — from the sensor to robot movement and voice response
    accDescr: A door-open event on the left splits into a 15-step movement flow and a 5-step conversation flow on the right. The two flows are stacked vertically.
    classDef door fill:#ffffff,stroke:#2b6cb8
    classDef move fill:#eef4fd,stroke:#2b6cb8
    classDef chat fill:#eaf6ec,stroke:#2f8a4c
    classDef badge fill:#c6dcff,stroke:#305bab

    DO["Door opens"]:::door

    subgraph MOVE["🤖 Movement flow"]
        direction LR
        subgraph MA["Sensor → cloud"]
            direction TB
            M1["1. Door opens"]:::move --> M2["2. DOOR_OPENED"]:::move
            M2 --> M3["3. Pi Translator"]:::move --> M4["4. Pi Mosquitto"]:::move
            M4 --> M5["5. Bridge"]:::move --> M6["6. EC2 Mosquitto"]:::move
        end
        subgraph MB["Command → path planning"]
            direction TB
            M7["7. Backend"]:::move --> M8["8. NAVIGATE(ENTRANCE)"]:::move
            M8 --> M9["9. Jetson"]:::move --> M10["10. Nav2"]:::move
            M10 --> M11["11. /cmd_vel"]:::move
        end
        subgraph MC["Drive → arrival"]
            direction TB
            M12["12. Pico"]:::move --> M13["13. MDD10A"]:::move
            M13 --> M14["14. Motor"]:::move --> M15["15. Move to entrance"]:::move
        end
        MA --> MB --> MC
    end

    subgraph TALK["💬 Conversation flow — runs alongside movement"]
        direction LR
        C1["1. DOOR_OPENED"]:::chat --> C2["2. Jetson AI Chat"]:::chat
        C2 --> C3["3. Welcome-home conversation scenario"]:::chat
        C3 --> C4["4. STT / Gemini / TTS"]:::chat --> C5["5. Speaker"]:::chat
    end

    DO --> MOVE
    DO --> TALK

    style MOVE fill:#f7fafd,stroke:#2b6cb8
    style MA fill:#ffffff,stroke:#9db8d9
    style MB fill:#ffffff,stroke:#9db8d9
    style MC fill:#ffffff,stroke:#9db8d9
    style TALK fill:#f4faf5,stroke:#2f8a4c
```

**Key points**

1. The sensor event reaches the server and the robot over MQTT.
2. The robot moves to the entrance using Nav2 path planning.
3. At the same time, AI Chat gives a spoken welcome-home response.

> "Runs alongside movement" in the diagram refers to the announcement spoken as the robot sets
> off. The main welcome-home conversation starts with the backend's `START_CONVERSATION` command
> after the robot arrives at the entrance.

The exact message-level sequence is in C2 of the [architecture slide collection](<docs/architecture/아키텍처 다이어그램.md>),
and the ten failure rules for the welcome-home scenario are in [Welcome-home scenario](<docs/scenario/귀가 환영 시나리오.md>).
The final reference for the message rules shared by all four scenarios is [Scenario contract v1](<docs/mqtt/시나리오 계약 v1.md>),
and the procedure for releasing the robot when a failed scenario locks it (SAFE_STOP) is [Operator scenario cancellation](<docs/scenario/운영자 시나리오 취소.md>). (All in Korean.)

### Medication reminder
https://github.com/user-attachments/assets/449c477d-8919-4814-a0ce-ebe6b529e5bb

BOMI remembers medication times and makes sure they are taken.

### Temperature/humidity alert
https://github.com/user-attachments/assets/5b62d9d2-2dd6-44cf-b145-3ad0d61a088a

BOMI keeps an eye on the environment and checks in first.

### Always-on behavior and extra features

Outside the scenarios, two things run all the time: **warning-sign alerts**, which tell the
guardian about situations that need checking, such as no response or risky utterances, and the
**guardian dashboard** (near-real-time, based on 1-second polling), which provides homecoming,
conversation and care records.

### Following the user
https://github.com/user-attachments/assets/15367ec8-7c80-41e5-96aa-a899e60192fe

BOMI moves along with the older adult at their walking pace.

### Guardian alerts in an emergency
https://github.com/user-attachments/assets/a54a09e6-0212-4bef-98c5-98af125e09f9

<table width="100%">
<tr>
<td width="50%"><img src="https://github.com/user-attachments/assets/2acac68b-442d-43b1-b0fe-b74bbd74da5e" width="100%" alt="Emergency alert screen on the guardian dashboard"></td>
<td width="50%">When BOMI detects an emergency, it sends an alert to the guardian.</td>
</tr>
</table>

## 💻 Web pages

<table>
<tr>
<td align="center"><img src="https://github.com/user-attachments/assets/294e53c3-7643-4c71-96bc-85c538ecf5e0" width="480" alt="Landing page introducing the BOMI service with a 3D robot"><br><sub><b>Service introduction and 3D robot landing page</b></sub></td>
<td align="center"><img src="https://github.com/user-attachments/assets/b1f36a12-81bf-4c78-96fb-e6b3c8cf0aed" width="480" alt="Page explaining how BOMI works, from the wake-word call to moving and talking"><br><sub><b>From the wake-word call to conversation</b></sub></td>
</tr>
<tr>
<td align="center"><img src="https://github.com/user-attachments/assets/3f0939c0-007d-4fc4-9302-fa4ae95093f6" width="480" alt="Page introducing the four care scenarios: call, homecoming, medication and environmental change"><br><sub><b>Call, homecoming, medication and environment scenarios</b></sub></td>
<td align="center"><img src="https://github.com/user-attachments/assets/367a71ac-aa71-4e4c-a724-db22f61faa1e" width="480" alt="Page introducing the roles of the LiDAR, camera, temperature/humidity and door sensors, and microphone and speaker"><br><sub><b>Sensors on the robot and in the home</b></sub></td>
</tr>
</table>

The pages are organized as follows. Data is refreshed by polling the backend REST API every second.

| Route | Page | Contents |
| --- | --- | --- |
| `/` | Landing | Service introduction, including a Three.js 3D robot scene |
| `/dashboard` `/bomi-home` `/confirmation-requests` `/health` `/medications` `/schedules` `/records` `/care-plan` | Guardian one-page view | Four sections on one screen: ① items to confirm (approve or reject facts extracted from the older adult's speech) ② BOMI and the home (robot and occupancy status) ③ medication management ④ schedule management. All eight routes go to the matching section of the same screen |
| `/elder/profile` | Older adult's profile | View and edit basic information and personality |
| `/conversation-preferences` | Conversation topic settings | Manage preferred topics derived from conversation memory |

## 🧩 System architecture

The system runs on three machines. The Raspberry Pi publishes sensor events, the backend on EC2
generates scenarios and issues commands, and the robot processes on the Jetson carry out the
commands and report back. All machine-to-machine communication goes through a single MQTT broker;
only the guardian dashboard uses REST polling.

```mermaid
flowchart TB
    accTitle: Overall architecture of the care robot system
    accDescr: The top row flows left to right from the smart-home sensors to EC2, and the bottom row from the Jetson to the drive hardware; the two rows are connected by an MQTT Command / Event arrow.
    classDef sensor fill:#f8d3af,stroke:#9b4a07
    classDef pi fill:#fff6b6,stroke:#af7e02
    classDef ec2 fill:#c6dcff,stroke:#305bab
    classDef jetson fill:#dbfaad,stroke:#608520
    classDef pico fill:#c3faf5,stroke:#187574
    classDef pdrv fill:#dedaff,stroke:#6631d7
    classDef hw fill:#ffd8f4,stroke:#af3fb9

    subgraph R1[" "]
        direction LR
        subgraph S1["1. Smart-home sensors"]
            DOOR["Door"]:::sensor
            PIR["PIR"]:::sensor
            TH["Temp/humidity"]:::sensor
        end
        subgraph S2["2. Raspberry Pi"]
            Z2M["Zigbee2MQTT"]:::pi
            LM["Local Mosquitto :1883"]:::pi
            TR["Translator"]:::pi
            MB["Mosquitto Bridge"]:::pi
        end
        EM["3. EC2 Mosquitto :8883"]:::ec2
        BE["Backend"]:::ec2
        JR["Jetson AI Chat / Robot"]:::jetson

        DOOR --> S2
        PIR --> S2
        TH --> S2
        S2 -->|"MQTT over TLS"| EM
        EM --> BE
        EM --> JR
    end

    subgraph R2[" "]
        direction LR
        subgraph S4["4. Jetson"]
            subgraph ROS["ROS 2"]
                NAV["Nav2"]:::jetson --> CMD["/cmd_vel"]:::jetson
            end
            subgraph CHAT["AI Chat"]
                STT["STT / LLM"]:::jetson --> TTS["TTS"]:::jetson
            end
            subgraph VIS["Vision"]
                YOLO["YOLO"]:::jetson --> BT["ByteTrack"]:::jetson
            end
        end
        PD["pico_driver"]:::pdrv
        subgraph PICO["Pico"]
            ENC["Encoder"]:::pico ---|"PI control"| IMU["IMU"]:::pico
        end
        MDD["MDD10A"]:::hw
        MOT["4 motors"]:::hw

        CMD --> PD
        PD -->|"USB Serial"| PICO
        PICO -->|"PWM / DIR"| MDD
        MDD --> MOT
    end

    R1 ==>|"MQTT Command / Event"| R2

    style R1 fill:transparent,stroke:transparent
    style R2 fill:transparent,stroke:transparent
```

- **MQTT**: Sensor and robot events, commands and results. The single channel for machine-to-machine communication.
- **REST**: The robot's record and lookup calls, and the guardian dashboard's 1-second polling.
- **UDP**: Two internal paths on the Jetson only: person coordinates from vision (5005) and sound
  direction from the conversation AI (5006) flow into drive control (core).
- **ROS 2**: Localization and autonomous driving (Nav2) inside the robot.

> A slot for real-time streaming (WebSocket) is reserved in the backend docs (`/asyncapi/websocket/`),
> but there is no implementation yet. The dashboard's "real time" is currently polling.

**[Details](<docs/architecture/시스템 개요.md>)** · [All 12 architecture slides](<docs/architecture/아키텍처 다이어그램.md>) (Korean)

### Hardware

Photos of the internal structure and the four-tier layout are in [Robot exterior](#-robot-exterior) at the top of this document.
For wiring and component details, see the [hardware docs](docs/hardware/README.md).

## 🔧 Tech stack

| Area | Technologies |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Three.js |
| Backend | Spring Boot 3.4, Java 17, Gradle, JPA, Flyway, Spring Integration MQTT |
| AI | Python 3.10–3.12, LangGraph conversation runtime, openWakeWord, STT (RTZR) · TTS (Typecast) · LLM (Gemini) |
| Robot | Ubuntu 22.04, ROS 2 Humble, Nav2, SLAM Toolbox, YOLO11n + ByteTrack |
| Data | PostgreSQL 17 (source of truth) · Qdrant (semantic search; off by default, because the 4096-dimension embeddings cannot be indexed with pgvector) |
| IoT / Messaging | Raspberry Pi 5, Eclipse Mosquitto, Zigbee2MQTT |
| Hardware | Jetson Orin Nano, YDLIDAR, camera, IMU, RP2040 Pico |
| Infra | Docker Compose, Jenkins, Nginx |

The definitions of the 19 tables are in the [MVP data model](docs/database/mvp-erd.md), the schema
change procedure and incident records are in the [Flyway guide](<docs/database/Flyway 가이드.md>), and
the behavior verification record for semantic search is in the [RAG runtime audit](<docs/architecture/RAG 런타임 감사.md>).

## 🚀 Getting started

This is the minimal path to run the backend, frontend and broker locally.
The robot and IoT devices need their own ROS 2 and hardware environments; see the
[Robot README](robot/README.md) and [IoT README](iot/README.md).

**Requirements**: Docker and Docker Compose · Node.js 20.19 or later (required by Vite 8) · Java 17

<details>
<summary><b>1. Prepare environment variables</b></summary>

```bash
cp .env.example .env
```

In PowerShell, use `Copy-Item .env.example .env`. Replace the `change-me` values in the copied
`.env` with values for local development.

</details>

<details>
<summary><b>2. Start PostgreSQL and MQTT</b></summary>

```bash
docker compose up -d
docker compose ps
```

**Success signal**: In the `ps` output, the `postgres` and `mosquitto` services show as
`running (healthy)` or `running`.

| Service | Address |
| --- | --- |
| PostgreSQL | `127.0.0.1:5432` |
| MQTT | `localhost:1883` |
| MQTT WebSocket | `localhost:9001` |

</details>

<details>
<summary><b>3. Run the backend</b></summary>

```bash
cd backend
./gradlew bootRun
```

On Windows, use `gradlew.bat bootRun`.
**Success signal**: `http://localhost:8080/api/health` responds, and the log shows the Flyway
migrations being applied and `Started BomiBackendApplication`.

</details>

<details>
<summary><b>4. Run the frontend</b></summary>

```bash
cd frontend
npm ci
npm run dev
```

**Success signal**: The guardian dashboard opens at `http://localhost:5173`.

</details>

> If something goes wrong, check the [hardware integration guide](<docs/scenario/실기 통합 가이드.md>) and each
> line's README. Demo and porting procedures are laid out step by step in [exec/](exec/01-build-deploy.md).

## 📁 Repository layout

| Path | What it does | Stack | Deployment |
| --- | --- | --- | --- |
| [backend/](backend/README.md) | Manages events, scenarios and records. The origin of robot commands | Spring Boot 3.4 · Java 17 | Automatic (Jenkins) |
| [frontend/](frontend/README.md) | Guardian dashboard. Polls the backend REST API every second | React 19 · TypeScript | Automatic (Jenkins) |
| [robot/](robot/README.md) | Driving (ROS 2), conversation AI and vision. Consumes backend commands and reports results | ROS 2 Humble · Python | Manual (Jetson) |
| [iot/](iot/README.md) | Publishes events from the front-door and temperature/humidity sensors | Zigbee2MQTT · Python | Manual (Raspberry Pi) |
| [docs/](docs/) | Architecture, contract, DB and scenario documents | — | — |
| [infra/](infra/README.md) | Compose, Nginx, Mosquitto and Jenkins configuration | Docker | EC2 |
| [ci/](ci/README.md) | Jenkins pipeline definitions per area | — | — |
| [scripts/](scripts/deploy/README.md) | Deployment and CI scripts, plus development and demo helpers | — | — |
| [exec/](exec/01-build-deploy.md) | Four documents on build, deployment and demo procedures | — | — |

The only automatic deployment path is [`ci/Jenkinsfile.integration`](ci/Jenkinsfile.integration), and it covers
only the backend, frontend and MQTT broker on EC2. For the Jetson and Raspberry Pi, CI only verifies the build;
deployment is manual.

## 📚 Documentation

The full guide and suggested reading order are in the [docs guide](docs/README.md). Most documents are in Korean.

- **docs/architecture/** — [System overview](<docs/architecture/시스템 개요.md>) · [Architecture diagrams](<docs/architecture/아키텍처 다이어그램.md>) · [RAG runtime audit](<docs/architecture/RAG 런타임 감사.md>)
- **docs/mqtt/** — [Scenario contract v1](<docs/mqtt/시나리오 계약 v1.md>) · [Topic conventions](<docs/mqtt/토픽 규약.md>) · [MQTT contract made easy](<docs/mqtt/MQTT 계약 쉽게 이해하기.md>)
- **docs/scenario/** — [Welcome-home scenario](<docs/scenario/귀가 환영 시나리오.md>) · [Hardware integration guide](<docs/scenario/실기 통합 가이드.md>) · [Operator scenario cancellation](<docs/scenario/운영자 시나리오 취소.md>) · [Local E2E verification report](<docs/scenario/로컬 E2E 검증 보고.md>)
- **docs/database/** — [MVP data model](docs/database/mvp-erd.md) · [Database](docs/database/README.md) · [Flyway guide](<docs/database/Flyway 가이드.md>) · [Onboarding environment design](<docs/database/온보딩 환경 설계.md>) · [Question set v1](docs/database/onboarding-question-set-v1.json) · [Column definitions guide](docs/database/column-definition/README.md)
- **docs/carebot/** — [Progress](<docs/carebot/진행 상황.md>) · [Code reading order](<docs/carebot/코드 읽는 순서.md>) · [Concepts and design decisions](<docs/carebot/개념과 설계 판단.md>) · [Cross-reference table](<docs/carebot/대조표.md>) · [Verification procedure](<docs/carebot/검증 절차.md>) · [Local personalization check](<docs/carebot/개인화 로컬 점검.html>)
- **docs/natural-conversation/** — [Current structure audit](<docs/natural-conversation/현재 구조 감사.md>) · [Implementation plan](<docs/natural-conversation/구현 계획.md>) · [Target structure](<docs/natural-conversation/목표 구조.md>)
- **docs/hardware/** — [Hardware configuration](docs/hardware/README.md) · [Audio echo and barge-in verification](<docs/hardware/오디오 에코 바지인 검증.md>)
- **docs/design/** — [Care robot design](<docs/design/돌봄봇 설계.md>)
- **docs/api/** — [API and message contracts](docs/api/README.md)
- **docs/meeting/** — [Meeting notes conventions](docs/meeting/README.md)
- **exec/** — [Build and deployment](exec/01-build-deploy.md) · [External services](exec/02-external-services.md) · [DB dump](exec/03-database-dump.md) · [Demo scenario](exec/04-demo-scenario.md)
- **Per-line READMEs** — [Frontend](frontend/README.md) · [Backend](backend/README.md) · [Robot](robot/README.md) · [IoT](iot/README.md)

The production deployment also ships three browser-based tools, all behind Nginx Basic
authentication: the operator console `/operator-console/`, the DB viewer `/db-viewer/` and the
waypoint editor `/waypoint-editor/`. The API documentation entry point is `/docs/` (Swagger UI and MQTT AsyncAPI).

## 👥 Team

BOMI is a **7-person team project**. We split the work across AI, Backend, Frontend, Robot, IoT
and Infra, and integrated real hardware and services so that they run as a single scenario.

<p align="center">
  <img src="docs/assets/팀 사진.jpg" width="760" alt="The seven BOMI team members with the BOMI robot">
</p>


<!-- Placeholder for the team to fill in a table of names, lines and main contributions. -->

<table align="center">
  <tr>
    <td align="center" width="200">
      <a href="https://github.com/K00-yjyj">
        <img src="https://github.com/K00-yjyj.png" width="100" height="100"><br>
        <b>구윤지</b>
      </a>
      <br>
      <sub>Vision AI</sub>
    </td>
    <td align="center" width="200">
      <a href="https://github.com/Seol-Munhyeok">
        <img src="https://github.com/Seol-Munhyeok.png" width="100" height="100"><br>
        <b>설문혁</b>
      </a>
      <br>
      <sub>Backend · Infra · Frontend</sub>
    </td>
    <td align="center" width="200">
      <a href="https://github.com/thisis-joe">
        <img src="https://github.com/thisis-joe.png" width="100" height="100"><br>
        <b>우동균</b>
      </a>
      <br>
      <sub>Backend · Chat AI</sub>
    </td>
    <td align="center" width="200">
      <a href="https://github.com/masihe">
        <img src="https://github.com/masihe.png" width="100" height="100"><br>
        <b>김용석</b>
      </a>
      <br>
      <sub>Vision AI</sub>
    </td>
  </tr>
</table>

<!-- Front row: left → right -->
<table align="center">
  <tr>
    <td align="center" width="200">
      <a href="https://github.com/sherry-107">
        <img src="https://github.com/sherry-107.png" width="100" height="100"><br>
        <b>차서영</b>
      </a>
      <br>
      <sub>Chat AI</sub>
    </td>
    <td align="center" width="200">
      <a href="https://github.com/givesilverstick">
        <img src="https://github.com/givesilverstick.png" width="100" height="100"><br>
        <b>조은채</b>
      </a>
      <br>
      <sub>Robot</sub>
    </td>
    <td align="center" width="200">
      <a href="https://github.com/hyeonnkang">
        <img src="https://github.com/hyeonnkang.png" width="100" height="100"><br>
        <b>강현</b>
      </a>
      <br>
      <sub>Robot</sub>
    </td>
  </tr>
</table>

## 🤝 Collaboration rules

- `main`: stable version that can be demoed and deployed
- `<line>-main` / `<line>-develop`: there are four lines, `ai` / `be` / `fe` / `robot`, and each
  line has its own pair of integration branches
- Work branches: follow the format already dominant in your line (path style
  `be/feat/S15P11E102-257-…` or Korean-slug style `S15P11E102-295-ai-…`)

For the detailed development and review rules, see [CONTRIBUTING.md](CONTRIBUTING.md) (Korean).

## 🔒 Security

Passwords, API keys, MQTT credentials, SSH private keys and device network settings are never
committed to the repository. Use `.env.example` and `*.example.yaml` instead of real settings.

## 📜 Terms of use

This repository is a project deliverable of the 15th cohort of SSAFY (Samsung Software & AI
Academy for Youth). The license policy has not been decided yet; until it is, use of the code and
documents follows the team's and SSAFY's rules. Making the repository public does not by itself
grant permission to freely use, modify or redistribute it.
