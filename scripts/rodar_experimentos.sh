#!/usr/bin/env bash
#
# Roda todos os experimentos de escalabilidade (equivalente Linux do
# scripts/rodar_experimentos.ps1):
#   2 datasets x 5 tamanhos x 2 algoritmos x 3 repeticoes = 60 execucoes
#
# Uso (na raiz do projeto):
#   ./scripts/rodar_experimentos.sh
#
# Variaveis opcionais (uteis para um teste rapido):
#   MASTER=local[4] PARTICOES=4 REPETICOES=1 DATASETS="sentiment140" \
#   TAMANHOS="10k 30k" ALGORITMOS="countvectorizer tfidf" \
#   ./scripts/rodar_experimentos.sh
#
# PARTICOES define o número de partições do RDD de documentos e o
# spark.default.parallelism. Use 1 para reproduzir a execução sequencial antiga.
#
# Antes de rodar: gerar os dados com
#   .venv/bin/python scripts/preparar_datasets.py
# Durante a execucao: nao usar o computador (o enunciado pede isolamento).
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."

MASTER="${MASTER:-local[4]}"
PARTICOES="${PARTICOES:-4}"
SAIDA="${SAIDA:-results/benchmark.csv}"
REPETICOES="${REPETICOES:-3}"
DATASETS="${DATASETS:-sentiment140 amazon_electronics}"
TAMANHOS="${TAMANHOS:-10k 30k 50k 100k 150k}"
ALGORITMOS="${ALGORITMOS:-countvectorizer tfidf}"
LOG="${LOG:-results/benchmark.log}"

if ! [[ "$PARTICOES" =~ ^[1-9][0-9]*$ ]]; then
  echo "[ERRO] PARTICOES deve ser um inteiro >= 1 (recebido: '$PARTICOES')." >&2
  exit 1
fi

read -r -a datasets <<< "$DATASETS"
read -r -a tamanhos <<< "$TAMANHOS"
read -r -a algoritmos <<< "$ALGORITMOS"

# ---------------------------------------------------------------------------
# Java: o Spark 4.1.2 e o build foram testados com Java 17/21.  O Java 24,
# que costuma ser o padrao da maquina, nao e suportado.  Se JAVA_HOME nao
# apontar para 17/21, procuramos uma instalacao conhecida.
# ---------------------------------------------------------------------------
java_major() {
  "$1" -version 2>&1 | awk -F'"' '/version/ {print $2}' | cut -d. -f1
}

if [[ -n "${JAVA_HOME:-}" && -x "$JAVA_HOME/bin/java" ]]; then
  major="$(java_major "$JAVA_HOME/bin/java" || true)"
  if [[ "$major" != "17" && "$major" != "21" ]]; then
    echo "[AVISO] JAVA_HOME aponta para Java ${major:-?}; procurando Java 17/21..."
    unset JAVA_HOME
  fi
fi

if [[ -z "${JAVA_HOME:-}" ]]; then
  for candidate in \
    /usr/lib/jvm/java-21-openjdk-amd64 \
    /usr/lib/jvm/java-17-openjdk-amd64 \
    /usr/lib/jvm/openjdk-21 \
    /usr/lib/jvm/openjdk-17; do
    if [[ -x "$candidate/bin/java" ]]; then
      export JAVA_HOME="$candidate"
      break
    fi
  done
fi

if [[ -z "${JAVA_HOME:-}" ]]; then
  echo "[ERRO] Java 17/21 nao encontrado. Defina JAVA_HOME ou instale o JDK 21." >&2
  exit 1
fi
export PATH="$JAVA_HOME/bin:$PATH"

# ---------------------------------------------------------------------------
# sbt: usa o do PATH ou o instalado pelo coursier.
# ---------------------------------------------------------------------------
if ! command -v sbt >/dev/null 2>&1; then
  export PATH="$HOME/.local/share/coursier/bin:$PATH"
fi
if ! command -v sbt >/dev/null 2>&1; then
  echo "[ERRO] sbt nao encontrado. Instale o sbt 1.11.7 ou coloque-o no PATH." >&2
  exit 1
fi

mkdir -p results
: > "$LOG"

echo "Java: $(java -version 2>&1 | head -1)"
echo "sbt:  $(command -v sbt)"
echo "Partições: $PARTICOES"
echo "CPUs: $(nproc)"
free -h

avail_kb="$(awk '/MemAvailable/ {print $2}' /proc/meminfo)"
if [[ -n "$avail_kb" ]] && (( avail_kb < 6000000 )); then
  echo "[AVISO] MemAvailable abaixo de ~6 GB; feche navegador/IDE para o heap de 4g nao swapar." >&2
fi

# ---------------------------------------------------------------------------
# Confere se os 10 CSVs existem antes de comecar.
# ---------------------------------------------------------------------------
for ds in "${datasets[@]}"; do
  for tam in "${tamanhos[@]}"; do
    arquivo="data/${ds}_${tam}.csv"
    if [[ ! -f "$arquivo" ]]; then
      echo "[ERRO] Arquivo nao encontrado: $arquivo" >&2
      echo "Rode primeiro: .venv/bin/python scripts/preparar_datasets.py" >&2
      exit 1
    fi
  done
done

# ---------------------------------------------------------------------------
# Guarda o resultado anterior, se houver.
# ---------------------------------------------------------------------------
if [[ -f "$SAIDA" ]]; then
  backup="${SAIDA%.csv}_antigo_$(date +%Y%m%d_%H%M%S).csv"
  mv "$SAIDA" "$backup"
  echo "Resultado anterior guardado em $backup"
fi

echo "Compilando o projeto..."
sbt compile

total=$(( ${#datasets[@]} * ${#tamanhos[@]} * ${#algoritmos[@]} * REPETICOES ))
contador=0

echo "=== Iniciando $total execucoes (master: $MASTER) ==="

for ds in "${datasets[@]}"; do
  for tam in "${tamanhos[@]}"; do
    arquivo="data/${ds}_${tam}.csv"
    for alg in "${algoritmos[@]}"; do
      for ((r = 1; r <= REPETICOES; r++)); do
        contador=$((contador + 1))
        echo
        echo "[$contador/$total] $alg em $arquivo (repeticao $r)"

        if ! sbt "runner/run $alg $arquivo $MASTER $SAIDA texto $PARTICOES" 2>&1 | tee -a "$LOG"; then
          echo "[ERRO] A execucao falhou. Veja $LOG." >&2
          exit 1
        fi
      done
    done
  done
done

echo
echo "=== Concluido! Resultados em $SAIDA ==="
echo "Proximo passo: .venv/bin/python scripts/gerar_graficos.py"
