
import requests

import json
from openai import OpenAI
import math


LAMBDA_FUNCTION = True


from dateutil.relativedelta import relativedelta

import mysql.connector
from mysql.connector import Error
from decimal import Decimal
from datetime import date, datetime, timedelta

from config import (DB_CONFIG, CLIENT_ID, CLIENT_SECRET, SCOPE, TENANT_ID,BC_COMPANY_NAME,ENVIRONMENT,BC_GL_API_URL,OPENAI_API_KEY)


if __name__ == "__main__":
    from flask import Flask, request, jsonify
    import requests
    #from fastapi import FastAPI, Request
    import numpy as np
    app = Flask(__name__)

    @app.route("/tink/pending-transactions", methods=["GET"])
   

    def get_pending_transactions():
        """
        Ejemplo de llamada:
        GET http://localhost:5000/tink/pending-transactions?iban=ES2321005874356587452473
        """
        iban = request.args.get("iban")

        print ("Solicitud de transacciones pendientes para IBAN:", iban)
        if not iban:
            return jsonify({
                "error": "Parámetro 'iban' obligatorio. Ej: /tink/pending-transactions?iban=ES23..."
            }), 400

        try:
            conn = get_connection()
            cur = conn.cursor(dictionary=True)

            # 🔎 Traemos las transacciones no importadas de ese IBAN
            query = """
                SELECT
                    a.iban,
                    t.tink_transaction_id,
                    t.booked_date,
                    t.amount,
                    t.currency_code,
                    t.description
                FROM bank_transaction t
                JOIN bank_account a ON t.bank_account_id = a.id
                WHERE a.iban = %s
                AND t.imported_to_bc = 0
                ORDER BY t.booked_date DESC, t.id DESC;
            """

            cur.execute(query, (iban,))
            rows = cur.fetchall()

            transactions = []
            for row in rows:
                transactions.append({
                    "externalId": row["tink_transaction_id"],
                    "bookingDate": date_to_iso(row["booked_date"]),
                    "amount": decimal_to_float(row["amount"]),
                    "currency": row["currency_code"],
                    "description": row["description"] or ""
                })

            print("Transacciones pendientes encontradas:", len(transactions))
            print("Transacciones:", transactions)
            result = {
                "bankAccountIban": iban,
                "transactions": transactions
            }

            return jsonify(result), 200

        except Error as e:
            print("Error al conectar o consultar la base de datos:", e)
            return jsonify({"error": str(e)}), 500

        finally:
            try:
                if cur:
                    cur.close()
                if conn and conn.is_connected():
                    conn.close()
            except:
                pass

    @app.post("/build_embeddings")
    def api_build_embeddings():
        build_embeddings_for_all()
        return {"status": "ok", "message": "Embeddings generados"}


    @app.post("/import/monthly")
    def api_import_monthly():
        data = request.get_json()
        year = int(data["year"])
        month = int(data["month"])


        import_month_range(year, month)

        return {"status": "ok", "year": year, "month": month}


    @app.post("/import/historical")
    def api_import_historical():
        data = request.get_json()  # por si luego quieres usar mode, etc.
        print("Importación histórica (últimos 18 meses) solicitada desde BC")
        import_18_months()
        return jsonify({"status": "ok", "mode": "last18months"})

    @app.post("/suggest")
    def suggest():
        data = request.get_json() or {}
        try:
            desc = data["description"]
            amount = float(data["amount"])
        except KeyError:
            return jsonify({"error": "Faltan 'description' o 'amount'"}), 400

        try:
            result = suggest_ia(desc, amount)
            return jsonify(result), 200
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        except Exception as e:
            print("ERROR en suggest_ia:", repr(e))
            return jsonify({"error": "Error interno en IA", "detail": str(e)}), 500







def get_access_token() -> str:
    token_url = f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token"

    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope": SCOPE,
        "grant_type": "client_credentials",
    }

    resp = requests.post(token_url, data=data)
    resp.raise_for_status()
    token = resp.json()["access_token"]

    print("Access token obtenido:", token)
    return token








def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def decimal_to_float(value):
    if isinstance(value, Decimal):
        return float(value)
    return value


def date_to_iso(value):
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return value






def fetch_gl_entries(from_date: date, to_date: date, access_token: str):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }

    filter_str = f"PostingDate ge {from_date.isoformat()} and PostingDate le {to_date.isoformat()}"
    # Puedes dejar $top=1000, pero ahora sí seguimos nextLink
    url = f"{BC_GL_API_URL}?$filter={filter_str}&$top=1000"

    all_entries = []
    page = 1

    while url:

        print(f"[BC] Página {page} - URL: {url}")
        resp = requests.get(url, headers=headers)
        resp.raise_for_status()
        data = resp.json()

        page_entries = data.get("value", [])
        print(f"[BC] Página {page} devuelve {len(page_entries)} asientos.")
        all_entries.extend(page_entries)

        # Si hay más páginas, vendrá en @odata.nextLink
        url = data.get("@odata.nextLink")
        page += 1

    print(f"[BC] Total asientos recuperados de BC en el rango: {len(all_entries)}")

    # Opcional: ver rango real de fechas que devuelve BC
    posting_dates = [
        e.get("PostingDate") for e in all_entries if e.get("PostingDate")
    ]
    if posting_dates:
        print(f"[BC] Rango real de fechas devueltas: {min(posting_dates)} .. {max(posting_dates)}")

    return all_entries



def save_entries_to_mysql(entries, company: str):
    if not entries:
        print("No hay entradas para guardar.")
        return

    # Cuentas que NO queremos guardar
    excluded_accounts = {"6100001", "30000003", "30000001", "30000100", "61100001"}

    conn = get_db_connection()
    cursor = conn.cursor()

   

    sql = """
        INSERT INTO ai_gl_entries
        (company,
         bc_entry_no,
         posting_date,
         document_no,
         description,
         gl_account_no,
         bal_account_type,
         bal_account_no,
         amount,
         global_dim1,
         global_dim2)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE
            posting_date     = VALUES(posting_date),
            document_no      = VALUES(document_no),
            description      = VALUES(description),
            gl_account_no    = VALUES(gl_account_no),
            bal_account_type = VALUES(bal_account_type),
            bal_account_no   = VALUES(bal_account_no),
            amount           = VALUES(amount),
            global_dim1      = VALUES(global_dim1),
            global_dim2      = VALUES(global_dim2)
    """

    rows = []
    for e in entries:
        entry_no         = e.get("EntryNo")
        posting_date_str = e.get("PostingDate")
        document_no      = e.get("DocumentNo")
        description      = e.get("Description")
        gl_account_no    = e.get("GLAccountNo")
        amount           = e.get("Amount")
        global_dim1      = e.get("GlobalDim1")
        global_dim2      = e.get("GlobalDim2")

        # 👇 NUEVO: tipo y nº contrapartida tal como vienen del OData
        bal_account_type = e.get("BalAccountType")
        bal_account_no   = e.get("BalAccountNo")

        if gl_account_no in excluded_accounts:
       
            continue

        print("entry:",entry_no," gl_account_no:",gl_account_no, " bal_account_type:", bal_account_type, " bal_account_no:", bal_account_no)





        # Normalizar fecha
        if posting_date_str:
            posting_date = posting_date_str.split("T")[0]
        else:
            posting_date = None

        rows.append((
            company,
            entry_no,
            posting_date,
            document_no,
            description,
            gl_account_no,
            bal_account_type,
            bal_account_no,
            amount,
            global_dim1,
            global_dim2,
        ))

    print("Ejemplo de fila que se insertará en MySQL:")
    print(rows[0])

    cursor.executemany(sql, rows)
    conn.commit()
    cursor.close()
    conn.close()

    print(f"Guardadas {len(rows)} entradas en Aurora (después de filtrar excluidas).")




def import_18_months():
    today = date.today()
    from_date = today - relativedelta(months=18)
    to_date = today

    print(f"Importando 18 meses desde {from_date} hasta {to_date}...")

    token = get_access_token()
    entries = fetch_gl_entries(from_date, to_date, token)
    print(f"Recuperados {len(entries)} asientos de BC.")

    save_entries_to_mysql(entries, BC_COMPANY_NAME)


# ==========================
# IMPORTACIÓN MENSUAL
# ==========================

def import_month_range(year: int, month: int):
    """
    Importa los movimientos de un mes concreto (year-month),
    por ejemplo: import_month_range(2025, 1) -> enero 2025.
    """
    from_date = date(year, month, 1)
    # Primer día del mes siguiente - 1 día
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    to_date = next_month - timedelta(days=1)

    print(f"Importando mes {year}-{month:02d} (del {from_date} al {to_date})...")

    token = get_access_token()
    entries = fetch_gl_entries(from_date, to_date, token)
    print(f"Recuperados {len(entries)} asientos de BC para el mes {month}/{year}.")

    save_entries_to_mysql(entries, BC_COMPANY_NAME)







client = OpenAI(api_key=OPENAI_API_KEY)

def build_embeddings_for_all():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    print("[EMB] Construyendo embeddings para entradas sin embedding...")

    # 1. Buscar solo entradas sin embedding y con descripción no vacía
    cursor.execute("""
        SELECT bc_entry_no,
               posting_date,
               document_no,
               description,
               gl_account_no,
               bal_account_type,
               bal_account_no,
               amount,
               global_dim1,
               global_dim2
        FROM ai_gl_entries
        WHERE embedding IS NULL
          AND description IS NOT NULL
          AND description <> ''
    """)
    rows = cursor.fetchall()
    print(f"[EMB] Entradas sin embedding (con descripción): {len(rows)}")

    if not rows:
        cursor.close()
        conn.close()
        print("[EMB] No hay nada que embedir.")
        return 0

    batch_size = 100
    total = len(rows)
    processed = 0

    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch = rows[start:end]
        print(f"[EMB] Procesando filas {start+1}..{end} de {total}")

        # 🔹 TEXTO ENRIQUECIDO PARA EL EMBEDDING
        # Incluir descripción + cuenta + tipo y cuenta contrapartida + dimensiones.
        texts = []
        for r in batch:
            desc        = r.get("description") or ""
            gl_acc      = r.get("gl_account_no") or ""
            bal_type    = r.get("bal_account_type") or ""
            bal_no      = r.get("bal_account_no") or ""
            dim1        = r.get("global_dim1") or ""
            dim2        = r.get("global_dim2") or ""
            amount      = r.get("amount") or 0

            texto = (
                f"Desc: {desc}. "
                f"Cuenta principal: {gl_acc}. "
                f"Tipo contrapartida: {bal_type}. "
                f"Cuenta contrapartida: {bal_no}. "
                f"Importe: {amount}. "
                f"Dim1: {dim1}. Dim2: {dim2}."
            )

            texts.append(texto)

        try:
            resp = client.embeddings.create(
                model="text-embedding-3-large",   # mismo modelo de antes
                input=texts
            )
        except openai.OpenAIError as e:
            print("[EMB] Error al llamar a OpenAI embeddings:", e)
            raise

        # 3. Guardar en la tabla
        for r, emb_item in zip(batch, resp.data):
            emb_vec = emb_item.embedding
            emb_json = json.dumps(emb_vec)
            cursor.execute(
                """
                UPDATE ai_gl_entries
                SET embedding = %s
                WHERE bc_entry_no = %s
                """,
                (emb_json, r["bc_entry_no"])
            )

        conn.commit()
        processed += len(batch)

    cursor.close()
    conn.close()

    print(f"[EMB] Guardados embeddings para {processed} filas.")
    return processed

    

def build_embeddings_for_all_movements():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # 1. Buscar solo entradas sin embedding y con descripción no vacía
    cursor.execute("""
        SELECT bc_entry_no, description
        FROM ai_gl_entries
        WHERE embedding IS NULL
          AND description IS NOT NULL
          AND description <> ''
    """)
    rows = cursor.fetchall()
    print(f"[EMB] Entradas sin embedding (con descripción): {len(rows)}")

    if not rows:
        cursor.close()
        conn.close()
        print("[EMB] No hay nada que embedir.")
        return

    # 2. Procesar en batches para no mandar todo de golpe
    batch_size = 100  # puedes subir a 500 si quieres
    total = len(rows)
    processed = 0

    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch = rows[start:end]
        print(f"[EMB] Procesando filas {start+1}..{end} de {total}")

        # Garantizar que todos los textos son strings válidos
        texts = [str(r["description"]) for r in batch]

        try:
            resp = client.embeddings.create(
                model="text-embedding-3-large",
                input=texts
            )
        except openai.OpenAIError as e:
            print("[EMB] Error al llamar a OpenAI embeddings:", e)
            # Opcional: podrías hacer continue para saltar el batch
            raise

        # 3. Guardar en la tabla
        for r, emb_item in zip(batch, resp.data):
            emb_vec = emb_item.embedding
            emb_json = json.dumps(emb_vec)
            cursor.execute(
                """
                UPDATE ai_gl_entries
                SET embedding = %s
                WHERE bc_entry_no = %s
                """,
                (emb_json, r["bc_entry_no"])
            )

        conn.commit()
        processed += len(batch)

    cursor.close()
    conn.close()

    print(f"[EMB] Guardados embeddings para {processed} filas.")

def build_embeddings_for_all_movs():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    print("[EMB] Construyendo embeddings para entradas sin embedding...")

    # 1. Buscar solo entradas sin embedding y con descripción no vacía
    cursor.execute("""
        SELECT bc_entry_no, description
        FROM ai_gl_entries
        WHERE embedding IS NULL
          AND description IS NOT NULL
          AND description <> ''
    """)
    rows = cursor.fetchall()
    print(f"[EMB] Entradas sin embedding (con descripción): {len(rows)}")

    if not rows:
        cursor.close()
        conn.close()
        print("[EMB] No hay nada que embedir.")
        return

    # 2. Procesar en batches para no mandar todo de golpe
    batch_size = 100  # puedes subir a 500 si quieres
    total = len(rows)
    processed = 0

    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch = rows[start:end]
        print(f"[EMB] Procesando filas {start+1}..{end} de {total}")

        # Garantizar que todos los textos son strings válidos
        texts = [str(r["description"]) for r in batch]

        try:
            resp = client.embeddings.create(
                model="text-embedding-3-large",
                input=texts
            )
        except openai.OpenAIError as e:
            print("[EMB] Error al llamar a OpenAI embeddings:", e)
            # Opcional: podrías hacer continue para saltar el batch
            raise

        # 3. Guardar en la tabla
        for r, emb_item in zip(batch, resp.data):
            emb_vec = emb_item.embedding
            emb_json = json.dumps(emb_vec)
            cursor.execute(
                """
                UPDATE ai_gl_entries
                SET embedding = %s
                WHERE bc_entry_no = %s
                """,
                (emb_json, r["bc_entry_no"])
            )

        conn.commit()
        processed += len(batch)

    cursor.close()
    conn.close()

    print(f"[EMB] Guardados embeddings para {processed} filas.")




client = OpenAI(api_key=OPENAI_API_KEY)



def suggest_ia(desc, amount):
    # 1. Embedding del movimiento actual
    emb_resp = client.embeddings.create(
        model="text-embedding-3-large",
        input=desc
    )
    emb = emb_resp.data[0].embedding  # ya es una lista de floats

    # 2. Recuperar embeddings desde MySQL
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT bc_entry_no,
               posting_date,
               description,
               gl_account_no,
               bal_account_no,
               bal_account_type,
               embedding
        FROM ai_gl_entries
        WHERE embedding IS NOT NULL
        AND posting_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
    """)
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        # ❌ antes: return jsonify(...), 400
        # ✅ ahora: lanzamos un error lógico
        raise ValueError("No hay embeddings precalculados en ai_gl_entries")

    similarities = []
    for r in rows:
        vec = json.loads(r["embedding"])  # lista de floats guardada en la BD
        sim = float(cosine_similarity(emb, vec))

        similarities.append((sim, r))

        similarities.sort(key=lambda x: x[0], reverse=True)
        #top = similarities[:10]
        top = similarities[:5]

    context = [
        {
            "similarity": sim,
            "postingDate": str(r.get("posting_date") or ""),
            "desc": r.get("description", ""),
            "accountNo": r.get("gl_account_no", ""),
            "balAccountNo": r.get("bal_account_no"),
            "balAccountType": r.get("bal_account_type"),
        }
        for (sim, r) in top
    ]

    # 3. Preguntamos a GPT con el contexto
   
    prompt = f"""
Eres un contable profesional español experto en Business Central.

Te doy un movimiento nuevo y un histórico de movimientos similares (con su cuenta contable y contrapartida).

Devuélveme UNA propuesta contable  de todo el asiento completo con todos los apuntes en formato JSON con estas claves:
- accountNo: cuenta contable principal (texto)
- balAccountNo: cuenta de  (texto, puede ser null si no aplica)
- description: descripción sugerida del asiento (texto en español)
Reglas importantes:

- La cuenta 572xxxxx  o la 520xxxxx se debe usar como cuenta contable (G/L) en la otra línea del asiento.
- Para clientes, usa el Nº de cliente (ej. '430234').
- Para proveedores, usa el Nº de proveedor.
Si el movimiento bancario parece un PAGO de una factura ya contabilizada
  (palabras como 'pago', 'recibo', 'confirming', 'domiciliación'),
  NO vuelvas a proponer la cuenta de gasto (6xx).
  - En esos casos, propone SOLO una línea de diario con:
Si es un pago (la cantidad es negativa) de un cliente en accountNo tiene que ir la cuenta 572xxx y no la Bxxx y en balAccountNo el nº de cliente (430xxx) si lo conocemos y si no la cuenta 43000001
Un pago a un proveedor no es lo mismo que un pagoa a un banco
Si es un pago a un proveedor( la cantidad es positiva) en accountNo tiene que ir la cuenta 572xxx y no la Bxxx y en balAccountNo el nº de proveedor (430xxx) si lo conocemos y si no la cuenta 40000001
Si es una liquidación de un producto bancarrio es contra una cuenta de gasto (6691XXX) y en balAccountNo la cuenta 572xxx o 520xxx, 
Si es un recibo, que no es de telefonos,  hay que buscar el proveedor (400xxx) en balAccountNo y en accountNo la cuenta 572xxx o 520xxx, 

Si es un recibo de un gasto recurrente (luz, agua, gas, telefono, internet, alquiler, transporte, seguros, nominas), en accountNo y en accountNo la cuenta 572xxx o 520xxxy en  BalAccountNo  la cuenta de gasto (6xxxx) , 
via T es transporte y no es via TPV
La primera cuenta de un grupo siempre termina en 1 , no en 0 (ejemplo: 60000001, no 60000000)
Si es un pago a un Banco (Prestamo, confirming, etc), en accountNo va la cuenta principal 572xxx o 520xxx y en balAccountNo el Nº de cuenta del prestamo 520xxxx



Movimiento nuevo:
- Descripción: "{desc}"
- Importe: {amount} €

Histórico (ejemplos similares):

{json.dumps(context, ensure_ascii=False)}
"""
    ###{json.dumps(context, ensure_ascii=False, indent=2)}
    chat_resp = client.chat.completions.create(
        model="gpt-5.1",
        #model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": "Responde siempre SOLO con un JSON válido."},
            {"role": "user", "content": prompt}
        ],
        temperature=0
    )

    content = chat_resp.choices[0].message.content

   

    try:
        raw = json.loads(content)
    except Exception:
        # ❌ antes: return jsonify(...), 500
        raise ValueError(f"La IA no devolvió JSON válido: {content}")

    print("Respuesta RAW de la IA:", raw)

    base_amount = abs(amount)

    # 1) Si ya viene con "lines", lo dejamos tal cual
    if isinstance(raw, dict) and "lines" in raw:
        return raw

    # 2) Formato simple: una línea con accountNo/balAccountNo en la raíz
    if isinstance(raw, dict) and "accountNo" in raw:
        line = {
            "accountNo": raw.get("accountNo"),
            "balAccountNo": raw.get("balAccountNo"),
            "amount": base_amount,
            "dc": "D" if amount > 0 else "H",
            "description": raw.get("description", desc),
        }
        normalized = {
            "description": raw.get("description", desc),
            "lines": [line],
        }
        print("Normalized 0 from 'propuesta simple':", normalized)
        return normalized

    # 3) Si viene con "propuesta": [ { ... }, { ... } ]
    if isinstance(raw, dict) and isinstance(raw.get("propuesta"), list):
        prop = raw["propuesta"]
        if len(prop) == 0:
            raise ValueError(f"La IA devolvió 'propuesta' vacía: {raw}")

        lines = []

        if len(prop) == 2:
            dc1 = "D" if amount > 0 else "H"
            dc2 = "H" if dc1 == "D" else "D"

            line1 = {
                "accountNo": prop[0].get("accountNo"),
                "balAccountNo": prop[0].get("balAccountNo"),
                "amount": base_amount,
                "dc": dc1,
                "description": prop[0].get("description", raw.get("description", desc)),
            }
            line2 = {
                "accountNo": prop[1].get("accountNo"),
                "balAccountNo": prop[1].get("balAccountNo"),
                "amount": base_amount,
                "dc": dc2,
                "description": prop[1].get("description", raw.get("description", desc)),
            }
            lines = [line1, line2]
        else:
            per_line = base_amount / len(prop)
            dc_default = "D" if amount > 0 else "H"
            for item in prop:
                lines.append({
                    "accountNo": item.get("accountNo"),
                    "balAccountNo": item.get("balAccountNo"),
                    "amount": per_line,
                    "dc": dc_default,
                    "description": item.get("description", raw.get("description", desc)),
                })

        normalized = {
            "description": raw.get("description", desc),
            "lines": lines,
        }
        print("Normalized 1 from 'propuesta':", normalized)
        return normalized

    # 4) La IA devuelve directamente una LISTA de líneas
    if isinstance(raw, list):
        if len(raw) == 0:
            raise ValueError(f"La IA devolvió lista vacía: {raw}")

        lines_src = raw
        lines = []

        if len(lines_src) == 2:
            dc1 = "D" if amount > 0 else "H"
            dc2 = "H" if dc1 == "D" else "D"

            line1_src = lines_src[0]
            line2_src = lines_src[1]

            line1 = {
                "accountNo": line1_src.get("accountNo"),
                "balAccountNo": line1_src.get("balAccountNo"),
                "amount": base_amount,
                "dc": dc1,
                "description": line1_src.get("description", desc),
            }
            line2 = {
                "accountNo": line2_src.get("accountNo"),
                "balAccountNo": line2_src.get("balAccountNo"),
                "amount": base_amount,
                "dc": dc2,
                "description": line2_src.get("description", desc),
            }
            lines = [line1, line2]
        else:
            per_line = base_amount / len(lines_src)
            dc_default = "D" if amount > 0 else "H"
            for item in lines_src:
                lines.append({
                    "accountNo": item.get("accountNo"),
                    "balAccountNo": item.get("balAccountNo"),
                    "amount": per_line,
                    "dc": dc_default,
                    "description": item.get("description", desc),
                })

        normalized = {
            "description": lines_src[0].get("description", desc),
            "lines": lines,
        }
        print("Normalized 2 from list:", normalized)
        return normalized

    # 5) Cualquier otro formato raro
    raise ValueError(f"Formato de respuesta inesperado: {raw}")

def cosine_similarity(a, b):
    # a y b son listas de floats
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)



def lambda_handler(event, context):
    # Útil para debug: ver la estructura que llega
    print("EVENT:", json.dumps(event))

    # 1) Ruta llamada (HTTP API → rawPath)
    path = event.get("rawPath") or event.get("requestContext", {}).get("http", {}).get("path", "")

    # 2) Método HTTP (por si quieres discriminar también GET/POST)
    method = event.get("requestContext", {}).get("http", {}).get("method", "")

    # 3) Cuerpo (body) que te envía Business Central
    body_raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body_raw = base64.b64decode(body_raw).decode("utf-8")

    try:
        data = json.loads(body_raw) if body_raw else {}
    except Exception:
        data = {}

    # 4) Router según la ruta llamada -----------------------
    if path == "/import/historical":
        result =  import_18_months()

    elif path == "/import/monthly":

        year = int(data["year"])
        month = int(data["month"])
        import_month_range(year, month)

   
    elif path == "/build_embeddings" :
        print("[EMB] Construyendo embeddings para entradas sin embedding...")

        try:
            updated = build_embeddings_for_all()
            # Siempre definimos result
            result = {
                "status": "ok",
                "updated": updated
            }
            if updated == 0:
                print("[EMB] No hay nada que embedir.")
        except Exception as e:
            print("[EMB] ERROR en build_embeddings:", e)
            result = {
                "status": "error",
                "detail": str(e),
            }
            return {
                "statusCode": 500,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps(result),
            }

        # Si todo fue bien (aunque updated sea 0):
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(result),
        }


    elif path == "/suggest":
        try:
            desc = data["description"]
            amount = float(data["amount"])
        except KeyError:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": "Faltan 'description' o 'amount' en el JSON"}),
            }

        try:
            result = suggest_ia(desc, amount)
            status_code = 200
        except ValueError as e:
            result = {"error": str(e)}
            status_code = 400
        except Exception as e:
            # Error no controlado
            print("ERROR en suggest_ia:", repr(e))
            result = {"error": "Error interno en IA", "detail": str(e)}
            status_code = 500

        return {
            "statusCode": status_code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(result, ensure_ascii=False),
        }

    else:
        # Ruta desconocida
        return {
            "statusCode": 404,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": f"Ruta no encontrada: {path}"}),
        }

    # 5) Respuesta estándar para API Gateway HTTP ----------
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(result),
    }

if __name__ == "__main__":
    # 🔥 Arrancar en localhost:5000 para pruebas
    app.run(host="0.0.0.0", port=5000, debug=True)
