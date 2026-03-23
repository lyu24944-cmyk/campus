from fastapi.testclient import TestClient
from app.main import app
from app.core.security import create_access_token

client = TestClient(app)

# Generate a mock token for user 1
token = create_access_token(1, "20210001")
headers = {"Authorization": f"Bearer {token}"}

response = client.post("/api/products/2/purchase", headers=headers)
print("PURCHASE CODE:", response.status_code)
print("PURCHASE BODY:", response.text)

response2 = client.get("/api/orders", headers=headers)
print("ORDERS CODE:", response2.status_code)
print("ORDERS BODY:", response2.text)
