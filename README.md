# HISSA — Voice-first shared ration companion

A Round 2 prototype for **India Runs on Voice** (Build for *Bharat*), the Scaler × Wispr hackathon. HISSA extends the original idea: a worker and family members in different locations can speak in their preferred language to maintain a shared household record of ration collections and understand the difference between family-reported quantities and available official records.

> **Prototype boundary:** This application uses a small, illustrative household entitlement and simulated ePoS transactions. It is not connected to ONORC, Mera Ration, Aadhaar, a state PDS system, or any government API. A mismatch is a prompt to verify, not proof of wrongdoing.

## Core end-to-end flow

1. Choose the household member and speaking language.
2. Speak a collection, for example: `मैंने आज सूरत में 8 किलो चावल लिया है` — or several items at once: `I collected 15 kgs of rice and 5 kgs of wheat today`.
3. HISSA extracts member, every grain with its own quantity, date and location, then reads all interpreted values back in one confirmation.
4. The user confirms before the entry is saved as **family-reported**; every item in the collection is saved together, or none are.
5. HISSA compares the report with a matching simulated official record, if one exists.
6. Ask how much ration remains. HISSA explains the official-demo balance separately from the balance calculated from family reports.

## Languages in this prototype

- Hindi (`hi-IN` browser speech-recognition locale)
- Bhojpuri (uses Hindi speech recognition locale; recognises a small set of Bhojpuri phrases and returns Bhojpuri-style responses)
- Marathi (`mr-IN`)
- English (`en-IN`)

Spoken replies are always written in the selected language (Hindi, Bhojpuri and Marathi replies contain no Latin text, because Indic voices skip Latin words and read only the digits). If the device has no `mr-IN` voice, HISSA reads Marathi with a Hindi voice, says numbers in Marathi, and shows a notice. If no Hindi or Marathi voice exists at all, the reply stays on screen and HISSA says that it cannot read it aloud, instead of speaking only the numbers. Installing a Marathi voice (for example in Windows *Settings → Time & language → Speech*, or using Microsoft Edge's online Marathi voice) gives fully native Marathi speech.

This is a hackathon prototype, not a fully trained accent-robust speech model. Browser recognition availability and language quality vary by browser, operating system, microphone and network. The text fallback keeps the complete application flow testable if recognition is unavailable.

## Start with Docker

Requirements: Docker Desktop or Docker Engine with the Compose plugin.

```bash
git clone https://github.com/umarmohd64/hissa-voice-companion.git
cd hissa-voice-companion
docker compose up --build
```

Open **http://localhost:8000**. The main screen and demo data start without API keys or external model credentials. The SQLite database is stored in a named Docker volume.

To stop:

```bash
docker compose down
```

To remove the persisted demo database as well:

```bash
docker compose down -v
```

## Run locally without Docker

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

On Windows PowerShell, set the database path before starting:

```powershell
$env:HISSA_DB_PATH = "data/hissa.db"
uvicorn app.main:app --reload
```

On macOS/Linux:

```bash
export HISSA_DB_PATH="data/hissa.db"
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000**.

## Test the core flow

Use a Chromium-based browser such as a recent Chrome or Edge and allow microphone access. SpeechRecognition is not consistently supported by all browsers; if it is unavailable, use the text command box or the example commands.

**Suggested demo sequence:**

1. Select Ramesh / Hindi.
2. Say: `मैंने आज सूरत में 8 किलो चावल लिया है`.
3. Confirm the draft. The app compares the 8 kg family report with a 10 kg simulated official record for Surat and flags a 2 kg difference for verification.
4. Select Sita / Bhojpuri.
5. Ask: `हमार परिवार के कतना राशन बाकी बा?`.
6. HISSA reads two different views: the official-demo balance and the family-reported balance. The two are not represented as the same thing.
7. Use **Reset demo** to clear family-reported entries and repeat the flow.

## API endpoints

- `GET /api/health` — health check.
- `GET /api/state` — household, balances and separate transaction ledgers.
- `POST /api/command` — interpret one transcript. Collection intents return a draft; they are not saved automatically.
- `POST /api/confirm` — save a user-confirmed family-reported collection and compare it with demo records.
- `POST /api/reset` — clear family-reported demo entries while retaining official demo entries.

Interactive API docs are available at **http://localhost:8000/docs**.

## Architecture and dependencies

- **Frontend:** HTML, CSS and vanilla JavaScript. The browser Web Speech API is used for speech recognition and speech synthesis when supported.
- **Backend:** Python + FastAPI.
- **Persistence:** SQLite.
- **Intent handling:** deterministic, transparent phrase/quantity matching. No external LLM or speech API key is required for startup or the demo's text flow.
- **Container:** Docker Compose.

SpeechRecognition is a browser capability with limited availability. Some browsers use a remote recognition service, so voice recognition can require a network connection and may process audio outside this app. HISSA does not record or store raw audio. The backend stores only the confirmed transcript and structured demo entry. Do not enter real Aadhaar numbers, ration-card numbers, or sensitive personal information in this prototype.

## Project structure

```text
hissa-round2/
├── app/
│   ├── main.py
│   ├── database.py
│   ├── voice_engine.py
│   └── static/
│       ├── index.html
│       ├── logo.svg
│       ├── styles.css
│       └── app.js
├── tests/
│   └── test_voice_engine.py
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Current limitations and next steps

- Entitlements and ePoS transactions are synthetic demo fixtures, not real household entitlements.
- Voice recognition quality depends on browser support and available regional-language voices. Bhojpuri uses a Hindi locale fallback in this prototype.
- Official-data comparison is a simple same-household, commodity, location and date-window match. It is not a production reconciliation algorithm.
- A real launch would require consent-led research with migrant households, accessibility testing, state-specific PDS integration agreements, strong identity and household-member permissions, secure data retention policies, audit trails and human-supported grievance pathways.

## Tests

```bash
pip install pytest httpx
pytest -q
```

---

Built for India Runs on Voice · Build for *Bharat* · Project: HISSA · Theme: Civic Services
