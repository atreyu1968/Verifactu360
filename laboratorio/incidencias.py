"""Control de incidencias exclusivamente local. No modifica registros de facturación."""
import sqlite3
from contextlib import closing
from datetime import datetime,timezone
CASES={
    "indisponible":"Servicio temporalmente no disponible (HTTP 503)",
    "respuesta_perdida":"Recepción correcta, pero pérdida de respuesta",
    "advertencia":"Aceptación con advertencia educativa",
    "rechazo":"Rechazo educativo controlado antes de almacenar",
    "representacion":"Autorización insuficiente simulada"
}
def stamp():return datetime.now(timezone.utc).isoformat()
def connect(data):
    c=sqlite3.connect(data/"incidencias.sqlite",timeout=10)
    c.row_factory=sqlite3.Row
    return c
def init(data):
    with closing(connect(data)) as c,c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS control(empresa TEXT,sistema TEXT,caso TEXT NOT NULL,PRIMARY KEY(empresa,sistema));
        CREATE TABLE IF NOT EXISTS historial(id INTEGER PRIMARY KEY,empresa TEXT NOT NULL,sistema TEXT NOT NULL,fecha TEXT NOT NULL,accion TEXT NOT NULL,caso TEXT NOT NULL,registro TEXT NOT NULL DEFAULT '');
        """)
def log(c,e,s,action,case,record=""):
    c.execute("INSERT INTO historial(empresa,sistema,fecha,accion,caso,registro) VALUES (?,?,?,?,?,?)",(e,s,stamp(),action,case,record))
def arm(data,e,s,case):
    if case not in CASES:raise ValueError("Incidencia desconocida")
    with closing(connect(data)) as c,c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT INTO control VALUES (?,?,?) ON CONFLICT(empresa,sistema) DO UPDATE SET caso=excluded.caso",(e,s,case))
        log(c,e,s,"ARMADA",case)
def clear(data,e,s):
    with closing(connect(data)) as c,c:
        c.execute("BEGIN IMMEDIATE")
        r=c.execute("SELECT caso FROM control WHERE empresa=? AND sistema=?",(e,s)).fetchone()
        c.execute("DELETE FROM control WHERE empresa=? AND sistema=?",(e,s))
        if r:log(c,e,s,"CANCELADA",r[0])
def consume(data,e,s,record):
    with closing(connect(data)) as c,c:
        c.execute("BEGIN IMMEDIATE")
        r=c.execute("SELECT caso FROM control WHERE empresa=? AND sistema=?",(e,s)).fetchone()
        if not r:return None
        c.execute("DELETE FROM control WHERE empresa=? AND sistema=?",(e,s))
        log(c,e,s,"APLICADA",r[0],record)
        return r[0]
def status(data,e,s):
    with closing(connect(data)) as c:
        r=c.execute("SELECT caso FROM control WHERE empresa=? AND sistema=?",(e,s)).fetchone()
        hist=c.execute("SELECT * FROM historial WHERE empresa=? AND sistema=? ORDER BY id DESC LIMIT 50",(e,s)).fetchall()
        return (r[0] if r else None),hist
