"""
Módulo: solucoes/especialista.py
Descrição: Implementações canônicas otimizadas em Python puro (biblioteca padrão)
           servindo como linha de base (Especialista) para os cenários A, B, C e D.
"""

import csv
import sqlite3
from collections import defaultdict


# ==============================================================================
# CENÁRIO A: CONCILIAÇÃO DE LOTES
# ==============================================================================
def conciliar_pedidos(pedidos: list[dict], pagamentos: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Concilia pedidos e pagamentos confirmados em complexidade linear O(n + m).

    Args:
        pedidos (list[dict]): Lista de pedidos.
        pagamentos (list[dict]): Lista de pagamentos.

    Returns:
        tuple[list[dict], list[dict]]: Tupla contendo (pedidos_pagos, pedidos_pendentes).
    """
    pagos_ids = {
        pag["pedido_id"]
        for pag in pagamentos
        if pag["status"] == "CONFIRMADO"
    }

    pedidos_pagos: list[dict] = []
    pedidos_pendentes: list[dict] = []
    add_pago = pedidos_pagos.append
    add_pendente = pedidos_pendentes.append

    for pedido in pedidos:
        if pedido["pedido_id"] in pagos_ids:
            add_pago(pedido)
        else:
            add_pendente(pedido)

    return pedidos_pagos, pedidos_pendentes


# ==============================================================================
# CENÁRIO B: LEITURA E AGREGAÇÃO DE CSV VOLUMOSO
# ==============================================================================
def agregar_despesas_csv(caminho_arquivo: str) -> dict[str, float]:
    """
    Agrega despesas aprovadas em fluxo (streaming) usando acesso posicional
    com csv.reader, evitando alocação de dicionários por linha.

    Args:
        caminho_arquivo (str): Caminho para o arquivo CSV de despesas.

    Returns:
        dict[str, float]: Totais acumulados por departamento (2 casas decimais).
    """
    totais: dict[str, float] = defaultdict(float)

    with open(caminho_arquivo, mode="r", encoding="utf-8", newline="") as arquivo:
        leitor = csv.reader(arquivo)
        cabecalho = next(leitor, None)
        if cabecalho is None:
            return {}

        idx_dep = cabecalho.index("departamento")
        idx_status = cabecalho.index("status")
        idx_valor = cabecalho.index("valor")

        for linha in leitor:
            if linha[idx_status] == "APROVADO":
                totais[linha[idx_dep]] += float(linha[idx_valor])

    return {dep: round(soma, 2) for dep, soma in totais.items()}


# ==============================================================================
# CENÁRIO C: DEDUPLICAÇÃO E AGRUPAMENTO
# ==============================================================================
def deduplicar_e_agrupar(registros: list[dict]) -> tuple[list[dict], dict[str, float]]:
    """
    Remove duplicatas compostas preservando ordem e agrupa totais em passagem única O(n).

    Args:
        registros (list[dict]): Lista de registros de integração.

    Returns:
        tuple[list[dict], dict[str, float]]: Tupla (registros_unicos, total_por_cliente).
    """
    vistos: set[tuple[str, str, float]] = set()
    registros_unicos: list[dict] = []
    totais: dict[str, float] = defaultdict(float)

    vistos_add = vistos.add
    unicos_append = registros_unicos.append

    for reg in registros:
        cliente_id = reg["cliente_id"]
        valor = reg["valor"]
        chave = (cliente_id, reg["data"], valor)

        if chave not in vistos:
            vistos_add(chave)
            unicos_append(reg)
            totais[cliente_id] += valor

    total_por_cliente = {cli: round(soma, 2) for cli, soma in totais.items()}
    return registros_unicos, total_por_cliente


# ==============================================================================
# CENÁRIO D: INTEGRAÇÃO E PERSISTÊNCIA COM SQLITE
# ==============================================================================
def processar_lancamentos(caminho_db: str, lancamentos: list[dict]) -> int:
    """
    Processa lançamentos financeiros em lote, substituindo consultas N+1
    por um único SELECT inicial e operações executemany em transação única.

    Args:
        caminho_db (str): Caminho para o banco de dados SQLite.
        lancamentos (list[dict]): Lista ordenada de lançamentos financeiros.

    Returns:
        int: Quantidade de lançamentos válidos processados.
    """
    conn = sqlite3.connect(caminho_db)
    try:
        cur = conn.cursor()

        # Carrega clientes válidos em uma única ida ao banco
        cur.execute("SELECT id, nome FROM clientes")
        mapa_clientes: dict[str, str] = dict(cur.fetchall())

        deltas_saldo: dict[str, float] = defaultdict(float)
        lote_extrato: list[tuple[str, str, float]] = []
        extrato_append = lote_extrato.append
        obter_nome = mapa_clientes.get

        for lanc in lancamentos:
            cliente_id = lanc["cliente_id"]
            nome = obter_nome(cliente_id)
            if nome is None:
                continue

            valor = lanc["valor"]
            deltas_saldo[cliente_id] += valor
            extrato_append((cliente_id, nome, valor))

        if lote_extrato:
            # Atualiza o saldo líquido de cada cliente afetado em lote
            cur.executemany(
                "UPDATE clientes SET saldo = saldo + ? WHERE id = ?",
                [(delta, cid) for cid, delta in deltas_saldo.items()],
            )
            # Insere todos os registros de extrato preservando a ordem exata
            cur.executemany(
                "INSERT INTO extrato (cliente_id, nome_cliente, valor) VALUES (?, ?, ?)",
                lote_extrato,
            )

        conn.commit()
        return len(lote_extrato)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
