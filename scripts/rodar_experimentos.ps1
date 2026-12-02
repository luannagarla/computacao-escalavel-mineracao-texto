# Roda todos os experimentos de escalabilidade:
#   2 datasets x 5 tamanhos x 2 algoritmos x 3 repeticoes = 60 execucoes
#
# Uso (no PowerShell, de qualquer pasta):
#   powershell -ExecutionPolicy Bypass -File scripts/rodar_experimentos.ps1
#
# Antes de rodar: gerar os dados com  python scripts/preparar_datasets.py
# Durante a execucao: nao usar o computador (o enunciado pede isolamento).


Set-Location (Join-Path $PSScriptRoot "..")

$MASTER     = "local[4]"               # mesmo numero de threads para os dois algoritmos
$SAIDA      = "results/benchmark.csv"
$REPETICOES = 3                        # grafico ta usando a media das repeticoes
$DATASETS   = @("sentiment140", "amazon_electronics")
$TAMANHOS   = @("10k", "30k", "50k", "100k", "150k")
$ALGORITMOS = @("countvectorizer", "tfidf")

foreach ($ds in $DATASETS) {
    foreach ($tam in $TAMANHOS) {
        $arquivoCsv = "data/${ds}_${tam}.csv"
        if (-not (Test-Path $arquivoCsv)) {
            Write-Host "[ERRO] Arquivo nao encontrado: $arquivoCsv. Rode preparar_datasets.py primeiro." -ForegroundColor Red
            exit 1
        }
    }
}

if (Test-Path $SAIDA) {
    $backup = "results/benchmark_antigo_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".csv"
    Move-Item $SAIDA $backup
    Write-Host "Resultado anterior guardado em $backup"
}

Write-Host "Compilando o projeto..." -ForegroundColor Cyan
sbt compile
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERRO] Falha ao compilar." -ForegroundColor Red
    exit 1
}

$total    = $DATASETS.Count * $TAMANHOS.Count * $ALGORITMOS.Count * $REPETICOES
$contador = 0
Write-Host "=== Iniciando $total execucoes (master: $MASTER) ===" -ForegroundColor Cyan

foreach ($ds in $DATASETS) {
    foreach ($tam in $TAMANHOS) {
        $arquivoCsv = "data/${ds}_${tam}.csv"
        foreach ($alg in $ALGORITMOS) {
            for ($r = 1; $r -le $REPETICOES; $r++) {
                $contador++
                Write-Host "`n[$contador/$total] $alg em $arquivoCsv (repeticao $r)" -ForegroundColor Green

                sbt "runner/run $alg $arquivoCsv $MASTER $SAIDA texto"

                if ($LASTEXITCODE -ne 0) {
                    Write-Host "[ERRO] A execucao falhou. Parando os experimentos." -ForegroundColor Red
                    exit 1
                }
            }
        }
    }
}

Write-Host "`n=== Concluido! Resultados em $SAIDA ===" -ForegroundColor Cyan
Write-Host "Proximo passo: python scripts/gerar_graficos.py"