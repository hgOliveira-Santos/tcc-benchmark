# tcc-benchmark

Benchmark experimental do TCC *A Erosão da Expertise Técnica na Era da IA: Uma Avaliação Empírica de Código e Eficiência Computacional* (UniCarioca, Ciência da Computação).

O experimento compara o tempo de execução e o pico de memória de códigos gerados por IA (Claude Sonnet 5.5 *low* e Gemini Flash 3.8 *low*, coletados em *zero-shot* em 21/11/2026) com uma implementação de referência (Especialista), em quatro cenários e três escalas de entrada.

## Estrutura

| Caminho | Conteúdo |
| :--- | :--- |
| `prompts/` | Prompts usados na coleta, um por cenário |
| `solucoes/sonnet_*.py`, `solucoes/gemini_flash_*.py` | Códigos devolvidos pelas IAs, sem edição |
| `solucoes/sonnet.py`, `solucoes/gemini.py` | Módulos agregadores (modelo e data da coleta) |
| `solucoes/especialista.py` | Implementação de referência |
| `gerar_dados.py` | Gera as bases sintéticas em `dados/` (`SEED = 42`) |
| `run_benchmark.py` | Valida a equivalência funcional e mede tempo e memória |
| `analise_estatistica.py` | Shapiro-Wilk, Mann-Whitney U, Holm-Bonferroni, r_rb, R e G |
| `gerar_figuras.py` | Figuras (300 DPI, paleta Okabe-Ito) em `resultados/figuras/` e tabelas formatadas em `resultados/tabelas/` |
| `resultados/` | Medições brutas, tabelas da análise, figuras e tabelas formatadas |

## Como reproduzir

Requer Python 3.11. Os três primeiros passos usam apenas a biblioteca padrão.

```bash
python gerar_dados.py
python run_benchmark.py
pip install -r requirements.txt
python analise_estatistica.py
python gerar_figuras.py
```

A pasta `dados/` não é versionada: `gerar_dados.py` recria os mesmos arquivos a partir da semente fixa.

## Observação sobre `resumo_estatistico.csv`

Na coleta oficial, a coluna `razao_vs_especialista` foi calculada com a média dos tempos. A metodologia define a razão R pela mediana, e o `run_benchmark.py` foi corrigido depois da coleta. A razão R usada no trabalho está em `resultados/comparacoes_mann_whitney.csv` (coluna `razao_r_mediana`), calculada a partir de `tempos_brutos.csv`, que não foi alterado.
