# DuckDB e Parquet: por que o mesmo filtro acha 4 ou 32 grupos?

[Read in English](README.md)

A AWS anunciou a prévia do Athena com DuckDB em 1º de dezembro de 2026. Para entender uma parte do que importa antes de medir velocidade ou custo, vamos rodar o mesmo filtro sobre duas cópias dos mesmos dados. A única mudança é a ordem em que as linhas foram gravadas. [Anúncio da AWS](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-athena-now-powered-by-duckdb/) · [Anúncio do DuckDB](https://duckdb.org/2026/12/01/duckdb-scales)

## Rode o teste

Na pasta do tutorial, instale a [versão fixada](requirements.txt) num ambiente virtual e execute o [script](check_parquet.py). Os arquivos são sintéticos e gravados em uma pasta temporária local.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python check_parquet.py
```

O script gera 65.536 linhas, com 8.192 para cada mês de 0 a 7, e grava arquivos Parquet com grupos de 2.048 linhas. A ordem por `id` mantém cada mês junto. A ordem por `id % 8192, id` intercala uma linha de cada mês. `WHERE mes = 3` devolve os mesmos 8.192 IDs nos dois arquivos.

| Arquivo | Linhas retornadas | Grupos no arquivo | Grupos candidatos |
| --- | ---: | ---: | ---: |
| Meses agrupados | 8.192 | 32 | 4 |
| Meses intercalados | 8.192 | 32 | 32 |

Um grupo é candidato quando `3` está entre o menor e o maior `mes` do grupo. No arquivo ordenado, apenas os quatro grupos do mês 3 passam por essa checagem. No intercalado, todos os grupos têm mínimo 0 e máximo 7. O DuckDB pode usar essas estatísticas para pular grupos fora do intervalo ao ler Parquet. [Documentação de Parquet](https://duckdb.org/docs/data/parquet)

O ensaio conta os grupos que os metadados permitem descartar para esse filtro. Uma comparação no Athena ainda precisaria medir bytes lidos, tempo e custo em arquivos e consultas representativos. Se você costuma filtrar por data, compare as estatísticas antes de testar uma mudança no layout dos dados.
