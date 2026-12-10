from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.plan import Plan


DEFAULT_PLANS = [
    {
        "name": "Free",
        "monthly_api_limit": 1000,
        "monthly_token_limit": 100000,
        "price_paise": 0,
    },
    {
        "name": "Pro",
        "monthly_api_limit": 100000,
        "monthly_token_limit": 10000000,
        "price_paise": 49900,
    },
]


def seed_plans():
    with SessionLocal() as db:
        for plan_data in DEFAULT_PLANS:
            existing = db.scalar(
                select(Plan).where(Plan.name == plan_data["name"])
            )

            if existing is None:
                db.add(Plan(**plan_data))

        db.commit()


if __name__ == "__main__":
    seed_plans()
    print("Free and Pro plans seeded successfully.")
