import os
from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row

load_dotenv()

DB_HOST=os.getenv("DB_HOST","localhost")
DB_PORT=int(os.getenv("DB_PORT","5432"))
DB_USER=os.getenv("DB_USER","postgres")
DB_PASSWORD=os.getenv("DB_PASSWORD","postgres")
DB_NAME=os.getenv("DB_NAME","datasets")

def get_conn():
    return psycopg.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASSWORD, dbname=DB_NAME,
        row_factory=dict_row,
        autocommit=True
    )