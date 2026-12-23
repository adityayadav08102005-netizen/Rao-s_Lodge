# Rao's Lodge: AI Lodge Tenant Management System

**Working document** · Aditya Raj, final year student, ADYPU, Pune, India

## 1. Problem Statement: The Lodge That Runs on Memory

A small lodge in Patna can hold many lives under one roof, yet often runs on a paper register, a phone full of screenshots, and someone's memory.

- **The vanishing rupee.** Rent arrives in cash and UPI. A month later, owner and tenant remember it differently.
- **The mystery meter.** An electricity bill appears, but nobody saw the reading.
- **The shrinking deposit.** Money is cut at move-out, and the tenant has no fair place to object.
- **The unannounced knock.** Staff need to enter a room, and privacy depends on goodwill.
- **The silent night.** A tenant feels unsafe, sometimes because of the very people meant to help.
- **The forgotten complaint.** "Kal ho jayega" (it will be done tomorrow) has no deadline.
- **The wandering ID.** Copies of identity documents are collected, and rarely deleted.

The root cause is not bad people. It is the **lack of one shared, trusted record** that both sides can see.

## 2. Proposed Solution

One web application with three views (login, resident, staff) on a layered server:

| Problem             | Answer in the system                                                |
| ------------------- | ------------------------------------------------------------------- |
| Disputed payments   | Each payment recorded with a numbered receipt                       |
| Unclear electricity | Meter reading with photo, rate and each resident's share            |
| Deposit cuts        | Itemised deductions the resident can dispute                        |
| Room privacy        | Entry requests the resident allows or denies                        |
| Safety              | Emergency alert, incident reports, urgent room change               |
| Slow repairs        | Complaints with a deadline, closed after the resident confirms      |
| ID privacy          | ID status, consent date and deletion request                        |
| Repeated questions  | AI assistant that answers from lodge documents and the user's bills |

## 3. How It Is Different

Existing PG apps already handle rent, electricity bills and complaints, and several offer e-KYC and online payments. This project focuses on **fairness, safety and privacy for the resident**.

1. **Deductions can be challenged.** A pending deposit deduction has a _Dispute_ button.
2. **Electricity comes with proof.** Staff must attach a meter photo to save a reading.
3. **Entry needs a yes.** Staff send a reason; the resident allows or denies it.
4. **Safety reports can name anyone.** A report can be about a resident, staff member or the owner, and can ask for an urgent room change.
5. **The resident closes the complaint.** After staff mark it resolved, the resident confirms.
6. **Cameras are disclosed.** Residents can see where cameras are.
7. **ID documents stay out of the AI.** They are excluded from the search index, and residents can request deletion.
8. **The assistant knows who is asking.** It searches with the user's ID and bill records, not one shared FAQ.

Where established products are ahead: online payment collection, e-KYC, police verification and multi-property support.

## 4. End-to-End Architecture

```mermaid
flowchart TB
  subgraph Users
    R[Resident]
    S[Owner or Warden]
  end
  subgraph Client["Browser: HTML, CSS, JavaScript"]
    L[index.html]
    RP[resident.html]
    SP[staff.html]
    API[api.js]
  end
  subgraph Server["FastAPI server"]
    RT["Routes: auth, billing, property, safety, maintenance, chat"]
    SV["Services: business rules"]
    SCH[Scheduler]
    subgraph AI["AI layer"]
      RAG[RAG engine]
      LC[LLM client]
    end
  end
  DB[(MongoDB)]
  IDX[(FAISS vector index)]
  FILES[/Lodge documents/]
  LLM[Language model]

  R --> L
  S --> L
  L --> API
  RP --> API
  SP --> API
  API -->|HTTP and token| RT
  RT --> SV
  SV --> DB
  SCH --> DB
  SV --> RAG
  FILES --> RAG
  RAG --> IDX
  RAG --> LC
  LC --> LLM
```

## 5. Data Flow Diagrams

### Level 0: the whole system

```mermaid
flowchart LR
  R[Resident] -->|requests, complaints, questions| SYS((Lodge system))
  SYS -->|dues, receipts, notices, answers| R
  S[Owner or Warden] -->|rooms, payments, readings, notices| SYS
  SYS -->|alerts, reports, complaints| S
```

### Level 1: main processes

```mermaid
flowchart LR
  R[Resident]
  S[Owner or Warden]
  P1((1 Login))
  P2((2 Billing))
  P3((3 Access and safety))
  P4((4 Maintenance))
  P5((5 Tenancy))
  P6((6 Assistant))
  D1[(Users)]
  D2[(Billing records)]
  D3[(Access and safety records)]
  D4[(Complaints)]
  D5[(Rooms and tenancies)]
  D6[(Document index)]

  R -->|phone, password| P1
  S -->|phone, password| P1
  P1 <--> D1
  S -->|payment, meter reading, deduction| P2
  P2 <--> D2
  P2 -->|dues, receipts| R
  R -->|dispute| P2
  R -->|report, alert, late pass| P3
  S -->|entry request, visitor| P3
  P3 <--> D3
  R -->|complaint, confirmation| P4
  S -->|status update| P4
  P4 <--> D4
  S -->|room, allocation, notice| P5
  P5 <--> D5
  P5 -->|notices, agreement| R
  R -->|question| P6
  D6 --> P6
  D2 --> P6
  P6 -->|answer, source| R
```

## 6. Database Schema

`users` and `documents` match the code. **The other collections and field names are a draft** based on the forms and screens, to be checked against `database.py`.

```mermaid
erDiagram
  users ||--o{ tenancies : has
  rooms ||--o{ tenancies : holds
  rooms ||--o{ meter_readings : records
  tenancies ||--o{ payments : makes
  tenancies ||--o{ deductions : receives
  tenancies ||--o{ notices : receives
  rooms ||--o{ entry_requests : concerns
  users ||--o{ incidents : reports
  users ||--o{ tickets : raises
  users ||--o{ late_passes : requests
  users |o--o{ documents : owns

  users {
    ObjectId _id
    string phone
    string password_hash
    string name
    string role
    string guardian_phone
  }
  rooms {
    ObjectId _id
    string number
    int capacity
    number rent
    bool verified
  }
  tenancies {
    ObjectId _id
    ObjectId user_id
    ObjectId room_id
    date join_date
    number deposit
  }
  payments {
    ObjectId tenancy_id
    string receipt_no
    number amount
    string mode
    date date
  }
  meter_readings {
    ObjectId room_id
    string month
    number value
    number rate
    string photo_path
  }
  deductions {
    ObjectId tenancy_id
    string item
    number amount
    string status
  }
  notices {
    ObjectId tenancy_id
    string message
    date date
  }
  entry_requests {
    ObjectId room_id
    string reason
    string status
  }
  incidents {
    ObjectId user_id
    string category
    string against
    string details
    string status
  }
  tickets {
    ObjectId user_id
    string category
    string description
    string status
    date deadline
  }
  late_passes {
    ObjectId user_id
    datetime return_time
    string reason
  }
  documents {
    ObjectId owner_id
    string type
    string file_path
  }
```

## 7. How It Works, in Simple Words

1. **Log in.** You enter your mobile number and password. The server checks them and returns a token, a digital entry pass.
2. **Open your page.** Residents see their own page; the owner or warden sees the staff page.
3. **Do a task.** When you press a button, the browser sends a request with your token.
4. **Server checks and saves.** A route receives it, a service applies the rules, and MongoDB stores the data.
5. **Screen updates.** The result comes back and the page shows it.
6. **Ask the assistant.** It finds matching parts of lodge documents, adds your bill details, and asks the language model to answer from them. This method is called RAG (retrieval-augmented generation).
7. **If the AI fails.** The rest of the site keeps working.

### Run it

```bash
cd server
venv/bin/python main.py
```

Then open http://127.0.0.1:8000. MongoDB must be running.

## Future Scope

- Automated browser tests with Selenium
- Online payment collection
- Tenant background and police verification
