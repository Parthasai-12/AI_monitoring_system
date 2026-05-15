import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from database import SessionLocal
import crud
import random

async def seed_data():
    async with SessionLocal() as db:
        print("Clearing old dummy data...")
        from sqlalchemy import text
        await db.execute(text("DELETE FROM alerts"))
        await db.execute(text("DELETE FROM reports"))
        await db.execute(text("DELETE FROM contacts"))
        await db.commit()
        
        print("Seeding Contacts...")
        contacts = [
            {"id": str(uuid.uuid4()), "name": "Dr. Rajesh Kumar", "role": "Chief Structural Engineer", "email": "r.kumar@nhai.gov.in", "enabled": True},
            {"id": str(uuid.uuid4()), "name": "Insp. Vikram Singh", "role": "Emergency Response Coordinator", "email": "vsingh@ndrf.gov.in", "enabled": True},
            {"id": str(uuid.uuid4()), "name": "Priya Sharma", "role": "PWD Bridge Inspector", "email": "psharma@pwd.gov.in", "enabled": True},
            {"id": str(uuid.uuid4()), "name": "Anand Patel", "role": "Historic Preservation Officer", "email": "apatel@asi.gov.in", "enabled": False},
        ]
        
        for c in contacts:
            await crud.upsert_contact(db, c)

        print("Seeding Reports...")
        
        # Morbi Suspension Bridge Collapse (Oct 30, 2022)
        morbi_date = datetime(2022, 10, 30, 12, 55, tzinfo=timezone.utc)
        
        # Majerhat Bridge Collapse, Kolkata (Sep 4, 2018)
        majerhat_date = datetime(2018, 9, 4, 11, 15, tzinfo=timezone.utc)
        
        # Agwani-Sultanganj Bridge Collapse, Bihar (June 4, 2023)
        agwani_date = datetime(2023, 6, 4, 12, 45, tzinfo=timezone.utc)
        
        reports = [
            {
                "timestamp": (morbi_date - timedelta(minutes=10)).isoformat(),
                "structure_id": "Morbi Suspension Bridge",
                "frequency": 2.45,
                "amplitude": 1.2, # mm
                "health_score": 42.5,
                "threat_level": "WARNING",
                "confidence": 0.95,
                "snapshot_url": ""
            },
            {
                "timestamp": morbi_date.isoformat(),
                "structure_id": "Morbi Suspension Bridge",
                "frequency": 2.80,
                "amplitude": 1.85, # mm
                "health_score": 28.0,
                "threat_level": "DANGER",
                "confidence": 0.98,
                "snapshot_url": ""
            },
            {
                "timestamp": majerhat_date.isoformat(),
                "structure_id": "Majerhat Bridge, Kolkata",
                "frequency": 3.1,
                "amplitude": 1.45,
                "health_score": 35.2,
                "threat_level": "DANGER",
                "confidence": 0.88,
                "snapshot_url": ""
            },
            {
                "timestamp": agwani_date.isoformat(),
                "structure_id": "Agwani-Sultanganj Bridge, Bihar",
                "frequency": 1.5,
                "amplitude": 2.15, 
                "health_score": 25.1,
                "threat_level": "DANGER",
                "confidence": 0.91,
                "snapshot_url": ""
            },
            {
                "timestamp": (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat(),
                "structure_id": "Delhi Metro Viaduct (Sector 29)",
                "frequency": 8.2,
                "amplitude": 0.45,
                "health_score": 72.0,
                "threat_level": "NORMAL",
                "confidence": 0.85,
                "snapshot_url": ""
            }
        ]
        
        for r in reports:
            await crud.insert_report(db, r)
            
        print("Seeding Alerts...")
        alerts = [
            {
                "timestamp": morbi_date.isoformat(),
                "contact_name": "Priya Sharma",
                "role": "PWD Bridge Inspector",
                "email": "psharma@pwd.gov.in",
                "status": "FIRED"
            },
            {
                "timestamp": majerhat_date.isoformat(),
                "contact_name": "Insp. Vikram Singh",
                "role": "Emergency Response Coordinator",
                "email": "vsingh@ndrf.gov.in",
                "status": "FIRED"
            },
            {
                "timestamp": (agwani_date + timedelta(minutes=2)).isoformat(),
                "contact_name": "Dr. Rajesh Kumar",
                "role": "Chief Structural Engineer",
                "email": "r.kumar@nhai.gov.in",
                "status": "ACKNOWLEDGED"
            }
        ]
        
        for a in alerts:
            await crud.insert_alert(db, a)
            
        print("Database seeded successfully with dummy real-world data!")

if __name__ == "__main__":
    asyncio.run(seed_data())
