# SNEAK//CTRL — Backend API REST

API REST desarrollada en **Django 6 y Django REST Framework** para la gestión de inventario por talla, autenticación JWT, ventas transaccionales y analítica con IA generativa para calzado urbano.

## URLs en Producción

* **API REST desplegada (Vercel):** https://backend-api-ivory-two.vercel.app/api/
* **Aplicación Frontend desplegada (Vercel):** https://frontend-eva3.vercel.app

---

## Problema que Resuelve y Características Principales

Las tiendas minoristas de calzado urbano suelen controlar su inventario por talla en planillas aisladas, generando quiebres de stock y falta de trazabilidad en ventas. **SNEAK//CTRL** centraliza la operación mediante:

* **Catálogo y Stock por Talla:** Consulta pública de disponibilidad real en PostgreSQL (Supabase).
* **Seguridad JWT y Control de Roles:** Autenticación con renovación automática de tokens, registro autónomo de compradores (`is_staff=False`) y protección estricta (`IsAdminUser`) para operaciones administrativas.
* **Transaccionalidad Atómica:** Descuento automático de stock por talla al confirmar cada venta.
* **Analista IA Generativo (`Groq Cloud API`):** Consultas en lenguaje natural sobre inventario crítico y rendimiento de ventas con selección dinámica de modelos y anonimización de datos personales.

---

## Arquitectura y Seguridad

```mermaid
flowchart LR
    UI["Frontend React + Vite<br/>(frontend-eva3.vercel.app)"] <-->|"HTTPS / JSON + JWT"| API["Backend Django REST<br/>(backend-api-ivory-two.vercel.app)"]
    API <-->|"SQL / TLS (Pooler)"| DB[("PostgreSQL (Supabase)")]
    API -->|"HTTPS + GROQ_API_KEY<br/>Datos Anonimizados"| GROQ["Groq Cloud API<br/>(Selección Dinámica de Modelo)"]
```

* **Autenticación y Roles (SimpleJWT):** Endpoints públicos de catálogo (`AllowAny`) y registro de compradores (`is_staff=False`). Operaciones administrativas e IA restringidas con `IsAdminUser` (`403 Forbidden` para compradores).
* **Privacidad y Secretos:** Las claves `GROQ_API_KEY`, `SECRET_KEY` y credenciales de PostgreSQL residen exclusivamente en variables de entorno del servidor. Antes de consultar a Groq, el backend anonimiza los datos personales de los clientes (excluyendo RUT, nombres y correos).
* **Resiliencia IA (`POST /api/asistente-ia/`):** Consulta dinámicamente `GET /v1/models` en Groq Cloud API para seleccionar un modelo LLM activo (con lista de respaldo y control de errores HTTP 400, 401, 403, 429 y timeouts).

---

## Endpoints Principales

* **`GET /api/productos/` y `GET /api/producto-tallas/`:** catálogo público con stock por talla.
* **`POST /api/registro/`:** registro de cuenta comprador (`is_staff=False`) con emisión de JWT.
* **`POST /api/token/` y `POST /api/token/refresh/`:** autenticación y renovación de sesión JWT.
* **`GET /api/perfil/`:** datos del cliente vinculado y rol (`is_staff`).
* **`POST/PATCH/DELETE /api/productos/` y `/api/clientes/`:** gestión CRUD solo para administradores.
* **`GET/POST /api/ventas/`:** compras propias para compradores; vista global y gestión completa para administradores.
* **`POST /api/asistente-ia/`:** análisis ejecutivo de inventario y ventas con Groq Cloud API (`IsAdminUser`).

---

## Ejecutar Localmente

1. **Crear y activar entorno virtual:**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

2. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configurar variables de entorno (`.env`):**
   ```env
   SECRET_KEY=tu_clave_secreta
   DEBUG=True
   host=aws-0-us-west-2.pooler.supabase.com
   port=6543
   database=postgres
   user=postgres.tu_proyecto
   password=tu_password_supabase
   GROQ_API_KEY=gsk_tu_api_key_de_groq
   ```

4. **Ejecutar migraciones, poblar datos de muestra y levantar servidor:**
   ```bash
   python manage.py migrate
   python manage.py poblar_datos
   python manage.py runserver
   ```

POST /api/asistente-ia/: análisis ejecutivo de inventario y ventas con Groq Cloud API (`IsAdminUser`).

**## EJECUTAR LOCALMENTE**
1. Crear y activar entorno virtual:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

5. **Ejecutar suite de pruebas automatizadas (36 tests):**
   ```bash
   set DJANGO_TESTING=1 && python manage.py test
   ```

---

## Credenciales de Prueba (Entorno Académico)

Para evaluar los dos perfiles de acceso en **https://frontend-eva3.vercel.app**:

* **Perfil Comprador (`is_staff=False`):**
  * Puede crearse directamente desde la web haciendo clic en **Iniciar sesión $\rightarrow$ Crear cuenta de comprador** (`POST /api/registro/`), o ingresar con una cuenta de prueba registrada en el catálogo.
  * *Permisos:* Consulta de catálogo, carrito, compra con descuento atómico de stock e historial propio. Recibe `403 Forbidden` en endpoints administrativos y de IA.

* **Perfil Administrador (`is_staff=True`):**
  * **Usuario:** `admin` *(o el usuario administrador definido en el entorno de evaluación)*
  * **Contraseña:** `AdminSneak.2026` *(credencial de prueba académica; en ejecución local se crea con `python manage.py createsuperuser`)*
  * *Permisos:* Acceso completo a CRUD de Inventario, Clientes, Ventas Globales, Dashboard `Chart.js` y **Analista IA del Negocio**.

---

## Declaración de Uso de Inteligencia Artificial Generativa

En cumplimiento con los lineamientos de integridad académica de la asignatura, se declara el uso de herramientas de IA generativa (GitHub Copilot y Google Gemini) como apoyo técnico para la implementación del endpoint `/api/asistente-ia/`, diseño de selección dinámica de modelos en Groq Cloud API, pruebas unitarias con mocks y revisión de seguridad. Todo el código fue validado, probado y desplegado por el autor.

**Autor:** Eduardo Ignacio Sánchez Palacios

