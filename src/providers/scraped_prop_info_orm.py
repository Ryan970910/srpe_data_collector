from sqlalchemy import Table, Column, Integer, String, Identity, DateTime
from sqlalchemy.sql import func
import os 

#for configuration and class code
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

#create declarative_base instance
Base = declarative_base()

TABLE_CENTALINE_TRAN_INFO = 'CENTALINE_TRAN_INFO'
TABLE_RICACORP_TRAN_INFO = 'RICACORP_TRAN_INFO'
TABLE_HKP_TRAN_INFO = 'HKP_TRAN_INFO'

class ScrapedProInfoCT(Base):
    __tablename__ = TABLE_CENTALINE_TRAN_INFO
    PRO_ID = Column(Integer, Identity(start=1), primary_key=True)
    info_date = Column(DateTime(timezone=False))
    address = Column(String(255))
    floor_plan = Column(String(255))
    price = Column(String(20))
    changes = Column(String(20))
    saleable_area = Column(String(20))
    unit_rate = Column(String(20))
    source = Column(String(20))
    update_by = Column(String(50), default=os.getlogin(), onupdate=os.getlogin())    
    update_at = Column(DateTime(timezone=False), default=func.now(), onupdate=func.now())
    create_at = Column(DateTime(timezone=False), default=func.now())

class ScrapedProinfoRC(Base):
    __tablename__ = TABLE_RICACORP_TRAN_INFO
    PRO_ID = Column(Integer, Identity(start=1), primary_key=True)
    registration_date = Column(DateTime(timezone=False))
    last_hold = Column(String(255))
    address = Column(String(255))
    floor_plan = Column(String(255))
    price = Column(String(20))
    changes = Column(String(20))
    saleable_area = Column(String(20))
    gross_area = Column(String(20))
    source = Column(String(20))
    update_by = Column(String(50), default=os.getlogin(), onupdate=os.getlogin())    
    update_at = Column(DateTime(timezone=False), default=func.now(), onupdate=func.now())
    create_at = Column(DateTime(timezone=False), default=func.now())
    
class ScrapedProinfoHKP(Base):
    __tablename__ = TABLE_HKP_TRAN_INFO
    PRO_ID = Column(Integer, Identity(start=1), primary_key=True)
    registration_date = Column(DateTime(timezone=False))
    holding_period = Column(String(255))
    address = Column(String(255))
    layout = Column(String(255))
    price = Column(String(20))
    saleable_area = Column(String(20))
    price_ft = Column(String(20))
    update_by = Column(String(50), default=os.getlogin(), onupdate=os.getlogin())    
    update_at = Column(DateTime(timezone=False), default=func.now(), onupdate=func.now())
    create_at = Column(DateTime(timezone=False), default=func.now())