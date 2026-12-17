# PVIA: prototipo de ventas e inventario

Prototipo educativo en Python 3.11+ para una plataforma de ventas y recomendación de suministros eléctricos en Quevedo. La lógica de negocio está separada de la CLI y del adaptador PostgreSQL para poder ejecutarse localmente en memoria y probarse sin conexión a la base de datos. El resumen de la implementación web, el acceso a PostgreSQL de Azure, Groq y los productos demo está en [docs/implementacion_actual.md](docs/implementacion_actual.md).

## Alcance

- Búsqueda por código, nombre técnico y sinónimos locales; los términos ambiguos devuelven todas las coincidencias.
- Unidades `metro`, `rollo`, `unidad` y `caja`, incluidas cantidades fraccionadas para productos vendidos por longitud.
- Precios `cliente_final`, `integrador` y `especial`, calculados con `Decimal`.
- Complementos y equivalencias técnicas informativas. Una equivalencia nunca se aplica sin confirmación explícita del vendedor (RE-02).
- Control de inventario, proyección de stock a partir de movimientos Kardex, alertas de stock crítico y propuestas de pedido en 24–48 horas.
- Reporte mensual de ventas y una rotación estimada sobre el stock disponible/minimo utilizado por la demo.
- El modo memoria usa datos sintéticos. El modo web conectado a PostgreSQL utiliza los datos de la base configurada; los productos sembrados para ejemplos están marcados `[DEMO]`. No envíes información personal al asistente de IA. La integración directa con el SRI está fuera del MVP.

## Proyección de stock desde movimientos Kardex

`calcular_stock_proyectado` en `src/inventario.py` calcula el saldo aplicando los movimientos en el orden recibido. Cada movimiento debe ser un mapeo con exactamente dos campos: `tipo` (`"ingreso"` o `"salida"`) y `cantidad` positiva. Las cantidades admiten `Decimal` para conservar precisión; una salida que exceda el saldo disponible o cualquier movimiento inválido produce `ValueError`. Una secuencia vacía conserva el stock inicial.

```python
from decimal import Decimal

from src.inventario import calcular_stock_proyectado

stock_final = calcular_stock_proyectado(
    Decimal("2.00"),
    [
        {"tipo": "ingreso", "cantidad": Decimal("1.50")},
        {"tipo": "salida", "cantidad": Decimal("0.25")},
    ],
)
```

El resultado del ejemplo es `Decimal("3.25")`. Esta función solo calcula la proyección: no persiste movimientos ni modifica el stock del catálogo.

## Estructura

```text
.
├── config.py
├── main.py
├── web_app.py
├── reset_user_password.py
├── seed_productos_demo.py
├── .env.example
├── pyproject.toml
├── src/
│   ├── catalogo.py
│   ├── _comun.py
│   ├── __init__.py
│   ├── asistente_ia.py
│   ├── autenticacion_web.py
│   ├── datos_iniciales.py
│   ├── inventario.py
│   ├── recomendaciones.py
│   └── ventas.py
├── templates/
├── static/
│   └── css/
│       └── pvia.css
├── db/
│   ├── __init__.py
│   ├── repositorio_pg.py
│   └── schema_pvia.sql
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_catalogo.py
│   ├── test_inventario.py
│   ├── test_recomendaciones.py
│   └── test_ventas.py
├── evidencias/
│   ├── resultados_pytest_respaldo.txt
│   └── reporte_junit.xml
└── docs/
    ├── implementacion_actual.md
    ├── arquitectura/
    └── vv/
```

Los entregables de V&V y arquitectura se movieron conservando sus archivos, reportes, imágenes y documentos PDF. El fuente histórico del análisis estático permanece dentro de su carpeta documental; los módulos activos están en `src/`. Para el detalle del frontend, login, permisos, Groq, conexión real y catálogo de ejemplos, consulta [docs/implementacion_actual.md](docs/implementacion_actual.md).

## Ejecución local en memoria

Requiere Python 3.11 o superior:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```

Verifica que `.env` tenga `APP_MODE=memory` y ejecuta:

```powershell
python main.py
```

En Linux o macOS, activa el entorno con `source .venv/bin/activate`. El modo memoria utiliza datos demostrativos sintéticos y no necesita PostgreSQL.

## Interfaz web conectada a PostgreSQL

La autenticación web consulta `public.usuario` y `public.rol` en PostgreSQL. El correo, hash de contraseña, estado activo y rol vienen de esas tablas; no se permite seleccionar el rol desde el formulario. Los permisos de la aplicación son:

- `Cajero`: punto de venta y confirmación de ventas.
- `Administrador`: punto de venta e inventario, incluidos los movimientos.
- `Digitador de inventario` y `Auditor`: los permisos están contemplados, pero deben existir como roles activos en `public.rol` para poder iniciar sesión con ellos.

La base actualmente reporta solo `Administrador` y `Cajero`. El usuario que conecta Flask a PostgreSQL es una sola cuenta de servicio; los permisos anteriores se aplican en Flask, no cambian el rol PostgreSQL de cada conexión.

La VM usa un esquema anterior al definido en `db/schema_pvia.sql`. La interfaz adapta sus columnas actuales (`codigo_barra`, `nombre_producto`, `stock_actual` y `precio_unitario`) sin ejecutar migraciones. Ese esquema tiene un solo precio por producto; por eso la web muestra la tarifa de catálogo y no permite seleccionar precios de integrador/especial. Tampoco tiene una tabla de sinónimos ni de equivalencias conectada a los productos, por lo que la búsqueda web usa código de barras y nombre.

La venta exige seleccionar un cliente activo. La aplicación guarda subtotal, IVA vigente del 15% y total en `venta`, e inserta los detalles; el trigger existente descuenta el stock y crea los movimientos `SALIDA_VENTA`. La opción de la interfaz confirma una venta local; no emite una factura electrónica ni se conecta con el SRI. Los ingresos y salidas manuales actualizan stock e insertan un movimiento con el usuario de la sesión en una sola transacción.

Con `APP_MODE=postgres`, usa `web_app.py`: la consola `main.py` no implementa autenticación ni debe escribir en el esquema real de la VM.

### Túnel SSH para desarrollo local en Windows

Como PostgreSQL está en la misma VM a la que entra DBeaver, abre otra terminal de PowerShell y mantén activo un túnel local:

```powershell
ssh -N -L 55432:127.0.0.1:5432 <USUARIO_SSH>@<HOST_PUBLICO_VM>
```

Si tu SSH usa otro puerto o una clave privada específica, añade `-p <PUERTO_SSH>` y/o `-i <RUTA_DE_TU_CLAVE_PRIVADA>`. No compartas la clave privada. Mantén esa terminal abierta mientras uses la web. No abras el puerto 5432 al público.

Instala el adaptador web y PostgreSQL:

```powershell
python -m pip install -e ".[web,postgres]"
```

En `.env` local, configura `APP_MODE=postgres`, `DB_HOST=127.0.0.1`, `DB_PORT=55432`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` y `DB_SSLMODE=prefer`. Usa una cuenta de PostgreSQL con privilegios mínimos; las credenciales se quedan en `.env`, que no debe subirse a Git.

Genera un secreto de sesión localmente:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Guarda el resultado como `PVIA_WEB_SECRET` en `.env`; no lo compartas. Para la demo local por HTTP, configura `PVIA_COOKIE_SECURE=false`. En un despliegue HTTPS, usa `PVIA_COOKIE_SECURE=true`.

### Cargar productos eléctricos de ejemplo

Con el túnel SSH abierto y `APP_MODE=postgres` en `.env`, ejecuta `python seed_productos_demo.py`. La carga agrega hasta 30 productos comunes de instalaciones eléctricas con precio y stock **ilustrativos**. Los nombres llevan el prefijo `[DEMO]`, y las especificaciones advierten que no son una cotización ni inventario real. Es idempotente: si vuelves a ejecutarla, no duplica ni modifica los productos ya cargados.

### Asistente de catálogo con Groq

El panel de asistencia del punto de venta requiere `GROQ_API_KEY` en el `.env` local. La clave permanece en el servidor y no se envía al navegador. El modelo predeterminado es `openai/gpt-oss-20b`; puedes cambiarlo con `GROQ_MODEL`.

Para responder, se envían a Groq la consulta escrita por el vendedor y una selección acotada de productos con código, nombre, categoría, especificaciones técnicas y términos locales. No se envían precios, existencias, carrito, clientes ni ventas; el precio y el stock que aparecen en la interfaz se vuelven a obtener del catálogo local. No incluyas información personal en la consulta. La IA es consultiva: sus sugerencias no prueban equivalencia o compatibilidad, no agregan productos al carrito por sí solas y deben verificarse contra la ficha técnica.

El hash actualmente guardado en la base no es un formato compatible conocido. Para cambiar la contraseña de una cuenta de prueba por una protegida con scrypt, ejecuta el siguiente comando **con el túnel SSH abierto**. El programa solicita correo y contraseña de forma interactiva, oculta la contraseña y pide confirmación antes de modificar una sola cuenta:

```powershell
python reset_user_password.py
```

Después inicia Flask:

```powershell
python web_app.py
```

Abre `http://127.0.0.1:5000/login`. El login no funcionará con el hash antiguo; usa la contraseña nueva que establezcas localmente. El restablecimiento requiere que `DB_USER` tenga permiso para actualizar `public.usuario.password_hash`.

## Ejecución en dos máquinas virtuales Linux de Azure

### Topología y red

1. Crea una VNet privada para las dos VMs. VM-1 (`pvia-app-vm`) ejecuta Python/CLI; VM-2 (`pvia-db-vm`) ejecuta PostgreSQL 15 o superior.
2. No expongas PostgreSQL a Internet. En el NSG y el firewall del sistema, permite TCP 5432 únicamente desde la IP privada de VM-1. Limita SSH a la IP administrativa.
3. Configura PostgreSQL para escuchar en la interfaz privada de VM-2 y autoriza en `pg_hba.conf` solo la IP privada de VM-1 con autenticación SCRAM. Habilita TLS si se usa `DB_SSLMODE=require`.

### Preparar PostgreSQL en VM-2

Copia [db/schema_pvia.sql](db/schema_pvia.sql) a VM-2 y ejecútalo como administrador de PostgreSQL, después de crear la base de datos `pvia_db`:

```bash
sudo -u postgres createdb pvia_db
sudo -u postgres psql -d pvia_db -f schema_pvia.sql
```

El esquema define `producto`, `categoria`, `unidad_medida`, `proveedor`, precios, sinónimos, relaciones de complementos/equivalencias, `movimiento_inventario`, `venta`, `detalle_venta`, `consulta_recomendacion`, `cache_tecnico_offline` y `busqueda_cache`. Incluye los roles `rol_administrador`, `rol_cajero` y `rol_auditor`, un trigger que valida y descuenta stock en ventas, y la función `obtener_productos_stock_critico()`.

El script crea roles sin inicio de sesión; el administrador debe crear el usuario de aplicación y asignarle el rol apropiado. Para la demo educativa, `pvia_app` puede recibir `rol_administrador`; en un despliegue real, aplica privilegio mínimo y asigna roles distintos según la tarea. No pongas la contraseña en el script SQL ni en Git.

### Preparar VM-1

Clona el repositorio en VM-1, instala el extra PostgreSQL y prepara un `.env` local:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[postgres]"
cp .env.example .env
```

Configura en `.env` `APP_MODE=postgres`, `DB_HOST` con la IP privada de VM-2, `DB_PORT=5432`, `DB_NAME=pvia_db`, `DB_USER=pvia_app`, `DB_PASSWORD` con el secreto local y el `DB_SSLMODE` correspondiente. Protege el archivo y no lo subas al repositorio. Inicia el prototipo:

```bash
python main.py
```

Al iniciar, el adaptador carga los datos de demostración únicamente si la tabla de productos está vacía. No reemplaza un catálogo existente. El trigger de PostgreSQL vuelve a validar el stock al confirmar una venta, protegiendo contra ventas concurrentes.

## Ejecución de Pruebas Unitarias en VS Code

Las pruebas usan datos ficticios en memoria; no requieren PostgreSQL ni credenciales. Para preparar el entorno:

1. Clona el repositorio y abre su carpeta raíz en VS Code:

   ```bash
   git clone <URL_DEL_REPOSITORIO>
   cd vv-pfc-grupo01
   code .
   ```

2. Instala la extensión **Python** de Microsoft en VS Code y crea un entorno virtual desde la terminal integrada:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   En Linux o macOS, usa:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Instala las herramientas de pruebas y estilo:

   ```bash
   python -m pip install --upgrade pip
   python -m pip install pytest ruff
   ```

4. En VS Code, abre la paleta con `Ctrl+Shift+P`, ejecuta **Python: Select Interpreter** y selecciona el intérprete de `.venv`.

5. Para ejecutar la suite desde la terminal integrada, asegúrate de estar en la raíz y ejecuta:

   ```bash
   python -B -m pytest -v --durations=0 tests/
   ```

   Para ejecutar un archivo durante el desarrollo, por ejemplo:

   ```bash
   python -B -m pytest -v tests/test_inventario.py
   ```

   Para ejecutar únicamente los casos PU-21 de proyección Kardex:

   ```bash
   python -B -m pytest -v --durations=0 tests/test_inventario.py -k pu21
   ```

6. Para ejecutar las pruebas desde el panel **Testing** (icono de matraz):
   - Abre el panel **Testing** en la barra lateral.
   - Si VS Code solicita configurar las pruebas, elige **pytest** y la carpeta `tests`.
   - Usa **Refresh Tests** si la lista no aparece, y luego selecciona **Run All Tests** o ejecuta una prueba individual desde el árbol.
   - Si pytest no se descubre automáticamente, vuelve a seleccionar el intérprete `.venv` y actualiza el panel.

   La configuración equivalente del espacio de trabajo es:

   ```json
   {
     "python.testing.pytestEnabled": true,
     "python.testing.pytestArgs": ["tests"]
   }
   ```

7. (Opcional) Comprueba el estilo de las pruebas:

   ```bash
   python -B -m ruff check tests/
   ```

`pyproject.toml` establece `testpaths = ["tests"]` y `pythonpath = ["."]`, por lo que también puedes ejecutar `python -B -m pytest` desde la raíz y los módulos se importan como `from src.catalogo import ...`. Cada caso conserva trazabilidad con su unidad `PU-XX` y caso `CP-YY`.

## Datos y limitaciones de la demo

- `.env.example` es una plantilla; el archivo `.env` está excluido por `.gitignore`.
- Los importes, cantidades y existencias del catálogo semilla usan `Decimal`.
- La CLI solo confirma una venta después de que el vendedor responda explícitamente. Las equivalencias no reemplazan automáticamente el producto consultado.
- La rotación mensual de la CLI es una estimación educativa basada en stock actual/mínimo; para un indicador contable preciso se deben conservar snapshots de inventario por período.
- No se almacenan datos personales ni texto libre de consultas de recomendación. `busqueda_cache` conserva hashes, no términos legibles.
- La emisión directa al SRI y la integración contable siguen en stand by.

## Organización académica

- Desarrollo y ABD: José Ignacio Gilces Carranza y Frixon Fernando Morán Pilaguano.
- V&V: José Ignacio Gilces Carranza y Frixon Fernando Morán Pilaguano.
