"""
Script de inicialización del sistema.
Crea el usuario super admin si no existe.
"""

import os
import csv
import uuid
from datetime import datetime
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auth.crypto_helper import encrypt_password

def init_super_admin():
    """Inicializa el usuario super admin."""
    csv_path = 'data/users.csv'
    
    # Crear directorio si no existe
    os.makedirs('data', exist_ok=True)
    
    # Verificar si ya existe el archivo y tiene usuarios
    if os.path.exists(csv_path):
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            users = list(reader)
            if users:
                print("OK - Usuario super admin ya existe")
                return
    
    # Credenciales del super admin
    username = "@dmin_2025"
    password = "Admin@2025#Sec"
    
    # Crear usuario
    user = {
        'id_user': str(uuid.uuid4()),
        'user_name': username,
        'rol': 'super_admin',
        'create_datetime': datetime.now().isoformat(),
        'tipo_asignacion': 'manual',
        'practitioner_id': ''
    }
    
    # Escribir users.csv
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=user.keys())
        writer.writeheader()
        writer.writerow(user)
    
    # Escribir passwords.csv con contraseña encriptada
    pwd_path = 'data/passwords.csv'
    encrypted_pwd = encrypt_password(password)
    with open(pwd_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['user_name', 'password'])
        writer.writerow([username, encrypted_pwd])
    
    print("=" * 60)
    print("OK - Usuario super admin creado exitosamente")
    print("=" * 60)
    print(f"Usuario: {username}")
    print(f"Contrasena: {password}")
    print("=" * 60)
    print("IMPORTANTE: Guarde estas credenciales en un lugar seguro")
    print("=" * 60)

if __name__ == '__main__':
    init_super_admin()
