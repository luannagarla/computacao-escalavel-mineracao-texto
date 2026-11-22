package br.uel.mineracao.tfidf

import br.uel.escalavel.TextMiningAlgorithm
import br.uel.escalavel.model.{Vocabulary, SparseVector, VectorizationResult}
import org.apache.spark.rdd.RDD

/** Implementação do TF-IDF sobre RDDs.
  *
  * Requisitos do contrato:
  *   - calcular a frequência do termo e o inverso da frequência nos documentos usando
  *     transformações/actions de RDD;
  *   - construir um único vocabulário para o corpus;
  *   - devolver um [[br.uel.escalavel.model.SparseVector]] por documento, com os índices do
  *     vocabulário e os pesos como `Double`.
  */
final class TfIdfAlgorithm extends TextMiningAlgorithm with Serializable {

  override val name: String = "TF-IDF"

  // Mesma tokenizacao do Count Vectorizer
  def tokenize(text: String): Seq[String] = {
    Option(text)
      .getOrElse("")
      .toLowerCase
      .split("[^\\p{L}\\p{N}]+")
      .filter(_.nonEmpty)
      .toSeq
  }

  override def fitTransform(documents: RDD[(Long, String)]): VectorizationResult = {

    // Primeiro criamos um RDD com ((id_documento, palavra), 1). A tupla (id_document, palavra) é a chave
    // faremos redução para conseguir TF
    val tokens: RDD[((Long, String), Int)] = documents.flatMap { case (docId, text) =>
      tokenize(text).map(word => ((docId, word), 1))
    }

    // O TF é simplesmente a redução por chave: resulta na ocorrencia de uma palavra em cada documento
    // Aplicamos cache pois usamos TF para calcular DF e, mais tarde, para os vetores. Isso evita um novo shuffle.
    val tf = tokens.reduceByKey(_ + _).cache()

    // DF transforma o TF em tuplas (palavra, 1) por cada documento, e então reduz somando por palavra.
    // Temos, então, a document frequency, RDD do tipo (palavra, DF)
    val df = tf.map { case ((docId, word), count) => (word, 1) }.reduceByKey(_ + _)

    // n = Quantidade de documentos
    val n = documents.count()

    val dfMap = df.collectAsMap()

    // transformamos DF em IDF, usando a formula que evita divisoes por zero:
    // IDF = ln((1+n) / (1 + df))
    // Ao final, temos um mapa (palavra -> IDF)
    val idfByTerm = dfMap.map { case (word, dfValue) =>
      word -> math.log((n.toDouble + 1.0) / (dfValue.toDouble + 1.0))
    }

    // Aqui, preparamos o vocabulário global do algoritmo, que será utilizado para criar os sparse vectos.
    // vocab simplesmente pega todas as chaves (palavras) do dfMap, transforma num vetor, ordena alfabeticamente
    val vocab = dfMap.keys.toVector.sorted
    // criamos um map (palavra -> indice), necessário para o sparse vector
    val vocabIndex = vocab.zipWithIndex.toMap
    // instanciamos o objeto vocabulario, definido no modulo shared, que contém todos os termos e um parametro size = tamanho do vocabulario
    val vocabulary = Vocabulary(vocab)

    // O vocabulário e o IDF serão utilizados por cada worker node para cálculo do TF-IDF. Para otimizar
    // a transferência de dados e uso de memória local de cada worker, criamos um Broadcast desses valores.
    val vocabBC = documents.sparkContext.broadcast(vocabIndex)
    val idfBC = documents.sparkContext.broadcast(idfByTerm)

    // Criamos o RDD de (id_documento, (indice_sparse_vector, valor_tf_idf))...
    val weighted = tf.map { case ((docId, term), tfValue) =>
      (docId, (vocabBC.value(term), tfValue.toDouble * idfBC.value(term)))
    }

    // ...e criamos o sparse vector agrupando por id_documento. Isso transforma
    // os valores, que sao tuplas de (indice, tf-idf) em um iterável.
    val vectorsByDoc = weighted.groupByKey().mapValues { entries =>
      // transformamos o iterável em sequencia, ordenando por índice...
      val sorted = entries.toSeq.sortBy(_._1)
      // e criamos nosso sparse vector, que precisa de duas sequencias: a de índices e a de valores tf_idf
      SparseVector(sorted.map(_._1).toIndexedSeq, sorted.map(_._2).toIndexedSeq)
    }
    // Ao final, temos um RDD[(docId, SparseVector)]

    // Agora, para finalizar, precisamos apenas garantir que documentos sem texto não
    // tenham sido excluídos. Pra isso, vamos fazer um left outer join com os documentos,
    // gerando um RDD[(Long, (String, Option[SparseVector]))]
    val allVectors = documents
      .leftOuterJoin(vectorsByDoc)
      // e mapear com getOrElse para que os documentos que não tem vetor tenham um vetor vazio
      .map { case (docId, (_, maybeVector)) =>
        (docId, maybeVector.getOrElse(SparseVector(IndexedSeq.empty, IndexedSeq.empty)))
      }

    VectorizationResult(vocabulary, allVectors)
  }
}
