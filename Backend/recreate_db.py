from database.connection import engine
from database.models import Base

print("Dropping all existing tables...")
Base.metadata.drop_all(bind=engine)

print("Creating all tables with updated schema...")
Base.metadata.create_all(bind=engine)

print("Database Schema Recreated Successfully!")
