from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import json

router = APIRouter()

@router.post("/register", response_model=schemas.User)
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = crud.get_user_by_email(db, email=user.email)
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    return crud.create_user(db=db, user=user)

@router.post("/patients", status_code=status.HTTP_201_CREATED)
async def create_patient(
    patient: schemas.PatientCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Store sensitive data in Vault
    patient_data = patient.dict()
    vault_path = f"secret/patients/{current_user.id}/{uuid.uuid4()}"
    
    vault_client.secrets.kv.v2.create_or_update_secret(
        path=vault_path,
        secret=dict(data=patient_data)
    )
    
    # Store reference in database
    db_patient = models.Patient(
        doctor_id=current_user.id,
        vault_reference=vault_path
    )
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    return {"id": db_patient.id, "message": "Patient created successfully"}

@router.get("/patients", response_model=List[schemas.Patient])
async def get_patients(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    db_patients = db.query(models.Patient).filter(
        models.Patient.doctor_id == current_user.id
    ).all()
    
    patients_data = []
    for patient in db_patients:
        # Retrieve data from Vault
        secret = vault_client.secrets.kv.v2.read_secret_version(
            path=patient.vault_reference
        )
        patient_data = secret['data']['data']
        patient_data['id'] = patient.id
        patients_data.append(patient_data)
    
    return patients_data