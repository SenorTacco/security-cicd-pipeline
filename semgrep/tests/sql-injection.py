# Semgrep kural testi: semgrep --test --config semgrep/custom/ semgrep/tests/
# "ruleid" satiri YAKALANMALI, "ok" satiri YAKALANMAMALI.
import sqlite3

from flask import request


def concat_with_tail(cursor, username):
    query = "SELECT * FROM users WHERE username = '" + username + "'"
    # ruleid: custom-sql-injection
    cursor.execute(query)


def concat_without_tail(cursor, user_id):
    query = "SELECT * FROM users WHERE id = " + user_id
    # ruleid: custom-sql-injection
    cursor.execute(query)


def inline_concat(cursor, user_id):
    # ruleid: custom-sql-injection
    cursor.execute("SELECT * FROM users WHERE id = " + user_id)


def percent_format(cursor, name):
    # ruleid: custom-sql-injection
    cursor.execute("SELECT * FROM users WHERE name = '%s'" % name)


def str_format(cursor, name):
    # ruleid: custom-sql-injection
    cursor.execute("SELECT * FROM users WHERE name = '{}'".format(name))


def fstring_variable(cursor, name):
    query = f"SELECT * FROM users WHERE name = '{name}'"
    # ruleid: custom-sql-injection
    cursor.execute(query)


def executescript_concat(conn, table):
    # ruleid: custom-sql-injection
    conn.executescript("DROP TABLE " + table)


def flask_source_without_function_param():
    conn = sqlite3.connect("app.db")
    user_id = request.args.get("id")
    # ruleid: custom-sql-injection
    conn.execute("SELECT * FROM users WHERE id = " + user_id)


def parameterized(cursor, username):
    # ok: custom-sql-injection
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))


def parameterized_executemany(conn, rows):
    # ok: custom-sql-injection
    conn.executemany("INSERT INTO users (id, name) VALUES (?, ?)", rows)


def constant_query(cursor):
    # ok: custom-sql-injection
    cursor.execute("SELECT COUNT(*) FROM users")


def integer_sanitized(cursor, user_id):
    # ok: custom-sql-injection
    cursor.execute("SELECT * FROM users WHERE id = %d" % int(user_id))
