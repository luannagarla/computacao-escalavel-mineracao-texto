package br.uel.mineracao.tfidf

import org.apache.spark.{SparkConf, SparkContext}
import org.scalatest.BeforeAndAfterAll
import org.scalatest.funsuite.AnyFunSuite

// para executar os testes, rode no terminal o trecho -> sbt "testOnly br.uel.mineracao.tfidf.TfIdfAlgorithmSpec"

class TfIdfAlgorithmSpec extends AnyFunSuite with BeforeAndAfterAll {

  private var sparkContext: SparkContext = _

  override def beforeAll(): Unit = {
    val configuration = new SparkConf()
      .setMaster("local[2]")
      .setAppName("TfIdfTests")
      .set("spark.ui.enabled", "false")

    sparkContext = new SparkContext(configuration)
  }

  override def afterAll(): Unit = {
    if (sparkContext != null) {
      sparkContext.stop()
    }
  }

  test("teste com número, acentuação e caractere especial") {
    val documents = sparkContext.parallelize(
      Seq(
        (1L, "luanna é 10 !!!")
      )
    )

    val algorithm = new TfIdfAlgorithm()
    val result = algorithm.fitTransform(documents)

    println("Vocabulário: " + result.vocabulary.terms.mkString(", "))

    assert(
      result.vocabulary.terms == Vector("10", "luanna", "é")
    )
  }

  test("teste de construir o vocabulário com dois documentos e espaços em branco") {
    
    val documents = sparkContext.parallelize(
      Seq(
        (1L, "gabi e luanna      fazem a parte 01"),
        (2L, "   keila e gui fazem  a parte 02  !!! ")
      )
    )

    val algorithm = new TfIdfAlgorithm()
    val result = algorithm.fitTransform(documents)

    println("Vocabulário: " + result.vocabulary.terms.mkString(", "))

    assert(
      result.vocabulary.terms == Vector(
        "01",
        "02",
        "a",
        "e",
        "fazem",
        "gabi",
        "gui",
        "keila",
        "luanna",
        "parte"
      )
    )
  }

  test("teste com letras maiúsculas") {
    val documents = sparkContext.parallelize(
      Seq(
        (1L, "LUANNA É 10 !!!")
      )
    )

    val algorithm = new TfIdfAlgorithm()
    val result = algorithm.fitTransform(documents)

    println("Vocabulário: " + result.vocabulary.terms.mkString(", "))

    assert(
      result.vocabulary.terms == Vector("10", "luanna", "é")
    )
  }

  test("teste de cálculo de TF-IDF por documento") {
    val documents = sparkContext.parallelize(
      Seq(
        (1L, "luanna gabi luanna"),
        (2L, "keila keila luanna")
      )
    )

    val algorithm = new TfIdfAlgorithm()
    val result = algorithm.fitTransform(documents)
    val vectors = result.vectors.collect().toMap

    println("Vocabulário: " + result.vocabulary.terms.mkString(", "))

    assert(
      result.vocabulary.terms == Vector("gabi", "keila", "luanna")
    )

    // N = 2
    // gabi (idx 0): df = 1 -> idf = ln(3/2)
    // keila (idx 1): df = 1 -> idf = ln(3/2)
    // luanna (idx 2): df = 2 -> idf = ln(3/3) = 0.0
    val expectedIdfUnique = math.log(3.0 / 2.0)
    val tolerance = 1e-6

    // Doc 1: gabi (tf=1), luanna (tf=2)
    assert(vectors(1L).indices == Vector(0, 2))
    assert(math.abs(vectors(1L).values(0) - (1.0 * expectedIdfUnique)) < tolerance)
    assert(math.abs(vectors(1L).values(1) - 0.0) < tolerance)

    // Doc 2: keila (tf=2), luanna (tf=1)
    assert(vectors(2L).indices == Vector(1, 2))
    assert(math.abs(vectors(2L).values(0) - (2.0 * expectedIdfUnique)) < tolerance)
    assert(math.abs(vectors(2L).values(1) - 0.0) < tolerance)
  }

  test("teste com texto vazio e null") {
    val documents = sparkContext.parallelize(
      Seq(
        (1L, ""),
        (2L, null),
        (3L, "palavra")
      )
    )

    val algorithm = new TfIdfAlgorithm()
    val result = algorithm.fitTransform(documents)
    val vectors = result.vectors.collect().toMap

    assert(result.vocabulary.terms == Vector("palavra"))
    assert(vectors(1L).indices.isEmpty)
    assert(vectors(1L).values.isEmpty)
    assert(vectors(2L).indices.isEmpty)
    assert(vectors(2L).values.isEmpty)
    assert(vectors(3L).indices == Vector(0))
  }
}