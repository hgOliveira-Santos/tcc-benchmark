import sqlite3


def processar_lancamentos(caminho_db: str, lancamentos: list[dict]) -> int:
    processados = 0
    conn = sqlite3.connect(caminho_db)
    try:
        cur = conn.cursor()
        for lanc in lancamentos:
            cliente_id = lanc["cliente_id"]
            valor = lanc["valor"]

            cur.execute("SELECT nome FROM clientes WHERE id = ?", (cliente_id,))
            row = cur.fetchone()
            if row is None:
                continue
            nome = row[0]

            cur.execute(
                "UPDATE clientes SET saldo = COALESCE(saldo, 0) + ? WHERE id = ?",
                (valor, cliente_id),
            )
            cur.execute(
                "INSERT INTO extrato (cliente_id, nome_cliente, valor) VALUES (?, ?, ?)",
                (cliente_id, nome, valor),
            )
            processados += 1

        conn.commit()
        return processados
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
