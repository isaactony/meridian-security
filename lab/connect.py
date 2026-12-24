"""Opens SQL connections to the project's items with the identity that runs the notebook."""
import struct


def connect(server, database):
    import notebookutils
    import pyodbc
    token = notebookutils.credentials.getToken("https://database.windows.net/").encode("utf-16-le")
    return pyodbc.connect(
        f"Driver={{ODBC Driver 18 for SQL Server}};Server={server};Database={database};Encrypt=yes;",
        attrs_before={1256: struct.pack(f"<I{len(token)}s", len(token), token)}, autocommit=True, timeout=60)


def attempt(connection, statement):
    """Runs one statement and returns its rows, or the reason it was refused."""
    cursor = connection.cursor()
    try:
        cursor.execute(statement)
        return cursor.fetchall() if cursor.description else "done"
    except Exception as e:
        return "REFUSED " + str(e.args[-1])[:300]
