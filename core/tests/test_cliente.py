"""Cliente particular: compra un equipo, se registra con su clave de activación y recibe sus propias alertas y servicio técnico."""
import json

from django.test import Client

from core import repo
from core.management.commands.usuarios_demo import CLAVE_ACTIVACION_DEMO, CODIGO_EQUIPO_VENTA, asegurar_equipo_venta_demo
from core.tests.base import Base

PW = "Cliente-Prueba-2026!x"


class ClienteParticular(Base):
    def setUp(self):
        super().setUp()
        self.assertIsNotNone(asegurar_equipo_venta_demo())
        self.adm, self.csrf_a = self.entrar("administrador")

    def registrar(self, correo="ana@ejemplo.cl", clave=CLAVE_ACTIVACION_DEMO, codigo=CODIGO_EQUIPO_VENTA):
        c = Client()
        r = c.post("/api/auth/registro", json.dumps({"email": correo, "nombre": "Ana Pérez", "password": PW, "codigo_dispositivo": codigo,
                                                      "clave_activacion": clave, "nombre_cultivo": "Albahaca"}), content_type="application/json")
        return c, r

    def test_registro_entrega_el_equipo_una_sola_vez(self):
        c, r = self.registrar()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["usuario"]["rol"], "cliente")
        self.assertEqual(c.get("/api/auth/me").status_code, 200)
        _, r2 = self.registrar("otra@ejemplo.cl")                      # la clave es de un solo uso
        self.assertEqual(r2.status_code, 400)
        _, r3 = self.registrar("mala@ejemplo.cl", clave="AAAA-BBBB-CCCC")
        self.assertEqual(r3.status_code, 400)

    def test_el_cliente_solo_ve_lo_suyo_y_el_supervisor_no_lo_ve(self):
        c, _ = self.registrar()
        mias = c.get("/api/instalaciones").json()
        self.assertEqual(len(mias), 1)
        self.assertEqual([d["codigo"] for d in c.get("/api/dispositivos").json()], [CODIGO_EQUIPO_VENTA])
        sup, _ = self.entrar("supervisor")
        self.assertNotIn(mias[0]["id"], [i["id"] for i in sup.get("/api/instalaciones").json()])
        self.assertNotIn(CODIGO_EQUIPO_VENTA, [d["codigo"] for d in sup.get("/api/dispositivos").json()])

    def test_solicita_tecnico_a_la_bolsa_y_puede_cancelar(self):
        c, _ = self.registrar()
        csrf = c.get("/api/auth/me").json()["csrfToken"]
        disp = c.get("/api/dispositivos").json()[0]
        r = self.post(c, csrf, "/api/mantenciones", {"dispositivo_id": disp["id"], "tipo": "tecnico", "accion": "mantencion", "nota": "Revisión preventiva del equipo"})
        self.assertEqual(r.status_code, 201, r.content)
        r2 = self.post(c, csrf, "/api/mantenciones", {"dispositivo_id": disp["id"], "tipo": "tecnico", "nota": "Quiero este técnico", "tecnico_id": "x"})
        self.assertEqual(r2.status_code, 201)                      # el técnico que pida se ignora: va a la bolsa común
        tec, _ = self.entrar("tecnico")
        lista = tec.get("/api/mantenciones").json()
        self.assertEqual(len(lista), 2)
        self.assertTrue(all(not m.get("tecnico_id") for m in lista))
        mid = r.json().get("id") or lista[0]["id"]
        self.assertEqual(self.patch(c, csrf, f"/api/mantenciones/{mid}", {"estado": "cancelada", "nota": "Ya no hace falta"}).status_code, 204)
        sup, _ = self.entrar("supervisor")
        self.assertEqual(sup.get("/api/mantenciones").json(), [])

    def test_clave_de_activacion_solo_la_genera_el_administrador(self):
        did = next(d["id"] for d in self.adm.get("/api/dispositivos").json() if d["codigo"] == CODIGO_EQUIPO_VENTA)
        r = self.post(self.adm, self.csrf_a, f"/api/dispositivos/{did}/clave-activacion")
        self.assertEqual(r.status_code, 200, r.content)
        c, _ = self.registrar("luis@ejemplo.cl", clave=r.json()["clave"])
        self.assertEqual(_.status_code, 201)
        self.assertEqual(self.post(self.adm, self.csrf_a, f"/api/dispositivos/{did}/clave-activacion").status_code, 409)
        enc, csrf = self.entrar("encargado_cultivo")
        self.assertEqual(self.post(enc, csrf, f"/api/dispositivos/{did}/clave-activacion").status_code, 403)

    def test_cliente_no_puede_ser_creado_sin_registro_con_equipo(self):
        c = Client()
        r = c.post("/api/auth/registro", json.dumps({"email": "x@ejemplo.cl", "nombre": "X Y", "password": PW}), content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_cliente_demo_listo_para_ingresar(self):
        from core.management.commands.usuarios_demo import CORREO_CLIENTE_DEMO, asegurar_cliente_demo
        pw = asegurar_cliente_demo()
        self.assertTrue(pw)
        c = Client()
        r = c.post("/api/auth/login", json.dumps({"email": CORREO_CLIENTE_DEMO, "password": pw}), content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["usuario"]["rol"], "cliente")
        self.assertEqual(len(c.get("/api/dispositivos").json()), 1)
        self.assertIsNone(asegurar_cliente_demo())                  # idempotente


class BaseLegible(Base):
    def test_las_escrituras_llevan_fecha_hora_y_nombres_completos(self):
        from core.rtdb import rtdb
        self.assertEqual(self.enviar([self.med("CAU1", "caudal", 2.0, "L/min")]).status_code, 200)
        sid = next(s["id"] for s in repo.lista("sensores") if s["codigo"] == "CAU1")
        clave, m = rtdb().rango(f"mediciones/{sid}", ultimos=1)[0]
        self.assertEqual(set(m), {"valor", "estado_conexion", "origen", "fecha_hora"})
        self.assertRegex(m["fecha_hora"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
        u = rtdb().get(f"ultima/{sid}")
        self.assertIn("medido_en_legible", u)
        self.assertIn("creado_en_legible", next(iter(rtdb().get("usuarios").values())))

    def test_legibilizar_base_convierte_lo_antiguo_y_la_lectura_acepta_ambos(self):
        from django.core.management import call_command
        from core.rtdb import rtdb
        sid = next(s["id"] for s in repo.lista("sensores") if s["codigo"] == "CAU1")
        ahora = 1_795_400_000_000
        rtdb().borrar(f"mediciones/{sid}")
        rtdb()._pedir("PUT", f"mediciones/{sid}/{ahora:013d}", cuerpo={"v": 1.5, "o": "manual"})        # formato antiguo, sin pasar por el anotador
        rtdb()._pedir("PUT", f"ultima/{sid}", cuerpo={"ts": ahora, "valor": 1.5, "conexion": "conectado"})
        call_command("legibilizar_base", stdout=__import__("io").StringIO())
        self.assertEqual(rtdb().get(f"mediciones/{sid}/{ahora:013d}"), {"valor": 1.5, "estado_conexion": "conectado", "origen": "manual",
                                                                          "fecha_hora": rtdb().get(f"mediciones/{sid}/{ahora:013d}/fecha_hora")})
        u = rtdb().get(f"ultima/{sid}")
        self.assertEqual((u["medido_en"], u["estado_conexion"]), (ahora, "conectado"))
        self.assertIn("fecha_hora", rtdb().get(f"mediciones/{sid}/{ahora:013d}"))
        self.assertIn("_titulo", rtdb().get("_leeme"))

    def test_los_codigos_llevan_al_lado_su_nombre(self):
        from core.rtdb import rtdb
        uid = next(u["id"] for u in repo.lista("usuarios") if u["rol"] == "administrador")
        sid = next(s["id"] for s in repo.lista("sensores") if s["codigo"] == "CAU1")
        rtdb().update({"mantenciones/prueba": {"creada_por": uid, "sensor_id": sid, "creada_en": 1_795_400_000_000}})
        r = rtdb().get("mantenciones/prueba")
        self.assertIn("(administrador)", r["creada_por_legible"])
        self.assertRegex(r["sensor_id_legible"], r"\[AQB-0\d\]$")
        self.assertEqual(r["creada_en_legible"], "2026-11-22 23:13:20")
        u = rtdb().get(f"usuarios/{uid}")
        self.assertIn("instalaciones_legible", u) if u.get("instalaciones") else None

    def test_diccionario_traduce_codigos(self):
        from core import diccionario
        from core.rtdb import rtdb
        diccionario.actualizar()
        sid = next(s["id"] for s in repo.lista("sensores") if s["codigo"] == "CAU1")
        d = rtdb().get("_diccionario")
        self.assertRegex(d["sensores"][sid], r"\[AQB-0\d\]$")
        self.assertTrue(all(v for v in d["usuarios"].values()))

    def test_normalizar_escala_corrige_valores_mal_convertidos(self):
        from core.management.commands.seed_demo import normalizar_escala
        from core.rtdb import rtdb
        did = next(d["id"] for d in repo.lista("dispositivos") if d["codigo"] == "AQB-01")
        sid = next(s["id"] for s in repo.lista("sensores") if s["dispositivo_id"] == did and s["codigo"] == "CON1")
        rtdb().borrar(f"mediciones/{sid}")
        base = 1_795_300_000_000
        rtdb().update({f"mediciones/{sid}/{base + i * 60000:013d}": {"valor": v, "estado_conexion": "conectado", "origen": "semilla"} for i, v in enumerate([21750, 21800, 0.35, 87.0])})
        self.assertGreater(normalizar_escala(), 0)
        valores = sorted(m["valor"] for _, m in rtdb().rango(f"mediciones/{sid}"))
        self.assertTrue(all(21.9 <= v <= 350 for v in valores), valores)
        self.assertEqual(normalizar_escala(), 0)


class ValoresPorCultivo(Base):
    """Los umbrales y niveles de cada cultivo salen de las tablas del informe (no son genéricos)."""

    def reglas(self, cultivo):
        return {r["nombre"].split(": ", 1)[1]: r for r in rtdb_reglas() if r["nombre"].startswith(f"{cultivo}: ")}

    def test_umbrales_distintos_por_cultivo_segun_el_informe(self):
        esperado = {                                               # (pH ácido, pH alcalino, EC baja, EC alta, solución alta, humedad baja, luz solar baja)
            "Lechuga": (5.0, 7.0, 1.5, 2.5, 25, 45, 150), "Albahaca": (5.5, 6.5, 1.1, 1.6, 24, 50, 80),
            "Tomate cherry": (5.5, 6.5, 1.6, 4.2, 27, 50, 50), "Frutilla": (5.5, 6.5, 1.8, 2.0, 30, 40, 115)}
        for cultivo, (ph1, ph2, ec1, ec2, ts, hum, luz) in esperado.items():
            r = self.reglas(cultivo)
            with self.subTest(cultivo=cultivo):
                self.assertEqual([r["pH demasiado ácido"]["umbral"], r["pH demasiado alcalino"]["umbral"], r["nutrientes bajos"]["umbral"], r["nutrientes altos"]["umbral"],
                                  r["temperatura de la solución alta"]["umbral"], r["humedad ambiental baja"]["umbral"], r["falta de luz solar"]["umbral"]],
                                 [ph1, ph2, ec1, ec2, ts, hum, luz])

    def test_tomate_sin_referencia_de_temperatura_ambiente_no_alerta_por_calor(self):
        self.assertNotIn("temperatura ambiente alta", self.reglas("Tomate cherry"))
        self.assertEqual(self.reglas("Lechuga")["temperatura ambiente alta"]["umbral"], 27)

    def test_unidades_del_informe(self):
        from core.rtdb import rtdb
        t = rtdb().get("tipos_sensor")
        self.assertEqual((t["nutrientes"]["unidad"], t["luz_intensidad"]["unidad"], t["consumo_hidrico"]["unidad"], t["nitrogeno"]["unidad"]),
                         ("mS/cm", "µmol/m²/s", "mL/planta/día", "mg/L"))

    def test_actualizar_una_base_antigua(self):
        from core.management.commands.seed_demo import ajustar_valores_cultivo
        from core.rtdb import rtdb
        reglas = rtdb().get("reglas")
        rid = next(k for k, r in reglas.items() if r["nombre"] == "Lechuga: nutrientes bajos")
        rtdb().update({f"reglas/{rid}/umbral": 525, "tipos_sensor/nutrientes/unidad": "ppm"})      # imita la base anterior
        self.assertGreater(ajustar_valores_cultivo(), 0)
        self.assertEqual(rtdb().get(f"reglas/{rid}/umbral"), 1.5)
        self.assertEqual(rtdb().get("tipos_sensor/nutrientes/unidad"), "mS/cm")
        self.assertEqual(ajustar_valores_cultivo(), 0)             # segunda vez: no toca nada


def rtdb_reglas():
    from core.rtdb import rtdb
    return list((rtdb().get("reglas") or {}).values())
