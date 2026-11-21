"""
Módulo: gerar_dados.py
Descrição: Gera massas de dados sintéticas e determinísticas (seed fixa)
           para os cenários A, B, C e D do benchmark experimental do TCC.
"""

import csv
import json
import random
import sqlite3
from pathlib import Path

# ==============================================================================
# CONFIGURAÇÕES GLOBAIS DE REPRODUTIBILIDADE
# ==============================================================================
SEED = 42
DIRETORIO_DADOS = Path("dados")

ESCALAS_CENARIO_A = [2_000, 10_000, 20_000]
ESCALAS_CENARIO_B = [50_000, 250_000, 500_000]
ESCALAS_CENARIO_C = [2_000, 10_000, 20_000]
ESCALAS_CENARIO_D = [2_000, 10_000, 20_000]
QTD_CLIENTES_DB = 1_000

DEPARTAMENTOS = ["TI", "FINANCEIRO", "RH", "OPERACOES", "COMERCIAL", "LOGISTICA"]
CATEGORIAS = ["SERVICO", "PRODUTO", "ASSINATURA", "MANUTENCAO", "CONSULTORIA"]
STATUS_PAGAMENTO = ["CONFIRMADO", "PENDENTE", "CANCELADO", "ESTORNADO"]
STATUS_DESPESA = ["APROVADO", "REJEITADO", "EM_ANALISE"]


# ==============================================================================
# GERADORES POR CENÁRIO
# ==============================================================================
def gerar_cenario_a(rng: random.Random, n: int) -> None:
    """
    Gera lotes de pedidos e pagamentos para o Cenário A (conciliação).

    Args:
        rng (random.Random): Instância controlada do gerador pseudoaleatório.
        n (int): Quantidade de pedidos a gerar.
    """
    pedidos = [
        {
            "pedido_id": f"PED-{i:06d}",
            "cliente_id": f"CLI-{rng.randint(1, max(100, n // 10)):05d}",
            "valor": round(rng.uniform(50.0, 5000.0), 2),
        }
        for i in range(n)
    ]

    pagamentos = []
    for idx, pedido in enumerate(pedidos):
        if rng.random() < 0.75:
            pagamentos.append(
                {
                    "pagamento_id": f"PAG-{idx:06d}",
                    "pedido_id": pedido["pedido_id"],
                    "valor_pago": pedido["valor"],
                    "status": rng.choices(STATUS_PAGAMENTO, weights=[0.80, 0.10, 0.05, 0.05])[0],
                }
            )
    rng.shuffle(pagamentos)

    caminho = DIRETORIO_DADOS / f"cenario_a_{n}.json"
    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump({"pedidos": pedidos, "pagamentos": pagamentos}, arquivo)


def gerar_cenario_b(rng: random.Random, n: int) -> None:
    """
    Gera arquivo CSV volumoso de despesas corporativas para o Cenário B.

    Args:
        rng (random.Random): Instância controlada do gerador pseudoaleatório.
        n (int): Quantidade de linhas do CSV.
    """
    caminho = DIRETORIO_DADOS / f"cenario_b_{n}.csv"
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(["id", "data", "departamento", "status", "valor"])

        for i in range(1, n + 1):
            mes = rng.randint(1, 12)
            dia = rng.randint(1, 28)
            escritor.writerow(
                [
                    f"DESP-{i:07d}",
                    f"2026-{mes:02d}-{dia:02d}",
                    rng.choice(DEPARTAMENTOS),
                    rng.choices(STATUS_DESPESA, weights=[0.70, 0.20, 0.10])[0],
                    f"{rng.uniform(10.0, 2500.0):.2f}",
                ]
            )


def gerar_cenario_c(rng: random.Random, n: int) -> None:
    """
    Gera lote de registros com ~25% de duplicatas compostas para o Cenário C.

    Args:
        rng (random.Random): Instância controlada do gerador pseudoaleatório.
        n (int): Quantidade total de registros (incluindo duplicatas).
    """
    qtd_unicos = int(n * 0.75)
    qtd_clientes = max(50, n // 20)

    registros = []
    for _ in range(qtd_unicos):
        mes = rng.randint(1, 12)
        dia = rng.randint(1, 28)
        registros.append(
            {
                "cliente_id": f"CLI-{rng.randint(1, qtd_clientes):05d}",
                "data": f"2026-{mes:02d}-{dia:02d}",
                "valor": round(rng.uniform(20.0, 1500.0), 2),
                "categoria": rng.choice(CATEGORIAS),
            }
        )

    qtd_duplicatas = n - qtd_unicos
    for _ in range(qtd_duplicatas):
        base = rng.choice(registros[:qtd_unicos])
        registros.append(
            {
                "cliente_id": base["cliente_id"],
                "data": base["data"],
                "valor": base["valor"],
                "categoria": rng.choice(CATEGORIAS),
            }
        )

    rng.shuffle(registros)

    caminho = DIRETORIO_DADOS / f"cenario_c_{n}.json"
    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(registros, arquivo)


def gerar_base_sqlite_cenario_d(rng: random.Random) -> None:
    """
    Cria o banco SQLite modelo com clientes iniciais para o Cenário D.

    Args:
        rng (random.Random): Instância controlada do gerador pseudoaleatório.
    """
    caminho_db = DIRETORIO_DADOS / "cenario_d_base.db"
    if caminho_db.exists():
        caminho_db.unlink()

    conn = sqlite3.connect(caminho_db)
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE clientes (
                id TEXT PRIMARY KEY,
                nome TEXT NOT NULL,
                saldo REAL NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE extrato (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id TEXT NOT NULL,
                nome_cliente TEXT NOT NULL,
                valor REAL NOT NULL
            )
            """
        )

        clientes = [
            (f"CLI-{i:05d}", f"Cliente Empresa {i:05d}", round(rng.uniform(100.0, 10000.0), 2))
            for i in range(1, QTD_CLIENTES_DB + 1)
        ]
        cur.executemany("INSERT INTO clientes (id, nome, saldo) VALUES (?, ?, ?)", clientes)
        conn.commit()
    finally:
        conn.close()


def gerar_cenario_d(rng: random.Random, n: int) -> None:
    """
    Gera lote de lançamentos financeiros (90% válidos, 10% inexistentes) para o Cenário D.

    Args:
        rng (random.Random): Instância controlada do gerador pseudoaleatório.
        n (int): Quantidade de lançamentos no lote.
    """
    lancamentos = []
    for _ in range(n):
        if rng.random() < 0.90:
            cliente_id = f"CLI-{rng.randint(1, QTD_CLIENTES_DB):05d}"
        else:
            cliente_id = f"CLI-{rng.randint(QTD_CLIENTES_DB + 1, QTD_CLIENTES_DB + 500):05d}"

        lancamentos.append(
            {
                "cliente_id": cliente_id,
                "valor": round(rng.uniform(-500.0, 1500.0), 2),
            }
        )

    caminho = DIRETORIO_DADOS / f"cenario_d_{n}.json"
    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(lancamentos, arquivo)


# ==============================================================================
# PONTO DE ENTRADA
# ==============================================================================
def main() -> None:
    """Executa a geração de todos os conjuntos de dados experimentais."""
    DIRETORIO_DADOS.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    print("Gerando dados do Cenário A (Conciliação)...")
    for n in ESCALAS_CENARIO_A:
        gerar_cenario_a(rng, n)

    print("Gerando dados do Cenário B (CSV Volumoso)...")
    for n in ESCALAS_CENARIO_B:
        gerar_cenario_b(rng, n)

    print("Gerando dados do Cenário C (Deduplicação e Agrupamento)...")
    for n in ESCALAS_CENARIO_C:
        gerar_cenario_c(rng, n)

    print("Gerando dados do Cenário D (Integração SQLite)...")
    gerar_base_sqlite_cenario_d(rng)
    for n in ESCALAS_CENARIO_D:
        gerar_cenario_d(rng, n)

    print("\nConcluído! Todos os arquivos (Cenários A, B, C e D) estão em 'dados/'.")


if __name__ == "__main__":
    main()
