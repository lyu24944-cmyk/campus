import asyncio
import httpx

async def main():
    async with httpx.AsyncClient() as client:
        # OAuth2PasswordRequestForm needs form data, so data=... is correct.
        res = await client.post("http://localhost:8000/api/auth/login", data={"username": "20210001", "password": "password"})
        if res.status_code != 200:
            print("Login Failed:")
            print(res.text)
            return
        token = res.json()["access_token"]
        
        # Product 2 is valid since ID 2 was seed data. We'll use 2.
        headers = {"Authorization": f"Bearer {token}"}
        res2 = await client.post("http://localhost:8000/api/products/2/purchase", headers=headers)
        print("Purchase HTTP Status:", res2.status_code)
        print("Response Body:", res2.text)

if __name__ == "__main__":
    asyncio.run(main())
