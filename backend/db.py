import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase,sessionmaker
load_dotenv()
engine=create_engine(os.getenv('DATABASE_URL','postgresql+psycopg://postgres:password@localhost:5432/hbot'),pool_pre_ping=True)
Session=sessionmaker(bind=engine,expire_on_commit=False)
class Base(DeclarativeBase): pass
def get_db():
    with Session() as db: yield db
