# SPDX-License-Identifier: Apache-2.0

"""Simulated clock stored in the database (decision D11)."""
from .util import add_minutes


def now(conn) -> str:
    return conn.execute("SELECT now FROM clock WHERE id = 1").fetchone()["now"]


def set_now(conn, value: str) -> None:
    conn.execute("UPDATE clock SET now = ? WHERE id = 1", (value,))


def advance(conn, minutes: float) -> str:
    v = add_minutes(now(conn), minutes)
    set_now(conn, v)
    return v
