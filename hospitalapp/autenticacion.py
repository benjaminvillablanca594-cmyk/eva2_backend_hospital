# =====================================================================
# AUTENTICACIÓN: JWT + SESIÓN DE DJANGO
# ---------------------------------------------------------------------
# Igual que en el proyecto del profesor:
#   - Al iniciar sesión se crean 2 tokens JWT (Access y Refresh).
#   - En la WEB los tokens se guardan dentro de la sesión de Django
#     (tabla django_session). El navegador solo recibe la cookie "sessionid".
#   - En POSTMAN / SWAGGER el Access Token se envía en el encabezado
#         Authorization: Bearer <access>
#
# Este archivo tiene:
#   1. estado_token(): explica por qué un token no sirve (vencido, inválido...)
#   2. JWTConMensajes: autenticación Bearer con mensajes claros en español
#   3. Funciones para registrar, renovar y revocar sesiones (SesionUsuario)
#   4. sesion_web_requerida: DECORADOR que protege las páginas HTML
#   5. SessionJWTAuthentication: permite que la API use el JWT de la sesión
# =====================================================================
from datetime import datetime, timedelta, timezone as tz
from functools import wraps

import jwt                                     # PyJWT (lo instala SimpleJWT)
from django.conf import settings
from django.contrib.auth.models import update_last_login
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.shortcuts import redirect
from django.utils import timezone

from rest_framework.authentication import BaseAuthentication, SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .models import SesionUsuario


# =====================================================================
# 1. ¿POR QUÉ NO SIRVE ESTE TOKEN?
# =====================================================================
def estado_token(token, tipo_esperado):
    """
    Revisa un token JWT y dice qué problema tiene.
    tipo_esperado: 'access' o 'refresh'.

    Devuelve: 'ausente', 'invalido', 'tipo', 'vencido', 'revocado' o 'valido'.
    """
    if not token or not isinstance(token, str):
        return 'ausente'

    try:
        # Se verifica la FIRMA con la clave secreta, pero sin revisar el
        # vencimiento todavía (para poder decir "vencido" en vez de "inválido").
        datos = jwt.decode(token, api_settings.SIGNING_KEY,
                           algorithms=[api_settings.ALGORITHM], options={'verify_exp': False})
    except jwt.PyJWTError:
        return 'invalido'           # mal copiado, modificado o firmado con otra clave

    if datos.get(api_settings.TOKEN_TYPE_CLAIM) != tipo_esperado:
        return 'tipo'               # ej: mandaron el Refresh donde va el Access

    if datos.get('exp', 0) <= datetime.now(tz.utc).timestamp():
        return 'vencido'

    if tipo_esperado == 'refresh' and BlacklistedToken.objects.filter(
            token__jti=datos.get(api_settings.JTI_CLAIM)).exists():
        return 'revocado'           # está en la lista negra (logout o ya se renovó)

    return 'valido'


MENSAJES_ACCESS = {
    'vencido': 'El Access Token venció (dura 5 minutos). Pide uno nuevo en POST /api/token/refresh/ con tu Refresh Token.',
    'tipo': 'Enviaste un Refresh Token. En el encabezado Authorization va el Access Token.',
    'invalido': 'Access Token inválido: está mal copiado, fue modificado o no es de este servidor.',
}

MENSAJES_REFRESH = {
    'ausente': 'Debes enviar el Refresh Token en el campo "refresh".',
    'vencido': 'El Refresh Token venció (dura 1 día). Inicia sesión de nuevo en POST /api/token/.',
    'revocado': 'El Refresh Token fue revocado (se cerró la sesión o ya se usó para renovar). Usa el último que recibiste o inicia sesión de nuevo.',
    'tipo': 'Enviaste un Access Token. Para renovar se usa el Refresh Token.',
    'invalido': 'Refresh Token inválido: está mal copiado, fue modificado o no es de este servidor.',
}


class TokenRechazado(AuthenticationFailed):
    """Error 401 con un mensaje propio (api_errores.py lo muestra tal cual)."""
    pass


# =====================================================================
# 2. AUTENTICACIÓN BEARER (Postman / Swagger)
# =====================================================================
class JWTConMensajes(JWTAuthentication):
    """
    Es el JWTAuthentication de SimpleJWT: lee el encabezado
        Authorization: Bearer <access>
    y valida el token. Lo único que cambia es el mensaje de error: dice
    si el token venció, es inválido o es del tipo equivocado.
    Si no viene el encabezado, devuelve None y se prueba la sesión web.
    """

    def get_validated_token(self, raw_token):
        try:
            return super().get_validated_token(raw_token)
        except InvalidToken:
            token = raw_token.decode() if isinstance(raw_token, bytes) else raw_token
            problema = estado_token(token, 'access')
            raise TokenRechazado(MENSAJES_ACCESS.get(problema, MENSAJES_ACCESS['invalido']))


# =====================================================================
# 3. REGISTRO Y ADMINISTRACIÓN DE SESIONES (tabla SesionUsuario)
# =====================================================================
DURACION_SESION = settings.SESSION_COOKIE_AGE          # 1800 s = 30 minutos


def ip_cliente(request):
    # IP desde donde llega la petición
    reenviada = request.META.get('HTTP_X_FORWARDED_FOR')
    return reenviada.split(',')[0].strip() if reenviada else request.META.get('REMOTE_ADDR')


def iniciar_sesion_web(request, usuario):
    """
    Se llama después de comprobar usuario y contraseña.
      1. Crea el Access y el Refresh Token (SimpleJWT).
      2. Crea una sesión nueva de Django y guarda ahí los tokens.
      3. Registra la sesión en la tabla SesionUsuario.
    """
    refresh = RefreshToken.for_user(usuario)       # también queda en token_blacklist_outstandingtoken
    update_last_login(None, usuario)               # fecha del último ingreso en auth_user

    # flush(): borra cualquier sesión anterior y crea una con clave nueva
    request.session.flush()
    request.session['access'] = str(refresh.access_token)
    request.session['refresh'] = str(refresh)
    request.session['usuario'] = usuario.username
    request.session.set_expiry(DURACION_SESION)    # cookie persistente de 30 minutos
    request.session.save()                         # guarda en django_session y genera la clave

    return SesionUsuario.objects.create(
        usuario=usuario,
        clave_sesion=request.session.session_key,
        jti_refresh=refresh[api_settings.JTI_CLAIM],
        ip=ip_cliente(request),
        navegador=request.META.get('HTTP_USER_AGENT', '')[:255],
        expira=timezone.now() + timedelta(seconds=DURACION_SESION),
    )


def lista_negra_por_jti(jti):
    # Pone en la lista negra el Refresh Token con ese identificador
    token = OutstandingToken.objects.filter(jti=jti).first()
    if token:
        BlacklistedToken.objects.get_or_create(token=token)


def revocar_sesion(registro, motivo='revocada'):
    """
    Cierra una sesión desde el servidor:
      - el Refresh Token queda en la lista negra (ya no puede renovar),
      - se borra la fila de django_session (la cookie deja de servir),
      - SesionUsuario queda inactiva con la fecha y el motivo.
    """
    lista_negra_por_jti(registro.jti_refresh)
    Session.objects.filter(session_key=registro.clave_sesion).delete()
    registro.activa = False
    registro.cerrada = timezone.now()
    registro.motivo_cierre = motivo
    registro.save(update_fields=['activa', 'cerrada', 'motivo_cierre'])


def cerrar_sesion_web(request):
    """Logout: revoca la sesión actual y borra la cookie."""
    refresh = request.session.get('refresh')
    if refresh:
        try:
            RefreshToken(refresh).blacklist()
        except TokenError:
            pass                                   # ya estaba vencido o en la lista negra

    registro = SesionUsuario.objects.filter(clave_sesion=request.session.session_key, activa=True).first()
    if registro:
        revocar_sesion(registro, motivo='logout')

    request.session.flush()


class SesionInvalida(Exception):
    """La sesión web no existe, venció o fue revocada."""
    pass


def access_de_la_sesion(request):
    """
    Revisa la sesión web y devuelve un Access Token VÁLIDO.
    Si el Access venció, lo renueva con el Refresh (igual que el profesor).
    Lanza SesionInvalida si no hay forma de seguir.
    """
    access = request.session.get('access')
    refresh = request.session.get('refresh')
    if not access or not refresh:
        raise SesionInvalida('No hay una sesión iniciada.')

    # ¿La sesión sigue registrada como activa? (pudo ser revocada desde otra pestaña o el admin)
    registro = SesionUsuario.objects.filter(clave_sesion=request.session.session_key).first()
    if registro is None or not registro.activa:
        raise SesionInvalida('La sesión fue cerrada o revocada.')
    if registro.expira <= timezone.now():
        revocar_sesion(registro, motivo='expirada')
        raise SesionInvalida('La sesión expiró.')

    # Access todavía válido: listo
    try:
        return AccessToken(access)
    except TokenError:
        pass

    # Access vencido: se pide uno nuevo con el Refresh Token
    try:
        serializer = TokenRefreshSerializer(data={'refresh': refresh})
        serializer.is_valid(raise_exception=True)
        nuevos = serializer.validated_data
    except Exception:
        # Puede pasar que otra petición al mismo tiempo ya lo haya renovado:
        # se leen los tokens más recientes guardados en la base de datos.
        guardada = SessionStore(session_key=request.session.session_key).load()
        if guardada.get('refresh') and guardada.get('refresh') != refresh:
            request.session['access'] = guardada['access']
            request.session['refresh'] = guardada['refresh']
            return AccessToken(guardada['access'])
        revocar_sesion(registro, motivo='expirada')
        raise SesionInvalida('No se pudo renovar el Access Token.')

    request.session['access'] = nuevos['access']
    if 'refresh' in nuevos:                        # ROTATE_REFRESH_TOKENS: llega un Refresh nuevo
        request.session['refresh'] = nuevos['refresh']
        registro.jti_refresh = RefreshToken(nuevos['refresh'], verify=False)[api_settings.JTI_CLAIM]
    registro.save(update_fields=['jti_refresh', 'ultimo_uso'])
    return AccessToken(nuevos['access'])


def sesion_valida(request):
    # True si hay una sesión web que se puede usar (para la página de login)
    try:
        access_de_la_sesion(request)
        return True
    except SesionInvalida:
        return False


# =====================================================================
# 4. DECORADOR PARA PROTEGER LAS PÁGINAS HTML
# =====================================================================
def sesion_web_requerida(vista):
    """
    DECORADOR (wrapper). Se pone encima de una vista:

        @sesion_web_requerida
        def listar_pacientes(request): ...

    Antes de mostrar la página comprueba que exista una sesión válida
    (con tokens y registrada como activa). Si el Access Token venció, lo
    renueva. Si no hay sesión válida, borra la sesión y manda al login,
    así nadie puede entrar escribiendo la URL directamente.

    @wraps(vista) conserva el nombre y la documentación de la vista original.
    """

    @wraps(vista)
    def funcion(request, *args, **kwargs):
        try:
            access_de_la_sesion(request)
        except SesionInvalida:
            # Si había tokens, la sesión venció o fue revocada: se avisa en el login
            habia_sesion = (bool(request.session.get('refresh'))
                            or settings.SESSION_COOKIE_NAME in request.COOKIES)
            request.session.flush()
            return redirect('/?sesion=expirada' if habia_sesion else 'login_pagina')
        return vista(request, *args, **kwargs)

    return funcion


# =====================================================================
# 5. LA API TAMBIÉN ACEPTA EL JWT GUARDADO EN LA SESIÓN
# =====================================================================
class SessionJWTAuthentication(BaseAuthentication):
    """
    Permite que la API funcione desde las páginas web, que no envían el
    encabezado Bearer: toma el Access Token guardado en la sesión de Django
    (y lo renueva si venció). Igual que en el proyecto del profesor.
    """

    def authenticate(self, request):
        # Sin tokens en la sesión: no es una petición de la web
        if not request.session.get('access') and not request.session.get('refresh'):
            return None

        # SEGURIDAD: con cookies hay que exigir el token CSRF
        SessionAuthentication().enforce_csrf(request)

        try:
            token = access_de_la_sesion(request)
        except SesionInvalida as error:
            request.session.flush()
            raise TokenRechazado(f'{error} Inicia sesión nuevamente.')

        jwt_auth = JWTAuthentication()
        usuario = jwt_auth.get_user(token)
        if not usuario.is_active:
            request.session.flush()
            raise TokenRechazado('Usuario desactivado.')
        return (usuario, token)

    def authenticate_header(self, request):
        return 'Bearer realm="api"'
