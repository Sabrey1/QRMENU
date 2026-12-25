import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()

connection_url = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "4000")),
    database=os.getenv("DB_NAME", "test"),
    query={
        "ssl_verify_cert": "true",
        "ssl_verify_identity": "true",
    },
)

engine = create_engine(connection_url, pool_pre_ping=True)

try:
    with engine.connect() as connection:
        version = connection.execute(text("SELECT VERSION()")).scalar()
        database = connection.execute(text("SELECT DATABASE()")).scalar()

        print("SUCCESS: Connected to TiDB Cloud!")
        print("Database:", database)
        print("Version:", version)

except Exception as error:
    print("CONNECTION FAILED!")
    print("Error:", error)

finally:
    engine.dispose()