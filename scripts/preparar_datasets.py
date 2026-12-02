"""
Baixa e recorta os dois datasets usados nos experimentos.

  - Sentiment140 (tweets)          -> textos curtos
  - Amazon Reviews 2023 Electronics -> textos longos (titulo + review)

Gera, na pasta data/, um CSV por tamanho, com uma unica coluna "texto":
  data/sentiment140_10k.csv, data/sentiment140_30k.csv, ...
  data/amazon_electronics_10k.csv, ...

Antes de rodar, baixe pelo navegador o arquivo do Sentiment140:
  https://cs.stanford.edu/people/alecmgo/trainingandtestdata.zip
e coloque o .zip (sem descompactar) dentro da pasta data/.
(O download automatico desse arquivo falha por erro de certificado SSL
do site de Stanford; pelo navegador funciona normalmente.)

Uso (a partir da raiz do projeto):
  pip install "datasets<4" pandas matplotlib
  python scripts/preparar_datasets.py
"""

import csv
import os
import re
import zipfile

import pandas as pd
from datasets import load_dataset

OUTPUT_DIR = "data"
ZIP_SENTIMENT140 = os.path.join(OUTPUT_DIR, "trainingandtestdata.zip")
CSV_DENTRO_DO_ZIP = "training.1600000.processed.noemoticon.csv"
TAMANHOS = [10_000, 30_000, 50_000, 100_000, 150_000]
MAX_DOCS = max(TAMANHOS)


def limpar_texto(texto):
    if not isinstance(texto, str):
        return ""
    return re.sub(r"\s+", " ", texto).strip()


def coletar_em_streaming(dataset_id, config, split, campos_texto, limite):
    print(f"[INFO] Conectando a '{dataset_id}' (config={config}) em modo streaming...")

    # streaming=True: le o dataset aos poucos, sem baixar o arquivo inteiro
    # trust_remote_code=True: os dois datasets usam um script de carregamento proprio
    kwargs = {"split": split, "streaming": True, "trust_remote_code": True}
    if config:
        ds = load_dataset(dataset_id, config, **kwargs)
    else:
        ds = load_dataset(dataset_id, **kwargs)

    documentos = []
    for linha in ds:
        partes = [str(linha.get(campo, "") or "") for campo in campos_texto]
        texto = limpar_texto(" ".join(partes))

        if texto:
            documentos.append(texto)
            if len(documentos) % 25_000 == 0:
                print(f"  -> {len(documentos)} / {limite} documentos coletados...")

        if len(documentos) >= limite:
            break

    if len(documentos) < limite:
        print(f"[AVISO] '{dataset_id}' so tinha {len(documentos)} documentos validos.")

    print(f"[OK] Total coletado para '{dataset_id}': {len(documentos)} documentos.")
    return documentos


def ler_sentiment140_local(limite):
    print(f"[INFO] Lendo o Sentiment140 de '{ZIP_SENTIMENT140}'...")

    if not os.path.exists(ZIP_SENTIMENT140):
        raise FileNotFoundError(
            f"Arquivo '{ZIP_SENTIMENT140}' nao encontrado. Baixe pelo navegador: "
            "https://cs.stanford.edu/people/alecmgo/trainingandtestdata.zip "
            "e coloque o .zip na pasta data/."
        )

    with zipfile.ZipFile(ZIP_SENTIMENT140) as arquivo_zip:
        with arquivo_zip.open(CSV_DENTRO_DO_ZIP) as arquivo_csv:
            df = pd.read_csv(arquivo_csv, encoding="ISO-8859-1", header=None, usecols=[5])

    textos = df[5].apply(limpar_texto)
    textos = textos[textos != ""]

    # O arquivo original vem ordenado (primeiro so tweets negativos, depois
    # so positivos). Embaralhamos com semente fixa para misturar os dois tipos
    # e para que todo mundo gere exatamente os mesmos arquivos
    textos = textos.sample(frac=1, random_state=42)

    documentos = textos.head(limite).tolist()
    print(f"[OK] Total coletado do Sentiment140: {len(documentos)} documentos.")
    return documentos


def salvar_recortes(documentos, prefixo):
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    for tamanho in TAMANHOS:
        df = pd.DataFrame({"texto": documentos[:tamanho]})
        caminho = os.path.join(OUTPUT_DIR, f"{prefixo}_{tamanho // 1000}k.csv")
        df.to_csv(caminho, index=False, encoding="utf-8", quoting=csv.QUOTE_ALL)
        print(f"  [SALVO] {caminho} ({len(df)} linhas)")


def main():
    # textos curtos Sentiment140 (tweets), lido do .zip baixado pelo navegador
    tweets = ler_sentiment140_local(limite=MAX_DOCS)
    salvar_recortes(tweets, prefixo="sentiment140")

    print("-" * 60)

    # textos longos Amazon Reviews 2023 categoria Electronics
    reviews = coletar_em_streaming(
        dataset_id="McAuley-Lab/Amazon-Reviews-2023",
        config="raw_review_Electronics",
        split="full",
        campos_texto=["title", "text"],
        limite=MAX_DOCS,
    )
    salvar_recortes(reviews, prefixo="amazon_electronics")

    print("\n[CONCLUIDO] Os 10 arquivos CSV foram gerados na pasta 'data/'.")


if __name__ == "__main__":
    main()