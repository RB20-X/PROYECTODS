# =============================================================================
# SISTEMA DE BIBLIOTECA  --  Seed de datos iniciales
# Archivo   : seed.py
# Ejecutar  : python seed.py
# Descripción: Puebla usuarios.db y biblioteca.db con datos coherentes y
#              realistas para que el sistema arranque ya funcional.
# =============================================================================

import sys
import logging
from datetime import datetime, timedelta
import random

# SQLModel / SQLAlchemy
from sqlmodel import Session, create_engine, select, SQLModel, Field
from sqlalchemy import Column, Integer
from typing import Optional, List

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# IMPORTAR MODELOS (reutilizamos los existentes; NO creamos otro engine global)
# -----------------------------------------------------------------------------
# Insertamos sys.path para poder importar los módulos del mismo directorio.
sys.path.insert(0, ".")

from usuarios import Usuario, engine as engine_usuarios, create_db_and_tables as init_usuarios
from libros   import Libro, Prestamo, engine as engine_libros, create_db_and_tables as init_libros


# =============================================================================
# DATOS SEED
# =============================================================================

USUARIOS_DATA = [
    {"id":  1, "nombre": "Valentina", "apellido": "Ríos Morales",     "email": "valentina.rios@gmail.com",       "telefono": "3101234567", "activo": True},
    {"id":  2, "nombre": "Sebastián", "apellido": "Castro Herrera",   "email": "sebastian.castro@outlook.com",   "telefono": "3209876543", "activo": True},
    {"id":  3, "nombre": "Daniela",   "apellido": "Vargas Ospina",    "email": "daniela.vargas@ucc.edu.co",      "telefono": "3154567890", "activo": True},
    {"id":  4, "nombre": "Andrés",    "apellido": "López Salcedo",    "email": "andres.lopez@ucatolica.edu.co",  "telefono": "3005551234", "activo": True},
    {"id":  5, "nombre": "Camila",    "apellido": "Moreno Jiménez",   "email": "camila.moreno@yahoo.com",        "telefono": "3187654321", "activo": True},
    {"id":  6, "nombre": "Mateo",     "apellido": "Gutiérrez Peña",   "email": "mateo.gutierrez@hotmail.com",    "telefono": "3112223334", "activo": True},
    {"id":  7, "nombre": "Isabela",   "apellido": "Ramírez Torres",   "email": "isabela.ramirez@gmail.com",      "telefono": "3168889990", "activo": True},
    {"id":  8, "nombre": "Felipe",    "apellido": "Sánchez Dávila",   "email": "felipe.sanchez@ucatolica.edu.co","telefono": "3201112223", "activo": True},
    {"id":  9, "nombre": "Lucía",     "apellido": "Mendoza Arango",   "email": "lucia.mendoza@gmail.com",        "telefono": "3134445556", "activo": True},
    {"id": 10, "nombre": "Santiago",  "apellido": "Herrera Cárdenas", "email": "santiago.herrera@unal.edu.co",   "telefono": "3256667778", "activo": True},
    {"id": 11, "nombre": "Natalia",   "apellido": "Pineda Ortiz",     "email": "natalia.pineda@outlook.com",     "telefono": "3178889991", "activo": True},
    {"id": 12, "nombre": "Julián",    "apellido": "Flores Duque",     "email": "julian.flores@gmail.com",        "telefono": "3102223345", "activo": True},
    {"id": 13, "nombre": "Ana María", "apellido": "Restrepo Vélez",   "email": "anamaria.restrepo@javeriana.edu.co","telefono":"3145556667","activo": True},
    {"id": 14, "nombre": "Diego",     "apellido": "Acosta Mejía",     "email": "diego.acosta@hotmail.com",       "telefono": "3219991234", "activo": False},
    {"id": 15, "nombre": "Paola",     "apellido": "Guerrero Salazar", "email": "paola.guerrero@gmail.com",       "telefono": "3166667778", "activo": True},
    {"id": 16, "nombre": "Carlos",    "apellido": "Pedraza Ruiz",     "email": "carlos.pedraza@ucc.edu.co",      "telefono": "3103334455", "activo": True},
    {"id": 17, "nombre": "Manuela",   "apellido": "Cifuentes Pardo",  "email": "manuela.cifuentes@gmail.com",    "telefono": "3148885566", "activo": True},
    {"id": 18, "nombre": "Nicolás",   "apellido": "Beltrán Quintero", "email": "nicolas.beltran@outlook.com",    "telefono": "3252225566", "activo": False},
    {"id": 19, "nombre": "Laura",     "apellido": "Suárez Montoya",   "email": "laura.suarez@ucatolica.edu.co",  "telefono": "3171118889", "activo": True},
    {"id": 20, "nombre": "Esteban",   "apellido": "Muñoz Gallego",    "email": "esteban.munoz@gmail.com",        "telefono": "3104443332", "activo": True},
]

LIBROS_DATA = [
    {"titulo": "Cien años de soledad",              "autor": "Gabriel García Márquez",  "genero": "Novela",          "isbn": "978-0-06-088328-7", "anio_publicacion": 1967, "stock_total": 5},
    {"titulo": "El amor en los tiempos del cólera", "autor": "Gabriel García Márquez",  "genero": "Novela",          "isbn": "978-0-14-028222-6", "anio_publicacion": 1985, "stock_total": 4},
    {"titulo": "1984",                              "autor": "George Orwell",            "genero": "Distopía",        "isbn": "978-0-45-228285-3", "anio_publicacion": 1949, "stock_total": 6},
    {"titulo": "Brave New World",                   "autor": "Aldous Huxley",            "genero": "Distopía",        "isbn": "978-0-06-085052-4", "anio_publicacion": 1932, "stock_total": 3},
    {"titulo": "Don Quijote de la Mancha",          "autor": "Miguel de Cervantes",      "genero": "Clásico",         "isbn": "978-84-376-0494-7", "anio_publicacion": 1605, "stock_total": 4},
    {"titulo": "El principito",                     "autor": "Antoine de Saint-Exupéry", "genero": "Fábula",          "isbn": "978-84-261-3274-3", "anio_publicacion": 1943, "stock_total": 7},
    {"titulo": "Sapiens: De animales a dioses",     "autor": "Yuval Noah Harari",        "genero": "Ensayo",          "isbn": "978-84-9942-335-0", "anio_publicacion": 2011, "stock_total": 5},
    {"titulo": "El nombre de la rosa",              "autor": "Umberto Eco",              "genero": "Misterio",        "isbn": "978-84-322-2613-3", "anio_publicacion": 1980, "stock_total": 3},
    {"titulo": "Ficciones",                         "autor": "Jorge Luis Borges",        "genero": "Cuento",          "isbn": "978-84-206-3482-7", "anio_publicacion": 1944, "stock_total": 4},
    {"titulo": "La casa de los espíritus",          "autor": "Isabel Allende",           "genero": "Realismo mágico", "isbn": "978-84-408-0623-5", "anio_publicacion": 1982, "stock_total": 3},
    {"titulo": "Rayuela",                           "autor": "Julio Cortázar",           "genero": "Novela",          "isbn": "978-84-376-0283-7", "anio_publicacion": 1963, "stock_total": 2},
    {"titulo": "Pedro Páramo",                      "autor": "Juan Rulfo",               "genero": "Novela",          "isbn": "978-84-376-0285-1", "anio_publicacion": 1955, "stock_total": 3},
    {"titulo": "La vorágine",                       "autor": "José Eustasio Rivera",     "genero": "Novela",          "isbn": "978-958-42-0165-5", "anio_publicacion": 1924, "stock_total": 2},
    {"titulo": "Matemáticas para ingenieros",       "autor": "Erwin Kreyszig",           "genero": "Académico",       "isbn": "978-0-47-116589-0", "anio_publicacion": 2011, "stock_total": 8},
    {"titulo": "Introducción a los algoritmos",     "autor": "Cormen, Leiserson et al.", "genero": "Académico",       "isbn": "978-0-26-203384-8", "anio_publicacion": 2009, "stock_total": 6},
    {"titulo": "Clean Code",                        "autor": "Robert C. Martin",         "genero": "Tecnología",      "isbn": "978-0-13-235088-4", "anio_publicacion": 2008, "stock_total": 5},
    {"titulo": "El mundo de Sofía",                 "autor": "Jostein Gaarder",          "genero": "Filosofía",       "isbn": "978-84-9793-529-3", "anio_publicacion": 1991, "stock_total": 4},
    {"titulo": "Homo Deus",                         "autor": "Yuval Noah Harari",        "genero": "Ensayo",          "isbn": "978-84-9942-576-7", "anio_publicacion": 2015, "stock_total": 4},
    {"titulo": "La sombra del viento",              "autor": "Carlos Ruiz Zafón",        "genero": "Misterio",        "isbn": "978-84-08-04995-9", "anio_publicacion": 2001, "stock_total": 5},
    {"titulo": "El alquimista",                     "autor": "Paulo Coelho",             "genero": "Novela",          "isbn": "978-84-08-05533-9", "anio_publicacion": 1988, "stock_total": 6},
    {"titulo": "Crimen y castigo",                  "autor": "Fiódor Dostoyevski",       "genero": "Clásico",         "isbn": "978-84-376-0312-4", "anio_publicacion": 1866, "stock_total": 3},
    {"titulo": "Anna Karénina",                     "autor": "Lev Tolstói",              "genero": "Clásico",         "isbn": "978-84-376-0311-7", "anio_publicacion": 1878, "stock_total": 3},
    {"titulo": "El Hobbit",                         "autor": "J.R.R. Tolkien",           "genero": "Fantasía",        "isbn": "978-84-450-7641-0", "anio_publicacion": 1937, "stock_total": 5},
    {"titulo": "Dune",                              "autor": "Frank Herbert",            "genero": "Ciencia ficción", "isbn": "978-0-44-101359-5", "anio_publicacion": 1965, "stock_total": 4},
    {"titulo": "Los miserables",                    "autor": "Victor Hugo",              "genero": "Clásico",         "isbn": "978-84-376-0310-0", "anio_publicacion": 1862, "stock_total": 3},
]

# Préstamos activos (libro_id, usuario_id) — índices 1-based en la lista de libros
PRESTAMOS_ACTIVOS = [
    (1, 2),   # Cien años de soledad → Sebastián
    (1, 7),   # Cien años de soledad → Isabela
    (3, 4),   # 1984 → Andrés
    (7, 10),  # Sapiens → Santiago
    (7, 13),  # Sapiens → Ana María
    (14, 6),  # Matemáticas para ingenieros → Mateo
    (14, 16), # Matemáticas para ingenieros → Carlos
    (15, 8),  # Introducción a los algoritmos → Felipe
    (16, 19), # Clean Code → Laura
    (20, 1),  # El alquimista → Valentina
    (23, 3),  # El Hobbit → Daniela
    (6, 5),   # El principito → Camila
]

# Historial de préstamos ya devueltos (libro_id, usuario_id, días_atrás_préstamo, días_duración)
PRESTAMOS_HISTORICOS = [
    (2, 1, 45, 12), (4, 9, 60, 8), (5, 11, 30, 15),
    (6, 12, 20, 7), (8, 15, 55, 10), (9, 17, 40, 6),
    (10, 20, 35, 9), (11, 3, 25, 11), (12, 4, 50, 14),
    (13, 7, 65, 5), (17, 2, 28, 13), (18, 8, 42, 7),
    (19, 11, 18, 10), (21, 14, 70, 8), (22, 6, 38, 12),
    (24, 9, 22, 9), (25, 13, 48, 6), (16, 20, 15, 4),
    (3, 5, 80, 16), (1, 17, 90, 11),
]


def poblar_usuarios():
    """Inserta los usuarios si la tabla está vacía."""
    init_usuarios()
    with Session(engine_usuarios) as session:
        ya_hay = session.exec(select(Usuario)).first()
        if ya_hay:
            logger.info("Tabla usuarios ya tiene datos. Omitiendo seed de usuarios.")
            return

        for datos in USUARIOS_DATA:
            usuario = Usuario(**datos)
            session.add(usuario)
        session.commit()
        logger.info(f"✔ {len(USUARIOS_DATA)} usuarios insertados correctamente.")


def poblar_libros_y_prestamos():
    """Inserta libros, préstamos activos e historial si la tabla está vacía."""
    init_libros()
    with Session(engine_libros) as session:
        ya_hay = session.exec(select(Libro)).first()
        if ya_hay:
            logger.info("Tabla libros ya tiene datos. Omitiendo seed de libros.")
            return

        # --- Insertar libros ---
        libros_db = []
        for datos in LIBROS_DATA:
            libro = Libro(
                **datos,
                stock_disponible=datos["stock_total"],   # todos disponibles al inicio
            )
            session.add(libro)
            session.flush()   # obtiene el id asignado
            libros_db.append(libro)
        session.commit()
        logger.info(f"✔ {len(LIBROS_DATA)} libros insertados correctamente.")

        # Recargar para tener los ids confirmados
        libros_db = session.exec(select(Libro)).all()
        libro_map = {i + 1: l for i, l in enumerate(sorted(libros_db, key=lambda x: x.id))}

        # --- Préstamos activos ---
        for libro_idx, usuario_id in PRESTAMOS_ACTIVOS:
            libro = libro_map.get(libro_idx)
            if not libro or libro.stock_disponible <= 0:
                logger.warning(f"Libro idx={libro_idx} sin stock disponible. Omitiendo préstamo activo.")
                continue
            prestamo = Prestamo(
                libro_id=libro.id,
                usuario_id=usuario_id,
                fecha_prestamo=datetime.utcnow() - timedelta(days=random.randint(1, 15)),
                activo=True,
            )
            libro.stock_disponible -= 1
            session.add(prestamo)
        session.commit()
        logger.info(f"✔ {len(PRESTAMOS_ACTIVOS)} préstamos activos insertados.")

        # --- Historial de devoluciones ---
        for libro_idx, usuario_id, dias_atras, duracion in PRESTAMOS_HISTORICOS:
            libro = libro_map.get(libro_idx)
            if not libro:
                continue
            fecha_prestamo = datetime.utcnow() - timedelta(days=dias_atras)
            fecha_devolucion = fecha_prestamo + timedelta(days=duracion)
            prestamo = Prestamo(
                libro_id=libro.id,
                usuario_id=usuario_id,
                fecha_prestamo=fecha_prestamo,
                fecha_devolucion=fecha_devolucion,
                activo=False,
            )
            session.add(prestamo)
        session.commit()
        logger.info(f"✔ {len(PRESTAMOS_HISTORICOS)} préstamos históricos insertados.")


if __name__ == "__main__":
    logger.info("=== Iniciando seed del Sistema Biblioteca ===")
    poblar_usuarios()
    poblar_libros_y_prestamos()
    logger.info("=== Seed completado exitosamente ===")
