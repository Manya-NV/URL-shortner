
from sqlalchemy import inspect, text
from database import engine, Base
from models import User, URL

# Create new tables, including users
Base.metadata.create_all(bind=engine)

# Inspect existing URL table
inspector = inspect(engine)

columns = {
    column["name"]
    for column in inspector.get_columns("urls")
}

# Add user_id without deleting existing records
if "user_id" not in columns:

    with engine.begin() as connection:

        connection.execute(
            text("""
                ALTER TABLE urls
                ADD COLUMN user_id INTEGER
                REFERENCES users(id)
            """)
        )

    print("user_id column added successfully.")

else:

    print("user_id column already exists.")

# Create index
with engine.begin() as connection:

    connection.execute(
        text("""
            CREATE INDEX IF NOT EXISTS ix_urls_user_id
            ON urls(user_id)
        """)
    )

print("Database migration completed.")
