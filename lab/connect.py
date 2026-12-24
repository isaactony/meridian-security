"""Opens SQL connections to the project's items with the identity that runs the notebook."""
import re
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
        return "REFUSED " + str(e.args[-1])


def reason(answer):
    """The server's own sentence, without the driver's prefix and codes."""
    text = re.sub(r"\[[^\]]*\]", "", str(answer).replace("REFUSED", "", 1)).strip()
    return "refused: " + re.sub(r"\s*\(\d+\).*$", "", text, flags=re.S)


def batches(script):
    """Splits a script on its GO lines and leaves out the comments."""
    script = re.sub(r"^\s*--.*$", "", script, flags=re.M)
    return [b.strip() for b in re.split(r"^\s*GO\s*$", script, flags=re.M) if b.strip()]


def run_script(connection, script):
    for b in batches(script):
        answer = attempt(connection, b)
        if isinstance(answer, str) and answer != "done":
            raise RuntimeError(f"{b[:120]}\n{reason(answer)}")
