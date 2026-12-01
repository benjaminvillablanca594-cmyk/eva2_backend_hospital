from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from . import views

urlpatterns = [
    # ------------------------------------------------------------
    # LOGIN Y SESIÓN WEB
    # ------------------------------------------------------------
    # Página de login (pública)
    path('', views.login_pagina, name='login_pagina'),
    # Inicia sesión: crea los JWT y los guarda en la sesión de Django
    path('web/login/', views.LoginWebView.as_view(), name='login_web'),
    # Cierra sesión: lista negra del Refresh Token + borra la sesión
    path('web/logout/', views.cerrar_sesion, name='cerrar_sesion'),

    # ------------------------------------------------------------
    # PÁGINAS DEL CRUD (protegidas con @sesion_web_requerida)
    # <int:id> solo acepta números: /editar/abc/ responde 404.
    # ------------------------------------------------------------
    path('pacientes/', views.listar_pacientes, name='listar_pacientes'),
    path('crear/', views.crear_paciente, name='crear_paciente'),
    path('detalle/<int:id>/', views.detalle_paciente, name='detalle_paciente'),
    path('editar/<int:id>/', views.editar_paciente, name='editar_paciente'),
    path('eliminar/<int:id>/', views.eliminar_paciente, name='eliminar_paciente'),
    path('sesiones/', views.mis_sesiones, name='mis_sesiones'),

    # ------------------------------------------------------------
    # JWT: GENERAR, RENOVAR Y REVOCAR TOKENS (Postman / Swagger)
    # ------------------------------------------------------------
    path('api/token/', views.TokenLoginView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', views.TokenRenovarView.as_view(), name='token_refresh'),
    path('api/logout/', views.LogoutApiView.as_view(), name='logout_api'),
    path('api/perfil/', views.PerfilApiView.as_view(), name='api_perfil'),

    # ------------------------------------------------------------
    # ADMINISTRACIÓN DE SESIONES (tabla SesionUsuario)
    # ------------------------------------------------------------
    path('api/sesiones/', views.SesionesApiView.as_view(), name='api_sesiones'),
    path('api/sesiones/<int:id>/', views.SesionDetalleApiView.as_view(), name='api_sesion_detalle'),

    # ------------------------------------------------------------
    # DOCUMENTACIÓN SWAGGER / OPENAPI (drf-spectacular)
    # ------------------------------------------------------------
    # Archivo OpenAPI (YAML) que describe toda la API
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    # Swagger UI: documentación interactiva (botón Authorize para el JWT)
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger'),
    # ReDoc: la misma documentación en formato de lectura
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),

    # ------------------------------------------------------------
    # API REST - PACIENTES
    # ------------------------------------------------------------
    # GET (listar) y POST (crear)
    path('api/pacientes/', views.PacientesApiView.as_view(), name='api_pacientes'),
    # GET (consultar), PUT/PATCH (actualizar) y DELETE (eliminar) por ID
    path('api/pacientes/<int:id>/', views.PacienteDetalleApiView.as_view(), name='api_paciente_detalle'),

    # Cualquier otra ruta que empiece con api/ -> 404 en JSON
    # (debe ir AL FINAL: Django revisa las rutas en orden)
    path('api/<path:ruta>', views.api_ruta_no_encontrada, name='api_ruta_no_encontrada'),
]
