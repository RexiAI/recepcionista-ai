# Página de administración

Cada tenant con bloque `admin` tiene una página en `/v1/admin/<tenant_id>`.

1. Login con contraseña: el hash Argon2id está en la variable de entorno que nombra `admin.password_hash_env`.
2. La cookie de sesión va firmada con `RECEPTIONIST_ADMIN_SESSION_SECRET` (`HttpOnly`, `Secure`, `SameSite=Strict`).
3. El formulario de ajustes permite cambiar `slots.max_options`, el formato de huecos y el personal visible.
4. Guardar reescribe el YAML del tenant conservando comentarios y claves. Los cambios **requieren reinicio**: la página muestra «Reinicio necesario para aplicar los cambios».

Cinco intentos fallidos bloquean el login un tiempo. Las cabeceras `Origin` y el token CSRF se validan al guardar. Más claves en [Configuración del tenant](Configuracion-tenant).
