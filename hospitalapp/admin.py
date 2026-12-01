from django.contrib import admin
from .models import Paciente, Atencion, SesionUsuario
from .autenticacion import revocar_sesion


# Muestra el historial de atención DENTRO de la ficha del paciente en /admin/
# (es posible gracias a la clave foránea Atencion.paciente)
class AtencionEnLinea(admin.TabularInline):
    model = Atencion
    extra = 0
    readonly_fields = ('estado', 'detalle', 'fecha', 'registrado_por')
    can_delete = False


# Registramos Paciente para verlo y administrarlo en /admin/
@admin.register(Paciente)
class PacienteAdmin(admin.ModelAdmin):
    list_display = ('id', 'rut', 'nombre_completo', 'fecha_nacimiento', 'telefono', 'estado', 'fecha_ingreso')
    search_fields = ('rut', 'nombre_completo')
    list_filter = ('estado',)
    inlines = [AtencionEnLinea]


# Tabla del historial de atención
@admin.register(Atencion)
class AtencionAdmin(admin.ModelAdmin):
    list_display = ('paciente', 'estado', 'detalle', 'fecha', 'registrado_por')
    list_filter = ('estado',)


# Sesiones web registradas (tabla hospitalapp_sesionusuario)
@admin.register(SesionUsuario)
class SesionUsuarioAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'ip', 'creada', 'ultimo_uso', 'expira', 'activa', 'motivo_cierre')
    list_filter = ('activa', 'motivo_cierre')
    search_fields = ('usuario__username', 'ip')
    readonly_fields = ('usuario', 'clave_sesion', 'jti_refresh', 'ip', 'navegador',
                       'creada', 'ultimo_uso', 'expira', 'activa', 'cerrada', 'motivo_cierre')
    actions = ['revocar']

    # Acción del admin: revoca las sesiones marcadas (lista negra + borra la sesión)
    @admin.action(description='Revocar las sesiones seleccionadas')
    def revocar(self, request, queryset):
        activas = queryset.filter(activa=True)
        total = activas.count()
        for registro in activas:
            revocar_sesion(registro, motivo='revocada')
        self.message_user(request, f'{total} sesión(es) revocada(s).')
