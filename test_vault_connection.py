#!/usr/bin/env python3
"""
Script para probar la conexión con Vault
"""

import os
import hvac
from dotenv import load_dotenv

def test_vault_connection():
    """Prueba la conexión con Vault"""
    load_dotenv()
    
    vault_url = os.getenv("VAULT_URL")
    vault_token = os.getenv("VAULT_TOKEN")
    
    print("=== Prueba de Conexión con Vault ===")
    print(f"VAULT_URL: {vault_url}")
    print(f"VAULT_TOKEN: {'*' * len(vault_token) if vault_token else 'No configurado'}")
    
    if not vault_url or not vault_token:
        print("❌ Error: VAULT_URL y VAULT_TOKEN deben estar configurados")
        return False
    
    try:
        # Crear cliente de Vault
        client = hvac.Client(url=vault_url, token=vault_token)
        
        # Verificar autenticación
        if not client.is_authenticated():
            print("❌ Error: No se pudo autenticar con Vault")
            return False
        
        print("✅ Autenticación exitosa con Vault")
        
        # Verificar que el motor KV v2 esté habilitado
        try:
            # Intentar leer un secreto de prueba
            test_path = "patients/users/test/data/test"
            test_data = {"test": "data", "doctor_id": 1}
            
            # Crear secreto de prueba
            client.secrets.kv.v2.create_or_update_secret(
                path=test_path,
                secret=test_data
            )
            print("✅ Escritura en Vault exitosa")
            
            # Leer secreto de prueba
            secret = client.secrets.kv.v2.read_secret_version(path=test_path)
            retrieved_data = secret["data"]["data"]
            
            if retrieved_data == test_data:
                print("✅ Lectura de Vault exitosa")
            else:
                print("❌ Error: Los datos leídos no coinciden con los escritos")
                return False
            
            # Limpiar secreto de prueba
            client.secrets.kv.v2.delete_metadata_and_all_versions(path=test_path)
            print("✅ Limpieza de datos de prueba exitosa")
            
        except Exception as e:
            print(f"❌ Error en operaciones KV: {e}")
            return False
        
        print("\n🎉 ¡Vault está configurado correctamente!")
        return True
        
    except Exception as e:
        print(f"❌ Error de conexión con Vault: {e}")
        return False

if __name__ == "__main__":
    success = test_vault_connection()
    exit(0 if success else 1)
