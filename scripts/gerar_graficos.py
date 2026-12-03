"""
Compara o tempo de execucao com 1 e 4 particoes e gera um grafico por dataset
em results/graficos/.

Em cada grafico:
  - a cor e o marcador identificam o algoritmo;
  - a linha tracejada representa 1 particao;
  - a linha continua representa 4 particoes.

Por padrao, o script usa results/benchmark.csv como a execucao com 4 particoes
e, como execucao com 1 particao, results/benchmark_p1.csv se ele existir ou o
results/benchmark_antigo_*.csv mais recente (o backup criado por
rodar_experimentos.sh antes do run paralelo).

Uso (a partir da raiz do projeto):
  python scripts/gerar_graficos.py
  python scripts/gerar_graficos.py --p1 results/benchmark_antigo_20261203_152642.csv --p4 results/benchmark.csv
"""

import argparse
import glob
import os

import matplotlib.pyplot as plt
import pandas as pd

CSV_RESUMO = "results/resumo.csv"
CSV_COMPARATIVO = "results/resumo_comparativo.csv"
PASTA_GRAFICOS = "results/graficos"

NOMES_DATASET = {
    "sentiment140": "Sentiment140 (textos curtos - tweets)",
    "amazon_electronics": "Amazon Reviews Electronics (textos longos)",
}

NOMES_ALGORITMO = {
    "countvectorizer": "CountVectorizer",
    "tfidf": "TF-IDF",
}

CORES = {
    "countvectorizer": "#1f77b4",
    "tfidf": "#d62728",
}

MARCADORES = {
    "countvectorizer": "o",
    "tfidf": "s",
}

COLUNAS_TEMPO = {
    1: "tempo_1_particao_s",
    4: "tempo_4_particoes_s",
}


def extrair_prefixo_dataset(caminho):
    # "data/sentiment140_10k.csv" -> "sentiment140"
    nome_arquivo = os.path.basename(caminho)
    return nome_arquivo.rsplit("_", 1)[0]


def localizar_p1_padrao():
    # Se o run com 1 particao tiver sido salvo explicitamente, ele tem prioridade.
    caminho_explicito = os.path.join("results", "benchmark_p1.csv")
    if os.path.exists(caminho_explicito):
        return caminho_explicito

    candidatos = glob.glob(os.path.join("results", "benchmark_antigo_*.csv"))
    if not candidatos:
        return None
    return max(candidatos, key=os.path.getmtime)


def carregar_benchmark(caminho, particoes):
    if not os.path.exists(caminho):
        raise FileNotFoundError(f"Arquivo '{caminho}' nao encontrado.")

    df = pd.read_csv(caminho)
    obrigatorias = {"algoritmo", "dataset", "num_documentos", "tempo_s"}
    faltando = obrigatorias - set(df.columns)
    if faltando:
        raise ValueError(f"'{caminho}' nao tem as colunas: {', '.join(sorted(faltando))}")

    df = df.copy()
    df["prefixo_dataset"] = df["dataset"].apply(extrair_prefixo_dataset)
    df["particoes"] = particoes
    return df[["prefixo_dataset", "algoritmo", "num_documentos", "tempo_s", "particoes"]]


def montar_comparativo(resumo):
    comparativo = resumo.pivot_table(
        index=["prefixo_dataset", "algoritmo", "num_documentos"],
        columns="particoes",
        values="tempo_medio_s",
    ).reset_index()
    comparativo.columns.name = None

    for particoes, coluna in COLUNAS_TEMPO.items():
        if particoes not in comparativo.columns:
            comparativo[particoes] = float("nan")
    comparativo = comparativo.rename(columns=COLUNAS_TEMPO)
    comparativo["speedup"] = (
        comparativo[COLUNAS_TEMPO[1]] / comparativo[COLUNAS_TEMPO[4]]
    )
    return comparativo.sort_values(
        ["prefixo_dataset", "algoritmo", "num_documentos"]
    ).reset_index(drop=True)


def anotar_ganho(ax, grupo):
    """Mostra, no canto livre, o ganho obtido no maior tamanho de dataset."""
    tamanho_max = grupo["num_documentos"].max()
    linhas = grupo[grupo["num_documentos"] == tamanho_max]

    partes = []
    for alg in ["countvectorizer", "tfidf"]:
        dados = linhas[linhas["algoritmo"] == alg]
        if dados.empty:
            continue
        speedup = dados.iloc[0]["speedup"]
        if pd.isna(speedup):
            continue
        valor = f"{speedup:.1f}".replace(".", ",")
        partes.append(f"{NOMES_ALGORITMO[alg]}: {valor}×")

    if not partes:
        return

    ax.text(
        0.985,
        0.035,
        f"Ganho com 4 partições em {tamanho_max // 1000}k\n" + " · ".join(partes),
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=9,
        color="#333333",
        bbox=dict(
            boxstyle="round,pad=0.35",
            facecolor="white",
            edgecolor="#cccccc",
            alpha=0.95,
        ),
    )


def desenhar_grafico(prefixo, grupo, pasta_saida):
    fig, ax = plt.subplots(figsize=(9.5, 5.6))
    tamanhos = sorted(grupo["num_documentos"].unique())

    for alg in ["countvectorizer", "tfidf"]:
        dados_alg = grupo[grupo["algoritmo"] == alg].sort_values("num_documentos")
        if dados_alg.empty:
            continue

        cor = CORES.get(alg, "gray")
        marcador = MARCADORES.get(alg, "o")

        for particoes, estilo, rotulo in (
            (1, "--", "1 partição"),
            (4, "-", "4 partições"),
        ):
            coluna = COLUNAS_TEMPO[particoes]
            dados = dados_alg.dropna(subset=[coluna])
            if dados.empty:
                continue

            ax.plot(
                dados["num_documentos"],
                dados[coluna],
                color=cor,
                linestyle=estilo,
                linewidth=2.0,
                marker=marcador,
                markersize=6,
                markerfacecolor="white" if particoes == 1 else cor,
                markeredgecolor=cor,
                markeredgewidth=1.4,
                label=f"{NOMES_ALGORITMO[alg]} — {rotulo}",
                zorder=3,
            )

    valores = grupo[[COLUNAS_TEMPO[1], COLUNAS_TEMPO[4]]].to_numpy().ravel()
    valores = valores[~pd.isna(valores)]
    ax.set_ylim(0, valores.max() * 1.18)

    ax.set_xticks(tamanhos)
    ax.set_xticklabels([f"{t // 1000}k" for t in tamanhos])

    titulo = NOMES_DATASET.get(prefixo, prefixo)
    ax.set_title(
        f"Escalabilidade: 1 partição vs. 4 partições\n{titulo}",
        fontsize=12,
        fontweight="bold",
    )
    ax.set_xlabel("Quantidade de documentos")
    ax.set_ylabel("Tempo de execução médio (segundos)")
    ax.grid(True, linestyle=":", linewidth=0.8, alpha=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, framealpha=0.95, loc="upper left", fontsize=9)

    anotar_ganho(ax, grupo)

    fig.tight_layout()
    caminho_png = os.path.join(pasta_saida, f"escalabilidade_{prefixo}.png")
    fig.savefig(caminho_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] Grafico salvo em: {caminho_png}")


def main():
    parser = argparse.ArgumentParser(
        description="Gera um grafico por dataset comparando 1 e 4 particoes."
    )
    parser.add_argument(
        "--p1",
        help="CSV da execucao com 1 particao (padrao: benchmark_antigo_*.csv mais recente).",
    )
    parser.add_argument(
        "--p4",
        default="results/benchmark.csv",
        help="CSV da execucao com 4 particoes (padrao: results/benchmark.csv).",
    )
    parser.add_argument(
        "--saida",
        default=PASTA_GRAFICOS,
        help=f"Pasta dos graficos (padrao: {PASTA_GRAFICOS}).",
    )
    args = parser.parse_args()

    caminho_p1 = args.p1 or localizar_p1_padrao()
    if caminho_p1 is None:
        raise FileNotFoundError(
            "Nao encontrei um benchmark com 1 particao. "
            "Passe o caminho com --p1 results/benchmark_antigo_<data>.csv."
        )

    print(f"[INFO] 1 partição: {caminho_p1}")
    print(f"[INFO] 4 partições: {args.p4}")

    os.makedirs(args.saida, exist_ok=True)

    df = pd.concat(
        [
            carregar_benchmark(caminho_p1, 1),
            carregar_benchmark(args.p4, 4),
        ],
        ignore_index=True,
    )

    resumo = (
        df.groupby(["prefixo_dataset", "algoritmo", "num_documentos", "particoes"])[
            "tempo_s"
        ]
        .agg(tempo_medio_s="mean", desvio_s="std", repeticoes="count")
        .reset_index()
        .sort_values(["prefixo_dataset", "algoritmo", "num_documentos", "particoes"])
    )
    resumo.to_csv(CSV_RESUMO, index=False, float_format="%.4f")
    print(f"[OK] Tabela resumo salva em: {CSV_RESUMO}")

    comparativo = montar_comparativo(resumo)

    if comparativo[COLUNAS_TEMPO[1]].isna().all():
        raise ValueError("O arquivo de 1 particao nao tem pontos em comum com o de 4 particoes.")
    if comparativo[COLUNAS_TEMPO[4]].isna().all():
        raise ValueError("O arquivo de 4 particoes nao tem pontos em comum com o de 1 particao.")

    comparativo.to_csv(CSV_COMPARATIVO, index=False, float_format="%.4f")
    print(f"[OK] Tabela comparativa salva em: {CSV_COMPARATIVO}")
    print()
    print(comparativo.round(3).to_string(index=False))
    print()

    for prefixo, grupo in comparativo.groupby("prefixo_dataset"):
        desenhar_grafico(prefixo, grupo, args.saida)


if __name__ == "__main__":
    main()
