package br.uel.escalavel.runner

import br.uel.escalavel.TextMiningAlgorithm
import br.uel.escalavel.countvectorizer.CountVectorizerAlgorithm
import br.uel.escalavel.io.CsvDocumentReader
import br.uel.escalavel.spark.SparkSessionFactory
import br.uel.mineracao.tfidf.TfIdfAlgorithm

import java.nio.charset.StandardCharsets
import java.nio.file.{Files, Paths, StandardOpenOption}
import java.util.Locale

/**
 * Ponto de entrada único dos experimentos de escalabilidade.
 *
 * Uso via sbt:
 *   sbt "runner/run <algoritmo> <caminho_csv> [master] [arquivo_saida] [coluna_texto] [particoes]"
 *
 * Exemplos:
 *   sbt "runner/run tfidf data/dataset1_10k.csv local[4] results/resultados.csv texto 4"
 *   sbt "runner/run countvectorizer data/dataset1_10k.csv local[4] results/resultados.csv texto 4"
 */
object BenchmarkApp {

  def main(args: Array[String]): Unit = {
    if (args.length < 2) {
      System.err.println(
        "Uso: BenchmarkApp <algoritmo: countvectorizer|tfidf> <caminho_csv> [master=local[*]] [arquivo_saida=results/benchmark.csv] [coluna_texto=texto] [particoes=1]"
      )
      sys.exit(1)
    }

    val algorithmName = args(0).trim.toLowerCase(Locale.ROOT)
    val csvPath       = args(1).trim
    val master        = if (args.length >= 3 && args(2).trim.nonEmpty) args(2).trim else "local[*]"
    val outputPath    = if (args.length >= 4 && args(3).trim.nonEmpty) args(3).trim else "results/benchmark.csv"
    val textColumn    = if (args.length >= 5 && args(4).trim.nonEmpty) args(4).trim else CsvDocumentReader.DefaultTextColumn
    val partitions    = if (args.length >= 6 && args(5).trim.nonEmpty) {
      val parsed = args(5).trim.toInt
      require(parsed >= 1, s"Número de partições inválido: $parsed")
      parsed
    } else {
      1
    }

    val algorithm: TextMiningAlgorithm = algorithmName match {
      case "countvectorizer" | "cv" => new CountVectorizerAlgorithm()
      case "tfidf" | "tf-idf"       => new TfIdfAlgorithm()
      case other =>
        throw new IllegalArgumentException(
          s"Algoritmo desconhecido: '$other'. Use 'countvectorizer' ou 'tfidf'."
        )
    }

    // Com mais de uma partição, o defaultPartitioner do Spark também precisa
    // saber quantas partições usar nos shuffles. Sem essa configuração, o modo
    // local mantém os shuffles em uma partição mesmo com N threads disponíveis.
    val sparkConfig = Map("spark.ui.enabled" -> "false") ++
      (if (partitions > 1) Map("spark.default.parallelism" -> partitions.toString) else Map.empty[String, String])

    // 1. Cria a SparkSession ANTES de qualquer medição
    val spark = SparkSessionFactory.local(
      appName = s"benchmark-${algorithm.name}",
      master = master,
      config = sparkConfig
    )

    try {
      // 2. Lê os documentos e materializa o RDD na memória antes de ligar o cronômetro.
      // O repartition também fica fora do cronômetro: ele só prepara a entrada.
      val baseDocuments = CsvDocumentReader
        .readDocuments(spark, csvPath, textColumn = textColumn)

      val documents =
        (if (partitions > 1) baseDocuments.repartition(partitions) else baseDocuments).cache()

      val totalDocs = documents.count()
      println(s"[INFO] Base '$csvPath' carregada com $totalDocs documentos " +
        s"(${documents.getNumPartitions} partições, master: $master).")

      // 3. Inicia o cronômetro, executa fitTransform e força materialização dos vetores
      val startTimeNs = System.nanoTime()
      val result      = algorithm.fitTransform(documents)
      val totalVecs   = result.vectors.count()
      val endTimeNs   = System.nanoTime()

      val elapsedMs  = (endTimeNs - startTimeNs) / 1_000_000.0
      val elapsedSec = elapsedMs / 1000.0
      val vocabSize  = result.vocabulary.size

      println(f"[RESULTADO] Algoritmo: ${algorithm.name} | Docs: $totalVecs | Vocabulário: $vocabSize | Tempo: $elapsedMs%.2f ms ($elapsedSec%.3f s)")

      // 4. Salva o resultado no CSV de saída (criando o cabeçalho se o arquivo ainda não existir)
      appendResultCsv(
        outputPath = outputPath,
        algorithm = algorithmName,
        dataset = csvPath,
        master = master,
        numDocs = totalVecs,
        vocabSize = vocabSize,
        elapsedMs = elapsedMs,
        elapsedSec = elapsedSec
      )

      documents.unpersist()
    } finally {
      // 5. Encerra a sessão do Spark
      spark.stop()
    }
  }

  private def appendResultCsv(
      outputPath: String,
      algorithm: String,
      dataset: String,
      master: String,
      numDocs: Long,
      vocabSize: Int,
      elapsedMs: Double,
      elapsedSec: Double
  ): Unit = {
    val path = Paths.get(outputPath)
    Option(path.getParent).foreach(parent => Files.createDirectories(parent))

    val fileExists = Files.exists(path)
    val header     = "algoritmo,dataset,master,num_documentos,tamanho_vocabulario,tempo_ms,tempo_s\n"
    val line       = String.format(
      Locale.US,
      "%s,%s,%s,%d,%d,%.2f,%.4f%n",
      algorithm,
      dataset,
      master,
      java.lang.Long.valueOf(numDocs),
      java.lang.Integer.valueOf(vocabSize),
      java.lang.Double.valueOf(elapsedMs),
      java.lang.Double.valueOf(elapsedSec)
    )

    if (!fileExists) {
      Files.write(
        path,
        (header + line).getBytes(StandardCharsets.UTF_8),
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND
      )
    } else {
      Files.write(
        path,
        line.getBytes(StandardCharsets.UTF_8),
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND
      )
    }
  }
}