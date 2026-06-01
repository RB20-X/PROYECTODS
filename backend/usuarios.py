# =============================================================================
# SISTEMA DE BIBLIOTECA  --  modulo de Usuarios
# Archivo   : usuarios.py
# Ejecutar  : uvicorn usuarios:app --reload --port 8001
# =============================================================================

# -----------------------------------------------------------------------------
# IMPORTS
# -----------------------------------------------------------------------------

# Importaciones necesarias para el funcionamiento del módulo de usuarios.
from typing import Annotated, Optional, Union, List
from contextlib import asynccontextmanager

# FastAPI: framework para la API, manejo de rutas, errores y dependencias.
from fastapi import Depends, FastAPI, HTTPException, Query, status

# SQLAlchemy: excepciones de integridad (unicidad) y funciones de agregación.
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, Column, Integer

# SQLModel: ORM + validación Pydantic en un solo modelo.
from sqlmodel import Field, Session, SQLModel, create_engine, select

# Fechas para auditoría (creación y modificación).
from datetime import datetime
# Expresiones regulares para validar formato de email.
import re
# Logging para registrar eventos importantes.
import logging


# -----------------------------------------------------------------------------
# CONFIGURACION DE LOGGING
# -----------------------------------------------------------------------------

# Configuración básica: nivel INFO para ver mensajes en consola.
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# CONFIGURACION DE BASE DE DATOS
# -----------------------------------------------------------------------------

# Se usa SQLite como base de datos ligera. El archivo es exclusivo para usuarios.
sqlite_file_name = "usuarios.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"
connect_args = {"check_same_thread": False}   # Necesario para FastAPI con SQLite.
engine = create_engine(sqlite_url, echo=False, connect_args=connect_args)


# =============================================================================
# MODELOS DE DATOS
# =============================================================================

# Expresión regular para validar formato de email (simple pero efectiva).
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")

def validar_email(email: str) -> str:
    """
    Función auxiliar que valida el formato de un email.
    Si el formato es inválido, lanza una excepción HTTP 422.
    Si es válido, lo devuelve en minúsculas y sin espacios.
    """
    if not EMAIL_REGEX.match(email):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"El email '{email}' no tiene un formato valido"
        )
    return email.lower().strip()


class UsuarioBase(SQLModel):
    """
    Campos comunes para un usuario: nombre, apellido, email, teléfono, estado activo.
    Se utiliza como base para creación, lectura y actualización.
    """
    nombre: str = Field(min_length=1, max_length=100)
    apellido: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=5, max_length=150)   # Se validará después con regex.
    telefono: Optional[str] = Field(default=None, max_length=20)
    activo: bool = Field(default=True)                 # Usuario habilitado/deshabilitado.


class UsuarioCreate(UsuarioBase):
    """
    Modelo para crear un usuario. Añade el campo 'id' que debe ser proporcionado
    manualmente por el cliente (no es autoincremental). Se valida que sea >= 1.
    """
    id: int = Field(ge=1, description="ID manual del usuario (debe ser unico)")


class UsuarioRead(UsuarioBase):
    """
    Modelo de respuesta para la API. Incluye el ID y los timestamps de auditoría.
    Se usa como response_model en los endpoints GET.
    """
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class UsuarioUpdate(SQLModel):
    """
    Modelo para actualizaciones parciales (PATCH). Todos los campos son opcionales.
    El cliente puede enviar solo los campos que desea modificar.
    """
    nombre: Optional[str] = Field(default=None, min_length=1, max_length=100)
    apellido: Optional[str] = Field(default=None, min_length=1, max_length=100)
    email: Optional[str] = Field(default=None, min_length=5, max_length=150)
    telefono: Optional[str] = Field(default=None, max_length=20)
    activo: Optional[bool] = Field(default=None)


class Usuario(SQLModel, table=True):
    """
    Modelo ORM que mapea la tabla 'usuario' en SQLite.
    Se desactiva el autoincremento de la columna id usando sa_column=Column(Integer, ...).
    El ID se asigna manualmente al crear el usuario.
    """
    id: int = Field(sa_column=Column(Integer, primary_key=True, autoincrement=False))
    nombre: str = Field(index=True)                    # Índice para búsquedas rápidas.
    apellido: str = Field(index=True)                  # Índice para búsquedas.
    email: str = Field(unique=True, index=True)        # Unicidad e índice.
    telefono: Optional[str] = None
    activo: bool = Field(default=True)
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)


# =============================================================================
# APLICACION Y DEPENDENCIAS
# =============================================================================

def create_db_and_tables():
    """Crea todas las tablas definidas (con table=True) si no existen."""
    SQLModel.metadata.create_all(engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manejador del ciclo de vida: crea tablas al iniciar la aplicación."""
    create_db_and_tables()
    logger.info("Modulo Usuarios iniciado correctamente -- usuarios.db lista")
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Sistema Biblioteca -- Usuarios",
    version="1.0.0",
    description="Gestion de usuarios de la biblioteca (alta, baja, modificacion, consulta)"
)


def get_session():
    """Generador que provee una sesión de base de datos y la cierra al finalizar."""
    with Session(engine) as session:
        yield session


# Dependencia tipada para inyectar la sesión en los endpoints.
SessionDep = Annotated[Session, Depends(get_session)]


# -----------------------------------------------------------------------------
# RAIZ
# -----------------------------------------------------------------------------

@app.get("/", tags=["General"])
def root():
    """Endpoint de bienvenida que muestra los recursos disponibles."""
    return {
        "sistema": "Biblioteca -- Modulo Usuarios v1.0",
        "endpoints": {
            "POST /usuarios/":              "Crear uno o varios usuarios (con ID manual)",
            "GET  /usuarios/":              "Listar usuarios con paginacion",
            "GET  /usuarios/search/":       "Buscar por nombre, apellido o email",
            "GET  /usuarios/{id}":          "Obtener un usuario por ID",
            "PATCH /usuarios/{id}":         "Editar datos del usuario",
            "DELETE /usuarios/{id}":        "Eliminar usuario",
            "GET  /stats/":                 "Estadisticas de usuarios",
            "GET  /health":                 "Estado de la API"
        },
        "modulo_libros": "http://localhost:8000/docs"
    }


# -----------------------------------------------------------------------------
# CRUD USUARIOS
# -----------------------------------------------------------------------------

@app.post(
    "/usuarios/",
    response_model=Union[UsuarioRead, List[UsuarioRead]],
    status_code=201,
    tags=["Usuarios"]
)
def crear_usuario(
    usuario: Union[UsuarioCreate, List[UsuarioCreate]],
    session: SessionDep
):
    """
    Crea uno o varios usuarios en el sistema.
    El ID debe ser proporcionado manualmente (único). También se valida que el email
    sea único y tenga formato correcto.

    Acepta un único objeto JSON o una lista de objetos.
    """
    creados = []
    items = usuario if isinstance(usuario, list) else [usuario]

    try:
        for u in items:
            # Verificar que el ID manual no esté ya en uso.
            if session.get(Usuario, u.id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Ya existe un usuario con el ID {u.id}"
                )

            # Validar y normalizar el email (minúsculas, sin espacios).
            email_validado = validar_email(u.email)
            u.email = email_validado

            # Verificar que el email no esté duplicado en la base de datos.
            existente = session.exec(
                select(Usuario).where(Usuario.email == u.email)
            ).first()
            if existente:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Ya existe un usuario registrado con el email '{u.email}'"
                )

            # Crear el objeto ORM con los datos validados.
            db_usuario = Usuario(
                id=u.id,
                nombre=u.nombre,
                apellido=u.apellido,
                email=u.email,
                telefono=u.telefono,
                activo=u.activo
            )
            session.add(db_usuario)
            session.commit()
            session.refresh(db_usuario)   # Obtiene los timestamps generados.
            creados.append(db_usuario)
            logger.info(
                f"Usuario creado: ID={db_usuario.id} {db_usuario.nombre} {db_usuario.apellido} "
                f"(email: {db_usuario.email})"
            )

        # Si se creó un solo usuario, devolver el objeto; si fueron varios, la lista.
        return creados[0] if len(creados) == 1 else creados

    except HTTPException:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Error de integridad: email duplicado"
        )
    except Exception as e:
        session.rollback()
        logger.error(f"Error creando usuario: {str(e)}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@app.get("/usuarios/", response_model=dict, tags=["Usuarios"])
def listar_usuarios(
    session: SessionDep,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    solo_activos: bool = Query(False)
):
    """
    Lista los usuarios con paginación.
    Si solo_activos=True, filtra solo los usuarios con activo=True.
    Devuelve metadatos de paginación (total, páginas, siguiente/anterior).
    """
    query = select(Usuario)
    if solo_activos:
        query = query.where(Usuario.activo == True)

    total = session.exec(
        select(func.count(Usuario.id)).where(
            Usuario.activo == True if solo_activos else True
        )
    ).one()

    usuarios = session.exec(query.offset(offset).limit(limit)).all()
    pages = (total + limit - 1) // limit if total > 0 else 1
    return {
        "usuarios": usuarios,
        "total": total,
        "offset": offset,
        "limit": limit,
        "pages": pages,
        "has_next": offset + limit < total,
        "has_prev": offset > 0
    }


@app.get("/usuarios/search/", response_model=dict, tags=["Usuarios"])
def buscar_usuarios(
    session: SessionDep,
    q: str = Query(..., min_length=1),
    offset: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=50)
):
    """
    Busca usuarios cuyo nombre, apellido o email contengan el texto 'q'.
    La búsqueda es parcial (contains) y devuelve resultados paginados.
    """
    resultados = session.exec(
        select(Usuario).where(
            Usuario.nombre.contains(q) |
            Usuario.apellido.contains(q) |
            Usuario.email.contains(q)
        ).offset(offset).limit(limit)
    ).all()
    return {
        "query": q,
        "usuarios": resultados,
        "total": len(resultados),
        "offset": offset,
        "limit": limit
    }


@app.get("/usuarios/{usuario_id}", response_model=UsuarioRead, tags=["Usuarios"])
def obtener_usuario(usuario_id: int, session: SessionDep):
    """Devuelve un usuario por su ID. Si no existe, responde con 404."""
    usuario = session.get(Usuario, usuario_id)
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontro el usuario con ID {usuario_id}"
        )
    return usuario


@app.patch("/usuarios/{usuario_id}", response_model=UsuarioRead, tags=["Usuarios"])
def editar_usuario(
    usuario_id: int,
    usuario_update: UsuarioUpdate,
    session: SessionDep
):
    """
    Actualiza parcialmente los datos de un usuario.
    Solo los campos enviados en el body se modifican.
    Si se actualiza el email, se valida formato y unicidad.
    """
    db_usuario = session.get(Usuario, usuario_id)
    if not db_usuario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontro el usuario con ID {usuario_id}"
        )

    # Obtener solo los campos que fueron enviados (excluye None y no enviados).
    update_data = usuario_update.model_dump(exclude_unset=True, exclude_none=True)

    # Validación especial para email: formato y unicidad.
    if "email" in update_data:
        email_validado = validar_email(update_data["email"])
        update_data["email"] = email_validado
        if email_validado != db_usuario.email:
            existente = session.exec(
                select(Usuario).where(Usuario.email == email_validado)
            ).first()
            if existente:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"El email '{email_validado}' ya esta registrado por otro usuario"
                )

    # Aplicar los cambios al objeto ORM.
    for field, value in update_data.items():
        setattr(db_usuario, field, value)

    # Actualizar timestamp de modificación.
    db_usuario.updated_at = datetime.utcnow()
    session.add(db_usuario)
    session.commit()
    session.refresh(db_usuario)
    logger.info(f"Usuario actualizado: ID={db_usuario.id} {db_usuario.nombre} {db_usuario.apellido}")
    return db_usuario


@app.delete("/usuarios/{usuario_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Usuarios"])
def eliminar_usuario(
    usuario_id: int,
    session: SessionDep,
    forzar: bool = Query(False)
):
    """
    Elimina un usuario de la base de datos.
    Parámetro 'forzar': si es True, se elimina sin advertencias adicionales.
    Si es False (por defecto), se registra una advertencia en el log para que el
    administrador verifique manualmente que el usuario no tenga préstamos activos
    en el sistema de libros (validación cruzada).
    """
    db_usuario = session.get(Usuario, usuario_id)
    if not db_usuario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontro el usuario con ID {usuario_id}"
        )

    if not forzar:
        logger.warning(
            f"Eliminando usuario {usuario_id}. "
            "Verificar manualmente en libros.py que no tenga prestamos activos."
        )

    nombre_completo = f"{db_usuario.nombre} {db_usuario.apellido}"
    session.delete(db_usuario)
    session.commit()
    logger.info(f"Usuario eliminado: {nombre_completo} (ID: {usuario_id})")
    return None


@app.get("/stats/", tags=["Sistema"])
def estadisticas(session: SessionDep):
    """
    Estadísticas básicas del sistema de usuarios:
    - total de usuarios
    - usuarios activos
    - usuarios inactivos
    - porcentaje de activos
    """
    total = session.exec(select(func.count(Usuario.id))).one()
    activos = session.exec(
        select(func.count(Usuario.id)).where(Usuario.activo == True)
    ).one()
    inactivos = total - activos
    return {
        "total_usuarios": total,
        "usuarios_activos": activos,
        "usuarios_inactivos": inactivos,
        "porcentaje_activos": round((activos / total * 100), 1) if total > 0 else 0
    }


@app.get("/health", tags=["Sistema"])
def health_check(session: SessionDep):
    """
    Endpoint de verificación de salud.
    Comprueba que la base de datos responda y devuelve el total de usuarios.
    Útil para monitoreo (por ejemplo, en contenedores Docker).
    """
    try:
        count = session.exec(select(func.count(Usuario.id))).one()
        return {
            "status": "healthy",
            "database": sqlite_file_name,
            "total_usuarios": count,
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