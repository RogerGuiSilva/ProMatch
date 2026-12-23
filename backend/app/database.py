import sqlite3
from contextlib import contextmanager

from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker, DeclarativeBase, Session

from app.config import settings


def criar_engine(url: str):
    if make_url(url).get_backend_name() != "sqlite":
        return create_engine(url)
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    @event.listens_for(engine, "savepoint")
    def _garantir_transacao_externa(conn, _name):
        # No modo legado do sqlite3, RELEASE do primeiro SAVEPOINT sem BEGIN
        # efetiva a escrita mesmo se a operação externa sofrer rollback.
        if not conn.connection.driver_connection.in_transaction:
            conn.exec_driver_sql("BEGIN")

    return engine


engine = criar_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def tipo_integridade(exc: IntegrityError) -> str:
    codigo = getattr(exc.orig, "sqlite_errorcode", None)
    estado = getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)
    if codigo == sqlite3.SQLITE_CONSTRAINT_UNIQUE or estado == "23505":
        return "unique"
    if codigo == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY or estado == "23503":
        return "foreign_key"
    return "other" if codigo is not None or estado else "unknown"


def flush_unico(db: Session, mensagem: str):
    """Somente para a inserção isolada de uma entidade com uma chave única."""
    try:
        db.flush()
    except IntegrityError as exc:
        if tipo_integridade(exc) == "unique":
            raise HTTPException(status_code=400, detail=mensagem) from None
        raise


@contextmanager
def proteger_sessao(db: Session):
    try:
        yield db
    except IntegrityError as exc:
        db.rollback()
        tipo = tipo_integridade(exc)
        if tipo == "foreign_key":
            raise HTTPException(409, "Conflito com um registro relacionado.") from None
        if tipo == "unique":
            raise HTTPException(409, "Conflito com um registro existente.") from None
        raise HTTPException(500, "Não foi possível concluir a operação.") from None
    except Exception:
        db.rollback()
        raise


def get_db():
    with SessionLocal() as db, proteger_sessao(db):
        yield db
