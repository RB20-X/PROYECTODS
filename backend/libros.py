# =============================================================================
# SISTEMA DE BIBLIOTECA  --  modulo de Libros y Prestamos
# Archivo   : libros.py
# Ejecutar  : uvicorn libros:app --reload --port 8000
# =============================================================================

# -----------------------------------------------------------------------------
# IMPORTS
# -----------------------------------------------------------------------------

# Importaciones necesarias para el funcionamiento del sistema.

from typing import Annotated, Optional, Union, List
from contextlib import asynccontextmanager

# FastAPI: framework principal, manejo de rutas, errores y dependencias.
from fastapi import Depends, FastAPI, HTTPException, Query, status

# SQLAlchemy exceptions: IntegrityError se usa para capturar violaciones de unicidad.
from sqlalchemy.exc import IntegrityError

# Funciones SQL para agregaciones (COUNT, SUM, AVG) usadas en estadísticas.
from sqlalchemy import func

# SQLModel: ORM + Pydantic en un solo modelo. Permite definir modelos que sirven
# tanto para validación de datos como para mapeo a la base de datos.
from sqlmodel import Field, Session, SQLModel, create_engine, select, Relationship

# Fechas para auditoría y control de préstamos (UTC).
from datetime import datetime, date

# Logging estándar de Python para registrar eventos importantes.
import logging


# -----------------------------------------------------------------------------
# CONFIGURACION DE LOGGING
# -----------------------------------------------------------------------------

# Configuración básica: nivel INFO para ver mensajes informativos.
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# CONFIGURACION DE BASE DE DATOS
# -----------------------------------------------------------------------------

# Se usa SQLite como base de datos ligera. El archivo es independiente
# de cualquier otro módulo (por ejemplo, no depende de usuarios.db).
sqlite_file_name = "biblioteca.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

# Para SQLite en entornos multihilo (como FastAPI con recarga automática)
# es necesario evitar el chequeo de same thread. Esto permite que la misma
# conexión sea usada por diferentes hilos.
connect_args = {"check_same_thread": False}

# El engine es el punto de entrada a la base de datos. echo=False evita
# que se impriman todas las sentencias SQL en la consola (útil en producción).
engine = create_engine(sqlite_url, echo=False, connect_args=connect_args)


# =============================================================================
# MODELOS DE DATOS
# =============================================================================
# Jerarquía de modelos explicada:
#
#   LibroBase     -- Esquema de entrada (validación Pydantic) para crear/editar.
#   LibroRead     -- Esquema de salida (respuesta de la API). No expone campos internos.
#   Libro         -- Modelo ORM con table=True; representa la tabla en SQLite.
#
#   PrestamoCreate -- Datos mínimos para registrar un préstamo.
#   PrestamoRead   -- Respuesta completa de un préstamo (incluye datos del libro).
#   Prestamo       -- Modelo ORM para la tabla de préstamos.
#
# Esta separación permite un control fino sobre qué datos entran y salen de la API.

class LibroBase(SQLModel):
    """
    Campos de entrada para crear o editar un libro.
    Todas las validaciones (min_length, ge, le, etc.) se ejecutan automáticamente
    antes de que la petición llegue al endpoint.
    """
    titulo: str = Field(min_length=1, max_length=200)
    autor: str = Field(min_length=1, max_length=200)
    genero: str = Field(min_length=1, max_length=100)
    isbn: str = Field(min_length=10, max_length=20)          # ISBN-13 o ISBN-10
    anio_publicacion: int = Field(ge=1000, le=2100)          # Rango razonable
    stock_total: int = Field(ge=1, le=500)                   # Ejemplares totales
    stock_disponible: int = Field(ge=0, le=500)              # Ejemplares no prestados


class LibroRead(LibroBase):
    """
    Modelo de respuesta: hereda todos los campos de LibroBase y agrega
    el id y los timestamps de auditoría. Se usa como response_model en
    todos los endpoints GET que devuelven libros.
    """
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class LibroUpdate(SQLModel):
    """
    Modelo para actualizaciones parciales (PATCH).
    Todos los campos son opcionales. El cliente puede enviar solo los que desea modificar.
    """
    titulo: Optional[str] = Field(default=None, min_length=1, max_length=200)
    autor: Optional[str] = Field(default=None, min_length=1, max_length=200)
    genero: Optional[str] = Field(default=None, min_length=1, max_length=100)
    isbn: Optional[str] = Field(default=None, min_length=10, max_length=20)
    anio_publicacion: Optional[int] = Field(default=None, ge=1000, le=2100)
    stock_total: Optional[int] = Field(default=None, ge=1, le=500)


class Libro(SQLModel, table=True):
    """
    Modelo ORM: mapea la tabla 'libro' en SQLite.
    No se usa directamente como response_model para evitar exponer
    la relación con préstamos u otros atributos internos.
    """
    id: Optional[int] = Field(default=None, primary_key=True)

    titulo: str = Field(index=True)                          # Índice para búsquedas rápidas
    autor: str = Field(index=True)                           # Índice para búsquedas
    genero: str
    isbn: str = Field(unique=True, index=True)               # Restricción UNIQUE e índice
    anio_publicacion: int
    stock_total: int
    stock_disponible: int

    # Auditoría: se asignan automáticamente al crear o actualizar.
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)

    # Relación inversa con la tabla Prestamo. cascade_delete=True significa que
    # si se elimina un libro, también se eliminan todos sus préstamos.
    prestamos: List["Prestamo"] = Relationship(back_populates="libro", sa_relationship_kwargs={"cascade": "all, delete-orphan"})


# -----------------------------------------------------------------------------
# MODELOS DE PRESTAMO
# -----------------------------------------------------------------------------

class PrestamoCreate(SQLModel):
    """
    Datos necesarios para registrar un nuevo préstamo.
    libro_id   : ID del libro que se quiere prestar.
    usuario_id : ID del usuario que lo solicita (debe existir en el módulo usuarios.py).
    """
    libro_id: int
    usuario_id: int


class PrestamoRead(SQLModel):
    """
    Respuesta completa de un préstamo. Incluye información del libro embebida
    para evitar consultas adicionales desde el cliente.
    """
    id: int
    libro_id: int
    usuario_id: int
    fecha_prestamo: datetime
    fecha_devolucion: Optional[datetime] = None
    activo: bool

    # Campos adicionales que se llenan manualmente al construir la respuesta.
    titulo_libro: Optional[str] = None
    autor_libro: Optional[str] = None
    isbn_libro: Optional[str] = None


class Prestamo(SQLModel, table=True):
    """
    Modelo ORM: cada fila representa un préstamo individual.
    activo=True mientras el libro no ha sido devuelto.
    """
    id: Optional[int] = Field(default=None, primary_key=True)

    # Clave foránea que apunta a la tabla libro.
    libro_id: Optional[int] = Field(default=None, foreign_key="libro.id")
    usuario_id: int                                 # No es FK porque los usuarios están en otra BD
    fecha_prestamo: datetime = Field(default_factory=datetime.utcnow)
    fecha_devolucion: Optional[datetime] = Field(default=None)
    activo: bool = Field(default=True)

    # Relación con Libro. Permite acceder al libro desde un préstamo.
    libro: Optional[Libro] = Relationship(back_populates="prestamos")


# =============================================================================
# CONFIGURACION DE LA APLICACION
# =============================================================================

def create_db_and_tables():
    """Crea todas las tablas definidas con table=True si no existen aún."""
    SQLModel.metadata.create_all(engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manejador del ciclo de vida de la aplicación FastAPI.
    Se ejecuta antes de que la API comience a recibir requests.
    Reemplaza el antiguo @app.on_event('startup').
    """
    create_db_and_tables()
    logger.info("Modulo Libros iniciado correctamente -- biblioteca.db lista")
    yield
    # Aquí se podrían poner tareas de limpieza al apagar la aplicación.

app = FastAPI(
    lifespan=lifespan,
    title="Sistema Biblioteca -- Libros y Prestamos",
    version="1.0.0",
    description="Gestion de catalogo de libros, prestamos y devoluciones"
)


# -----------------------------------------------------------------------------
# DEPENDENCIA DE SESION
# -----------------------------------------------------------------------------

def get_session():
    """
    Generador que crea una sesión de base de datos y la cierra automáticamente
    al finalizar la petición. Se inyecta en los endpoints mediante SessionDep.
    """
    with Session(engine) as session:
        yield session

# Annotated permite una mejor integración con las herramientas de edición.
# SessionDep se usa en los parámetros de los endpoints para obtener la sesión.
SessionDep = Annotated[Session, Depends(get_session)]


# =============================================================================
# ENDPOINTS -- orden: raiz -> CRUD libros -> prestamos -> estadisticas -> health
# =============================================================================


# -----------------------------------------------------------------------------
# RAIZ
# -----------------------------------------------------------------------------

@app.get("/", tags=["General"])
def root():
    """Bienvenida con mapa de rutas disponibles. Útil para explorar la API."""
    return {
        "sistema": "Biblioteca -- Modulo Libros y Prestamos v1.0",
        "endpoints": {
            "POST /libros/":                          "Agregar uno o varios libros",
            "GET  /libros/":                          "Listar libros con paginacion",
            "GET  /libros/search/":                   "Buscar por titulo, autor o genero",
            "GET  /libros/{id}":                      "Obtener un libro por ID",
            "PATCH /libros/{id}":                     "Editar datos del libro",
            "DELETE /libros/{id}":                    "Eliminar libro (solo si no tiene prestamos activos)",
            "POST /prestamos/":                       "Registrar un prestamo",
            "POST /prestamos/{id}/devolver":          "Registrar devolucion",
            "GET  /prestamos/":                       "Listar todos los prestamos activos",
            "GET  /prestamos/usuario/{usuario_id}":   "Prestamos activos de un usuario",
            "GET  /stats/":                           "Estadisticas del sistema",
            "GET  /health":                           "Estado de la API"
        },
        "modulo_usuarios": "http://localhost:8001/docs"
    }


# =============================================================================
# CRUD LIBROS
# =============================================================================


# -----------------------------------------------------------------------------
# CREAR LIBRO(S)
# -----------------------------------------------------------------------------

@app.post(
    "/libros/",
    response_model=Union[LibroRead, List[LibroRead]],
    status_code=201,
    tags=["Libros"]
)
def crear_libro(
    libro: Union[LibroBase, List[LibroBase]],
    session: SessionDep
):
    """
    Agrega uno o varios libros al catálogo.

    Regla de negocio: al ingresar un libro, stock_disponible debe ser
    igual a stock_total (todos los ejemplares disponibles desde el inicio).
    Si el cliente envía un stock_disponible mayor al total, se corrige automáticamente.

    Acepta un objeto JSON único { ... } o una lista [ {...}, {...} ].
    Esto permite crear lotes de libros en una sola petición.

    Validaciones:
      - Unicidad de ISBN (a nivel de base de datos y aplicación)
      - stock_disponible <= stock_total
    """
    creados = []
    # Si libro no es una lista, se convierte en lista de un elemento.
    items = libro if isinstance(libro, list) else [libro]

    try:
        for lb in items:
            # Verificar duplicado de ISBN antes de insertar (evita error de integridad).
            existente = session.exec(
                select(Libro).where(Libro.isbn == lb.isbn)
            ).first()
            if existente:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Ya existe un libro con el ISBN '{lb.isbn}'"
                )

            # Ajuste automático: disponible no puede ser mayor que total.
            if lb.stock_disponible > lb.stock_total:
                lb.stock_disponible = lb.stock_total

            # Convertir el modelo Pydantic (LibroBase) en modelo ORM (Libro).
            db_libro = Libro.model_validate(lb)
            session.add(db_libro)
            session.commit()
            session.refresh(db_libro)   # Obtiene el id y los timestamps generados.
            creados.append(db_libro)
            logger.info(f"Libro creado: '{db_libro.titulo}' (ISBN: {db_libro.isbn}, ID: {db_libro.id})")

        # Si se creó un solo libro, se devuelve el objeto; si fueron varios, la lista.
        return creados[0] if len(creados) == 1 else creados

    except HTTPException:
        session.rollback()
        raise

    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Error de integridad: ISBN duplicado"
        )

    except Exception as e:
        session.rollback()
        logger.error(f"Error creando libro: {str(e)}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


# -----------------------------------------------------------------------------
# LISTAR LIBROS
# -----------------------------------------------------------------------------

@app.get("/libros/", response_model=dict, tags=["Libros"])
def listar_libros(
    session: SessionDep,
    offset: int = Query(0, ge=0, description="Desde que registro empezar"),
    limit: int = Query(20, ge=1, le=100, description="Resultados por pagina (max 100)"),
    solo_disponibles: bool = Query(False, description="Mostrar solo libros con stock disponible > 0")
):
    """
    Lista el catálogo completo con paginación.
    Con solo_disponibles=True filtra los que se pueden prestar inmediatamente.

    Se devuelve un diccionario con los libros, el total sin paginar,
    y metadatos de paginación (páginas, siguiente/anterior).
    """
    query = select(Libro)

    if solo_disponibles:
        query = query.where(Libro.stock_disponible > 0)

    # Consulta separada para el total (sin paginación).
    total = session.exec(select(func.count(Libro.id))).one()
    libros = session.exec(query.offset(offset).limit(limit)).all()

    # Cálculo de número de páginas y flags de navegación.
    pages = (total + limit - 1) // limit if total > 0 else 1
    return {
        "libros": libros,
        "total": total,
        "offset": offset,
        "limit": limit,
        "pages": pages,
        "has_next": offset + limit < total,
        "has_prev": offset > 0
    }


# -----------------------------------------------------------------------------
# BUSCAR LIBROS
# Debe estar ANTES de /libros/{libro_id} para evitar conflicto de rutas.
# -----------------------------------------------------------------------------

@app.get("/libros/search/", response_model=dict, tags=["Libros"])
def buscar_libros(
    session: SessionDep,
    q: str = Query(..., min_length=1, description="Texto a buscar en titulo, autor o genero"),
    offset: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=50)
):
    """
    Busca libros cuyo título, autor o género contengan el texto indicado.
    La búsqueda es parcial (contiene) y sensible a mayúsculas/minúsculas en SQLite
    a menos que se use COLLATE NOCASE; aquí se usa .contains que en SQLite es LIKE
    con case-insensitive por defecto si la columna no tiene COLLATE BINARY.
    """
    resultados = session.exec(
        select(Libro)
        .where(
            Libro.titulo.contains(q) |
            Libro.autor.contains(q) |
            Libro.genero.contains(q)
        )
        .offset(offset)
        .limit(limit)
    ).all()

    return {
        "query": q,
        "libros": resultados,
        "total": len(resultados),      # Nota: este total es solo de la página actual.
        "offset": offset,
        "limit": limit
    }


# -----------------------------------------------------------------------------
# OBTENER LIBRO POR ID
# -----------------------------------------------------------------------------

@app.get("/libros/{libro_id}", response_model=LibroRead, tags=["Libros"])
def obtener_libro(libro_id: int, session: SessionDep):
    """
    Devuelve un libro por su ID incluyendo el stock disponible actual.
    Útil para verificar disponibilidad antes de hacer un préstamo.
    """
    libro = session.get(Libro, libro_id)
    if not libro:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontro el libro con ID {libro_id}"
        )
    return libro


# -----------------------------------------------------------------------------
# EDITAR LIBRO (PATCH parcial)
# -----------------------------------------------------------------------------

@app.patch("/libros/{libro_id}", response_model=LibroRead, tags=["Libros"])
def editar_libro(
    libro_id: int,
    libro_update: LibroUpdate,
    session: SessionDep
):
    """
    Actualiza parcialmente los datos de un libro.
    Solo los campos enviados en el body se modifican.

    Restricción importante: no se puede reducir stock_total por debajo del número
    de ejemplares actualmente prestados (stock_total - stock_disponible).
    Si se cambia stock_total, se ajusta automáticamente stock_disponible para
    mantener la misma cantidad de ejemplares prestados.
    """
    db_libro = session.get(Libro, libro_id)
    if not db_libro:
        raise HTTPException(status_code=404, detail=f"No se encontro el libro con ID {libro_id}")

    # Obtener solo los campos que fueron enviados (excluye None y valores no enviados).
    update_data = libro_update.model_dump(exclude_unset=True, exclude_none=True)

    # Validar reducción de stock_total.
    if "stock_total" in update_data:
        prestados = db_libro.stock_total - db_libro.stock_disponible
        if update_data["stock_total"] < prestados:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"No se puede reducir el stock total a {update_data['stock_total']}. "
                    f"Hay {prestados} ejemplares actualmente prestados."
                )
            )
        # Ajustar stock_disponible: nuevo_total - prestados.
        db_libro.stock_disponible = update_data["stock_total"] - prestados

    # Validar unicidad del ISBN si se está cambiando.
    if "isbn" in update_data and update_data["isbn"] != db_libro.isbn:
        existente = session.exec(
            select(Libro).where(Libro.isbn == update_data["isbn"])
        ).first()
        if existente:
            raise HTTPException(
                status_code=400,
                detail=f"Ya existe un libro con el ISBN '{update_data['isbn']}'"
            )

    # Aplicar los cambios (excepto stock_total que ya fue manejado).
    for field, value in update_data.items():
        if field != "stock_total":
            setattr(db_libro, field, value)

    if "stock_total" in update_data:
        db_libro.stock_total = update_data["stock_total"]

    # Actualizar timestamp de modificación.
    db_libro.updated_at = datetime.utcnow()
    session.add(db_libro)
    session.commit()
    session.refresh(db_libro)
    logger.info(f"Libro actualizado: '{db_libro.titulo}' (ID: {db_libro.id})")
    return db_libro


# -----------------------------------------------------------------------------
# ELIMINAR LIBRO
# -----------------------------------------------------------------------------

@app.delete("/libros/{libro_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Libros"])
def eliminar_libro(libro_id: int, session: SessionDep):
    """
    Elimina un libro del catálogo.

    Regla de negocio: no se puede eliminar un libro si tiene préstamos activos.
    Es decir, todos los ejemplares deben estar disponibles (stock_disponible == stock_total).
    Esta regla evita perder el historial de préstamos activos asociados.
    """
    db_libro = session.get(Libro, libro_id)
    if not db_libro:
        raise HTTPException(status_code=404, detail=f"No se encontro el libro con ID {libro_id}")

    # Verificar que no existan préstamos activos para este libro.
    prestamos_activos = session.exec(
        select(Prestamo).where(
            Prestamo.libro_id == libro_id,
            Prestamo.activo == True
        )
    ).first()

    if prestamos_activos:
        raise HTTPException(
            status_code=400,
            detail=(
                f"No se puede eliminar '{db_libro.titulo}'. "
                f"Tiene ejemplares actualmente prestados. "
                f"Espere a que sean devueltos."
            )
        )

    session.delete(db_libro)
    session.commit()
    logger.info(f"Libro eliminado: '{db_libro.titulo}' (ID: {libro_id})")
    return None   # 204 No Content no devuelve cuerpo.


# =============================================================================
# PRESTAMOS Y DEVOLUCIONES
# =============================================================================


# -----------------------------------------------------------------------------
# REGISTRAR PRESTAMO
# -----------------------------------------------------------------------------

@app.post(
    "/prestamos/",
    response_model=PrestamoRead,
    status_code=201,
    tags=["Prestamos"]
)
def prestar_libro(prestamo: PrestamoCreate, session: SessionDep):
    """
    Registra el préstamo de un libro a un usuario.

    Operación atómica que:
      1. Verifica que el libro exista y tenga stock_disponible > 0.
      2. Verifica que el mismo usuario no tenga ya un ejemplar del mismo libro prestado.
      3. Disminuye stock_disponible en 1.
      4. Crea un registro en la tabla Prestamo con activo=True.

    El usuario_id debe corresponder a un usuario activo en el módulo usuarios.py.
    (Esta validación se omite aquí porque la base de datos de usuarios es independiente,
     pero se podría agregar una llamada HTTP al servicio de usuarios.)
    """
    # 1. Verificar existencia del libro.
    db_libro = session.get(Libro, prestamo.libro_id)
    if not db_libro:
        raise HTTPException(status_code=404, detail=f"No se encontro el libro con ID {prestamo.libro_id}")

    # 2. Verificar disponibilidad.
    if db_libro.stock_disponible <= 0:
        raise HTTPException(
            status_code=400,
            detail=f"No hay ejemplares disponibles de '{db_libro.titulo}'. Todos los {db_libro.stock_total} ejemplares estan prestados."
        )

    # 3. Evitar que un mismo usuario tome dos ejemplares del mismo libro simultáneamente.
    prestamo_existente = session.exec(
        select(Prestamo).where(
            Prestamo.libro_id == prestamo.libro_id,
            Prestamo.usuario_id == prestamo.usuario_id,
            Prestamo.activo == True
        )
    ).first()

    if prestamo_existente:
        raise HTTPException(
            status_code=400,
            detail=f"El usuario {prestamo.usuario_id} ya tiene prestado un ejemplar de '{db_libro.titulo}'."
        )

    # 4. Actualizar stock.
    db_libro.stock_disponible -= 1
    db_libro.updated_at = datetime.utcnow()
    session.add(db_libro)

    # 5. Crear el préstamo.
    db_prestamo = Prestamo(
        libro_id=prestamo.libro_id,
        usuario_id=prestamo.usuario_id
    )
    session.add(db_prestamo)
    session.commit()
    session.refresh(db_prestamo)
    session.refresh(db_libro)

    logger.info(f"Prestamo registrado: libro '{db_libro.titulo}' -> usuario {prestamo.usuario_id} (prestamo ID: {db_prestamo.id})")

    # Construir respuesta con datos del libro embebidos.
    return PrestamoRead(
        id=db_prestamo.id,
        libro_id=db_prestamo.libro_id,
        usuario_id=db_prestamo.usuario_id,
        fecha_prestamo=db_prestamo.fecha_prestamo,
        fecha_devolucion=db_prestamo.fecha_devolucion,
        activo=db_prestamo.activo,
        titulo_libro=db_libro.titulo,
        autor_libro=db_libro.autor,
        isbn_libro=db_libro.isbn
    )


# -----------------------------------------------------------------------------
# REGISTRAR DEVOLUCION
# -----------------------------------------------------------------------------

@app.post(
    "/prestamos/{prestamo_id}/devolver",
    response_model=PrestamoRead,
    tags=["Prestamos"]
)
def devolver_libro(prestamo_id: int, session: SessionDep):
    """
    Registra la devolución de un libro prestado.

    Operación:
      1. Busca el préstamo activo por su ID.
      2. Marca el préstamo como inactivo y registra la fecha de devolución actual.
      3. Aumenta en 1 el stock_disponible del libro correspondiente.
      4. Si el libro ya no existe (caso extremo), se registra la devolución pero no se modifica stock.

    Solo se puede devolver un préstamo que esté activo (activo=True).
    """
    db_prestamo = session.get(Prestamo, prestamo_id)
    if not db_prestamo:
        raise HTTPException(status_code=404, detail=f"No se encontro el prestamo con ID {prestamo_id}")

    if not db_prestamo.activo:
        raise HTTPException(
            status_code=400,
            detail=f"El prestamo {prestamo_id} ya fue cerrado. Devolucion registrada el {db_prestamo.fecha_devolucion}."
        )

    # Cerrar préstamo.
    db_prestamo.activo = False
    db_prestamo.fecha_devolucion = datetime.utcnow()
    session.add(db_prestamo)

    # Incrementar stock disponible del libro, siempre que no supere el total.
    db_libro = session.get(Libro, db_prestamo.libro_id)
    if db_libro:
        db_libro.stock_disponible = min(
            db_libro.stock_disponible + 1,
            db_libro.stock_total
        )
        db_libro.updated_at = datetime.utcnow()
        session.add(db_libro)

    session.commit()
    session.refresh(db_prestamo)

    logger.info(f"Devolucion registrada: prestamo {prestamo_id} -- libro ID {db_prestamo.libro_id} devuelto por usuario {db_prestamo.usuario_id}")

    # Preparar respuesta.
    titulo = db_libro.titulo if db_libro else None
    autor = db_libro.autor if db_libro else None
    isbn = db_libro.isbn if db_libro else None

    return PrestamoRead(
        id=db_prestamo.id,
        libro_id=db_prestamo.libro_id,
        usuario_id=db_prestamo.usuario_id,
        fecha_prestamo=db_prestamo.fecha_prestamo,
        fecha_devolucion=db_prestamo.fecha_devolucion,
        activo=db_prestamo.activo,
        titulo_libro=titulo,
        autor_libro=autor,
        isbn_libro=isbn
    )


# -----------------------------------------------------------------------------
# LISTAR PRESTAMOS ACTIVOS
# -----------------------------------------------------------------------------

@app.get("/prestamos/", response_model=dict, tags=["Prestamos"])
def listar_prestamos(
    session: SessionDep,
    solo_activos: bool = Query(True, description="True = solo prestamos activos, False = todos"),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100)
):
    """
    Lista los préstamos registrados en el sistema.
    Por defecto muestra solo los préstamos activos (libros no devueltos).
    Con solo_activos=False muestra el historial completo.
    Se incluye paginación.
    """
    query = select(Prestamo)
    if solo_activos:
        query = query.where(Prestamo.activo == True)

    # Total de préstamos según el filtro.
    total = session.exec(
        select(func.count(Prestamo.id)).where(
            Prestamo.activo == True if solo_activos else True
        )
    ).one()

    prestamos_db = session.exec(query.offset(offset).limit(limit)).all()

    # Enriquecer cada préstamo con datos del libro.
    resultado = []
    for pr in prestamos_db:
        libro = session.get(Libro, pr.libro_id)
        resultado.append(PrestamoRead(
            id=pr.id,
            libro_id=pr.libro_id,
            usuario_id=pr.usuario_id,
            fecha_prestamo=pr.fecha_prestamo,
            fecha_devolucion=pr.fecha_devolucion,
            activo=pr.activo,
            titulo_libro=libro.titulo if libro else None,
            autor_libro=libro.autor if libro else None,
            isbn_libro=libro.isbn if libro else None
        ))

    return {
        "prestamos": resultado,
        "total": total,
        "solo_activos": solo_activos,
        "offset": offset,
        "limit": limit
    }


# -----------------------------------------------------------------------------
# PRESTAMOS POR USUARIO
# -----------------------------------------------------------------------------

@app.get("/prestamos/usuario/{usuario_id}", response_model=dict, tags=["Prestamos"])
def prestamos_por_usuario(
    usuario_id: int,
    session: SessionDep,
    solo_activos: bool = Query(True, description="True = solo activos, False = historial completo")
):
    """
    Lista todos los préstamos de un usuario específico.
    Útil para ver qué libros tiene actualmente en su poder.
    """
    query = select(Prestamo).where(Prestamo.usuario_id == usuario_id)
    if solo_activos:
        query = query.where(Prestamo.activo == True)

    prestamos_db = session.exec(query).all()

    resultado = []
    for pr in prestamos_db:
        libro = session.get(Libro, pr.libro_id)
        resultado.append(PrestamoRead(
            id=pr.id,
            libro_id=pr.libro_id,
            usuario_id=pr.usuario_id,
            fecha_prestamo=pr.fecha_prestamo,
            fecha_devolucion=pr.fecha_devolucion,
            activo=pr.activo,
            titulo_libro=libro.titulo if libro else None,
            autor_libro=libro.autor if libro else None,
            isbn_libro=libro.isbn if libro else None
        ))

    return {
        "usuario_id": usuario_id,
        "prestamos": resultado,
        "total": len(resultado),
        "solo_activos": solo_activos
    }


# =============================================================================
# ESTADISTICAS Y SISTEMA
# =============================================================================

@app.get("/stats/", tags=["Sistema"])
def estadisticas(session: SessionDep):
    """
    Estadísticas generales del sistema de biblioteca.
    Utiliza funciones de agregación de SQL (COUNT, SUM) para obtener
    información resumida sin cargar todos los registros en memoria.
    """
    # Totales de libros
    total_libros = session.exec(select(func.count(Libro.id))).one()
    total_ejemplares = session.exec(select(func.sum(Libro.stock_total))).first() or 0
    ejemplares_disponibles = session.exec(select(func.sum(Libro.stock_disponible))).first() or 0
    ejemplares_prestados = int(total_ejemplares) - int(ejemplares_disponibles)

    # Préstamos
    prestamos_activos = session.exec(
        select(func.count(Prestamo.id)).where(Prestamo.activo == True)
    ).one()
    total_prestamos_historico = session.exec(select(func.count(Prestamo.id))).one()

    # Títulos sin ningún ejemplar disponible (stock_disponible == 0)
    libros_agotados = session.exec(
        select(func.count(Libro.id)).where(Libro.stock_disponible == 0)
    ).one()

    return {
        "catalogo": {
            "total_titulos": total_libros,
            "total_ejemplares": int(total_ejemplares),
            "ejemplares_disponibles": int(ejemplares_disponibles),
            "ejemplares_prestados": ejemplares_prestados,
            "titulos_agotados": libros_agotados
        },
        "prestamos": {
            "activos_ahora": prestamos_activos,
            "total_historico": total_prestamos_historico
        }
    }


@app.get("/health", tags=["Sistema"])
def health_check(session: SessionDep):
    """
    Endpoint de verificación de salud.
    Comprueba que la base de datos responda y retorna indicadores básicos.
    Útil para orquestadores (Kubernetes, Docker) que realizan health checks.
    """
    try:
        libros = session.exec(select(func.count(Libro.id))).one()
        prestamos = session.exec(
            select(func.count(Prestamo.id)).where(Prestamo.activo == True)
        ).one()
        return {
            "status": "healthy",
            "database": sqlite_file_name,
            "libros_en_catalogo": libros,
            "prestamos_activos": prestamos,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Health check fallido: {str(e)}")
        raise HTTPException(status_code=500, detail="Base de datos no disponible")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],                     # o lista de orígenes específicos
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)