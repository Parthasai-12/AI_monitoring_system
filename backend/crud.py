from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc, delete
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert
import models
import uuid

async def get_reports(db: AsyncSession, limit=50, offset=0, structure_type=None, threat_level=None):
    stmt = select(models.Report).order_by(desc(models.Report.timestamp))
    if structure_type and structure_type != "All":
        stmt = stmt.filter(models.Report.structure_id == structure_type)
    if threat_level:
        stmt = stmt.filter(models.Report.threat_level == threat_level)
    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)
    return [r.__dict__ for r in result.scalars().all()]

async def insert_report(db: AsyncSession, data: dict):
    report = models.Report(**data)
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report.__dict__

async def get_alerts(db: AsyncSession, limit=100):
    stmt = select(models.Alert).order_by(desc(models.Alert.timestamp)).limit(limit)
    result = await db.execute(stmt)
    return [r.__dict__ for r in result.scalars().all()]

async def insert_alert(db: AsyncSession, data: dict):
    alert = models.Alert(**data)
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert.__dict__

async def get_contacts(db: AsyncSession):
    stmt = select(models.Contact).order_by(models.Contact.name)
    result = await db.execute(stmt)
    return [r.__dict__ for r in result.scalars().all()]

async def upsert_contact(db: AsyncSession, data: dict):
    if "id" not in data or not data["id"]:
        data["id"] = str(uuid.uuid4())
    
    stmt = sqlite_upsert(models.Contact).values(**data)
    stmt = stmt.on_conflict_do_update(
        index_elements=['id'],
        set_={k: v for k, v in data.items() if k != 'id'}
    )
    await db.execute(stmt)
    await db.commit()
    
    # fetch updated
    stmt2 = select(models.Contact).filter(models.Contact.id == data["id"])
    res = await db.execute(stmt2)
    return res.scalar_one().__dict__

async def delete_contact(db: AsyncSession, contact_id: str):
    stmt = delete(models.Contact).where(models.Contact.id == contact_id)
    await db.execute(stmt)
    await db.commit()
    return True

async def get_settings(db: AsyncSession):
    stmt = select(models.Setting)
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return {r.key: r.value for r in rows}

async def save_setting(db: AsyncSession, key: str, value: str):
    stmt = sqlite_upsert(models.Setting).values(key=key, value=value)
    stmt = stmt.on_conflict_do_update(
        index_elements=['key'],
        set_=dict(value=value)
    )
    await db.execute(stmt)
    await db.commit()
    return True

