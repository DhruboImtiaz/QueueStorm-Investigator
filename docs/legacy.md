# Legacy sandbox API

The examples below describe the original development endpoint. See [the current setup](../README.md) for installation and authorization.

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
    "confidence": 0.5800000000000001,
    "reason_codes": [
      "transaction_match",
      "status_match",
      "refund_request",
      "ambiguous_evidence",
      "confidence_low"
    ]
  }
  ```
