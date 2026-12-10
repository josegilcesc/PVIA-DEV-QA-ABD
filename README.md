# PVIA: prototipo de ventas e inventario

Prototipo educativo en Python 3.11+ para una plataforma de ventas y recomendación de suministros eléctricos en Quevedo. La lógica de negocio está separada de la CLI y del adaptador PostgreSQL para poder ejecutarse localmente en memoria y probarse sin conexión a la base de datos.

## Alcance

- Búsqueda por código, nombre técnico y sinónimos locales; los términos ambiguos devuelven todas las coincidencias.
- Unidades `metro`, `rollo`, `unidad` y `caja`, incluidas cantidades fraccionadas para productos vendidos por longitud.
- Precios `cliente_final`, `integrador` y `especial`, calculados con `Decimal`.
- Complementos y equivalencias técnicas informativas. Una equivalencia nunca se aplica sin confirmación explícita del vendedor (RE-02).
- Control de inventario, proyección de stock a partir de movimientos Kardex, alertas de stock crítico y propuestas de pedido en 24–48 horas.
- Reporte mensual de ventas y una rotación estimada sobre el stock disponible/minimo utilizado por la demo.
- Datos sintéticos únicamente; no almacenar datos personales reales. La integración directa con el SRI está fuera del MVP.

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
├── .env.example
├── pyproject.toml
├── src/
│   ├── catalogo.py
│   ├── _comun.py
│   ├── __init__.py
│   ├── datos_iniciales.py
│   ├── inventario.py
│   ├── recomendaciones.py
│   └── ventas.py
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
    ├── arquitectura/
    └── vv/
        ├── ga-pc-fundamentos-vv/
        └── vvs05-analisis-estatico/
```

Los entregables de V&V y arquitectura se movieron conservando sus archivos, reportes, imágenes y documentos PDF. El fuente histórico del análisis estático permanece dentro de su carpeta documental; los módulos activos están en `src/`.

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
