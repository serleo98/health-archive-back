from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from pydantic import BaseModel

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    email = Column(String, unique=True, index=True)

class Patient(Base):
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, index=True)
    doctor_id = Column(Integer, ForeignKey("users.id"))
    vault_reference = Column(String, unique=True)  # Reference to patient data in Vault

# Pydantic models for request/response
class UserCreate(BaseModel):
    username: str
    email: str
    password: str

class PatientCreate(BaseModel):
    name: str
    medical_history: str
    diagnosis: str