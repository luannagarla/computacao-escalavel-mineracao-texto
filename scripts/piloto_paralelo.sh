#!/usr/bin/env bash
#
# Piloto A/B de paralelismo: 1 partição (sequencial) x 4 partições.
#
# Roda pontos representativos em 150k e um ponto pequeno para medir o custo
# de reparticionar dados pequenos. A ordem é intercalada (1, 4, 1, 4...) para
# que variações da máquina afetem os dois modos de forma parecida.
#
# Uso (na raiz do projeto, com a máquina ociosa):
#   ./scripts/piloto_paralelo.sh
#
# Saídas:
#   results/piloto_p1.csv   (1 partição)
#   results/piloto_p4.csv   (4 partições)
#   results/piloto_paralelo.log
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."

SAIDA_P1="${SAIDA_P1:-results/piloto_p1.csv}"
SAIDA_P4="${SAIDA_P4:-results/piloto_p4.csv}"
LOG="${LOG:-results/piloto_paralelo.log}"
REPS_AMAZON="${REPS_AMAZON:-2}"
REPS_SENTIMENT="${REPS_SENTIMENT:-1}"

# ---------------------------------------------------------------------------
# Java: o Spark 4.1.2 não roda no Java 24, que costuma ser o padrão.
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
  echo "[ERRO] Java 17/21 não encontrado. Defina JAVA_HOME ou instale o JDK 21." >&2
  exit 1
fi
export PATH="$JAVA_HOME/bin:$HOME/.local/share/coursier/bin:$PATH"

if ! command -v sbt >/dev/null 2>&1; then
  echo "[ERRO] sbt não encontrado. Instale o sbt 1.11.7 ou coloque-o no PATH." >&2
  exit 1
fi

mkdir -p results
rm -f "$SAIDA_P1" "$SAIDA_P4"
: > "$LOG"

echo "Java: $(java -version 2>&1 | head -1)"
echo "sbt:  $(command -v sbt)"
echo "CPUs: $(nproc)"
free -h
uptime
echo

run() {
  local alg="$1"
  local csv="$2"
  local p="$3"
  local out

  if [[ "$p" == "1" ]]; then
    out="$SAIDA_P1"
  else
    out="$SAIDA_P4"
  fi

  echo
  echo ">>> $alg | $(basename "$csv") | particoes=$p | saida=$out"
  sbt -batch "runner/run $alg $csv local[4] $out texto $p" 2>&1 | tee -a "$LOG"
}

echo "=== Amazon 150k (2 repeticoes por modo) ==="
for ((r = 1; r <= REPS_AMAZON; r++)); do
  echo
  echo "--- repeticao $r/$REPS_AMAZON ---"
  for p in 1 4; do
    for alg in countvectorizer tfidf; do
      run "$alg" "data/amazon_electronics_150k.csv" "$p"
    done
  done
done

echo
echo "=== Sentiment140 150k (1 repeticao por modo) ==="
for ((r = 1; r <= REPS_SENTIMENT; r++)); do
  echo
  echo "--- repeticao $r/$REPS_SENTIMENT ---"
  for p in 1 4; do
    for alg in countvectorizer tfidf; do
      run "$alg" "data/sentiment140_150k.csv" "$p"
    done
  done
done

echo
echo "=== Sentiment140 10k (overhead de particionamento) ==="
for p in 1 4; do
  run countvectorizer "data/sentiment140_10k.csv" "$p"
done

echo
echo "=== Piloto concluído ==="
echo "Sequencial: $SAIDA_P1"
echo "Paralelo:   $SAIDA_P4"
echo "Log:        $LOG"
