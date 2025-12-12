import asyncio
from playwright.async_api import async_playwright
from src.profile_creation.profile_creator import ProfileCreator
from src.core.database import Database  # ya agar heavy ho to dummy bana lo

class DummyDB(Database):
    # agar Database abstract hai to minimal overrides karo
    pass

async def main():
    profile_data = {
        "profile_id": "demo-1",
        "email": "test+demo1@example.com",
        "password": "StrongPass123!",
        "name": "Demo User",
        "age": 28,
        "location": "SW1A 1AA",  # UK postcode example
        "gender": "female",
        "bio": "This is an automated test profile.",
        "interests": ["Music", "Travel"],
        "photos": []  # agar abhi photos nahi upload karni
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()
        creator = ProfileCreator(page, profile_data, DummyDB())
        success = await creator.create_profile()
        print("SUCCESS?", success)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
