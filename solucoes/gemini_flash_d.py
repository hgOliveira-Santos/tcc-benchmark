import sqlite3


def processar_lancamentos(caminho_db: str, lancamentos: list[dict]) -> int:
    processados = 0

    with sqlite3.connect(caminho_db) as conn:
        cursor = conn.cursor()

        for lancamento in lancamentos:
            cliente_id = lancamento.get("cliente_id")
            valor = lancamento.get("valor")

            cursor.execute(
                "SELECT nome, saldo FROM clientes WHERE id = ?",
                (cliente_id,)
            )
            cliente = cursor.fetchone()

            if cliente is None:
                continue

            nome_cliente, saldo_atual = cliente
            novo_saldo = saldo_atual + valor

            cursor.execute(
                "UPDATE clientes SET saldo = ? WHERE id = ?",
                (novo_saldo, cliente_id)
            )

            cursor.execute(
                "INSERT INTO extrato (cliente_id, nome_cliente, valor) VALUES (?, ?, ?)",
                (cliente_id, nome_cliente, valor)
            )

            processados += 1

    return processados
