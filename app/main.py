import os

from fastapi import FastAPI
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://collections:collections@localhost:5432/collections",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

app = FastAPI(title="ERPNext Collections Agent")


@app.get("/")
def root():
    return {"message": "Hello from the collections agent"}


@app.get("/health/db")
def health_db():
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar()
    return {"database": "ok", "select_1": result}