"""Respaldo de la base de datos.

  python manage.py respaldo                      crea un respaldo comprimido en data/respaldos/
  python manage.py respaldo --listar             muestra los respaldos existentes
  python manage.py respaldo --verificar ARCHIVO  comprueba que el archivo se pueda leer
  python manage.py respaldo --restaurar ARCHIVO --confirmar   vuelve la base a ese momento
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from core import respaldo


class Command(BaseCommand):
    help = "Crea, lista, verifica o restaura respaldos de la base de datos."

    def add_arguments(self, p):
        p.add_argument("--sin-mediciones", action="store_true", help="No incluye el histórico de mediciones (más liviano).")
        p.add_argument("--conservar", type=int, default=14, help="Cuántos respaldos mantener (14 por defecto).")
        p.add_argument("--listar", action="store_true")
        p.add_argument("--verificar", metavar="ARCHIVO")
        p.add_argument("--restaurar", metavar="ARCHIVO")
        p.add_argument("--confirmar", action="store_true", help="Necesario para restaurar (reemplaza datos actuales).")

    def handle(self, *a, **o):
        if o["listar"]:
            for r in respaldo.listar():
                self.stdout.write(f"{r.name}  {r.stat().st_size / 1024:.0f} KB")
            return
        if o["verificar"]:
            meta, datos = respaldo.verificar(Path(o["verificar"]))
            self.stdout.write(self.style.SUCCESS(f"Archivo válido: creado {meta['creado_en_legible']}, {len(datos)} nodos."))
            return
        if o["restaurar"]:
            if not o["confirmar"]:
                raise CommandError("Restaurar reemplaza los datos actuales. Repite el comando agregando --confirmar.")
            meta, n = respaldo.restaurar(Path(o["restaurar"]))
            self.stdout.write(self.style.SUCCESS(f"Base restaurada al {meta['creado_en_legible']} ({n} nodos). Las personas deberán volver a ingresar."))
            return
        ruta, n, tam = respaldo.crear(not o["sin_mediciones"], o["conservar"])
        self.stdout.write(self.style.SUCCESS(f"Respaldo creado: {ruta} ({n} nodos, {tam / 1024:.0f} KB)"))
