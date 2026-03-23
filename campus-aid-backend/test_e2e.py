import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import async_session_factory
from app.models.user import User
from app.models.product import Product
from app.models.product_order import ProductOrder
from app.models.wallet_flow import WalletFlow
from app.core.deps import get_current_user

def run_tests():
    from sqlalchemy import text
    
    async def setup_db():
        async with async_session_factory() as session:
            async with session.begin():
                await session.execute(text("TRUNCATE TABLE users, products, product_orders, wallet_flows RESTART IDENTITY CASCADE"))
                
                seller = User(student_id="seller123", password_hash="pwd", nickname="Seller", balance_cent=0)
                buyer = User(student_id="buyer123", password_hash="pwd", nickname="Buyer", balance_cent=0)
                session.add_all([seller, buyer])
                await session.flush()
                
                product1 = Product(seller_id=seller.id, category="电子产品", title="二手手机", price_cent=5000, status="on_sale")
                product2 = Product(seller_id=seller.id, category="书籍", title="高数", price_cent=2000, status="on_sale")
                session.add_all([product1, product2])
                await session.commit()
                
                return seller.id, buyer.id, product1.id, product2.id

    seller_id, buyer_id, prod1_id, prod2_id = asyncio.run(setup_db())

    print("Test Flow 1: normal")
    client = TestClient(app)
    
    # Flow 1
    app.dependency_overrides[get_current_user] = lambda: User(id=buyer_id, student_id="buyer123")
    res = client.post(f"/api/products/{prod1_id}/purchase")
    assert res.status_code == 201, res.text
    order1_id = res.json()["order_id"]
    print(f"Purchased: order {order1_id}")
    
    res = client.post(f"/api/orders/{order1_id}/pay")
    assert res.status_code == 200, res.text
    print("Paid!")
    
    app.dependency_overrides[get_current_user] = lambda: User(id=seller_id, student_id="seller123")
    res = client.post(f"/api/orders/{order1_id}/deliver")
    assert res.status_code == 200, res.text
    print("Delivered!")
    
    app.dependency_overrides[get_current_user] = lambda: User(id=buyer_id, student_id="buyer123")
    res = client.post(f"/api/orders/{order1_id}/confirm")
    assert res.status_code == 200, res.text
    print("Confirmed!")
    
    async def verify_wallet():
        async with async_session_factory() as session:
            seller = await session.get(User, seller_id)
            assert seller.balance_cent == 5000
    asyncio.run(verify_wallet())
    print("Flow 1 PASSED: Wallet verified")
    
    # Flow 2
    print("Test Flow 2: refund")
    app.dependency_overrides[get_current_user] = lambda: User(id=buyer_id, student_id="buyer123")
    res = client.post(f"/api/products/{prod2_id}/purchase")
    assert res.status_code == 201, res.text
    order2_id = res.json()["order_id"]
    
    res = client.post(f"/api/orders/{order2_id}/pay")
    assert res.status_code == 200, res.text
    
    app.dependency_overrides[get_current_user] = lambda: User(id=seller_id, student_id="seller123")
    res = client.post(f"/api/orders/{order2_id}/deliver")
    assert res.status_code == 200, res.text
    
    app.dependency_overrides[get_current_user] = lambda: User(id=buyer_id, student_id="buyer123")
    res = client.post(f"/api/orders/{order2_id}/refund")
    assert res.status_code == 200, res.text
    
    app.dependency_overrides[get_current_user] = lambda: User(id=seller_id, student_id="seller123")
    res = client.post(f"/api/orders/{order2_id}/agree_refund")
    assert res.status_code == 200, res.text
    
    async def verify_refund():
        async with async_session_factory() as session:
            p = await session.get(Product, prod2_id)
            assert p.status == "on_sale"
    asyncio.run(verify_refund())
    print("Flow 2 PASSED: Refund verified")
    
    print("ALL TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()
