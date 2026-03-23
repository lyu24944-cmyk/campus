import asyncio
import requests
from app.core.database import async_session_factory
from app.models.user import User
from app.models.product import Product
from app.core.security import create_access_token, hash_password
from sqlalchemy import text

BASE_URL = "http://localhost:8000/api"

async def setup():
    async with async_session_factory() as session:
        async with session.begin():
            await session.execute(text("TRUNCATE TABLE users, products, product_orders, wallet_flows RESTART IDENTITY CASCADE"))
            
            seller = User(student_id="seller123", password_hash=hash_password("pwd"), nickname="Seller", balance_cent=0)
            buyer = User(student_id="buyer123", password_hash=hash_password("pwd"), nickname="Buyer", balance_cent=0)
            session.add_all([seller, buyer])
            await session.flush()
            
            product1 = Product(seller_id=seller.id, category="test", title="二手手机", price_cent=5000, status="on_sale")
            product2 = Product(seller_id=seller.id, category="test", title="高数", price_cent=2000, status="on_sale")
            session.add_all([product1, product2])
            await session.commit()
            
            seller_token = create_access_token(seller.id, seller.student_id)
            buyer_token = create_access_token(buyer.id, buyer.student_id)
            
            return {
                "seller_id": seller.id, "buyer_id": buyer.id,
                "prod1_id": product1.id, "prod2_id": product2.id,
                "seller_token": seller_token, "buyer_token": buyer_token
            }

def run_tests():
    data = asyncio.run(setup())
    
    buyer_headers = {"Authorization": f"Bearer {data['buyer_token']}"}
    seller_headers = {"Authorization": f"Bearer {data['seller_token']}"}
    
    print("--- Flow 1: Purchase -> Pay -> Deliver -> Confirm ---")
    
    res = requests.post(f"{BASE_URL}/products/{data['prod1_id']}/purchase", headers=buyer_headers)
    assert res.status_code == 201, res.text
    order1_id = res.json()["order_id"]
    print(f"Purchased: order {order1_id}")
    
    res = requests.post(f"{BASE_URL}/orders/{order1_id}/pay", headers=buyer_headers)
    assert res.status_code == 200, res.text
    print("Paid!")
    
    res = requests.post(f"{BASE_URL}/orders/{order1_id}/deliver", headers=seller_headers)
    assert res.status_code == 200, res.text
    print("Delivered!")
    
    res = requests.post(f"{BASE_URL}/orders/{order1_id}/confirm", headers=buyer_headers)
    assert res.status_code == 200, res.text
    print("Confirmed!")
    
    # Verify wallet API exists and succeeds
    res = requests.get(f"{BASE_URL}/auth/me", headers=seller_headers)
    assert res.status_code == 200, res.text
    print("UserInfo:", res.json())
    print("Flow 1 PASSED!")
    
    print("--- Flow 2: Purchase -> Refund ---")
    res = requests.post(f"{BASE_URL}/products/{data['prod2_id']}/purchase", headers=buyer_headers)
    assert res.status_code == 201, res.text
    order2_id = res.json()["order_id"]
    
    res = requests.post(f"{BASE_URL}/orders/{order2_id}/pay", headers=buyer_headers)
    assert res.status_code == 200, res.text
    
    res = requests.post(f"{BASE_URL}/orders/{order2_id}/deliver", headers=seller_headers)
    assert res.status_code == 200, res.text
    
    res = requests.post(f"{BASE_URL}/orders/{order2_id}/refund", headers=buyer_headers)
    assert res.status_code == 200, res.text
    
    res = requests.post(f"{BASE_URL}/orders/{order2_id}/agree_refund", headers=seller_headers)
    assert res.status_code == 200, res.text
    
    print("Flow 2 PASSED!")
    print("ALL TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()
