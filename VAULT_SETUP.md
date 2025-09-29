# Configuración de Vault para Health Archive

## Variables de Entorno Requeridas

Crea un archivo `.env` en la raíz del proyecto con las siguientes variables:

```env
# Configuración de la base de datos
DATABASE_URL=postgresql://usuario:password@localhost:5432/health_archive

# Configuración de JWT
SECRET_KEY=tu_secret_key_muy_seguro_aqui

# Configuración de Vault
VAULT_URL=https://tu-vault-server.com
VAULT_TOKEN=tu_token_de_vault_aqui

# Configuración de la aplicación
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

## Configuración de Vault

### 1. Habilitar el motor KV v2
```bash
vault secrets enable -path=patients kv-v2
```

### 2. Crear una política para la aplicación
```bash
vault policy write health-archive-policy - <<EOF
path "patients/data/*" {
  capabilities = ["create", "read", "update", "delete"]
}
EOF
```

### 3. Crear un token con la política
```bash
vault token create -policy=health-archive-policy
```

### 4. Usar el token generado en VAULT_TOKEN

## Estructura de Datos en Vault

Los datos de pacientes se almacenan con control de acceso por usuario en la ruta:
```
patients/users/{user_id}/data/{patient_id}
```

Ejemplo:
```
patients/users/1/data/1
```

Contenido:
```json
{
  "name": "Juan Pérez",
  "medical_history": "Historia médica del paciente",
  "diagnosis": "Diagnóstico médico",
  "doctor_id": 1
}
```

### Política de Acceso Recomendada

```bash
vault policy write health-archive-policy - <<EOF
# Permitir acceso solo a los datos del usuario específico
path "patients/users/{{identity.entity.aliases.auth_userpass_*.*.name}}/data/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# O alternativamente, usar metadata para control de acceso
path "patients/users/*/data/*" {
  capabilities = ["create", "read", "update", "delete"]
  required_parameters = ["doctor_id"]
}
EOF
```

## Solución de Problemas

### Error: "permission denied" o "invalid token"
1. Verifica que el token tenga los permisos correctos
2. Asegúrate de que el motor KV v2 esté habilitado
3. Verifica que la política esté correctamente configurada

### Error: "Vault no está configurado correctamente"
1. Verifica que VAULT_URL y VAULT_TOKEN estén configurados
2. Asegúrate de que el servidor de Vault esté accesible
3. Verifica que el token sea válido y no haya expirado
