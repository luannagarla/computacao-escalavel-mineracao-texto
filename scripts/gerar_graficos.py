"""
Le results/benchmark.csv e gera um grafico por dataset em results/graficos/,
com uma linha para cada algoritmo (eixo X = documentos, eixo Y = tempo).

Como cada ponto foi medido varias vezes, o grafico usa a media das repeticoes.
Tambem salva results/resumo.csv com media e desvio padrao (util para o relatorio).

Uso (a partir da raiz do projeto):
  python scripts/gerar_graficos.py
"""

import os

import matplotlib.pyplot as plt
import pandas as pd

CSV_RESULTADOS = "results/benchmark.csv"
CSV_RESUMO = "results/resumo.csv"
PASTA_GRAFICOS = "results/graficos"

NOMES_DATASET = {
    "sentiment140": "Sentiment140 (textos curtos - tweets)",
    "amazon_electronics": "Amazon Reviews Electronics (textos longos)",
}

NOMES_ALGORITMO = {
    "countvectorizer": "CountVectorizer",
    "tfidf": "TF-IDF",
}


def extrair_prefixo_dataset(caminho):
    # "data/sentiment140_10k.csv" -> "sentiment140"
    nome_arquivo = os.path.basename(caminho)
    return nome_arquivo.rsplit("_", 1)[0]


def main():
    if not os.path.exists(CSV_RESULTADOS):
        raise FileNotFoundError(f"Arquivo '{CSV_RESULTADOS}' nao encontrado. Rode os experimentos primeiro.")

    os.makedirs(PASTA_GRAFICOS, exist_ok=True)

    df = pd.read_csv(CSV_RESULTADOS)
    df["prefixo_dataset"] = df["dataset"].apply(extrair_prefixo_dataset)

    # Media e desvio padrao das repeticoes de cada ponto
    resumo = (
        df.groupby(["prefixo_dataset", "algoritmo", "num_documentos"])["tempo_s"]
        .agg(["mean", "std", "count"])
        .reset_index()
        .rename(columns={"mean": "tempo_medio_s", "std": "desvio_s", "count": "repeticoes"})
    )
    resumo.to_csv(CSV_RESUMO, index=False)
    print(f"[OK] Tabela resumo salva em: {CSV_RESUMO}")

    for prefixo, grupo in resumo.groupby("prefixo_dataset"):
        fig, ax = plt.subplots(figsize=(9, 5.5))

        # Guarda os pontos de cada tamanho de dataset para anotar depois de
        # desenhar todas as linhas (assim da para posicionar os rotulos em
        # funcao da altura relativa de cada valor).
        pontos_por_tamanho = {}

        for alg in ["countvectorizer", "tfidf"]:
            dados = grupo[grupo["algoritmo"] == alg].sort_values("num_documentos")
            if dados.empty:
                continue

            (linha_grafico,) = ax.plot(
                dados["num_documentos"],
                dados["tempo_medio_s"],
                marker="o",
                linewidth=2,
                label=NOMES_ALGORITMO.get(alg, alg),
            )

            for _, linha in dados.iterrows():
                pontos_por_tamanho.setdefault(linha["num_documentos"], []).append(
                    (linha["tempo_medio_s"], linha_grafico.get_color())
                )

        # Para cada tamanho, o rotulo do maior valor fica acima do ponto e o do
        # menor fica abaixo. Como as curvas sao quase coincidentes, rotulos
        # empilhados no mesmo lado acabariam sobrepostos.
        for tamanho, pontos in sorted(pontos_por_tamanho.items()):
            for indice, (tempo, cor) in enumerate(sorted(pontos, reverse=True)):
                if indice == 0:
                    deslocamento, alinhamento = 9, "bottom"
                else:
                    deslocamento, alinhamento = -9, "top"

                ax.annotate(
                    f"{tempo:.2f}s",
                    (tamanho, tempo),
                    textcoords="offset points",
                    xytext=(0, deslocamento),
                    ha="center",
                    va=alinhamento,
                    fontsize=8,
                    color=cor,
                    bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.85),
                )

        # Folga vertical para os rotulos sobre os pontos nao encostarem na borda
        # (sem passar de zero, para o eixo nao mostrar tempo negativo)
        tempos = grupo["tempo_medio_s"]
        intervalo = tempos.max() - tempos.min()
        ax.set_ylim(
            max(0, tempos.min() - 0.12 * intervalo),
            tempos.max() + 0.12 * intervalo,
        )

        # Marcas do eixo X tiradas dos proprios dados (10k, 30k)
        tamanhos = sorted(grupo["num_documentos"].unique())
        ax.set_xticks(tamanhos)
        ax.set_xticklabels([f"{t // 1000}k" for t in tamanhos])

        titulo = NOMES_DATASET.get(prefixo, prefixo)
        ax.set_title(f"Escalabilidade: CountVectorizer vs. TF-IDF\n{titulo}", fontsize=12, fontweight="bold")
        ax.set_xlabel("Quantidade de documentos")
        ax.set_ylabel("Tempo de execucao medio (segundos)")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()

        caminho_png = os.path.join(PASTA_GRAFICOS, f"escalabilidade_{prefixo}.png")
        fig.savefig(caminho_png, dpi=300, bbox_inches="tight")
        plt.close(fig)
        print(f"[OK] Grafico salvo em: {caminho_png}")


if __name__ == "__main__":
    main()