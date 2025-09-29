from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import hvac
import os
from typing import List

from . import models, schemas, crud
from .database import engine, get_db
from .auth import create_access_token, get_current_user

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Health Archive API")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Vault client setup
vault_client = hvac.Client(
    url=os.getenv("VAULT_URL"),
    token=os.getenv("VAULT_TOKEN")
)

@app.options("/register")
async def register_options():
    return {"message": "OK"}

@app.post("/register", response_model=schemas.User)
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = crud.get_user_by_email(db, email=user.email)
    if db_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )
    return crud.create_user(db=db, user=user)

@app.options("/login")
async def login_options():
    return {"message": "OK"}

@app.post("/login", response_model=schemas.Token)
async def login(
    user_credentials: schemas.UserLogin,
    db: Session = Depends(get_db)
):
    user = crud.authenticate_user(db, user_credentials.email, user_credentials.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@app.options("/patients/")
async def patients_options():
    return {"message": "OK"}

@app.post("/patients/", response_model=schemas.Patient)
async def create_patient(
    patient: schemas.PatientCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return crud.create_patient(db=db, patient=patient, user_id=current_user.id)

@app.get("/patients/", response_model=List[schemas.Patient])
async def read_patients(
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    patients = crud.get_patients(db, user_id=current_user.id, skip=skip, limit=limit)
    return patients