from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime
from database import Base
import datetime

class Report(Base):
    __tablename__ = "reports"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(String, index=True)
    structure_id = Column(String, index=True)
    frequency = Column(Float)
    amplitude = Column(Float)
    health_score = Column(Float)
    threat_level = Column(String)
    confidence = Column(Float)
    snapshot_url = Column(String)

class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(String, index=True)
    contact_name = Column(String)
    role = Column(String)
    email = Column(String)
    status = Column(String)

class Contact(Base):
    __tablename__ = "contacts"
    id = Column(String, primary_key=True, index=True) # UUID string
    name = Column(String)
    role = Column(String)
    email = Column(String)
    enabled = Column(Boolean, default=True)

class Setting(Base):
    __tablename__ = "settings"
    key = Column(String, primary_key=True, index=True)
    value = Column(String)
