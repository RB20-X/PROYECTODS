# Documentación Técnica — Sistema de Biblioteca

## Arquitectura general

```
┌─────────────────────────────────────────────────────────────┐
│                      FRONTEND                               │
│              frontend/index.html                            │
│   (HTML + CSS + JS vanilla + Chart.js vía CDN)              │
└────────────────┬────────────────────────────────────────────┘
                 │  HTTP / fetch API
        ┌────────┴─────────┐
        │                  │
   :8000 (libros)     :8001 (usuarios)
        │                  │
┌───────┴────────┐  ┌──────┴─────────┐
│   libros.py    │  │  usuarios.py   │
│   FastAPI      │  │  FastAPI       │
│   SQLModel     │  │  SQLModel      │
└───────┬────────┘  └──────┬─────────┘
        │                  │
  biblioteca.db        usuarios.db
  (SQLite)             (SQLite)
```

## Modelos de datos

### Módulo libros (`biblioteca.db`)

**Tabla `libro`**

| Campo              | Tipo      | Restricciones                     |
|--------------------|-----------|-----------------------------------|
| id                 | INTEGER   | PK, autoincremental               |
| titulo             | TEXT      | NOT NULL, índice                  |
| autor              | TEXT      | NOT NULL, índice                  |
| genero             | TEXT      | NOT NULL                          |
| isbn               | TEXT      | UNIQUE, NOT NULL, índice          |
| anio_publicacion   | INTEGER   | 1000–2100                         |
| stock_total        | INTEGER   | ≥ 1                               |
| stock_disponible   | INTEGER   | ≥ 0, ≤ stock_total                |
| created_at         | DATETIME  | Default: utcnow                   |
| updated_at         | DATETIME  | Default: utcnow, actualizar PATCH |

**Tabla `prestamo`**

| Campo            | Tipo      | Restricciones                         |
|------------------|-----------|---------------------------------------|
| id               | INTEGER   | PK, autoincremental                   |
| libro_id         | INTEGER   | FK → libro.id (cascade delete)        |
| usuario_id       | INTEGER   | Sin FK (DB de usuarios es externa)    |
| fecha_prestamo   | DATETIME  | Default: utcnow                       |
| fecha_devolucion | DATETIME  | NULL mientras activo                  |
| activo           | BOOLEAN   | True = en préstamo, False = devuelto  |

### Módulo usuarios (`usuarios.db`)

**Tabla `usuario`**

| Campo      | Tipo     | Restricciones                   |
|------------|----------|---------------------------------|
| id         | INTEGER  | PK manual (no autoincremental)  |
| nombre     | TEXT     | NOT NULL, índice                |
| apellido   | TEXT     | NOT NULL, índice                |
| email      | TEXT     | UNIQUE, NOT NULL, índice        |
| telefono   | TEXT     | Opcional                        |
| activo     | BOOLEAN  | Default: True                   |
| created_at | DATETIME | Default: utcnow                 |
| updated_at | DATETIME | Default: utcnow                 |

## Reglas de negocio

1. **Unicidad de ISBN:** no se pueden registrar dos libros con el mismo ISBN.
2. **Stock coherente:** `stock_disponible` nunca puede superar `stock_total`. Al crear un libro, `stock_disponible = stock_total`.
3. **Préstamo:** solo se puede prestar si `stock_disponible > 0`. Al prestar, `stock_disponible -= 1`.
4. **Préstamo duplicado:** un usuario no puede tener dos ejemplares activos del mismo libro.
5. **Devolución:** solo se puede devolver un préstamo con `activo=True`. Al devolver, `stock_disponible += 1` (sin superar `stock_total`).
6. **Eliminación de libro:** no se puede eliminar un libro con préstamos activos.
7. **Email de usuario:** validado con regex. Se normaliza a minúsculas. Único en el sistema.
8. **ID de usuario:** asignado manualmente por el cliente. Entero ≥ 1, único.

## Flujo de un préstamo

```
Cliente                  libros.py               biblioteca.db
  │                          │                        │
  │  POST /prestamos/        │                        │
  │  {libro_id, usuario_id}  │                        │
  │─────────────────────────►│                        │
  │                          │  SELECT libro WHERE id │
  │                          │───────────────────────►│
  │                          │◄──────────────────────│
  │                          │                        │
  │                          │ ¿stock_disponible > 0? │
  │                          │ ¿préstamo duplicado?   │
  │                          │                        │
  │                          │  UPDATE libro          │
  │                          │  stock_disponible -= 1 │
  │                          │───────────────────────►│
  │                          │  INSERT prestamo       │
  │                          │───────────────────────►│
  │                          │◄──────────────────────│
  │◄─────────────────────────│                        │
  │  201 PrestamoRead        │                        │
```

## Separación de bases de datos

Los módulos `libros.py` y `usuarios.py` usan bases de datos SQLite diferentes (`biblioteca.db` y `usuarios.db`). Esto refleja una arquitectura de microservicios donde cada servicio posee sus propios datos.

La relación entre préstamos y usuarios se mantiene mediante `usuario_id` en la tabla `prestamo`, pero no como clave foránea a nivel de base de datos (porque las tablas están en archivos distintos). La integridad referencial se delega al nivel de aplicación: el frontend verifica la existencia del usuario antes de confirmar el préstamo.

## Paginación

Todos los endpoints de listado implementan paginación con los parámetros:
- `offset` (int, ≥ 0): registro desde el que empezar
- `limit` (int, 1–100): máximo de resultados por página

La respuesta incluye `total`, `pages`, `has_next` y `has_prev` para facilitar la navegación en el frontend.

## CORS

Ambos servicios tienen CORS configurado con `allow_origins=["*"]` para funcionar en desarrollo local. En un entorno productivo se debe reemplazar por el origen específico del frontend:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mi-biblioteca.ejemplo.com"],
    ...
)
```
