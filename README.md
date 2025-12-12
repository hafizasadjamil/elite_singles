# EliteSingles Automation System

This repository contains a **production-ready automation system** for EliteSingles, built using **Python, Playwright, and NST Browser**, with **WebSocket-based orchestration**.
The system is designed to be deployed and run by the client in their own environment (where EliteSingles access is allowed).

The service acts as an **automation worker** that receives commands via WebSockets, performs browser automation, and sends results/events back to a consuming backend.

---

## Key Features

* Automated account creation
* Profile editing automation
* Intelligent swiping logic
* Prospect data scraping
* Message monitoring and fast message sending
* WebSocket-based command & event handling
* Modular, scalable architecture
* NST Browser support (Docker-based)
* Production logging and screenshots

---

## Technology Stack

* **Python 3.10+**
* **Playwright (async)**
* **NST Browser (browserless via Docker)**
* **WebSockets**
* **Modular Python architecture**
* **Kubernetes-ready design**

---

## Repository Structure

```
src/
├── core/
│   ├── logger.py              # Session logs & screenshots
│   ├── device_manager.py      # Browser / Playwright handling
│   ├── state_store.py         # Runtime state store
│   ├── ws_profile_server.py   # Incoming WebSocket server (8001)
│   ├── ws_consuming_client.py # Outgoing WebSocket client (8002)
│
├── profile_creation/          # Account creation automation
├── profile_editing/           # Profile editing automation
├── swiping/                   # Swiping logic
├── prospect_info/             # Prospect scraping
├── messaging/                 # Messaging & monitoring
│
└── main.py                    # Application entry point
```

---

## Prerequisites

### Required

* Python **3.10 or newer**
* Docker Desktop
* Git

### Optional

* External database (PostgreSQL, etc.)
* Kubernetes cluster (for scale deployment)

---

## NST Browser Setup (Required)

This project uses **NST Browser** instead of a local Chromium instance to ensure stability and scalability.

### Start NST Browser using Docker

From any terminal:

```bash
docker run -d \
  --name nst-browser \
  -p 3000:3000 \
  -e CONNECTION_TIMEOUT=60000 \
  -e MAX_CONCURRENT_SESSIONS=10 \
  nstbrowser/browserless:latest
```

Verify that it is running:

```bash
docker ps
```

NST Browser must be accessible at:

```
ws://localhost:3000
```

---

## Python Environment Setup

### 1. Create virtual environment

```bash
python -m venv venv
```

### 2. Activate virtual environment

**Windows (PowerShell)**

```powershell
.\venv\Scripts\activate
```

**Linux / macOS**

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set PYTHONPATH

**Windows (PowerShell)**

```powershell
$env:PYTHONPATH="src"
```

**Linux / macOS**

```bash
export PYTHONPATH=src
```

---

## Environment Configuration

Create a `.env` file in the project root if not already present:

```env
# NST Browser
NST_BROWSER_URL=ws://localhost:3000

# WebSocket endpoints
PROFILE_DATA_WS_URL=ws://localhost:8001
CONSUMING_APPS_WS_URL=ws://localhost:8002

# Development
DEV_MODE=false
```

---

## Running the Application

Start the automation service:

```bash
python src/main.py
```

Expected output:

```
✅ main.py started
INFO: WebSocket server listening on ws://localhost:8001
```

---

## WebSocket Interfaces

### Incoming Commands (Server)

The automation service listens for commands on:

```
ws://localhost:8001
```

Supported command types:

* `createAccount`
* `setProfile`
* `startSwiping`
* `sendMessage`
* `startMessageMonitor`
* `stopMessageMonitor`

Example payload:

```json
{
  "type": "createAccount",
  "request_id": "req-1",
  "payload": {
    "profile_id": "profile-1",
    "email": "user@example.com",
    "password": "Password123!",
    "name": "Test User",
    "age": 29
  }
}
```

---

### Outgoing Events (Client)

The service connects outward to:

```
ws://localhost:8002
```

This endpoint is expected to be provided by the client’s backend.
The automation service sends:

* Acknowledgements (ACK)
* Errors
* Chat messages
* Prospect data
* Status updates

If the consuming service is not running, the client will retry automatically.

---

## Logs and Screenshots

For every profile session, logs and screenshots are saved automatically:

```
logs/
└── profile_id/
    └── session_id/
        ├── actions.jsonl
        └── screenshots/
```

This includes:

* Step-by-step action logs
* Error logs
* Screenshots on failures or checkpoints

---

## Scalability Notes

* One NST Browser instance per node
* Multiple tabs per browser instance
* Stateless orchestration
* Designed to support **30+ concurrent profiles**
* Kubernetes-ready architecture

---

## Important Notes

* The system must be deployed in a region/IP where EliteSingles is accessible.
* CAPTCHA and verification handling is supported via a state-transfer mechanism.
* VPN / proxy configuration is expected to be handled externally by the deployment environment.
* This repository contains **automation logic only**, not proxy or VPN infrastructure.

---

## Status

* ✔ Production-ready
* ✔ Client-deployable
* ✔ Modular and maintainable
* ✔ Scalable design

---



