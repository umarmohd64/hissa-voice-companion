# HISSA — Voice-first shared ration companion

Built for **India Runs on Voice** (Build for *Bharat*), the Scaler × Wispr hackathon. Round 3 build.

Millions of migrant workers collect subsidised grain far from home, while the family back in the village needs to know what was taken and what is left. HISSA lets a worker and family members **speak in their own language** to keep one shared household ration record, and shows the gap between what the family reports and what the shop's records show.

> **Prototype boundary:** entitlements and ePoS "official" records are simulated. HISSA is not connected to ONORC, Mera Ration, Aadhaar or any state PDS system. A mismatch is a prompt to verify, never proof of wrongdoing.

## What it does

- **Speak or type a collection** in 8 languages. Several items at once work: `I collected 15 kg rice and 5 kg wheat today`. HISSA reads everything back and saves only after you confirm (tap, or say yes/no in hands-free mode).
- **Corrections and undo by voice**: "no, it was 12 kg", "undo the last one". Soft-deleted entries stay in an audit trail.
- **Ask anything**: how much is left, what was reported this month, what the shop recorded, how entitlement works, what to do if the shop refuses.
- **A real conversation, not single commands**: HISSA remembers the chat, so "and wheat?" or "what about Sita?" works. The AI answers questions about your own ledger ("how much rice did Sita collect last month?") from the household's actual records.
- **Never stuck on small talk or sums**: "how are you", "who are you", "what is 15 plus 5", "what is 18 percent of 250" are answered instantly, offline, in your language. General questions go to the AI when a key is set. Off-topic answers always end with a polite pointer back to rations.
- **Entitlement engine**: AAY (35 kg per household) or PHH (5 kg per person) quotas, split into rice and wheat, per month.
- **Reconciliation**: every family report is matched one-to-one with the shop's record (same grain, place, within 2 days) and marked *matched*, *differs* or *awaiting*, with a 6-month trend and an insight when one place is repeatedly short.
- **Safe to collect**: remaining quota is calculated from whichever is higher, official or reported, so families do not over-collect.
- **Shared households with live sync**: create a household, share a join code or link, and every family member's phone updates within seconds.
- **Grievance pack**: a ready-to-send complaint summary with evidence, plus helpline numbers (1967, IVRS 14457, WhatsApp 9868200445), and CSV export.
- **Everything works by voice, not just ration entries**:
  - *Family:* "add a member Priya in Pune" (asks for any missing detail), "switch to Sita", "speak in Marathi".
  - *Help:* "call the helpline" (asks first, then dials 1967 or the IVRS line), "send my complaint on WhatsApp", "what is our household code", "share the invite link".
  - *Account:* "set rice quota to 30", "reset my entries", "download my ledger".
  - *Display:* "dark mode", "make the text bigger", "turn off hands-free", "mute".
  - *Before you have a household:* the welcome screen has a mic. Say "try the demo", "join HISSA 2 0 4 8", or "create a household" and answer a few spoken questions.
  - A floating mic on every screen means you never have to go back to the Talk tab.
  - Anything with a real effect (adding a member, calling, sending, clearing, changing the share) shows a confirmation card and waits for "yes" or "no". Typing and tapping still work everywhere.
- **Accessible by design**: large touch targets, adjustable text size, light/dark themes, screen-reader labels, reduced-motion support, hands-free mode.

### Languages

English, Hindi, Marathi, Bhojpuri, Gujarati, Bengali, Tamil, Telugu. English, Hindi and Marathi are fully translated; Gujarati, Bengali, Tamil and Telugu cover the core flow and are labelled **beta** in the app (not yet reviewed by native speakers). Bhojpuri uses Hindi speech recognition and the Hindi interface.

## Works without any key

HISSA starts, shows its main screen and runs its whole voice flow **with no API key and no `.env` file**.

| Layer | No key | With optional free key |
|---|---|---|
| Understanding | Deterministic multilingual parser (numbers, grains, dates, places, intents), plus offline small talk and a safe calculator. All numbers and money-critical logic always go through it. | A free LLM (Groq Qwen, then gpt-oss, then Gemini) handles open phrasing, follow-ups, ledger questions and general questions, with the household data and chat history as context. |
| Speech-to-text | Browser SpeechRecognition (Chrome/Edge) | **AI first**: Groq Whisper large-v3 (then turbo, then Gemini audio) records in the browser and transcribes far more accurately in Indian languages; the browser recogniser is the automatic backup |
| Speech output | Natural neural voices from the server (`edge-tts`, no key), falling back to the device voice | same |
| Failure handling | Circuit breakers and caches per provider; any AI failure silently falls back to the rules | same |

**AI guardrails.** The AI never decides numbers on its own. Its answer is accepted only if every quantity and every grain it returns appears in what the user actually said; otherwise it is discarded. Answers containing links or unknown values are rejected, and every entry still needs explicit confirmation. Reply text comes from templates, so figures cannot be hallucinated.

### Optional free keys

Copy `.env.example` to `.env` and add either key (both have free tiers; do not enable billing and nothing can be charged). `.env` is gitignored and is read automatically by Docker Compose and by a local `uvicorn` run:

- Groq: <https://console.groq.com/keys>
- Gemini: <https://aistudio.google.com/apikey>

**Free-tier limits are handled.** Groq limits each model to roughly 7,000-8,000 tokens a minute. HISSA keeps prompts small, only calls the AI when the rules are not enough, rolls over to the second Groq model (it has its own quota), then to Gemini, and enforces an 11-second ceiling so a conversation never hangs. If every AI is busy the user hears a friendly "try again in a few seconds" and the rules-based features keep working.

## Start with Docker

```bash
git clone https://github.com/umarmohd64/hissa-voice-companion.git
cd hissa-voice-companion
docker compose up --build
```

Open **http://localhost:8000**. Data is kept in a Docker volume. To stop: `docker compose down` (add `-v` to wipe data).

## Run locally without Docker

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

```powershell
$env:HISSA_DB_PATH = "data/hissa.db"   # PowerShell
uvicorn app.main:app --reload
```

```bash
export HISSA_DB_PATH="data/hissa.db"   # macOS/Linux
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000**. Use Chrome or Edge and allow the microphone for voice; every voice action also works by typing.

## Try it (2 minutes)

1. Open the app and choose **Try the demo family** (`HISSA-2048`).
2. Say or type `I collected 15 kg rice and 5 kg wheat today` and confirm. The rings update.
3. Switch the language to Hindi or Marathi and say `मैंने आज सूरत में 8 किलो चावल लिया`.
4. Ask `How much is left?` and `What should I do if the shop refuses?`.
5. In **Family**, play the shop's ePoS machine to add an official record and watch matched/differs change; open the grievance summary from the insight card.
6. Open the app in a second browser, join with the household code, and watch changes sync live.
7. **Reset my entries** (in the Family tab, demo household) clears the entries you made.

## API

All household routes are under `/api/households/{code}`. Interactive docs: `/docs`.

| Route | Purpose |
|---|---|
| `GET /api/health`, `GET /api/config` | Status, which AI/voice features are active, languages |
| `POST /api/households`, `POST /api/households/join` | Create or join a household |
| `GET .../state`, `GET .../version` | Full state; cheap version for live-sync polling |
| `POST .../members`, `PUT .../entitlements` | Family members and quota |
| `POST .../command`, `POST .../confirm` | Interpret an utterance; save a confirmed draft |
| `POST .../undo`, `POST .../reset` | Undo last entry; reset demo |
| `POST .../official` | Demo tool: simulate a shop record |
| `GET .../grievance`, `GET .../export.csv` | Complaint summary; CSV export |
| `POST /api/welcome/command` | Spoken onboarding before a household exists |
| `POST /api/stt`, `POST /api/tts` | Server speech-to-text (AI) and neural TTS |

Inputs are validated and rate-limited; quantities are capped, and every write is transactional.

## Architecture

```text
app/
├── main.py      FastAPI routes, rate limits, error handling
├── dialog.py    Conversation logic: pending yes/no/revision, slot-filling, rules-first then AI
├── rules.py     Deterministic multilingual parser (the money-critical path)
├── ai.py        Optional Groq/Gemini LLM + Whisper STT, model chain, circuit breakers, cache, guardrails
├── chat.py      Offline small talk and safe arithmetic (no AI needed)
├── commands.py  Voice commands for the whole app (members, helpline, language, quota, settings) in 8 languages
├── welcome.py   Spoken onboarding: demo, join by code, create a household
├── tts.py       Neural TTS with cache and fail-soft fallback
├── store.py     SQLite ledger: households, entitlements, reconcile, insights, undo, grievance, CSV
├── langs.py     8-language reply templates and name tables
├── kb.py        Curated help notes and helpline numbers
├── config.py    Environment settings
└── static/      Vanilla JS/CSS UI (index.html, styles.css, js/app|voice|views|i18n|api, self-hosted fonts)
tests/           204 tests: parser, languages, ledger, API, AI guardrails, chat and maths, frontend assets
```

- **Frontend:** HTML, CSS and vanilla JavaScript, no build step, no CDN (fonts are self-hosted), works offline once loaded.
- **Backend:** Python + FastAPI. **Persistence:** SQLite. **Container:** Docker Compose with a healthcheck.

## Privacy

HISSA does not store audio. With a Groq or Gemini key set, each spoken sentence is sent to that provider for transcription, and typed or spoken questions plus a short summary of the household ledger are sent for answering; without a key nothing leaves the server except neural-voice text, and the browser recogniser may use the browser vendor's speech service. Stored data is the confirmed transcript and structured entry. Do not enter real Aadhaar or ration-card numbers in this prototype.

## Honest limitations

- Entitlements and shop records are synthetic. A real launch needs state PDS integration agreements, consent-led research with migrant households, strong identity and permissions, audit trails and human-supported grievance paths.
- Speech quality depends on the browser, microphone and network. Marathi uses an online neural voice when available, otherwise a Hindi device voice, with an on-screen notice.
- Gujarati, Bengali, Tamil and Telugu translations are beta. Bhojpuri speech recognition uses Hindi.
- Groq (speech and chat) was tested live from the browser in English, Hindi, Marathi, Gujarati, Bengali, Tamil and Telugu using synthesized speech; real accents, noisy rooms and real microphones may differ. The Gemini fallback follows Google's documented API but could not be exercised from the development network. Provider quotas and model names can change; they are configurable in `.env`.
- `edge-tts` is an unofficial Microsoft endpoint; if it is blocked, HISSA uses the device voice.

## Tests

```bash
pip install -r requirements.txt pytest
pytest -q
```

---

Built for India Runs on Voice · Build for *Bharat* · Project: HISSA · Theme: Civic Services
