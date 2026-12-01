# =====================================================================
# DOCUMENTACIÓN DE LA API (Swagger / OpenAPI con drf-spectacular)
# ---------------------------------------------------------------------
# Swagger lee las vistas de la API y arma la documentación en
#   /api/docs/    (Swagger UI: probar la API desde el navegador)
#   /api/schema/  (el archivo OpenAPI en formato YAML)
#
# Nuestras vistas validan a mano (validar_paciente, validar_atencion),
# así que aquí se DESCRIBE qué reciben y qué responden. Estas clases son
# solo para la documentación: no validan nada.
# =====================================================================
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiResponse, OpenApiTypes
from rest_framework import serializers


# =====================================================================
# 1. CÓMO SE AUTENTICA LA API (botón "Authorize" de Swagger)
# En Swagger solo se muestra el Bearer Token. La otra forma (el JWT
# guardado en la sesión web) la usan las páginas HTML, no Swagger
# (ver AUTHENTICATION_WHITELIST en settings.py).
# =====================================================================
class EsquemaBearer(OpenApiAuthenticationExtension):
    """Authorization: Bearer <access>  (JWTConMensajes)"""
    target_class = 'hospitalapp.autenticacion.JWTConMensajes'
    name = 'jwtAuth'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'http',
            'scheme': 'bearer',
            'bearerFormat': 'JWT',
            'description': (
                'Access Token JWT. Obtenlo en **POST /api/token/**, presiona **Authorize** '
                'y pega solo el token (Swagger agrega "Bearer"). Dura 5 minutos; '
                'renuévalo en **POST /api/token/refresh/**.'
            ),
        }


# =====================================================================
# 2. FORMATOS DE ENTRADA Y SALIDA
# =====================================================================
ESTADOS = ['En Espera', 'Atendido', 'Derivado', 'Dado de alta']


class CredencialesDoc(serializers.Serializer):
    username = serializers.CharField(max_length=30, help_text='Usuario (máximo 30 caracteres)')
    password = serializers.CharField(max_length=50, help_text='Contraseña (máximo 50 caracteres)')


class TokensDoc(serializers.Serializer):
    access = serializers.CharField(help_text='Access Token: se envía en Authorization: Bearer <access>. Dura 5 minutos.')
    refresh = serializers.CharField(help_text='Refresh Token: sirve para pedir un Access nuevo. Dura 1 día.')


class RefreshDoc(serializers.Serializer):
    refresh = serializers.CharField(help_text='Refresh Token recibido en /api/token/ o en la última renovación')


class LoginWebDoc(serializers.Serializer):
    mensaje = serializers.CharField()
    usuario = serializers.CharField()
    expira = serializers.CharField(help_text='Hora (HH:MM) en que vence la sesión')


class MensajeDoc(serializers.Serializer):
    mensaje = serializers.CharField()


class ErrorDoc(serializers.Serializer):
    error = serializers.CharField(help_text='Mensaje claro del problema')


class ErrorCamposDoc(serializers.Serializer):
    error = serializers.CharField()
    errores = serializers.DictField(child=serializers.CharField(), help_text='{campo: mensaje} por cada campo con error')


class PerfilDoc(serializers.Serializer):
    id = serializers.IntegerField()
    usuario = serializers.CharField()
    nombre = serializers.CharField()
    email = serializers.CharField()
    es_administrador = serializers.BooleanField()
    ultimo_login = serializers.CharField(allow_null=True)
    sesiones_web_activas = serializers.IntegerField()


class AtencionDoc(serializers.Serializer):
    estado = serializers.ChoiceField(choices=ESTADOS)
    detalle = serializers.CharField()
    fecha = serializers.CharField(help_text='AAAA-MM-DD HH:MM')
    registrado_por = serializers.CharField(allow_null=True)


class PacienteDoc(serializers.Serializer):
    id = serializers.IntegerField()
    rut = serializers.CharField(help_text='Sin puntos, con guion: 12345678-5')
    nombre_completo = serializers.CharField()
    fecha_nacimiento = serializers.DateField(allow_null=True)
    edad = serializers.IntegerField(allow_null=True, help_text='Calculada desde la fecha de nacimiento')
    email_contacto = serializers.EmailField()
    telefono = serializers.CharField(help_text='+56912345678')
    fecha_ingreso = serializers.DateField()
    estado = serializers.ChoiceField(choices=ESTADOS)
    siguientes_estados = serializers.ListField(child=serializers.CharField(), help_text='Estados a los que puede avanzar')


class PacienteConHistorialDoc(PacienteDoc):
    historial = AtencionDoc(many=True)


class PacienteRespuestaDoc(serializers.Serializer):
    mensaje = serializers.CharField()
    paciente = PacienteConHistorialDoc()


class PacienteCrearDoc(serializers.Serializer):
    rut = serializers.CharField(max_length=10, help_text='7 u 8 números, guion y dígito verificador válido. No puede repetirse.')
    nombre_completo = serializers.CharField(min_length=3, max_length=50, help_text='Solo letras y espacios')
    fecha_nacimiento = serializers.DateField(help_text='AAAA-MM-DD. No futura, máximo 120 años, no posterior al ingreso.')
    email_contacto = serializers.EmailField(max_length=70)
    telefono = serializers.CharField(help_text='9 dígitos. Acepta "+56 9 1234 5678" o "912345678".')
    fecha_ingreso = serializers.DateField(help_text='AAAA-MM-DD. No futura.')
    detalle_atencion = serializers.CharField(min_length=10, max_length=300, help_text='Motivo de ingreso. El paciente queda "En Espera".')


class PacienteEditarDoc(serializers.Serializer):
    rut = serializers.CharField(max_length=10)
    nombre_completo = serializers.CharField(min_length=3, max_length=50)
    fecha_nacimiento = serializers.DateField()
    email_contacto = serializers.EmailField(max_length=70)
    telefono = serializers.CharField()
    fecha_ingreso = serializers.DateField()


class PacienteEstadoDoc(serializers.Serializer):
    estado = serializers.ChoiceField(choices=ESTADOS, required=False,
                                     help_text='Orden: En Espera -> Atendido -> Derivado o Dado de alta')
    detalle_atencion = serializers.CharField(required=False, min_length=10, max_length=300,
                                             help_text='Obligatorio al cambiar el estado')
    nombre_completo = serializers.CharField(required=False)
    telefono = serializers.CharField(required=False)
    email_contacto = serializers.EmailField(required=False)


class SesionDoc(serializers.Serializer):
    id = serializers.IntegerField()
    dispositivo = serializers.CharField(help_text='Navegador y sistema (desde el User-Agent)')
    ip = serializers.CharField(allow_null=True)
    creada = serializers.CharField()
    ultimo_uso = serializers.CharField()
    expira = serializers.CharField()
    vigente = serializers.BooleanField()
    motivo_cierre = serializers.CharField(help_text='logout, revocada, expirada o vacío si está vigente')
    actual = serializers.BooleanField(help_text='True si es la sesión desde la que se consulta')


# =====================================================================
# 3. RESPUESTAS QUE SE REPITEN
# =====================================================================
R401 = OpenApiResponse(ErrorDoc, description='Sin Access Token, o token vencido, inválido o revocado', examples=[
    OpenApiExample('Sin token', value={'error': 'No se envió el Access Token. Inicia sesión en POST /api/token/ y envía el encabezado "Authorization: Bearer <access>".'}),
    OpenApiExample('Token vencido', value={'error': 'El Access Token venció (dura 5 minutos). Pide uno nuevo en POST /api/token/refresh/ con tu Refresh Token.'}),
    OpenApiExample('Token inválido', value={'error': 'Access Token inválido: está mal copiado, fue modificado o no es de este servidor.'}),
])
R404 = OpenApiResponse(ErrorDoc, description='El paciente no existe',
                       examples=[OpenApiExample('No existe', value={'error': 'Paciente no encontrado'})])
R400 = OpenApiResponse(ErrorCamposDoc, description='Datos inválidos: no se guarda nada', examples=[
    OpenApiExample('RUT inválido', value={'error': 'Datos inválidos. Revisa los campos indicados.',
                                          'errores': {'rut': 'RUT inválido: el dígito verificador no corresponde.'}}),
])
R429 = OpenApiResponse(ErrorDoc, description='Más de 5 intentos de login en un minuto', examples=[
    OpenApiExample('Demasiados intentos', value={'error': 'Demasiados intentos de inicio de sesión. Espera 60 segundos e inténtalo de nuevo.'}),
])

PARAM_ID = OpenApiParameter('id', OpenApiTypes.INT, OpenApiParameter.PATH, description='ID del paciente')
PARAM_RUT = OpenApiParameter('rut', OpenApiTypes.STR, OpenApiParameter.QUERY, required=False,
                             description='Filtra por RUT (ej: 12345678-5). Lo usa el formulario para avisar si ya existe.')

EJEMPLO_CREAR = OpenApiExample('Paciente nuevo', request_only=True, value={
    'rut': '12345678-5', 'nombre_completo': 'Ana Pérez Soto', 'fecha_nacimiento': '1990-05-10',
    'email_contacto': 'ana.perez@correo.cl', 'telefono': '+56 9 1234 5678',
    'fecha_ingreso': '2026-11-28', 'detalle_atencion': 'Dolor abdominal intenso desde la mañana',
})
EJEMPLO_EDITAR = OpenApiExample('Todos los datos', request_only=True, value={
    'rut': '12345678-5', 'nombre_completo': 'Ana María Pérez Soto', 'fecha_nacimiento': '1990-05-10',
    'email_contacto': 'ana.perez@correo.cl', 'telefono': '+56 9 8765 4321', 'fecha_ingreso': '2026-11-28',
})
EJEMPLO_ESTADO = OpenApiExample('Avanzar a Atendido', request_only=True, value={
    'estado': 'Atendido', 'detalle_atencion': 'Evaluada en box 3, se indica ecografía',
})
