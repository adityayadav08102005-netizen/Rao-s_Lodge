# 🏠 Aman Lodge

**AI Lodge Tenant Management System** for lodges in Patna.

It handles the daily problems residents and owners face: disputed deposits and electricity bills, unrecorded cash, unsafe entry, ignored complaints and misused ID documents.

![Python](https://img.shields.io/badge/Python-3.11+-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688) ![MongoDB](https://img.shields.io/badge/MongoDB-database-47A248) ![Ollama](https://img.shields.io/badge/Ollama-local%20AI-black)

## Contents

1. [Problems and solutions](#-problems-and-solutions)
2. [Roles](#-roles)
3. [Feature status](#-feature-status)
4. [Architecture](#-architecture)
5. [Key flows](#-key-flows)
6. [AI design](#-ai-design)
7. [Data model](#-data-model)
8. [API](#-api)
9. [Project structure](#-project-structure)
10. [Setup](#-setup)
11. [Security and privacy](#-security-and-privacy)
12. [Troubleshooting](#-troubleshooting)
13. [Limitations and roadmap](#-limitations-and-roadmap)

## 🎯 Problems and solutions

| Problem | Solution |
|---|---|
| Deposit disputes | Itemised deductions that the resident can dispute |
| Unclear electricity bills | Meter photo, units, rate and share shown to each resident |
| Cash with no proof | Numbered receipt for every payment |
| Overcrowded rooms | Bed limit enforced by the database update |
| Staff entering rooms | Resident must allow or deny each request |
| Complaints ignored | Deadlines and hourly escalation |
| Resident does not return | Overdue list and written notice before any action |

## 👥 Roles

```mermaid
flowchart LR
    R([Tenant]) --> R1[View dues and receipts]
    R --> R2[Raise complaints and reports]
    R --> R3[Allow or deny room entry]
    R --> R4[Late pass, emergency, assistant]
    W([Warden]) --> W1[Allocate beds]
    W --> W2[Record payments and meter readings]
    W --> W3[Handle tickets, visitors, late passes]
    O([Owner]) --> O1[Everything a warden does]
    O --> O2[Add and verify rooms]
    O --> O3[Notices, deductions, broadcast]
    T([Trusted contact]) -. screen not built .-> T1[Reports about staff or owner]
```

## ✅ Feature status

| Area | Feature | Status |
|---|---|---|
| Billing | Payments, receipts, electricity split, deductions | ✅ |
| Listing | Rooms, verification, bed limit, allocation | ✅ |
| Access | Entry approval, visitors, late passes | ✅ |
| Safety | Incidents, emergency alert to staff | ✅ |
| Maintenance | Tickets and water schedule | ✅ |
| Tenancy | Notices, broadcast, absence tracking | ✅ |
| AI | Lodge assistant | ✅ |
| AI | Complaint sorting | ⚠️ Saved, not shown on screen |
| AI | Meter reading from photo | ⬜ Not connected |
| Safety | Trusted contact screen | ⬜ Not built |
| Safety | SMS to guardian | ⬜ Not built |

## 🏗 Architecture

```mermaid
flowchart TB
    subgraph Client["🖥 Client: HTML, CSS, vanilla JS"]
        P[index, resident, staff pages]
    end
    subgraph Server["⚙ FastAPI server"]
        direction TB
        RT[Routes: login, roles, validation]
        SV[Services: business rules]
        AI[AI layer: suggestions only]
        RT --> SV --> AI
    end
    DB[(MongoDB)]
    FA[(FAISS files)]
    OL[[Ollama]]
    P -- "fetch / JSON" --> RT
    SV --> DB
    AI --> FA
    AI --> OL
    SC[⏰ Scheduler] --> DB
```

**Rules**

1. The client only displays pages and calls the server.
2. Routes call services and never query the database.
3. Only services use MongoDB.
4. The AI layer never saves business data.

## 🔄 Key flows

### Login

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser
    participant A as Auth route
    participant S as Auth service
    participant D as MongoDB
    U->>C: Phone and password
    C->>A: POST /auth/login
    A->>S: login()
    S->>D: Find user, check scrypt hash
    S->>D: Save hashed session token (12 hours)
    S-->>C: token, role, name
    C->>C: Open resident or staff page
```

### Bed allocation

```mermaid
flowchart TD
    A[Staff submits form] --> B{Phone belongs to staff?}
    B -- Yes --> X[Reject]
    B -- No --> C{Already has a room?}
    C -- Yes --> X
    C -- No --> D{Room verified and has a free bed?}
    D -- No --> X
    D -- Yes --> E[Take the bed in one atomic update]
    E --> F{Existing account?}
    F -- No --> G[Create account and temporary password]
    F -- Yes --> H[Create tenancy and deposit]
    G --> H
```

### Electricity bill

```mermaid
sequenceDiagram
    actor W as Warden
    participant B as Billing service
    participant D as MongoDB
    W->>B: Room, month, reading, rate, photo
    B->>D: Get previous reading
    Note over B: units = new - previous
    Note over B: share = units × rate ÷ residents
    B->>D: Save reading and one bill per resident
    D-->>W: Saved
```

The first reading of a room only sets the starting point.

### Incident routing

```mermaid
flowchart LR
    I[Tenant report] --> Q{Against staff or owner?}
    Q -- Yes --> T[Trusted contact only]
    Q -- No --> W[Warden and owner]
```

### Complaint life cycle

```mermaid
stateDiagram-v2
    [*] --> open: Tenant raises
    open --> in_progress: Staff starts
    in_progress --> resolved: Staff resolves
    resolved --> closed: Tenant confirms
    closed --> [*]
```

| Category | Deadline |
|---|---|
| Water | 6 hours |
| Other | 48 hours |
| Pest | 72 hours |

### Tenant who does not return

```mermaid
stateDiagram-v2
    [*] --> Away: Tenant saves return date
    Away --> Returned: Tenant taps I have returned
    Away --> Overdue: Date passes
    Overdue --> Notice: Owner sends written notice
    Notice --> Returned: Tenant comes back
    Notice --> Closed: 30 days AND written surrender or court order
```

> ⚖ The app never removes a tenant by itself. Do not lock a room or move belongings without legal advice.

### Scheduled jobs (Indian time)

| Job | When |
|---|---|
| Create rent bills | 1st of the month, 00:05 |
| Save rent reminders | 5th of the month, 09:00 |
| Escalate overdue tickets | Every hour |

Jobs run only while the server is running. Reminders and escalations are stored but have no screen yet.

## 🤖 AI design

```mermaid
flowchart LR
    subgraph Indexing["At server start"]
        F[Rules and agreements] --> C[Chunks of about 400 tokens] --> E[multilingual e5] --> V[(FAISS)]
    end
    subgraph Asking["When a user asks"]
        Q[Question] --> S[Search] --> O{Public or own document?}
        O -- Yes --> P[Prompt with top 4 chunks]
        R[Own billing records] --> P
        P --> L[[Ollama, temperature 0.1]] --> A[Answer]
    end
    V --> S
```

- Everything runs on your computer.
- Another tenant’s documents are filtered out before the model sees anything.
- ID documents are never indexed.
- A small model can be wrong. Trust the figures on the page.

## 🗃 Data model

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : has
    USERS ||--o{ TENANCIES : lives
    ROOMS ||--o{ TENANCIES : holds
    ROOMS ||--o{ METER_READINGS : records
    TENANCIES ||--o{ BILLS : owes
    TENANCIES ||--o{ PAYMENTS : pays
    TENANCIES ||--o{ DEPOSITS : holds
    TENANCIES ||--o{ DEDUCTIONS : charged
    TENANCIES ||--o{ ABSENCES : reports
    ROOMS ||--o{ TICKETS : about
    USERS ||--o{ INCIDENTS : reports
    USERS ||--o{ EMERGENCIES : sends
    USERS ||--o{ DOCUMENTS : owns
    ROOMS ||--o{ ENTRY_REQUESTS : receives
```

Other collections: `late_passes`, `access_logs`, `cameras`, `schedules`, `notifications`, `deletion_requests`, `counters`.

## 🔌 API

Interactive docs: `http://localhost:8000/docs`

| Method | Endpoint | Who |
|---|---|---|
| POST | `/auth/login`, `/auth/logout` | Everyone |
| GET | `/billing/me` | Tenant |
| POST | `/billing/payments`, `/billing/meter-readings` | Staff |
| POST | `/billing/deductions` | Owner |
| POST | `/billing/deductions/{id}/dispute` | Tenant |
| GET | `/listing/rooms` | Staff |
| POST | `/listing/rooms`, `/listing/rooms/{id}/verify` | Owner |
| POST | `/listing/allocations` | Staff |
| GET | `/tenancy/residents`, `/tenancy/absences` | Staff |
| GET | `/tenancy/me`, `/tenancy/agreement` | Tenant |
| GET | `/tenancy/notices` | Logged in |
| POST | `/tenancy/notices`, `/tenancy/notices/broadcast` | Owner |
| POST | `/tenancy/absence`, `/tenancy/absence/return` | Tenant |
| POST | `/tenancy/absences/{id}/notice`, `/tenancy/absences/{id}/close` | Owner |
| POST | `/tenancy/id-deletion-request` | Tenant |
| GET | `/access/me` | Tenant |
| POST | `/access/entry-requests`, `/access/visitors` | Staff |
| POST | `/access/entry-requests/{id}/decision` | Tenant |
| GET | `/access/late-passes` | Staff |
| POST | `/access/late-passes` | Tenant |
| POST | `/access/late-passes/{id}/decision` | Staff |
| GET | `/safety/incidents`, `/safety/cameras` | Logged in |
| POST | `/safety/incidents`, `/safety/emergency` | Tenant |
| PATCH | `/safety/incidents/{id}` | Staff |
| GET | `/safety/emergencies` | Staff |
| POST | `/safety/emergencies/{id}/acknowledge` | Staff |
| GET | `/maintenance/tickets`, `/maintenance/water-schedule` | Logged in |
| POST | `/maintenance/tickets` | Tenant |
| PATCH | `/maintenance/tickets/{id}` | Staff, or tenant to close |
| POST | `/chat` | Logged in |

## 📁 Project structure

```
aman_lodge/
├── client/
│   ├── index.html, resident.html, staff.html
│   ├── css/style.css          # neon glass theme
│   └── js/                    # api, auth, resident, staff
├── server/
│   ├── main.py, config.py, database.py, create_owner.py
│   ├── routes/                # auth, billing, property, safety, maintenance, chat
│   ├── services/              # one per route area, plus scheduler
│   ├── ai/                    # llm_client, rag, classifier, meter_reader
│   ├── data/                  # documents, uploads, vector_store (not in Git)
│   └── requirements.txt
├── .gitignore
└── README.md
```

## 🚀 Setup

**You need:** Python 3.11+, MongoDB, `mongosh` and Ollama.

```bash
git clone <your-repo-url>
cd aman_lodge/server
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen2.5:1.5b
```

Create `server/.env`:

```dotenv
MONGODB_URI=mongodb://localhost:27017/aman_lodge
SECRET_KEY=<long random text>
OLLAMA_HOST=http://localhost:11434
LLM_MODEL=qwen2.5:1.5b
VISION_MODEL=llama3.2-vision
EMBEDDING_MODEL=intfloat/multilingual-e5-small
VECTOR_STORE_PATH=data/vector_store
```

Create the owner and start:

```bash
python create_owner.py
uvicorn main:app --reload
```

Open `http://localhost:8000`.

**Add a warden**

```bash
python -c "from services.auth_service import create_user; create_user('<name>', '<10 digit phone>', 'warden', '<password>')"
```

**Teach the assistant your rules** (put the file in `data/documents/` first)

```bash
python -c "from services import chat_service as c; print(c.add_document('data/documents/lodge_rules.md', 'rules'))"
```

Run this once per file. The first run downloads about 470 MB.

## 🔐 Security and privacy

- Passwords are hashed with scrypt. Session tokens are stored hashed.
- Roles are checked on the server.
- Keep `.env`, `venv/` and `server/data/` out of Git.
- Only ID verification status is stored.
- Use HTTPS, rate limit logins and move away from demo passwords before real use.
- Get local legal advice on eviction, police verification and Aadhaar.

## 🛠 Troubleshooting

| Message | Fix |
|---|---|
| `command not found: uvicorn` | Activate `venv` |
| `Address already in use` | `lsof -ti:8000 \| xargs kill` |
| `model not found` | `ollama pull` the model named in `.env` |
| Assistant says it does not know | Add the document with `add_document` |
| `bad auth` | Check the database username and password |
| Page looks old | Cmd + Shift + R |

## 🗺 Limitations and roadmap

- [ ] Trusted contact screen (needed before real use)
- [ ] SMS or WhatsApp alerts
- [ ] Show reminders and escalations on screen
- [ ] AI meter reading
- [ ] PDF agreement upload
- [ ] Change room and locker management
- [ ] Automated tests

## 👤 Author

**Aditya Raj**