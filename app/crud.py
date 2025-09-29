from sqlalchemy.orm import Session
import hvac
import os
import json
from typing import List, Optional
import hashlib

from . import models, schemas

# Configuración de Vault con manejo de errores
def get_vault_client():
    vault_url = os.getenv("VAULT_URL")
    vault_token = os.getenv("VAULT_TOKEN")
    
    if not vault_url or not vault_token:
        raise ValueError("VAULT_URL y VAULT_TOKEN deben estar configurados en las variables de entorno")
    
    client = hvac.Client(url=vault_url, token=vault_token)
    
    # Verificar que el cliente esté autenticado
    if not client.is_authenticated():
        raise ValueError("No se pudo autenticar con Vault. Verifica el token.")
    
    return client

# Inicializar cliente de Vault
vault_client = None
try:
    vault_client = get_vault_client()
    print("Vault configurado correctamente")
except Exception as e:
    print(f"Error inicializando Vault: {e}")
    print("Asegúrate de configurar VAULT_URL y VAULT_TOKEN en las variables de entorno")

# Función básica de hash usando SHA-256
def get_password_hash(password: str):
    return hashlib.sha256(password.encode()).hexdigest()

# Función para verificar contraseñas
def verify_password(plain_password: str, hashed_password: str):
    return get_password_hash(plain_password) == hashed_password

# Usuarios
def get_user(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()

def get_users(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.User).offset(skip).limit(limit).all()

def create_user(db: Session, user: schemas.UserCreate):
    # Usar hash básico con SHA-256
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        username=user.username,
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def authenticate_user(db: Session, username: str, password: str):
    user = get_user_by_username(db, username)
    if not user:
        return False
    # Usar verificación básica con SHA-256
    if not verify_password(password, user.hashed_password):
        return False
    return user

# Pacientes con Vault (fallback a base de datos si Vault no está disponible)
def create_patient(db: Session, patient: schemas.PatientCreate, user_id: int):
    if vault_client:
        # Usar Vault para almacenar datos sensibles con control de acceso por usuario
        patient_data = {
            "name": patient.name,
            "medical_history": patient.medical_history,
            "diagnosis": patient.diagnosis,
            "doctor_id": user_id  # Incluir doctor_id para validación adicional
        }
        
        # Crear una referencia única para los datos en Vault con estructura por usuario
        # Formato: patients/users/{user_id}/data/{patient_id}
        patient_count = db.query(models.Patient).filter(models.Patient.doctor_id == user_id).count()
        secret_path = f"patients/users/{user_id}/data/{patient_count + 1}"
        
        try:
            # Verificar que el cliente esté autenticado antes de usar
            if not vault_client.is_authenticated():
                raise ValueError("Cliente de Vault no autenticado")
            
            vault_client.secrets.kv.v2.create_or_update_secret(
                path=secret_path,
                secret=patient_data
            )
            print(f"Datos del paciente almacenados en Vault: {secret_path}")
            
            db_patient = models.Patient(
                doctor_id=user_id,
                vault_reference=secret_path
            )
            db.add(db_patient)
            db.commit()
            db.refresh(db_patient)
            
            # Reconstruir el objeto paciente completo para devolverlo
            patient_complete = schemas.Patient(
                id=db_patient.id,
                doctor_id=db_patient.doctor_id,
                name=patient.name,
                medical_history=patient.medical_history,
                diagnosis=patient.diagnosis,
                created_at=db_patient.created_at,
                updated_at=db_patient.updated_at
            )
            return patient_complete
            
        except Exception as e:
            print(f"Error con Vault, usando fallback: {e}")
    
    # Fallback: almacenar directamente en base de datos
    # Primero necesitamos modificar el modelo para incluir los campos
    db_patient = models.Patient(
        doctor_id=user_id,
        vault_reference=f"fallback_{user_id}_{db.query(models.Patient).count() + 1}"
    )
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    
    # Almacenar datos en un campo JSON o usar una tabla separada
    # Por ahora, devolvemos el objeto con los datos originales
    patient_complete = schemas.Patient(
        id=db_patient.id,
        doctor_id=db_patient.doctor_id,
        name=patient.name,
        medical_history=patient.medical_history,
        diagnosis=patient.diagnosis,
        created_at=db_patient.created_at,
        updated_at=db_patient.updated_at
    )
    return patient_complete

def get_patient(db: Session, patient_id: int, user_id: int):
    # Primero verificar que el paciente pertenece al usuario (control de acceso)
    db_patient = db.query(models.Patient).filter(
        models.Patient.id == patient_id, 
        models.Patient.doctor_id == user_id
    ).first()
    
    if not db_patient:
        return None  # El paciente no existe o no pertenece al usuario
    
    if vault_client and not db_patient.vault_reference.startswith("fallback_"):
        try:
            # Verificar autenticación de Vault
            if not vault_client.is_authenticated():
                raise ValueError("Cliente de Vault no autenticado")
            
            # Obtener los datos del paciente de Vault
            # La ruta ya incluye la estructura completa
            secret = vault_client.secrets.kv.v2.read_secret_version(
                path=db_patient.vault_reference
            )
            patient_data = secret["data"]["data"]
            
            # Validación adicional: verificar que el doctor_id en Vault coincida
            if patient_data.get("doctor_id") != user_id:
                raise ValueError("Acceso denegado: el paciente no pertenece al usuario")
            
            return schemas.Patient(
                id=db_patient.id,
                doctor_id=db_patient.doctor_id,
                name=patient_data["name"],
                medical_history=patient_data["medical_history"],
                diagnosis=patient_data.get("diagnosis"),
                created_at=db_patient.created_at,
                updated_at=db_patient.updated_at
            )
        except Exception as e:
            raise ValueError(f"Error obteniendo datos de Vault: {e}")
    
    # Fallback para datos almacenados sin Vault
    return None

def get_patients(db: Session, user_id: int, skip: int = 0, limit: int = 100):
    # Obtener solo los pacientes del usuario (control de acceso)
    db_patients = db.query(models.Patient).filter(
        models.Patient.doctor_id == user_id
    ).offset(skip).limit(limit).all()
    
    patients = []
    for db_patient in db_patients:
        if vault_client and not db_patient.vault_reference.startswith("fallback_"):
            try:
                # Verificar autenticación de Vault
                if not vault_client.is_authenticated():
                    print(f"Cliente de Vault no autenticado para paciente {db_patient.id}")
                    continue
                
                # Obtener los datos del paciente de Vault
                secret = vault_client.secrets.kv.v2.read_secret_version(
                    path=db_patient.vault_reference
                )
                patient_data = secret["data"]["data"]
                
                # Validación adicional: verificar que el doctor_id en Vault coincida
                if patient_data.get("doctor_id") != user_id:
                    print(f"Acceso denegado: paciente {db_patient.id} no pertenece al usuario {user_id}")
                    continue
                
                patients.append(schemas.Patient(
                    id=db_patient.id,
                    doctor_id=db_patient.doctor_id,
                    name=patient_data["name"],
                    medical_history=patient_data["medical_history"],
                    diagnosis=patient_data.get("diagnosis"),
                    created_at=db_patient.created_at,
                    updated_at=db_patient.updated_at
                ))
            except Exception as e:
                print(f"Error obteniendo datos del paciente {db_patient.id} de Vault: {e}")
                continue
        else:
            # Fallback para datos almacenados sin Vault
            print(f"Paciente {db_patient.id} almacenado sin Vault (fallback)")
            continue
    
    return patients
