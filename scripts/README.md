# Scripts de experimentos

| Script | O que faz |
|---|---|
| `preparar_datasets.py` | Baixa o Sentiment140 e o Amazon Reviews (Electronics) e gera 10 CSVs em `data/` (5 tamanhos para cada dataset) |
| `rodar_experimentos.ps1` | Roda os dois algoritmos em todos os arquivos, 3 vezes cada, e salva os tempos em `results/benchmark.csv` (Windows) |
| `rodar_experimentos.sh` | Equivalente Linux/macOS do `.ps1`; use este no Linux |
| `gerar_graficos.py` | Gera um gráfico por dataset comparando 1 e 4 partições em `results/graficos/` e as tabelas `results/resumo.csv` e `results/resumo_comparativo.csv` |

## Pré-requisitos

- Java 21, sbt 1.11.7 (ver README principal)
- Python 3.10 ou mais novo
- Bibliotecas Python (instalar uma vez):

```powershell
pip install "datasets<4" pandas matplotlib
```

A versão `datasets<4` é necessária porque os dois datasets usam scripts de
carregamento, que deixaram de ser suportados na versão 4.

## Como rodar (na raiz do projeto)

Antes do passo 1, baixe pelo navegador o arquivo do Sentiment140 e coloque-o
(sem descompactar) na pasta `data/`:
<https://cs.stanford.edu/people/alecmgo/trainingandtestdata.zip>
O download automático desse arquivo falha por um problema no certificado SSL
do site de Stanford; pelo navegador funciona normalmente.

No **Linux/macOS** (a partir da raiz do projeto):

```bash
# 1. Gerar os dados (precisa de internet; roda uma vez)
.venv/bin/python scripts/preparar_datasets.py

# 2. Rodar os experimentos (demora; não usar o computador durante)
./scripts/rodar_experimentos.sh

# 3. Gerar os gráficos
.venv/bin/python scripts/gerar_graficos.py
```

No **Windows**:

```powershell
# 1. Gerar os dados (precisa de internet; roda uma vez)
python scripts/preparar_datasets.py

# 2. Rodar os experimentos (demora; não usar o computador durante)
powershell -ExecutionPolicy Bypass -File scripts/rodar_experimentos.ps1

# 3. Gerar os gráficos
python scripts/gerar_graficos.py
```

## Gráficos comparativos

Por padrão, `gerar_graficos.py` usa `results/benchmark.csv` como a execução com
4 partições e, como execução com 1 partição, `results/benchmark_p1.csv` se ele
existir ou o `results/benchmark_antigo_*.csv` mais recente (o backup criado
antes do run paralelo). Para indicar os arquivos explicitamente:

```bash
.venv/bin/python scripts/gerar_graficos.py \
  --p1 results/benchmark_antigo_20261203_152642.csv \
  --p4 results/benchmark.csv
```

Em cada gráfico, a cor e o marcador identificam o algoritmo; a linha tracejada
representa 1 partição e a linha contínua representa 4 partições.

## Configuração dos experimentos

- **Datasets:** Sentiment140 (tweets, textos curtos) e Amazon Reviews 2023
  Electronics (título + review, textos longos).
- **Tamanhos:** 10k, 30k, 50k, 100k e 150k documentos.
- **Paralelismo:** `local[4]` (4 threads) para os dois algoritmos.
- **Memória:** `-Xmx4g` para os dois algoritmos (definido no `build.sbt`).
- **Repetições:** 3 por ponto; o gráfico mostra a média.
- **Medição:** cada execução roda em uma JVM nova. A criação da
  `SparkSession` e a leitura do CSV ficam fora do tempo medido (ver
  `runner/.../BenchmarkApp.scala`).

Os arquivos de `data/` e `results/` não são enviados ao GitHub (estão no
`.gitignore`).
