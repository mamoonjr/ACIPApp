"""SQL Server Unicode column types (NVARCHAR)."""

from sqlalchemy.dialects.mssql import NVARCHAR

# VARCHAR bindings corrupt Arabic text via pyodbc; use NVARCHAR for all user text.
Nvarchar = NVARCHAR
