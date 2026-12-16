"""Run against a disposable migrated development database."""

from fastapi.testclient import TestClient

from app import app
from database.seeds.demo import seed

with TestClient(app) as client:
    client.headers["Authorization"] = f"Bearer {seed()}"
    response = client.post(
        "/investigations", json={"ticket_id": "T1", "complaint": "Payment failed 250.50 PAY-1"}
    )
    assert response.status_code == 201, response.text
    assert response.json()["relevant_transaction_id"] == "TX-1"
    assert client.get("/investigations/T1").json()[0] == response.json()
    print("Investigation created and retrieved")
