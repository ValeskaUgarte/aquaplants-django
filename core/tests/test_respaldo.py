"""Pruebas del respaldo y la restauración de la base."""
import io

from django.core.management import call_command
from django.core.management.base import CommandError

from core import respaldo
from core.rtdb import rtdb
from core.tests.base import Base


class RespaldoTests(Base):
    def test_respaldo_no_incluye_sesiones_y_se_puede_verificar(self):
        rtdb().set("sesiones/abc", {"uid": "x", "expira": 1})
        ruta, nodos, tam = respaldo.crear()
        meta, datos = respaldo.verificar(ruta)
        self.assertNotIn("sesiones", datos)
        self.assertIn("usuarios", datos)
        self.assertIn("creado_en_legible", meta)
        self.assertGreater(tam, 0)

    def test_restaurar_vuelve_al_momento_del_respaldo(self):
        c = rtdb()
        c.set("parametros/prueba_respaldo", {"valor": "antes"})
        ruta, _, _ = respaldo.crear(con_mediciones=False)
        c.set("parametros/prueba_respaldo", {"valor": "despues"})
        out = io.StringIO()
        with self.assertRaises(CommandError):
            call_command("respaldo", restaurar=str(ruta), stdout=out)          # sin --confirmar no hace nada
        self.assertEqual(c.get("parametros/prueba_respaldo")["valor"], "despues")
        call_command("respaldo", restaurar=str(ruta), confirmar=True, stdout=out)
        self.assertEqual(c.get("parametros/prueba_respaldo")["valor"], "antes")

    def test_solo_conserva_los_ultimos(self):
        for _ in range(3):
            respaldo.crear(con_mediciones=False, conservar=2)
        self.assertLessEqual(len(respaldo.listar()), 2)


class PrivacidadTests(Base):
    def _cliente(self):
        import json
        from django.test import Client
        from core.management.commands.usuarios_demo import asegurar_usuarios_demo, asegurar_cliente_demo, CORREO_CLIENTE_DEMO
        extra = asegurar_usuarios_demo()
        asegurar_cliente_demo()
        pw = next((x["password"] for x in extra if x.get("email") == CORREO_CLIENTE_DEMO), None) or extra[0]["password"]
        c = Client()
        r = c.post("/api/auth/login", json.dumps({"email": CORREO_CLIENTE_DEMO, "password": pw}), content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return c, r.json()["csrfToken"], pw

    def test_descargar_mis_datos_y_eliminar_cuenta(self):
        import json
        c, csrf, pw = self._cliente()
        r = c.get("/api/mis-datos")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d["perfil"]["email"], "cliente@aquaplants.demo")
        self.assertNotIn("hash", json.dumps(d))
        cab = {"HTTP_X_CSRF_TOKEN": csrf}
        mal = c.post("/api/mi-cuenta/eliminar", json.dumps({"password": pw, "confirmacion": "no"}), content_type="application/json", **cab)
        self.assertEqual(mal.status_code, 400)
        ok = c.post("/api/mi-cuenta/eliminar", json.dumps({"password": pw, "confirmacion": "ELIMINAR"}), content_type="application/json", **cab)
        self.assertIn(ok.status_code, (200, 204))
        self.assertIsNone(rtdb().get("indice_email/cliente@aquaplants,demo"))
        self.assertEqual(c.get("/api/auth/me").status_code, 401)
