"""Load demo data: an admin, two agents, 40 leads with calls and follow-ups.

Run from the project root:  python -m scripts.seed
"""
import random
from datetime import timedelta

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import Call, CallDirection, CallOutcome, FollowUp, Lead, LeadSource, LeadStatus, Role, User, utcnow
from app.security import hash_password

FIRST = ["Aarav", "Diya", "Rohan", "Ananya", "Vikram", "Priya", "Karthik", "Sneha", "Arjun", "Meera",
         "Rahul", "Kavya", "Siddharth", "Lakshmi", "Nikhil", "Pooja", "Aditya", "Divya", "Varun", "Isha"]
LAST = ["Sharma", "Reddy", "Iyer", "Patel", "Nair", "Gupta", "Rao", "Menon", "Kumar", "Joshi"]
COMPANIES = ["Infotech Solutions", "BrightPath Retail", "Nimbus Logistics", "Sunrise Clinics", "Apex Builders",
             "GreenLeaf Foods", "Vertex Finance", "BluePeak Travels", None, None]
NOTES = ["Interested in annual plan", "Asked for a demo next week", "Price sensitive", "Wants WhatsApp updates",
         "Decision maker is the CFO", "Comparing with a competitor"]
FOLLOWUP_NOTES = ["Send pricing proposal", "Call back after the demo", "Share case study", "Confirm meeting time"]

DEMO_USERS = [
    ("admin@callflow.dev", "Admin User", Role.admin),
    ("ravi@callflow.dev", "Ravi Kumar", Role.agent),
    ("anjali@callflow.dev", "Anjali Rao", Role.agent),
]
PASSWORD = "Password@123"


def main() -> None:
    Base.metadata.create_all(bind=engine)
    random.seed(42)
    db = SessionLocal()
    try:
        if db.scalar(select(User).where(User.email == DEMO_USERS[0][0])):
            print("Demo data already present — nothing to do.")
            return

        users = [User(email=e, full_name=n, role=r, hashed_password=hash_password(PASSWORD)) for e, n, r in DEMO_USERS]
        db.add_all(users)
        db.flush()

        now = utcnow()
        for i in range(40):
            first, last = random.choice(FIRST), random.choice(LAST)
            created = now - timedelta(days=random.randint(0, 45), hours=random.randint(0, 23))
            lead = Lead(
                name=f"{first} {last}",
                phone=f"+91 9{random.randint(100000000, 999999999)}",
                email=f"{first.lower()}.{last.lower()}{i}@example.com",
                company=random.choice(COMPANIES),
                source=random.choice(list(LeadSource)),
                status=random.choices(list(LeadStatus), weights=[3, 4, 3, 2, 2, 1])[0],
                notes=random.choice(NOTES),
                owner_id=random.choice(users).id,
                created_at=created,
                updated_at=created,
            )
            db.add(lead)
            db.flush()

            if lead.status != LeadStatus.new:
                for _ in range(random.randint(1, 4)):
                    outcome = random.choices(list(CallOutcome), weights=[5, 3, 2, 1, 1, 0.3])[0]
                    db.add(Call(
                        lead_id=lead.id, user_id=lead.owner_id,
                        direction=random.choice(list(CallDirection)), outcome=outcome,
                        duration_seconds=random.randint(60, 900) if outcome == CallOutcome.connected else 0,
                        notes="Discussed requirements" if outcome == CallOutcome.connected else None,
                        called_at=now - timedelta(days=random.randint(0, 10), hours=random.randint(0, 10)),
                    ))
            if lead.status not in (LeadStatus.won, LeadStatus.lost) and random.random() < 0.6:
                db.add(FollowUp(
                    lead_id=lead.id, user_id=lead.owner_id, note=random.choice(FOLLOWUP_NOTES),
                    due_at=now + timedelta(days=random.randint(-3, 7), hours=random.randint(0, 8)),
                ))
        db.commit()
        print("Demo data loaded. Log in with any of:")
        for email, _, role in DEMO_USERS:
            print(f"  {email} / {PASSWORD}  ({role.value})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
