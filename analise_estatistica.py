"""
Módulo: analise_estatistica.py
Descrição: Aplica a análise estatística descrita na metodologia sobre as medições
           brutas de tempo (resultados/tempos_brutos.csv): estatística descritiva,
           regra de Tukey, teste de Shapiro-Wilk, Mann-Whitney U com ajuste de
           Holm-Bonferroni, tamanho de efeito (r_rb), razão R e fator G.
"""

import csv
import statistics
from collections import defaultdict
from pathlib import Path

from scipy import stats

# ==============================================================================
# CONFIGURAÇÕES
# ==============================================================================
DIRETORIO_RESULTADOS = Path("resultados")
ARQUIVO_BRUTOS = DIRETORIO_RESULTADOS / "tempos_brutos.csv"

ALFA = 0.05
LINHA_DE_BASE = "Especialista"
IMPLEMENTACOES_IA = ["Sonnet_5.5_low", "Gemini_Flash_3.8_low"]


# ==============================================================================
# FUNÇÕES AUXILIARES
# ==============================================================================
def carregar_tempos() -> dict[tuple[str, int, str], list[float]]:
    """Agrupa os tempos brutos por (cenário, escala, implementação)."""
    grupos: dict[tuple[str, int, str], list[float]] = defaultdict(list)
    with ARQUIVO_BRUTOS.open(encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            chave = (linha["cenario"], int(linha["escala_n"]), linha["implementacao"])
            grupos[chave].append(float(linha["tempo_ms"]))
    return grupos


def quartis(valores: list[float]) -> tuple[float, float]:
    """Retorna (Q1, Q3) com o mesmo método usado em run_benchmark.py."""
    q1, _, q3 = statistics.quantiles(valores, n=4)
    return q1, q3


def outliers_tukey(valores: list[float]) -> list[float]:
    """Observações fora de [Q1 - 1,5 x IQR; Q3 + 1,5 x IQR]."""
    q1, q3 = quartis(valores)
    iqr = q3 - q1
    return [v for v in valores if v < q1 - 1.5 * iqr or v > q3 + 1.5 * iqr]


def ajustar_holm(p_valores: list[float]) -> list[float]:
    """Ajuste sequencial de Holm-Bonferroni, preservando a ordem original."""
    m = len(p_valores)
    ordem = sorted(range(m), key=lambda i: p_valores[i])
    ajustados = [0.0] * m
    maximo_acumulado = 0.0
    for posicao, i in enumerate(ordem):
        valor = min(1.0, (m - posicao) * p_valores[i])
        maximo_acumulado = max(maximo_acumulado, valor)
        ajustados[i] = maximo_acumulado
    return ajustados


def salvar_csv(caminho: Path, registros: list[dict]) -> None:
    """Exporta uma lista de dicionários para CSV."""
    with caminho.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(registros[0].keys()))
        escritor.writeheader()
        escritor.writerows(registros)


# ==============================================================================
# ANÁLISES
# ==============================================================================
def estatistica_descritiva(grupos: dict) -> list[dict]:
    """Descritivas, outliers de Tukey e Shapiro-Wilk por grupo."""
    registros = []
    for (cenario, n, impl), tempos in sorted(grupos.items()):
        q1, q3 = quartis(tempos)
        atipicos = outliers_tukey(tempos)
        sem_atipicos = [t for t in tempos if t not in atipicos]
        w, p_shapiro = stats.shapiro(tempos)
        registros.append(
            {
                "cenario": cenario,
                "escala_n": n,
                "implementacao": impl,
                "n_rodadas": len(tempos),
                "media_ms": round(statistics.mean(tempos), 3),
                "dp_ms": round(statistics.stdev(tempos), 3),
                "mediana_ms": round(statistics.median(tempos), 3),
                "q1_ms": round(q1, 3),
                "q3_ms": round(q3, 3),
                "iqr_ms": round(q3 - q1, 3),
                "min_ms": round(min(tempos), 3),
                "max_ms": round(max(tempos), 3),
                "outliers_tukey": len(atipicos),
                "media_sem_outliers_ms": round(statistics.mean(sem_atipicos), 3),
                "dp_sem_outliers_ms": round(statistics.stdev(sem_atipicos), 3),
                "shapiro_w": round(w, 4),
                "shapiro_p": f"{p_shapiro:.3e}",
                "normal_a_5pct": p_shapiro >= ALFA,
            }
        )
    return registros


def comparacoes_mann_whitney(grupos: dict) -> list[dict]:
    """Mann-Whitney U bilateral (IA vs. Especialista), Holm-Bonferroni e r_rb."""
    registros = []
    for cenario, n in sorted({(c, n) for c, n, _ in grupos}):
        base = grupos[(cenario, n, LINHA_DE_BASE)]
        for impl in IMPLEMENTACOES_IA:
            ia = grupos[(cenario, n, impl)]
            # U refere-se à amostra da IA: r_rb > 0 indica IA mais lenta
            u, p = stats.mannwhitneyu(ia, base, alternative="two-sided")
            registros.append(
                {
                    "cenario": cenario,
                    "escala_n": n,
                    "implementacao": impl,
                    "razao_r_mediana": round(statistics.median(ia) / statistics.median(base), 3),
                    "u": u,
                    "p_bruto": p,
                    "r_rb": round(2 * u / (len(ia) * len(base)) - 1, 3),
                }
            )

    p_ajustados = ajustar_holm([r["p_bruto"] for r in registros])
    for registro, p_holm in zip(registros, p_ajustados):
        registro["p_bruto"] = f"{registro['p_bruto']:.3e}"
        registro["p_holm"] = f"{p_holm:.3e}"
        registro["significativo"] = p_holm < ALFA
    return registros


def crescimento_sob_escala(grupos: dict) -> list[dict]:
    """Fator G e custo marginal por registro entre a menor e a maior escala."""
    registros = []
    for cenario in sorted({c for c, _, _ in grupos}):
        escalas = sorted({n for c, n, _ in grupos if c == cenario})
        n_min, n_max = escalas[0], escalas[-1]
        custos = {}
        for impl in [LINHA_DE_BASE, *IMPLEMENTACOES_IA]:
            t_min = statistics.median(grupos[(cenario, n_min, impl)])
            t_max = statistics.median(grupos[(cenario, n_max, impl)])
            custos[impl] = (t_max - t_min) / (n_max - n_min) * 1000.0
            registros.append(
                {
                    "cenario": cenario,
                    "implementacao": impl,
                    "n_min": n_min,
                    "n_max": n_max,
                    "fator_g": round(t_max / t_min, 3),
                    "custo_marginal_us_por_registro": round(custos[impl], 4),
                }
            )
        for registro in registros[-3:]:
            registro["custo_marginal_vs_especialista"] = round(
                custos[registro["implementacao"]] / custos[LINHA_DE_BASE], 3
            )
    return registros


# ==============================================================================
# ORQUESTRAÇÃO
# ==============================================================================
def main() -> None:
    """Executa as análises e exporta os CSVs de resultados."""
    grupos = carregar_tempos()

    descritiva = estatistica_descritiva(grupos)
    comparacoes = comparacoes_mann_whitney(grupos)
    crescimento = crescimento_sob_escala(grupos)

    salvar_csv(DIRETORIO_RESULTADOS / "estatistica_descritiva.csv", descritiva)
    salvar_csv(DIRETORIO_RESULTADOS / "comparacoes_mann_whitney.csv", comparacoes)
    salvar_csv(DIRETORIO_RESULTADOS / "crescimento_escala.csv", crescimento)

    nao_normais = sum(not r["normal_a_5pct"] for r in descritiva)
    significativas = sum(r["significativo"] for r in comparacoes)
    print(f"Shapiro-Wilk: {nao_normais} de {len(descritiva)} grupos rejeitam normalidade (alfa = {ALFA}).")
    print(f"Mann-Whitney + Holm: {significativas} de {len(comparacoes)} comparações significativas.")
    print(f"Outliers de Tukey: {sum(r['outliers_tukey'] for r in descritiva)} no total.")
    print(f"\nResultados exportados em '{DIRETORIO_RESULTADOS}/'.")


if __name__ == "__main__":
    main()
