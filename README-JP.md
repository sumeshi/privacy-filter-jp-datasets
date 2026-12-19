# Privacy Filter JP Datasets

[English](README.md)

[Privacy Filter JP](https://github.com/sumeshi/privacy-filter-jp.cpp/tree/develop) の日本語学習データ、評価セット、文書生成ツールを収録しています。個人情報と認証情報を8種類のラベルで記録しています。

## 収録データ

| パス | 文書数 | 用途 |
| --- | ---: | --- |
| [generated/](generated/) | 9,800 | 氏名・住所の境界（3,000件）、日付・識別番号（2,000件）、構造化項目（4,800件）の合成学習データ |
| [benchmark/train.jsonl](benchmark/train.jsonl) | 18 | 追加の学習例 |
| [benchmark/eval2.jsonl](benchmark/eval2.jsonl) | 52 | 開発用。役職に隣接する氏名、郵便番号を含む住所、複数行の記録など96箇所 |
| [benchmark/formats.jsonl](benchmark/formats.jsonl) | 64 | 開発用。表記ゆれや電話番号の各種書式など73箇所。個人情報を含まない文書も収録 |
| [benchmark/challenge2.jsonl](benchmark/challenge2.jsonl) | 54 | 最終評価用。対象を含む45文書に98箇所、対象を含まない文書が9件 |
| `benchmark/eval.jsonl`、`benchmark/challenge.jsonl` | 18、20 | 回帰テスト用。学習データと一部の文型が重複する旧版 |

第2版の評価セットは、架空の日本語文書を人手で作成したものです。誤りの分析には `eval2` と `formats` を使います。`challenge2` はモデルとしきい値を確定した後の集計に使います。

[`samples/sample.txt`](samples/sample.txt) は配布パッケージに同梱する業務引継書です。[`samples/jp_sample.jsonl`](samples/jp_sample.jsonl) は学習用と旧評価用のデータから抜粋した16件の注釈例です。いずれも独立した評価には使いません。

## 注釈形式

UTF-8 の JSONL で1行が1文書です。`text` の先頭を0として Unicode コードポイント単位で数え、`start` を含み `end` を含まない範囲を記録します。範囲は互いに重なりません。対象がない場合は `spans` を空配列にします。

```json
{"text":"担当：山田太郎さん","spans":[{"start":3,"end":7,"label":"private_person"}]}
```

[labels.json](labels.json) に氏名、住所、電話番号、メールアドレス、日付、URL、識別番号、秘密情報の定義と置換記号があります。氏名には役職や敬称を含めません。公的な識別番号と顧客番号には共通の `account_number` を使います。

## 再現手順

[生成ツール](scripts/) は Python 3.11 以降に対応しています。以下のコマンドで収録データを検証し、第2版の評価セットを `generated/benchmark/` に再生成します。連絡記録の追加生成では乱数シードを固定して2,500件を作ります。

```sh
uv run python scripts/validate_jsonl.py benchmark/*.jsonl samples/*.jsonl
uv run python scripts/validate_jsonl.py --strict-duplicates generated/synthetic_*.jsonl --against benchmark/*.jsonl
uv run python scripts/make_benchmark_v2.py
uv run python scripts/gen_synthetic_records_jp.py -n 2500 --seed 16 --out generated/records.jsonl
uv run python -m unittest discover -s tests
```

[学習スクリプト](https://github.com/sumeshi/privacy-filter-jp.cpp/blob/develop/scripts/train_jp.py) は追加文書を生成し、本文の重複を検査した上で、評価セットと同じ文型を学習から除外します。

## 出典とライセンス

コードと同梱の合成データには [MIT ライセンス](LICENSE) が適用されます。住所の生成には[日本郵便の郵便番号データ](https://www.post.japanpost.jp/zipcode/download.html) の町域名を利用します。Stockmark の変換ツールは [ner-wikipedia-dataset](https://github.com/stockmarkteam/ner-wikipedia-dataset)（CC BY-SA 3.0）を読み込みます。これらの外部データと派生ファイルは利用者の環境で生成し、各提供元の条件に従って扱います。
