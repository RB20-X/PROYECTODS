# 📚 Sistema de Gestión de Biblioteca

Sistema completo de gestión de biblioteca con backend en FastAPI, bases de datos SQLite/SQLModel y frontend HTML puro. Permite administrar el catálogo de libros, usuarios y el ciclo completo de préstamos y devoluciones.

---

## 🗂 Estructura del proyecto

```
biblioteca/
├── backend/
│   ├── libros.py          # API de libros y préstamos  (puerto 8000)
│   ├── usuarios.py        # API de usuarios            (puerto 8001)
│   ├── seed.py            # Script de datos iniciales
│   └── requirements.txt   # Dependencias Python
├── frontend/
│   └── index.html         # Interfaz web (abrir directo en el navegador)
├── docs/
│   └── ARQUITECTURA.md    # Documentación técnica
├── .gitignore
└── README.md
```

---

## ⚙️ Requisitos previos

- Python 3.10 o superior
- pip

---

## 🚀 Instalación y ejecución

### 1. Clonar o descargar el repositorio

```bash
git clone <url-del-repo>
cd biblioteca
```

### 2. Crear y activar entorno virtual

```bash
# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1

# macOS / Linux
python -m venv venv
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r backend/requirements.txt
```

### 4. Poblar las bases de datos con datos iniciales

```bash
cd backend
python seed.py
```

Este comando crea `biblioteca.db` y `usuarios.db` con:
- 20 usuarios colombianos realistas
- 25 libros clásicos y académicos
- 12 préstamos activos
- 20 préstamos históricos devueltos

### 5. Levantar los servidores (en terminales separadas)

**Terminal 1 — Módulo de libros y préstamos (puerto 8000):**
```bash
cd backend
uvicorn libros:app --reload --port 8000
```

**Terminal 2 — Módulo de usuarios (puerto 8001):**
```bash
cd backend
uvicorn usuarios:app --reload --port 8001
```

### 6. Abrir el frontend

Abrir `frontend/index.html` directamente en el navegador (doble clic o arrastrar a Chrome/Edge/Firefox).

---

## 📡 Documentación de la API

Disponible en Swagger UI al levantar los servidores:

| Módulo    | URL Swagger                          |
|-----------|--------------------------------------|
| Libros    | http://localhost:8000/docs           |
| Usuarios  | http://localhost:8001/docs           |

---

## 🔗 Endpoints principales

### Libros (`localhost:8000`)

| Método   | Ruta                             | Descripción                            |
|----------|----------------------------------|----------------------------------------|
| `GET`    | `/libros/`                       | Listar catálogo con paginación         |
| `GET`    | `/libros/search/?q=...`          | Buscar por título, autor o género      |
| `GET`    | `/libros/{id}`                   | Obtener libro por ID                   |
| `POST`   | `/libros/`                       | Crear uno o varios libros              |
| `PATCH`  | `/libros/{id}`                   | Editar datos del libro                 |
| `DELETE` | `/libros/{id}`                   | Eliminar libro (sin préstamos activos) |
| `POST`   | `/prestamos/`                    | Registrar nuevo préstamo               |
| `POST`   | `/prestamos/{id}/devolver`       | Registrar devolución                   |
| `GET`    | `/prestamos/`                    | Listar préstamos (activos o historial) |
| `GET`    | `/prestamos/usuario/{id}`        | Préstamos de un usuario específico     |
| `GET`    | `/stats/`                        | Estadísticas del catálogo              |
| `GET`    | `/health`                        | Estado del servicio                    |

### Usuarios (`localhost:8001`)

| Método   | Ruta                    | Descripción                          |
|----------|-------------------------|--------------------------------------|
| `GET`    | `/usuarios/`            | Listar usuarios con paginación       |
| `GET`    | `/usuarios/search/?q=`  | Buscar por nombre, apellido o email  |
| `GET`    | `/usuarios/{id}`        | Obtener usuario por ID               |
| `POST`   | `/usuarios/`            | Crear usuario (ID manual requerido)  |
| `PATCH`  | `/usuarios/{id}`        | Editar datos del usuario             |
| `DELETE` | `/usuarios/{id}`        | Eliminar usuario                     |
| `GET`    | `/stats/`               | Estadísticas de usuarios             |
| `GET`    | `/health`               | Estado del servicio                  |

---

## 🖥 Funcionalidades del frontend

- **Dashboard:** estadísticas en tiempo real, gráficas de dona (inventario, usuarios) y barras de estado.
- **Reportes:** análisis completo con gráficas Chart.js — libros más prestados, distribución por género, stock por categoría, top usuarios activos.
- **Catálogo:** listado paginado, búsqueda, filtros, edición en modal y eliminación con confirmación.
- **Préstamos activos:** tabla con indicador de días activos (verde/amarillo/rojo), devolución directa.
- **Nuevo préstamo:** formulario con previsualización de libro y usuario antes de confirmar.
- **Devolución:** búsqueda del préstamo por ID y cierre con confirmación.
- **Usuarios:** listado paginado, búsqueda, filtro por estado, edición en modal.
- **Estado en tiempo real:** los puntos de la barra lateral se actualizan cada 30s mostrando si los backends están activos.

---

## 🏗 Decisiones técnicas

- **Dos microservicios independientes:** `libros.py` y `usuarios.py` tienen sus propias bases de datos SQLite para permitir despliegue independiente. La validación cruzada de usuario al prestar se hace a nivel de aplicación (no FK entre bases de datos).
- **SQLModel:** actúa como ORM y como esquema Pydantic simultáneamente, reduciendo código duplicado.
- **ID manual en usuarios:** el diseño permite controlar el espacio de IDs desde el cliente (útil para integración con sistemas externos).
- **CORS abierto:** configurado con `allow_origins=["*"]` para facilitar el desarrollo local. En producción debe restringirse.
- **Frontend sin bundler:** HTML + JS vanilla + Chart.js via CDN. Sin dependencias de build, funciona abriendo el archivo directamente.

---

## 🧪 Pruebas rápidas con curl

```bash
# Listar libros
curl http://localhost:8000/libros/

# Buscar por autor
curl "http://localhost:8000/libros/search/?q=borges"

# Crear préstamo
curl -X POST http://localhost:8000/prestamos/ \
  -H "Content-Type: application/json" \
  -d '{"libro_id": 1, "usuario_id": 5}'

# Registrar devolución
curl -X POST http://localhost:8000/prestamos/1/devolver

# Estadísticas del sistema
curl http://localhost:8000/stats/
curl http://localhost:8001/stats/
```

---

## 👥 Créditos

Proyecto desarrollado como práctica académica de FastAPI + SQLModel + frontend HTML.  
Universidad Católica de Colombia — Ingeniería de Sistemas.
