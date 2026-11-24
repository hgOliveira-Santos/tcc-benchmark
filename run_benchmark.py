"""
Módulo: run_benchmark.py
Descrição: Executa validação de equivalência funcional e benchmark controlado
           (tempo de execução e pico de memória RAM) comparando implementações
           geradas por LLMs (Sonnet 5.5 e Gemini Flash 3.8) contra a linha de
           base canônica (Especialista).
"""

import csv
import gc
import json
import math
import shutil
import sqlite3
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path
from typing import Callable

from solucoes import especialista, gemini, sonnet

# ==============================================================================
# CONFIGURAÇÕES EXPERIMENTAIS
# ==============================================================================
DIRETORIO_DADOS = Path("dados")
DIRETORIO_RESULTADOS = Path("resultados")

REPETICOES_TEMPO = 30
REPETICOES_MEMORIA = 5
WARMUP_ROUNDS = 2

IMPLEMENTACOES = {
    "Especialista": especialista,
    "Sonnet_5.5_low": sonnet,
    "Gemini_Flash_3.8_low": gemini,
}

ESCALAS = {
    "A": [2_000, 10_000, 20_000],
    "B": [50_000, 250_000, 500_000],
    "C": [2_000, 10_000, 20_000],
    "D": [2_000, 10_000, 20_000],
}


# ==============================================================================
# FUNÇÕES AUXILIARES DE ESTADO E EQUIVALÊNCIA FUNCIONAL
# ==============================================================================
def ler_estado_sqlite(caminho_db: Path) -> tuple[list[tuple], list[tuple]]:
    """Extrai o estado completo das tabelas clientes e extrato para validação."""
    conn = sqlite3.connect(caminho_db)
    try:
        cur = conn.cursor()
        clientes = cur.execute("SELECT id, nome, saldo FROM clientes ORDER BY id").fetchall()
        extrato = cur.execute(
            "SELECT id, cliente_id, nome_cliente, valor FROM extrato ORDER BY id"
        ).fetchall()
        return clientes, extrato
    finally:
        conn.close()


def validar_equivalencia_d(ref_db: Path, cand_db: Path, ref_ret: int, cand_ret: int) -> None:
    """Valida equivalência funcional do Cenário D com tolerância de ponto flutuante."""
    assert ref_ret == cand_ret, f"Retorno divergente: {ref_ret} vs {cand_ret}"

    cli_ref, ext_ref = ler_estado_sqlite(ref_db)
    cli_cand, ext_cand = ler_estado_sqlite(cand_db)

    assert len(cli_ref) == len(cli_cand), "Quantidade de clientes divergente."
    for (id1, n1, s1), (id2, n2, s2) in zip(cli_ref, cli_cand):
        assert id1 == id2 and n1 == n2, f"Cliente divergente: {id1} vs {id2}"
        assert math.isclose(s1, s2, rel_tol=1e-9, abs_tol=1e-6), (
            f"Saldo divergente para {id1}: {s1} vs {s2}"
        )

    assert ext_ref == ext_cand, "Tabela extrato divergente."


def validar_todos_cenarios() -> None:
    """Comprova equivalência funcional de todas as implementações na menor escala."""
    print("=== 1. VALIDANDO EQUIVALÊNCIA FUNCIONAL ===")

    # Cenário A
    dados_a = json.loads((DIRETORIO_DADOS / f"cenario_a_{ESCALAS['A'][0]}.json").read_text("utf-8"))
    ref_a = especialista.conciliar_pedidos(dados_a["pedidos"], dados_a["pagamentos"])
    for nome, mod in IMPLEMENTACOES.items():
        if nome == "Especialista":
            continue
        res = mod.conciliar_pedidos(dados_a["pedidos"], dados_a["pagamentos"])
        assert res == ref_a, f"Falha de equivalência no Cenário A ({nome})"
    print("  [OK] Cenário A: todas as saídas são idênticas.")

    # Cenário B
    arq_b = str(DIRETORIO_DADOS / f"cenario_b_{ESCALAS['B'][0]}.csv")
    ref_b = especialista.agregar_despesas_csv(arq_b)
    for nome, mod in IMPLEMENTACOES.items():
        if nome == "Especialista":
            continue
        res = mod.agregar_despesas_csv(arq_b)
        assert res == ref_b, f"Falha de equivalência no Cenário B ({nome})"
    print("  [OK] Cenário B: todas as saídas são idênticas.")

    # Cenário C
    dados_c = json.loads((DIRETORIO_DADOS / f"cenario_c_{ESCALAS['C'][0]}.json").read_text("utf-8"))
    ref_c = especialista.deduplicar_e_agrupar(dados_c)
    for nome, mod in IMPLEMENTACOES.items():
        if nome == "Especialista":
            continue
        res = mod.deduplicar_e_agrupar(dados_c)
        assert res == ref_c, f"Falha de equivalência no Cenário C ({nome})"
    print("  [OK] Cenário C: todas as saídas são idênticas.")

    # Cenário D
    base_db = DIRETORIO_DADOS / "cenario_d_base.db"
    dados_d = json.loads((DIRETORIO_DADOS / f"cenario_d_{ESCALAS['D'][0]}.json").read_text("utf-8"))
    with tempfile.TemporaryDirectory() as tmp_dir:
        ref_db = Path(tmp_dir) / "ref.db"
        shutil.copy2(base_db, ref_db)
        ref_ret = especialista.processar_lancamentos(str(ref_db), dados_d)

        for nome, mod in IMPLEMENTACOES.items():
            if nome == "Especialista":
                continue
            cand_db = Path(tmp_dir) / f"{nome}.db"
            shutil.copy2(base_db, cand_db)
            cand_ret = mod.processar_lancamentos(str(cand_db), dados_d)
            validar_equivalencia_d(ref_db, cand_db, ref_ret, cand_ret)
            # Garante liberação de conexões não fechadas explicitamente no Windows
            gc.collect()
    print("  [OK] Cenário D: retorno, saldos e extrato idênticos.\n")


# ==============================================================================
# MOTOR DE MEDIÇÃO CONTROLADA
# ==============================================================================
def medir_desempenho(
    executar_fn: Callable[[], object],
    preparar_fn: Callable[[], None] | None = None,
) -> tuple[list[float], list[float]]:
    """
    Mede tempo de execução (ms) e pico de memória (MB) em ciclos isolados.

    Args:
        executar_fn: Callable sem argumentos que executa a função sob teste.
        preparar_fn: Callable opcional executado antes de cada rodada (fora da medição).

    Returns:
        tuple[list[float], list[float]]: Listas de tempos (ms) e picos de RAM (MB).
    """
    # Fase 1: Warm-up descartado
    for _ in range(WARMUP_ROUNDS):
        if preparar_fn:
            preparar_fn()
        executar_fn()
        gc.collect()

    # Fase 2: Coleta de tempo puro (sem sobrecarga do tracemalloc)
    tempos_ms: list[float] = []
    for _ in range(REPETICOES_TEMPO):
        if preparar_fn:
            preparar_fn()
        gc.collect()
        inicio = time.perf_counter()
        executar_fn()
        fim = time.perf_counter()
        tempos_ms.append((fim - inicio) * 1000.0)
        gc.collect()

    # Fase 3: Coleta de pico de alocação de memória RAM (tracemalloc isolado)
    picos_mb: list[float] = []
    for _ in range(REPETICOES_MEMORIA):
        if preparar_fn:
            preparar_fn()
        gc.collect()
        tracemalloc.start()
        executar_fn()
        _, pico_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        picos_mb.append(pico_bytes / (1024.0 * 1024.0))
        gc.collect()

    return tempos_ms, picos_mb


def calcular_iqr(valores: list[float]) -> float:
    """Calcula o intervalo interquartil (Q3 - Q1)."""
    if len(valores) < 4:
        return 0.0
    q1, _, q3 = statistics.quantiles(valores, n=4)
    return q3 - q1


# ==============================================================================
# ORQUESTRAÇÃO DO BENCHMARK
# ==============================================================================
def main() -> None:
    """Executa validação, medições e exportação dos CSVs de resultados."""
    DIRETORIO_RESULTADOS.mkdir(parents=True, exist_ok=True)
    validar_todos_cenarios()

    print("=== 2. EXECUTANDO BENCHMARK CONTROLADO ===")
    registros_brutos_tempo: list[dict] = []
    registros_resumo: list[dict] = []

    base_db = DIRETORIO_DADOS / "cenario_d_base.db"

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_trabalho = Path(tmp_dir) / "bench_trabalho.db"

        for cenario, escalas in ESCALAS.items():
            for n in escalas:
                print(f"\n--- Cenário {cenario} | Escala N = {n:,} ---")

                # Carrega os dados de entrada uma única vez fora da medição
                if cenario == "A":
                    dados = json.loads((DIRETORIO_DADOS / f"cenario_a_{n}.json").read_text("utf-8"))
                elif cenario == "B":
                    arq_csv = str(DIRETORIO_DADOS / f"cenario_b_{n}.csv")
                elif cenario == "C":
                    dados = json.loads((DIRETORIO_DADOS / f"cenario_c_{n}.json").read_text("utf-8"))
                elif cenario == "D":
                    dados = json.loads((DIRETORIO_DADOS / f"cenario_d_{n}.json").read_text("utf-8"))

                mediana_especialista = None

                for nome_impl, mod in IMPLEMENTACOES.items():
                    if cenario == "A":
                        fn = lambda m=mod, d=dados: m.conciliar_pedidos(d["pedidos"], d["pagamentos"])
                        prep = None
                    elif cenario == "B":
                        fn = lambda m=mod, p=arq_csv: m.agregar_despesas_csv(p)
                        prep = None
                    elif cenario == "C":
                        fn = lambda m=mod, d=dados: m.deduplicar_e_agrupar(d)
                        prep = None
                    else:
                        def prep_db() -> None:
                            gc.collect()
                            shutil.copy2(base_db, db_trabalho)

                        fn = lambda m=mod, d=dados: m.processar_lancamentos(str(db_trabalho), d)
                        prep = prep_db

                    tempos, picos_ram = medir_desempenho(fn, prep)

                    for rodada, t_ms in enumerate(tempos, start=1):
                        registros_brutos_tempo.append(
                            {
                                "cenario": cenario,
                                "escala_n": n,
                                "implementacao": nome_impl,
                                "rodada": rodada,
                                "tempo_ms": round(t_ms, 4),
                            }
                        )

                    media_t = statistics.mean(tempos)
                    dp_t = statistics.stdev(tempos)
                    mediana_t = statistics.median(tempos)
                    iqr_t = calcular_iqr(tempos)
                    media_ram = statistics.mean(picos_ram)
                    max_ram = max(picos_ram)

                    if nome_impl == "Especialista":
                        mediana_especialista = mediana_t

                    razao = (mediana_t / mediana_especialista) if mediana_especialista else 1.0

                    registros_resumo.append(
                        {
                            "cenario": cenario,
                            "escala_n": n,
                            "implementacao": nome_impl,
                            "tempo_medio_ms": round(media_t, 3),
                            "tempo_dp_ms": round(dp_t, 3),
                            "tempo_mediana_ms": round(mediana_t, 3),
                            "tempo_iqr_ms": round(iqr_t, 3),
                            "ram_pico_medio_mb": round(media_ram, 4),
                            "ram_pico_max_mb": round(max_ram, 4),
                            "razao_vs_especialista": round(razao, 2),
                        }
                    )

                    print(
                        f"  {nome_impl:<22} | Tempo: {media_t:8.2f} ms (±{dp_t:6.2f}) "
                        f"| Mediana: {mediana_t:8.2f} ms | RAM Pico: {media_ram:7.3f} MB "
                        f"| Razão: {razao:5.2f}x"
                    )

        # Libera qualquer handle pendente antes de encerrar o diretório temporário
        gc.collect()

    # Exportação dos arquivos CSV para auditoria e geração de gráficos
    arq_brutos = DIRETORIO_RESULTADOS / "tempos_brutos.csv"
    with arq_brutos.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(registros_brutos_tempo[0].keys()))
        escritor.writeheader()
        escritor.writerows(registros_brutos_tempo)

    arq_resumo = DIRETORIO_RESULTADOS / "resumo_estatistico.csv"
    with arq_resumo.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(registros_resumo[0].keys()))
        escritor.writeheader()
        escritor.writerows(registros_resumo)

    print(f"\nConcluído! Resultados exportados em '{DIRETORIO_RESULTADOS}/'.")


if __name__ == "__main__":
    main()
