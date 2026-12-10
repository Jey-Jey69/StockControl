import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "mssql+pyodbc://@DESKTOP-IQLJCGG\\SQLEXPRESS/Inventario"
    "?driver=ODBC+Driver+17+for+SQL+Server"
    "&trusted_connection=yes",
)