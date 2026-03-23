from app.core.security import create_access_token
token = create_access_token(5, "20210005")
import urllib.request, urllib.error
req = urllib.request.Request(
    "http://localhost:8000/api/products/2/purchase",
    headers={"Authorization": f"Bearer {token}"},
    method="POST"
)
try:
    with urllib.request.urlopen(req) as response:
        print("PURCHASE:", response.read().decode())
except urllib.error.HTTPError as e:
    print("PURCHASE HTTP ERROR:", e.code, e.read().decode())

req2 = urllib.request.Request(
    "http://localhost:8000/api/orders",
    headers={"Authorization": f"Bearer {token}"}
)
try:
    with urllib.request.urlopen(req2) as response:
        print("ORDERS:", response.read().decode())
except urllib.error.HTTPError as e:
    print("ORDERS HTTP ERROR:", e.code, e.read().decode())
