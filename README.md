# Rao's_Lodge

AI Lodge Tenant Management System

A system for lodges in Patna that handles the daily problems residents and owners face: disputed deposits and electricity bills, unrecorded cash payments, unsafe entry, ignored complaints and misused ID documents. It uses a **client-server architecture**, with a **layered** design inside the server, with a local AI model and Retrieval-Augmented Generation (RAG) planned for Phase 2.

> **Status:** design stage. **Phase 1** builds the website and core services. **Phase 2** adds the LLM, sentence-transformers and the scheduler.

## Contents

1. [User Roles](#user-roles)
2. [Features](#features)
3. [Architecture](#architecture)
4. [Project Structure](#project-structure)
5. [AI Design](#ai-design)
6. [Data Model](#data-model)
7. [API Endpoints](#api-endpoints)
8. [Tech Stack](#tech-stack)
9. [Setup](#setup)
10. [Security and Privacy](#security-and-privacy)
11. [Roadmap](#roadmap)
12. [Future Scope](#future-scope)

## User Roles

| Role | Can do |
|---|---|
| Resident | View own dues and records, raise reports, request entry or late passes |
| Warden | Handle tickets and visitors, log entries and meter readings |
| Owner | Manage rooms, billing, notices and reports; view audit logs |
| Trusted contact | Receive safety reports that involve the owner or staff |

## Features

### Billing Service
- **Deposit protection:** deposit ledger, refund due date, itemised deductions that the resident can dispute.
- **Electricity bills:** meter photo, per-unit calculation visible to each resident.
- **Payment records:** numbered digital receipt for every payment, including cash.

### Listing Service
- **Verified listings:** a room must be verified before an advance is accepted.
- **Overcrowding control:** bed limit per room; allocation beyond it is blocked.

### Access Service
- **Staff entry control:** entry request approved by resident OTP, plus key-use log.
- **Theft prevention:** visitor log and locker assignment.
- **Late entry:** advance late-pass request and a named night contact.

### Safety Service
- **Harassment reporting:** reports about staff or the owner go to the trusted contact.
- **Camera transparency:** published camera map; no cameras in private areas.
- **Roommate violence:** urgent room-change request and timestamped incident log.
- **Medical emergency:** one-tap alert to warden and guardian.

### Maintenance Service
- **Water outages:** one-tap report, tank and pump schedule.
- **Pests:** reports mapped by room, with scheduled follow-up.

### Tenancy Service
- **Eviction protection:** written notice history and agreement lookup.
- **ID privacy:** store verification status only, with consent and deletion records.

## Architecture

The system is **client-server** on the outside and **layered** inside the server.

```
+-------------------------------------------------------------+
| CLIENT    Website in HTML, CSS and vanilla JavaScript       |
+-------------------------------------------------------------+
                  |  HTTP requests (JSON)  |
+-------------------------------------------------------------+
| SERVER                                                      |
|  1. Routes     Endpoints, login, roles, validation          |
|  2. Services   Business rules and database operations       |
|  3. AI         LLM, RAG, classifier, meter reading (Phase 2)|
+-------------------------------------------------------------+
                  |
          MongoDB (Phase 1); FAISS files, Ollama (Phase 2)
```

### Architecture Rules

- The client only displays pages and calls the server with `fetch`.
- Routes call services; they never query the database.
- Services hold the business rules and are the only layer that uses MongoDB.
- Services call the AI layer. The AI layer returns suggestions and never saves business data.
- A lower layer never calls a higher one.

### Request Flow Examples

**Electricity bill**
1. Warden uploads a meter photo in the client.
2. A route checks the role and passes it to the Billing Service.
3. The warden types in the reading. In Phase 2, the AI layer reads it from the photo.
4. Warden confirms the reading.
5. The service calculates each share and saves it in MongoDB.

**Harassment report**
1. Resident submits a report from the client.
2. The Safety Service applies fixed routing rules and notifies the right person.
3. In Phase 2, the AI layer also suggests an urgency level. The report is delivered even if the model is down.

## Project Structure

```
Rao's_Lodge/
├── client/
│   ├── index.html                  # login
│   ├── resident.html
│   ├── staff.html                  # warden and owner
│   ├── css/style.css
│   └── js/
│       ├── api.js                  # all calls to the server
│       ├── auth.js
│       ├── resident.js
│       └── staff.js
├── server/
│   ├── main.py                     # starts the app, serves the website
│   ├── config.py
│   ├── database.py                 # MongoDB connection
│   ├── routes/
│   │   ├── auth.py
│   │   ├── billing.py
│   │   ├── property.py             # listing, tenancy
│   │   ├── safety.py               # access, incidents, emergency
│   │   ├── maintenance.py
│   │   └── chat.py
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── billing_service.py
│   │   ├── property_service.py
│   │   ├── safety_service.py
│   │   ├── maintenance_service.py
│   │   └── chat_service.py
│   ├── ai/                         # Phase 2
│   │   ├── llm_client.py
│   │   ├── rag.py                  # embeddings, FAISS, retrieval
│   │   ├── classifier.py
│   │   └── meter_reader.py
│   ├── data/
│   │   ├── documents/
│   │   └── vector_store/
│   ├── requirements.txt
│   └── .env.example
├── .gitignore
└── README.md
```

## AI Design

*Planned for Phase 2.*

The model runs locally through Ollama, and the vector database is a local FAISS index.

| Use | What AI does | Safeguard |
|---|---|---|
| Chat assistant | Answers from rules, agreements and the user's records | Says "I don't know" if nothing is found |
| Complaint sorting | Classifies Hindi or English text by type and urgency | Staff can correct it |
| Meter reading | Reads the number from a photo | A person confirms it |
| Anomaly flags | Explains unusual readings or entry patterns found by rules | Flags only; no penalties |
| Listing check | Compares new listings for likely duplicates | Owner decides |
| Incident summary | Builds a timeline from logs | Original entries are kept |

### RAG Flow

1. On server start, `ai/rag.py` splits documents in `data/documents/` into chunks of about 300 to 500 tokens.
2. A multilingual embedding model converts them to vectors.
3. FAISS stores the vectors locally, with each chunk's owner recorded.
4. The search covers only public documents and the logged-in user's documents.
5. Live data such as dues comes from MongoDB, not FAISS.
6. The LLM answers at temperature 0.1.

## Data Model

| Collection | Main fields |
|---|---|
| `users` | name, phone, role, password_hash, guardian_contact |
| `rooms` | number, capacity, occupied, rent, verified, locker_ids |
| `tenancies` | user_id, room_id, join_date, notice_history, id_verified, consent |
| `deposits` | tenancy_id, amount, refund_due, deductions, dispute_status |
| `payments` | tenancy_id, amount, mode, receipt_no, date |
| `meter_readings` | room_id, month, value, photo_path, confirmed_by |
| `access_logs` | room_id, type, person, approved_by, timestamp |
| `incidents` | reporter_id, against, category, urgency, routed_to, events |
| `tickets` | room_id, category, description, deadline, status |
| `documents` | owner_id (empty if public), type, file_path |

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/login` | Log in |
| GET | `/billing/me` | Own dues, deposit and receipts |
| POST | `/billing/payments` | Record a payment |
| POST | `/billing/meter-readings` | Upload a meter reading |
| POST | `/listing/rooms` | Add a room |
| POST | `/listing/allocations` | Allocate a bed |
| POST | `/access/entry-requests` | Request room entry |
| POST | `/access/late-passes` | Request a late pass |
| POST | `/safety/incidents` | Report an incident |
| POST | `/safety/emergency` | Send an emergency alert |
| POST | `/maintenance/tickets` | Raise a ticket |
| GET | `/tenancy/notices` | View notice history |
| DELETE | `/tenancy/id-documents/{id}` | Delete an ID document |
| POST | `/chat` | Ask the assistant (Phase 2) |

## Tech Stack

| Area | Tool |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript (no frameworks) |
| Backend | Python 3.11+, FastAPI |
| Database | MongoDB |
| Vector store (Phase 2) | FAISS (local) |
| Embeddings (Phase 2) | sentence-transformers (multilingual) |
| LLM and vision (Phase 2) | Ollama |
| Scheduler (Phase 2) | APScheduler (rent reminders, ticket escalation) |

## Setup

These steps apply once the code matches the structure above.

**Requirements:** Python 3.11+ and MongoDB.

`server/requirements.txt`:

```
fastapi
uvicorn
python-multipart
pymongo
pydantic-settings
```

Add these in Phase 2: `faiss-cpu`, `sentence-transformers`, `ollama`, `apscheduler`.

```bash
git clone <your-repo-url>
cd Rao's_Lodge/server
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
uvicorn main:app --reload
```

Then open `http://localhost:8000` in a browser. The server delivers the website, so no separate frontend step is needed.

`.env.example`:

```
MONGODB_URI=mongodb://localhost:27017/Rao's_Lodge
SECRET_KEY=change-this

# Phase 2
OLLAMA_HOST=http://localhost:11434
LLM_MODEL=<model-name>
VISION_MODEL=<vision-model-name>
EMBEDDING_MODEL=<embedding-model-name>
VECTOR_STORE_PATH=data/vector_store
```

## Security and Privacy

- Passwords are stored as hashes.
- The user ID comes from the login session, never from request or chat text.
- ID images are not embedded or sent to the LLM.
- Audit logs cannot be edited from the application.
- `.env` and `server/data/` stay out of Git.
- No blacklist is shared between lodges.
- Police verification, Aadhaar use and eviction rules need local legal confirmation before real use.

## Roadmap

### Phase 1: Core system

- [ ] Login, roles, rooms and tenancy
- [ ] Billing
- [ ] Maintenance and safety
- [ ] Access and listing features
- [ ] Website pages

### Phase 2: AI and scheduler

- [ ] LLM setup with Ollama
- [ ] RAG assistant with sentence-transformers and FAISS
- [ ] Complaint classifier
- [ ] Meter reading and anomaly flags
- [ ] Scheduled rent reminders and ticket escalation

## Future Scope

- Unit and integration tests for business rules and the API
- Selenium tests for login and booking
- Test cases to cover:
  - A resident cannot read another resident's records.
  - A full room cannot be allocated.
  - A report against a staff member is hidden from that person.
  - The emergency alert works with the AI model switched off.
  - The assistant admits when it has no answer.
- SMS or WhatsApp reminders
- Deployment

## Author

Aditya Raj
