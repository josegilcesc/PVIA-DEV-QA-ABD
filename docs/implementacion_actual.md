# Implementación actual de PVIA

Este documento resume la aplicación web, su conexión con PostgreSQL, la asistencia de Groq y los datos de demostración añadidos al proyecto.

## Interfaz web

La interfaz web se implementó en Flask con plantillas Jinja y CSS propio, tomando como referencia el prototipo PFC de Figma. Las pantallas principales son:

- **Inicio de sesión:** acceso por correo y contraseña. El formulario no permite escoger ni cambiar el rol.
- **Mostrador inteligente:** selección de cliente cuando se usa PostgreSQL, búsqueda de catálogo, carrito, proforma y confirmación de venta.
- **Catálogo e inventario:** búsqueda, indicadores de stock y registro de movimientos para los roles autorizados.
- **Asistente de catálogo:** consulta en lenguaje natural a Groq, con sugerencias informativas validadas contra el catálogo.

Las plantillas están en `templates/`; los estilos se encuentran en `static/css/pvia.css`. La lógica HTTP se concentra en `web_app.py`, mientras que las reglas de búsqueda, venta e inventario permanecen en módulos de `src/`.

## Inicio de sesión, sesiones y permisos

En `APP_MODE=postgres`, el inicio de sesión consulta `public.usuario` y `public.rol`. Se requiere una cuenta y un rol activos. La aplicación acepta hashes Werkzeug `scrypt` y `pbkdf2:sha256`; no devuelve el hash a la sesión web.

| Rol reconocido en PostgreSQL | Permisos web |
| --- | --- |
| `Cajero` | Mostrador y operaciones de venta |
| `Administrador` | Mostrador e inventario |
| `Digitador de inventario` o `Inventario` | Lectura del inventario y movimientos autorizados |
| `Auditor` | Lectura de inventario |

Los permisos se verifican en las rutas Flask; no sustituyen los privilegios de la cuenta PostgreSQL. Las sesiones usan cookies `HttpOnly` y `SameSite=Lax`; el secreto se configura mediante `PVIA_WEB_SECRET`. Para HTTPS se debe activar `PVIA_COOKIE_SECURE=true`.

Si una cuenta conserva un hash que no sea compatible, `reset_user_password.py` permite establecer uno nuevo de forma interactiva. Solicita una contraseña de al menos 12 caracteres, la oculta mientras se escribe, verifica su confirmación y exige escribir `CAMBIAR` antes de actualizar la cuenta.

## PostgreSQL de Azure

La conexión local se realiza mediante un túnel SSH a la VM que aloja PostgreSQL; no se debe exponer el puerto de la base a Internet. Para la conexión de desarrollo en Windows, la configuración típica usa `DB_HOST=127.0.0.1` y `DB_PORT=55432`. Los valores de conexión y credenciales se guardan en `.env`, que está excluido de Git.

El esquema encontrado en la VM no coincide con el esquema de referencia `db/schema_pvia.sql`. El adaptador `db/repositorio_pg.py` usa el esquema existente y, entre otros campos, lee:

- `public.usuario` y `public.rol` para autenticar.
- `public.producto`, con `id_producto`, `codigo_barra`, `nombre_producto`, `stock_actual`, `stock_minimo` y `precio_unitario`.
- `public.categoria`, `public.unidad_medida`, `public.cliente`, `public.venta`, `public.detalle_venta` y `public.movimiento_inventario`.

El código de catálogo que ve la aplicación se obtiene de `codigo_barra` (o genera un identificador `PVIA-<id>` si no hay uno). La VM proporciona un solo precio por producto; la interfaz muestra ese precio y no ofrece las listas `integrador` y `especial` del esquema de referencia. Tampoco existe una relación conectada de sinónimos o equivalencias para el catálogo real.

Al confirmar una venta se exige un cliente activo. La aplicación persiste la venta y sus detalles; el trigger existente en PostgreSQL valida y descuenta el stock y registra el movimiento asociado. No se debe descontar el stock otra vez desde la aplicación. Los movimientos manuales requieren rol autorizado y se guardan junto con el cambio de stock. La conexión del repositorio usa `autocommit=True` para que las transacciones explícitas de estas operaciones se confirmen correctamente.

La aplicación no emite facturas electrónicas ni se conecta con el SRI. No se ha registrado una venta real como parte de esta implementación.

## Asistente de catálogo con Groq

La integración está en `src/asistente_ia.py`; la ruta autenticada es `POST /api/assistant`. No depende de instalar o importar el SDK `openai`: hace una petición HTTP compatible directamente al endpoint de chat de Groq. Se configura con:

```dotenv
GROQ_API_KEY=...
GROQ_MODEL=openai/gpt-oss-20b
```

La clave se carga en el servidor desde `.env`; nunca se envía al navegador. El cliente HTTP incluye un `User-Agent` de la aplicación. Esto es importante en este entorno: la llamada directa sin ese encabezado recibió un bloqueo de Cloudflare (403, código 1010), aunque la clave estuviera cargada. Con el encabezado explícito se verificó una consulta real a Groq correctamente.

Para una consulta se envían a Groq el texto escrito por el vendedor y hasta 30 candidatos con código, nombre, categoría, especificaciones técnicas y términos locales. **No** se envían clientes, identificaciones, carrito, ventas, precios ni stock. La consulta tiene un máximo de 500 caracteres y la llamada un timeout de 20 segundos.

La salida debe cumplir un esquema JSON. La aplicación descarta códigos que no pertenezcan a los candidatos y vuelve a leer precio y stock del catálogo local antes de mostrarlos. La IA no agrega artículos al carrito, no modifica inventario ni confirma compatibilidad o equivalencia; el vendedor debe verificar la ficha técnica. No se debe escribir información personal en la consulta.

## Productos eléctricos de demostración

`seed_productos_demo.py` carga 30 productos frecuentes de instalaciones eléctricas, identificados como `PVIA-DEMO-001` a `PVIA-DEMO-030`. Incluye conductores, puesta a tierra, canalización, cajas, mecanismos, protecciones y luminarias. El script inserta únicamente los códigos que faltan y no modifica productos existentes.

La carga se ejecutó en `pvia_db` el 16 de diciembre de 2026: antes había 2 productos y se agregaron 30. En la verificación posterior los 30 códigos eran únicos, estaban activos y tenían el prefijo `[DEMO]` en el nombre, además de una advertencia en especificaciones. Sus precios y existencias son ilustrativos, no representan cotizaciones ni inventario físico. **Al estar activos y tener stock de demostración, podrían aparecer disponibles para una venta; reemplaza esos datos o desactívalos antes de usar el catálogo para operaciones comerciales reales.**

Para volver a ejecutar la carga, con el túnel abierto y `APP_MODE=postgres`:

```powershell
python seed_productos_demo.py
```

## Ejecución local de la aplicación

1. Crea y activa un entorno virtual, instala Flask y PostgreSQL:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -e ".[web,postgres]"
   Copy-Item .env.example .env
   ```

2. Configura `.env` con el modo PostgreSQL, los datos de conexión al túnel, un secreto local para `PVIA_WEB_SECRET` y la clave `GROQ_API_KEY`. No copies secretos en el repositorio ni en el chat.
3. Abre y mantén activo el túnel SSH.
4. Si el usuario todavía no tiene un hash compatible, ejecuta `python reset_user_password.py`.
5. Inicia el sitio:

   ```powershell
   python web_app.py
   ```

6. Abre `http://127.0.0.1:5000/login`. Después de editar `.env` o código, detén y reinicia Flask para volver a cargar la configuración.

## Archivos principales

| Archivo | Responsabilidad |
| --- | --- |
| `web_app.py` | Rutas Flask, login, sesiones, permisos, carrito, ventas e inventario |
| `config.py` | Configuración desde variables de entorno y `.env` |
| `db/repositorio_pg.py` | Acceso al esquema PostgreSQL existente |
| `src/autenticacion_web.py` | Validación de contraseña, estado y rol |
| `src/asistente_ia.py` | Petición a Groq, validación de su respuesta y selección de candidatos |
| `reset_user_password.py` | Restablecimiento interactivo de contraseña |
| `seed_productos_demo.py` | Carga idempotente del catálogo de demostración |
| `templates/` y `static/css/pvia.css` | Interfaz web |
| `tests/` | Pruebas automatizadas locales; usan catálogo ficticio salvo que se indique lo contrario |
