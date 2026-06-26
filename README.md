# QueueStorm Investigator API

QueueStorm Investigator is a production-ready, fully deterministic, rule-based ticket investigation API for automated ticket classification, transaction matching, evidence validation, and routing.

## Project Structure

```text
project_root/
  ├── app.py                   # Main FastAPI entry point & global exception handling
  ├── requirements.txt         # Project package dependencies
  ├── README.md                # Project documentation & deployment guide
  ├── .env.example             # Environment configuration template
  ├── .gitignore               # Standard git ignore definitions
  ├── models/
  │    ├── request_models.py   # Request validation schemas (Transaction, TicketAnalyzeRequest)
  │    └── response_models.py  # Response schemas & Enums (EvidenceVerdict, CaseType, Severity, Department)
  ├── routers/
  │    ├── health.py           # Health check endpoint router (GET /health)
  │    └── analyze.py          # Ticket analysis endpoint router (POST /analyze-ticket)
  ├── services/
  │    ├── investigation.py    # Coordinator orchestrating the investigation pipeline
  │    ├── matcher.py          # Complaint regex parsing and weighted transaction matching
  │    ├── classifier.py       # Prioritized keyword classifier (English, Bangla, and Banglish)
  │    ├── evidence.py         # Evidence consistency analysis, patterns, and dynamic confidence scoring
  │    ├── routing.py          # Department routing, severity metrics, and human review gating
  │    ├── templates.py        # Case-specific professional customer reply and agent summary templates
  │    └── safety.py           # Safety validation layer to inspect and sanitize outgoing customer replies
  ├── tests/
  │    └── engine_robustness_test.py # Comprehensive unit test suite for all engine logic
  └── utils/
       └── helpers.py          # Helper utilities and date normalizers
```

---

## Project Architecture

```mermaid
graph TD
    Request[TicketAnalyzeRequest] --> app[app.py]
    app --> router[routers/analyze.py]
    router --> Inv[services/investigation.py]
    Inv --> Matcher[services/matcher.py]
    Inv --> Classifier[services/classifier.py]
    Inv --> Evidence[services/evidence.py]
    Inv --> Routing[services/routing.py]
    Routing --> Templates[services/templates.py]
    Templates --> Safety[services/safety.py]
    Safety --> Response[TicketAnalyzeResponse]
```

---

## Installation & Local Setup

### 1. Create a Virtual Environment

Initialize a virtual environment using Python 3.11+:

```bash
# Create the virtual environment
python3 -m venv venv

# Activate the virtual environment
# On macOS / Linux:
source venv/bin/activate

# On Windows (Command Prompt):
# venv\Scripts\activate.bat
```

### 2. Install Dependencies

Install the required packages:

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy the `.env.example` file to `.env`:

```bash
cp .env.example .env
```

---

## Running the Application Locally

Start the local development server:

```bash
uvicorn app:app --reload
```

By default, the server will listen on [http://127.0.0.1:8000](http://127.0.0.1:8000). Interactive API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

---

## API Endpoints

### 1. Health Check
* **Endpoint:** `GET /health`
* **Description:** Basic endpoint to verify service health status.
* **Response (HTTP 200):**
  ```json
  {
    "status": "ok"
  }
  ```

### 2. Analyze Ticket
* **Endpoint:** `POST /analyze-ticket`
* **Description:** Receives ticket complaints, parses amounts/times/types, matches transactions, checks evidence consistency, and returns a sanitized routing decision.
* **Payload Structure:**
  ```json
  {
    "ticket_id": "TCK-1029",
    "complaint": "I transferred money to John Doe but it failed and wasn't refunded.",
    "language": "en",
    "channel": "mobile_app",
    "user_type": "retail",
    "campaign_context": "summer_cashback",
    "transaction_history": [
      {
        "transaction_id": "TXN-9012",
        "timestamp": "2026-06-26T12:00:00Z",
        "type": "transfer",
        "amount": 250.00,
        "counterparty": "John Doe",
        "status": "failed"
      }
    ],
    "metadata": {}
  }
  ```
* **Response (HTTP 200):**
  ```json
  {
    "ticket_id": "TCK-1029",
    "relevant_transaction_id": "TXN-9012",
    "evidence_verdict": "inconsistent",
    "case_type": "refund_request",
    "severity": "low",
    "department": "customer_support",
    "agent_summary": "The customer reported a refund request regarding transaction TXN-9012 of amount 250.00, but logs indicate contradictory evidence. Limited supporting evidence supports this claim.",
    "recommended_next_action": "Perform a manual history review and check audit logs for account anomalies. Freeze credentials if fraud is suspected.",
    "customer_reply": "We appreciate you reaching out about this refund request. We are here to help guide you through the process. We reviewed transaction TXN-9012 of amount 250.00, but found a discrepancy compared to your report. An official support specialist will review your case and contact you shortly.",
    "human_review_required": true,
    "confidence": 0.58,
    "reason_codes": [
      "transaction_match",
      "status_match",
      "refund_request",
      "ambiguous_evidence",
      "confidence_low"
    ]
  }
  ```

---

## Render Deployment Instructions

This repository is optimized for deployment on Render.

1. **Create a Web Service** on Render.
2. Connect your GitHub repository.
3. Configure the build settings:
   - **Environment:** `Python`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app:app --host 0.0.0.0 --port $PORT`
4. Render will automatically expose the service on the dynamically allocated `$PORT` and bind it to all interfaces (`0.0.0.0`), allowing external web traffic.

---

## Project Limitations & Scope

- **Deterministic Logic:** The engine uses rule matrices, regex, scoring, and keyword mappings. It does not utilize LLMs or external ML models, ensuring zero hallucination rates and constant execution latency.
- **Language Coverage:** Deterministic keyword checks cover English, Bengali (Unicode), and mixed Banglish expressions. It is not an NLP translation engine.
- **Context Boundaries:** The investigation quality directly correlates with transaction history logs; queries without transaction lists default to insufficient evidence verdicts.
