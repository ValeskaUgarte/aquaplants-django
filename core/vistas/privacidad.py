"""Derechos de las personas sobre sus datos personales (Ley 19.628 y Ley 21.719): acceso/portabilidad y supresión.

  * GET  /api/mis-datos           descarga en JSON todo lo que el sistema guarda de la persona que lo pide.
  * POST /api/mi-cuenta/eliminar  (solo clientes particulares) elimina la cuenta: borra nombre, correo y contraseña, cierra
                                  sus sesiones y desactiva sus equipos. Las mediciones de sus cultivos se conservan sin
                                  nombre asociado. Los registros de auditoría se mantienen por seguridad, solo con un identificador.
Las cuentas de la empresa (administrador, supervisor, encargado, técnico) las da de baja el administrador.
"""
from django.conf import settings
from django.http import JsonResponse

from core import repo, seguridad
from core.http import Campo, ErrorApi, ip_cliente, ruta, sin_contenido, texto, validar
from core.rtdb import rtdb
from core.util import ahora_ms, fecha_legible


@ruta(("GET",))
def mis_datos(request):
    u = request.usuario
    uid = u["id"]
    completo = rtdb().get(f"usuarios/{uid}", {})
    perfil = {k: v for k, v in completo.items() if k in ("email", "nombre", "rol", "creado_en", "creado_en_legible", "activo", "totp_activo")}
    instalaciones = [{"nombre": i.get("nombre"), "codigo": i.get("codigo"), "descripcion": i.get("descripcion")}
                     for k, i in repo.col("instalaciones").items() if k in (completo.get("instalaciones") or {}) or i.get("propietario_id") == uid]
    equipos = [{"codigo": d.get("codigo"), "estado": d.get("estado"), "ultima_comunicacion": fecha_legible(d.get("ultima_comunicacion")) if d.get("ultima_comunicacion") else None}
               for k, d in repo.col("dispositivos").items() if k in (completo.get("dispositivos") or {}) or d.get("propietario_id") == uid]
    solicitudes = [{"fecha_hora": fecha_legible(m.get("creada_en")), "estado": m.get("estado"), "tipo": m.get("tipo"), "descripcion": m.get("descripcion")}
                   for m in repo.lista("mantenciones") if m.get("creada_por") == uid]
    acciones = [{"fecha_hora": fecha_legible(r.get("ts")), "accion": r.get("accion"), "ip": r.get("ip")}
                for _, r in rtdb().rango("auditoria", ultimos=2000) if r.get("usuario_id") == uid][-200:]
    seguridad.registrar_auditoria(usuario_id=uid, accion="datos_descargados", entidad="usuario", entidad_id=uid, ip=ip_cliente(request))
    r = JsonResponse({"generado_en": fecha_legible(ahora_ms()), "perfil": perfil, "instalaciones": instalaciones, "equipos": equipos, "solicitudes_de_tecnico": solicitudes,
                      "ultimas_acciones": acciones, "nota": "No incluye contraseñas ni secretos; se guardan cifrados y no son legibles."},
                     json_dumps_params={"ensure_ascii": False, "indent": 2})
    r["Content-Disposition"] = 'attachment; filename="mis-datos-aquaplants.json"'
    return r


@ruta(("POST",), roles=("cliente",), limite="login")
def eliminar_cuenta(request):
    d = validar(request.cuerpo, {"password": Campo(texto(1, 128)), "confirmacion": Campo(texto(1, 20))})
    u = repo.usuario_por_email(request.usuario["email"])
    if d["confirmacion"].strip().upper() != "ELIMINAR":
        raise ErrorApi(400, "confirmacion_invalida", "Escribe ELIMINAR para confirmar.")
    if not seguridad.verificar_password(d["password"], u["hash"]):
        raise ErrorApi(403, "password_incorrecta", "La contraseña no es correcta.")
    uid, email = u["id"], u["email"]
    mapa = {f"indice_email/{repo.clave_email(email)}": None,
            f"usuarios/{uid}": {"nombre": "Cuenta eliminada", "email": f"eliminado-{uid[:8]}@eliminado.invalid", "rol": "cliente", "activo": False,
                                "eliminada_en": ahora_ms()}}
    for k, dsp in repo.col("dispositivos").items():
        if dsp.get("propietario_id") == uid:
            mapa[f"dispositivos/{k}/activo"] = False
    seguridad.revocar_sesiones_usuario(uid)
    rtdb().update(mapa)
    repo.invalidar()
    seguridad.invalidar_cache_sesiones()
    seguridad.registrar_auditoria(usuario_id=uid, accion="cuenta_eliminada_por_titular", entidad="usuario", entidad_id=uid, ip=ip_cliente(request))
    respuesta = sin_contenido()
    respuesta.delete_cookie(settings.AQ["COOKIE_SESION"], path="/", samesite="Strict")
    return respuesta
