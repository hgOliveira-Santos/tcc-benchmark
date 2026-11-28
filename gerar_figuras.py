"""Gera as figuras (300 DPI) e as tabelas da seção de Resultados a partir de resultados/*.csv."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

RAIZ = Path(__file__).parent
RES = RAIZ / "resultados"
FIG = RES / "figuras"
TAB = RES / "tabelas"

IMPLS = ["Especialista", "Sonnet_5.5_low", "Gemini_Flash_3.8_low"]
ROTULO = {"Especialista": "Especialista", "Sonnet_5.5_low": "Claude Sonnet 5.5 low",
          "Gemini_Flash_3.8_low": "Gemini Flash 3.8 low"}
CURTO = {"Especialista": "Especialista", "Sonnet_5.5_low": "Sonnet", "Gemini_Flash_3.8_low": "Gemini"}
# Okabe-Ito
COR = {"Especialista": "#3A3A3A", "Sonnet_5.5_low": "#E69F00", "Gemini_Flash_3.8_low": "#0072B2"}
MARCA = {"Especialista": "o", "Sonnet_5.5_low": "s", "Gemini_Flash_3.8_low": "^"}
LINHA = {"Especialista": "-", "Sonnet_5.5_low": "--", "Gemini_Flash_3.8_low": ":"}
NOME_CEN = {"A": "A · Conciliação", "B": "B · Leitura de CSV",
            "C": "C · Deduplicação", "D": "D · Persistência SQLite"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 10,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.labelcolor": "#333333",
    "axes.edgecolor": "#999999", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True, "axes.formatter.use_locale": False, "grid.color": "#E5E5E5", "grid.linewidth": 0.8,
    "xtick.color": "#555555", "ytick.color": "#555555", "legend.frameon": False,
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.facecolor": "white",
})


def fmt_n(n):
    return f"{int(n):,}".replace(",", ".")


def fmt_br(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def handles(impls):
    return [Line2D([], [], color=COR[i], marker=MARCA[i], ls=LINHA[i], lw=1.8, ms=6,
                   label=ROTULO[i]) for i in impls]


def eixo_n(ax, ns):
    ax.set_xticks(range(len(ns)))
    ax.set_xticklabels([fmt_n(n) for n in ns])
    ax.set_xlim(-0.3, len(ns) - 0.7)
    ax.set_xlabel("N (registros)")


def fig_tempo(desc):
    fig, axes = plt.subplots(2, 2, figsize=(7.5, 5.8))
    for ax, cen in zip(axes.flat, "ABCD"):
        d = desc[desc.cenario == cen]
        ns = sorted(d.escala_n.unique())
        for imp in IMPLS:
            s = d[d.implementacao == imp].sort_values("escala_n")
            x = np.arange(len(ns))
            ax.fill_between(x, s.q1_ms, s.q3_ms, color=COR[imp], alpha=0.15, lw=0)
            ax.plot(x, s.mediana_ms, color=COR[imp], marker=MARCA[imp], ls=LINHA[imp],
                    lw=1.8, ms=6)
        ax.set_title(NOME_CEN[cen])
        ax.set_ylabel("Tempo mediano (ms)")
        ax.set_ylim(bottom=0)
        eixo_n(ax, ns)
    fig.legend(handles=handles(IMPLS), loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0))
    fig.tight_layout(rect=(0, 0.05, 1, 1), h_pad=2)
    virgula(fig)
    fig.savefig(FIG / "figura1_tempo_mediano_por_escala.png")
    plt.close(fig)


def fig_razao(mw):
    fig, axes = plt.subplots(1, 4, figsize=(9, 3), sharey=True)
    for ax, cen in zip(axes, "ABCD"):
        d = mw[mw.cenario == cen]
        ns = sorted(d.escala_n.unique())
        ax.axhline(1, color="#666666", lw=1, ls=(0, (4, 2)))
        for imp in IMPLS[1:]:
            s = d[d.implementacao == imp].sort_values("escala_n")
            ax.plot(range(len(ns)), s.razao_r_mediana, color=COR[imp], marker=MARCA[imp],
                    ls=LINHA[imp], lw=1.8, ms=6)
        ax.set_title(NOME_CEN[cen], fontsize=9)
        eixo_n(ax, ns)
        ax.tick_params(axis="x", labelsize=7.5)
    axes[0].set_ylabel("Razão R (IA ÷ Especialista)")
    axes[0].set_ylim(0.8, 3.0)
    axes[1].text(0.98, 0.93, "R = 1: paridade", color="#666666", fontsize=7.5, ha="right",
                 va="top", transform=axes[1].get_yaxis_transform())
    fig.legend(handles=handles(IMPLS[1:]), loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    virgula(fig)
    fig.savefig(FIG / "figura2_razao_r_por_escala.png")
    plt.close(fig)


def fig_boxplot_d(brutos):
    """Caixas com eixo focado na massa dos dados; outliers fora da janela são indicados no topo."""
    d = brutos[brutos.cenario == "D"]
    ns = sorted(d.escala_n.unique())
    rng = np.random.default_rng(42)
    fig, axes = plt.subplots(1, 3, figsize=(8.5, 3.4))
    for ax, n in zip(axes, ns):
        series = [d[(d.escala_n == n) & (d.implementacao == i)].tempo_ms.to_numpy() for i in IMPLS]
        limites = []
        for v in series:
            q1, q3 = np.percentile(v, [25, 75])
            iqr = q3 - q1
            limites += [v[v >= q1 - 1.5 * iqr].min(), v[v <= q3 + 1.5 * iqr].max()]
        lo, hi = min(limites), max(limites)
        margem = (hi - lo) * 0.12
        ymin, ymax = lo - margem, hi + margem * 2.2
        for k, (v, imp) in enumerate(zip(series, IMPLS)):
            ax.boxplot(v, positions=[k], widths=0.5, whis=1.5, showfliers=False,
                       patch_artist=True,
                       boxprops={"facecolor": COR[imp], "alpha": 0.25, "edgecolor": COR[imp]},
                       medianprops={"color": COR[imp], "lw": 2},
                       whiskerprops={"color": COR[imp]}, capprops={"color": COR[imp]})
            dentro = v[v <= ymax]
            ax.scatter(k + rng.uniform(-0.12, 0.12, len(dentro)), dentro, s=7,
                       color=COR[imp], marker=MARCA[imp], alpha=0.55, lw=0, zorder=3)
            fora = v[v > ymax]
            if len(fora):
                ax.annotate("↑ " + " · ".join(fmt_br(x) for x in sorted(fora)) + " ms",
                            xy=(k, ymax), xytext=(0, -3), textcoords="offset points",
                            ha="center", va="top", fontsize=6.5, color=COR[imp])
        ax.set_ylim(ymin, ymax)
        ax.set_xticks(range(3))
        ax.set_xticklabels([CURTO[i] for i in IMPLS])
        ax.set_title(f"N = {fmt_n(n)}", fontsize=9)
    axes[0].set_ylabel("Tempo por rodada (ms)")
    fig.tight_layout()
    virgula(fig)
    fig.savefig(FIG / "figura3_boxplot_cenario_d.png")
    plt.close(fig)


def fig_crescimento(cres):
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    largura = 0.26
    for k, imp in enumerate(IMPLS):
        s = cres[cres.implementacao == imp].set_index("cenario").loc[list("ABCD")]
        xs = [x + (k - 1) * largura for x in range(4)]
        barras = ax.bar(xs, s.custo_marginal_us_por_registro, largura * 0.92, color=COR[imp],
                        label=ROTULO[imp], hatch=["", "///", "..."][k], edgecolor="white", lw=0.6)
        for b, rel in zip(barras, s.custo_marginal_vs_especialista):
            if imp != "Especialista":
                ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.05,
                        f"{fmt_br(rel)}×", ha="center", va="bottom", fontsize=7, color="#333333")
    ax.set_xticks(range(4))
    ax.set_xticklabels([NOME_CEN[c] for c in "ABCD"], fontsize=8)
    ax.set_ylabel("Custo marginal (µs/registro)")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    virgula(fig)
    fig.savefig(FIG / "figura4_custo_marginal.png")
    plt.close(fig)


def tabelas(desc, mw, resumo, cres):
    t1 = desc[["cenario", "escala_n", "implementacao", "media_ms", "dp_ms", "mediana_ms",
               "iqr_ms", "min_ms", "max_ms", "outliers_tukey", "shapiro_p"]].copy()
    t1["implementacao"] = t1.implementacao.map(ROTULO)
    t1.to_csv(TAB / "tabela_descritiva_tempo.csv", index=False)

    t2 = mw[["cenario", "escala_n", "implementacao", "razao_r_mediana", "u", "r_rb",
             "p_holm", "significativo"]].copy()
    t2["implementacao"] = t2.implementacao.map(ROTULO)
    t2.to_csv(TAB / "tabela_inferencial.csv", index=False)

    t3 = resumo.pivot_table(index=["cenario", "escala_n"], columns="implementacao",
                            values="ram_pico_max_mb")[IMPLS].rename(columns=ROTULO)
    t3.to_csv(TAB / "tabela_ram_pico.csv")

    t4 = cres[["cenario", "implementacao", "fator_g", "custo_marginal_us_por_registro",
               "custo_marginal_vs_especialista"]].copy()
    t4["implementacao"] = t4.implementacao.map(ROTULO)
    t4.to_csv(TAB / "tabela_crescimento.csv", index=False)


def virgula(fig):
    from matplotlib.ticker import FuncFormatter
    for ax in fig.axes:
        locs = ax.get_yticks()
        passo = abs(locs[1] - locs[0]) if len(locs) > 1 else 1
        casas = 0 if passo >= 1 else (1 if passo >= 0.1 else 2)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _, c=casas: f"{v:.{c}f}".replace(".", ",")))


def main():
    FIG.mkdir(exist_ok=True)
    TAB.mkdir(exist_ok=True)
    desc = pd.read_csv(RES / "estatistica_descritiva.csv")
    mw = pd.read_csv(RES / "comparacoes_mann_whitney.csv")
    resumo = pd.read_csv(RES / "resumo_estatistico.csv")
    cres = pd.read_csv(RES / "crescimento_escala.csv")
    brutos = pd.read_csv(RES / "tempos_brutos.csv")
    fig_tempo(desc)
    fig_razao(mw)
    fig_boxplot_d(brutos)
    fig_crescimento(cres)
    tabelas(desc, mw, resumo, cres)
    print("Figuras em", FIG, "| Tabelas em", TAB)


if __name__ == "__main__":
    main()
