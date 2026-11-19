"""Crea datos sintéticos para el Compose local (nunca usar en otro ambiente)."""

import getpass
import os

from auth.user_manager import UserManager


def main():
    if os.environ.get("DB_HOST") != "postgres" or os.environ.get("FHIR_BASE_URL") != "http://blaze:8080/fhir":
        raise RuntimeError("Este comando solo puede ejecutarse en compose.local.yml")
    username = input("Usuario local administrador [admin_local]: ").strip() or "admin_local"
    users = UserManager()
    if users.get_user_by_username(username):
        print("El usuario local ya existe")
    else:
        print("La contraseña no se muestra mientras la escribe.")
        while True:
            password = getpass.getpass("Contraseña local (mínimo 10 caracteres): ")
            if len(password) < 10:
                print("La contraseña debe tener mínimo 10 caracteres. Inténtelo de nuevo.")
                continue
            confirmation = getpass.getpass("Repita la contraseña: ")
            if password == confirmation:
                break
            print("Las contraseñas no coinciden. Inténtelo de nuevo.")
        users.create_user(username, password, "super_admin", "manual")
        print("Usuario local creado")
if __name__ == "__main__":
    main()
