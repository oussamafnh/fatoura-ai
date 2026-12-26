"""Database with SQLAlchemy 2: SQLite by default, PostgreSQL if DATABASE_URL says so.

The same Python code works for both; only the URL changes. SQLAlchemy sends the
values separately from the SQL text, so a vendor name can never be run as SQL.
"""
import os
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import (Date, DateTime, ForeignKey, Numeric, String, Text, create_engine, inspect,
                        text)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
DEFAULT_SQLITE = ROOT / "data" / "app" / "api.db"  # data/ is ignored by Git


class Base(DeclarativeBase):
    pass


class Receipt(Base):
    """One saved receipt. raw_* = what the machine read, before the user's corrections."""
    __tablename__ = "receipts"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    file_name: Mapped[str | None] = mapped_column(Text)
    file_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    image_path: Mapped[str | None] = mapped_column(Text)
    vendor: Mapped[str] = mapped_column(Text)
    receipt_date: Mapped[date] = mapped_column(Date)
    # Numeric = exact decimals (good for money); asdecimal=False gives Python floats.
    total: Mapped[float] = mapped_column(Numeric(14, 2, asdecimal=False))
    currency: Mapped[str] = mapped_column(String(3), default="MAD")
    raw_vendor: Mapped[str | None] = mapped_column(Text)
    raw_date: Mapped[str | None] = mapped_column(Text)
    raw_total: Mapped[str | None] = mapped_column(Text)
    # Extra details, all optional. Added to old databases by add_missing_columns().
    ht: Mapped[float | None] = mapped_column(Numeric(14, 2, asdecimal=False))
    tva: Mapped[float | None] = mapped_column(Numeric(14, 2, asdecimal=False))
    tva_rate: Mapped[float | None] = mapped_column(Numeric(5, 2, asdecimal=False))
    ttc: Mapped[float | None] = mapped_column(Numeric(14, 2, asdecimal=False))
    ice: Mapped[str | None] = mapped_column(String(15))
    invoice_no: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    items: Mapped[list["ReceiptItem"]] = relationship(
        back_populates="receipt", cascade="all, delete-orphan", order_by="ReceiptItem.position",
        lazy="selectin")


class ReceiptItem(Base):
    """One line of a receipt. Deleted together with its receipt."""
    __tablename__ = "receipt_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[int] = mapped_column(ForeignKey("receipts.id", ondelete="CASCADE"),
                                            index=True)
    position: Mapped[int] = mapped_column()
    description: Mapped[str | None] = mapped_column(Text)
    qty: Mapped[float | None] = mapped_column(Numeric(14, 3, asdecimal=False))
    unit_price: Mapped[float | None] = mapped_column(Numeric(14, 2, asdecimal=False))
    amount: Mapped[float | None] = mapped_column(Numeric(14, 2, asdecimal=False))
    receipt: Mapped[Receipt] = relationship(back_populates="items")


def _value_from_env_file(name):
    """Read NAME=value from the root .env file, or None."""
    if not ENV_FILE.is_file():
        return None
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == name:
            return value.strip().strip("\"'") or None
    return None


def database_url():
    """DATABASE_URL from the environment, else from .env, else a local SQLite file."""
    url = os.environ.get("DATABASE_URL") or _value_from_env_file("DATABASE_URL")
    if not url:
        return f"sqlite:///{DEFAULT_SQLITE.as_posix()}"
    scheme, separator, rest = url.partition("://")
    if separator and scheme.split("+")[0] in ("postgresql", "postgres"):
        return f"postgresql+psycopg://{rest}"  # psycopg 3 driver
    return url


def add_missing_columns(engine):
    """Upgrade an older database in place: add the columns it does not have yet.

    Safe to run at every start: it only issues ALTER TABLE ... ADD COLUMN for a
    column that is missing, and never drops, rewrites or copies any data. New
    tables (receipt_items) are made by create_all(), which skips existing ones.
    """
    existing = {column["name"] for column in inspect(engine).get_columns(Receipt.__tablename__)}
    prepare = engine.dialect.identifier_preparer
    with engine.begin() as connection:
        for column in Receipt.__table__.columns:
            if column.name not in existing:
                kind = column.type.compile(dialect=engine.dialect)
                connection.execute(text(
                    f"ALTER TABLE {prepare.quote(Receipt.__tablename__)} "
                    f"ADD COLUMN {prepare.quote(column.name)} {kind}"))


def open_database():
    """Connect, create the tables if needed. Returns (engine, session factory)."""
    url = database_url()
    try:
        options = {}
        if url.startswith("postgresql"):
            options = {"connect_args": {"connect_timeout": 10}, "pool_pre_ping": True}
        elif url.startswith("sqlite:///"):
            Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        # hide_parameters keeps receipt values out of error messages and logs.
        engine = create_engine(url, hide_parameters=True, **options)
        Base.metadata.create_all(engine)
        add_missing_columns(engine)
    except Exception as error:
        # "from None": the original message could contain parts of the URL (password).
        raise RuntimeError(
            f"Could not open the database ({type(error).__name__}). Check DATABASE_URL: "
            "is PostgreSQL running, does the database exist, are user and password right?"
        ) from None
    return engine, sessionmaker(engine, expire_on_commit=False)
