from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, String, Boolean, JSON, DateTime
import datetime

class Base(DeclarativeBase):
    pass

class HCP(Base):
    __tablename__ = "hcp_master"
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String, index=True)
    hcp_id = Column(String, index=True)
    first_name = Column(String)
    last_name = Column(String)
    specialty = Column(String)
    segment = Column(Integer)
    region = Column(String)
    territory = Column(String)
    target_flag = Column(Boolean)

class RX(Base):
    __tablename__ = "rx_data"
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String, index=True)
    rx_id = Column(String, index=True)
    hcp_id = Column(String)
    product = Column(String)
    period = Column(String)
    trx = Column(Integer)
    nrx = Column(Integer)
    units = Column(Integer)

class RepActivity(Base):
    __tablename__ = "rep_activity"
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String, index=True)
    call_id = Column(String, index=True)
    rep_id = Column(String)
    hcp_id = Column(String)
    call_date = Column(String)
    channel = Column(String)
    product = Column(String)
    samples_dropped = Column(Integer)
    duration_min = Column(Integer)

class CustomDatasetRow(Base):
    __tablename__ = "custom_dataset_rows"
    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String, index=True)
    dataset_name = Column(String)
    row_index = Column(Integer)
    data = Column(JSON)

class DatasetHistory(Base):
    __tablename__ = "dataset_history"
    batch_id = Column(String, primary_key=True, index=True)
    dataset_type = Column(String)  # 'standard' or 'custom'
    dataset_name = Column(String)
    record_count = Column(Integer)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)