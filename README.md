# CatalogoVentas_Eva3

Aplicacion Django para catalogo de productos, control de stock y registro de
ventas. Incluye interfaz web responsive, Django Admin personalizado y API REST
protegida con JWT.

## Produccion

- Web y API: `https://backend-api-ivory-two.vercel.app`
- API base pública REST: `https://backend-api-ivory-two.vercel.app/api/`
- Frontend autorizado por CORS: `https://frontend-eva3.vercel.app`

La URL puede cambiar si se configura otro dominio en Vercel. El dominio
publico se controla mediante `ALLOWED_HOSTS`, `VERCEL_URL` y
`VERCEL_BRANCH_URL`.

El despliegue usa [`api/index.py`](./api/index.py) como entrypoint WSGI y
[`vercel.json`](./vercel.json) envia todas las rutas a Django. En Vercel,
configura `SECRET_KEY`, `DEBUG=False` y una conexion PostgreSQL mediante
`DATABASE_URL` o `POSTGRES_URL`. Tambien son compatibles los nombres
`POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DATABASE`, `POSTGRES_USER` y
`POSTGRES_PASSWORD`, o los nombres antiguos `host`, `port`, `database`, `user`
y `password`. No subas el archivo `.env`.

## Configuracion local

1. Crea un entorno virtual e instala dependencias:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Define en `.env` las variables de PostgreSQL y seguridad:

   ```env
   host=...
   port=5432
   database=postgres
   user=...
   password=...
   SECRET_KEY=una-clave-larga-y-privada
   DEBUG=true
   ALLOWED_HOSTS=localhost,127.0.0.1
   CORS_ALLOWED_ORIGINS=https://frontend-eva3.vercel.app,http://localhost:3000,http://localhost:5173
   ```

   No subas `.env` ni credenciales al repositorio. En pruebas automatizadas se
   puede usar `DJANGO_TESTING=1`, que utiliza SQLite en memoria.

3. Ejecuta migraciones y servidor:

   ```powershell
   python manage.py migrate
   python manage.py runserver 127.0.0.1:8000
   ```

   Para agregar catálogo, clientes y ventas ficticias sin borrar datos
   existentes, ejecuta `python manage.py poblar_datos`. El comando es
   idempotente y se puede volver a ejecutar.

## API REST

El catalogo permite lectura publica. Las cuentas comprador pueden registrarse
sin autenticacion, consultar y registrar sus propias compras; las operaciones
de inventario, clientes, ventas globales y el asistente requieren rol
administrador (`is_staff` o `is_superuser`).

| Metodo | Endpoint | Acceso | Descripcion |
|---|---|---|---|
| POST | `/api/registro/` | Publico | Crea una cuenta comprador y devuelve tokens JWT |
| GET | `/api/perfil/` | JWT | Devuelve rol y perfil de cliente asociado |
| POST | `/api/token/` | Publico | Obtiene access y refresh token |
| POST | `/api/token/refresh/` | Publico | Renueva el access token |
| GET | `/api/productos/` | Publico | Lista productos activos con tallas |
| POST/PATCH/DELETE | `/api/productos/` | Administrador | Gestiona productos |
| GET | `/api/producto-tallas/` | Publico | Consulta stock por talla |
| POST/PATCH/DELETE | `/api/producto-tallas/` | Administrador | Gestiona tallas y stock |
| GET/POST/PATCH/DELETE | `/api/clientes/` | Administrador | Gestiona clientes |
| GET | `/api/ventas/` | Administrador / comprador | Lista global o solo las compras propias |
| POST | `/api/ventas/` | JWT | Registra compra; comprador queda vinculado a su perfil |
| PATCH/DELETE | `/api/ventas/` | Administrador | Mantiene o elimina ventas |
| GET/POST/PATCH/DELETE | `/api/venta-detalles/` | Administrador | Gestiona detalles con stock atomico |
| POST | `/api/asistente-ia/` | Administrador | Analiza inventario y ventas con Groq (`GROQ_API_KEY`) |

### Autenticarse

```bash
curl -X POST https://backend-api-ivory-two.vercel.app/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"TU_PASSWORD"}'
```

Usa el valor `access` en las siguientes peticiones:

```bash
curl https://backend-api-ivory-two.vercel.app/api/productos/ \
  -H "Authorization: Bearer TU_ACCESS_TOKEN"
```

### Registrar una venta atomica

El endpoint valida cada talla, bloquea producto y talla con `select_for_update`
y revierte toda la operacion si un item no tiene stock.

```bash
curl -X POST https://backend-api-ivory-two.vercel.app/api/ventas/ \
  -H "Authorization: Bearer TU_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "rut_cliente": "12345678-9",
    "items": [
      {"producto": 1, "talla": 2, "cantidad": 1}
    ]
  }'
```

La respuesta incluye `cliente_detalle`, `detalles`, `total` y `fecha` para
evitar peticiones adicionales del cliente consumidor.

Las cuentas nuevas se crean como compradores, sin privilegios administrativos.
Una venta registrada por un comprador queda asociada al perfil vinculado y el
backend ignora cualquier RUT o cliente distinto que se envie en el payload.
El asistente de inventario usa Groq Chat Completions; configura `GROQ_API_KEY`
en el entorno del servidor. Consulta los modelos disponibles de la cuenta,
prioriza modelos LLM de chat y prueba hasta tres. Si no puede consultar el
catálogo de Groq, usa una lista estática de respaldo.

## Django Admin

Ingresa en `/admin/` con un superusuario. El espacio esta personalizado con
branding SNEAK//CTRL e incluye:

- Productos con busqueda por nombre, codigo y descripcion, filtros de estado,
  acciones para activar/desactivar y recalcular stock.
- Tallas editables dentro del producto mediante inline y gestionables desde su
  propio listado.
- Clientes con busqueda por RUT, nombre, telefono y correo.
- Ventas con inline de detalles, calculo automatico de total, busqueda por
  cliente/producto y reporte acumulado por rango de fechas.

## Verificacion

```powershell
$env:DJANGO_TESTING='1'
python manage.py check
python manage.py test inventario
```
