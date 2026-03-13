from sqlalchemy import Column, Integer, String, Date, Numeric, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
import os 

Base = declarative_base()

class CptPriceListAi(Base):
    __tablename__ = 'cpt_price_list_ai_n'

    pid = Column(Numeric, primary_key=True)
    price_list_no = Column(String(20), primary_key=True)
    issue_date = Column(Date)
    block = Column(String(255),primary_key=True)
    flat = Column(String(255),primary_key=True)
    floor = Column(String(255),primary_key=True)
    unit = Column(String(255))
    list_price = Column(Numeric)
    transaction_price = Column(Numeric)
    discount_rate = Column(Numeric)
    discount_fixed = Column(Numeric)
    discount_detail = Column(String(255))
    rebate_rate = Column(Numeric)
    rebate_fixed = Column(Numeric)
    rebate_detail = Column(String(255))
    all_in_discount_price = Column(Numeric)
    carpark_option = Column(Numeric) 
    update_by = Column(String(50), default=os.getlogin(), onupdate=os.getlogin())    
    update_at = Column(DateTime(timezone=False), default=func.now(), onupdate=func.now())
    create_at = Column(DateTime(timezone=False), default=func.now())