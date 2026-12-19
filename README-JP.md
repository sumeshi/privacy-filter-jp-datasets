# Privacy Filter JP Datasets

[English](README.md)

[Privacy Filter JP](https://github.com/sumeshi/privacy-filter-jp.cpp/tree/develop) の学習と評価に使う日本語データと、合成データの生成ツールを収録しています。

## 収録データ

| ファイル | 文書数 | 用途 |
| --- | ---: | --- |
| [train/](train/) | 9,818 | 学習用。基本例18件、氏名・住所3,000件、日付・識別番号2,000件、構造化データ4,800件 |
| [v1/development.jsonl](benchmark/v1/development.jsonl) | 52 | 開発用。敬称付きの氏名や建物名を含む住所など、96か所に注釈 |
| [v1/formats.jsonl](benchmark/v1/formats.jsonl) | 64 | 表記ゆれの確認用。電話番号などの書式が異なる例と、マスク対象のない文書を収録 |
| [v1/holdout.jsonl](benchmark/v1/holdout.jsonl) | 54 | 最終評価用。マスク対象を含む45件（98か所）と含まない9件 |

[benchmark/v1/](benchmark/v1/) の3ファイルが評価セットの第1版です。評価用の文書は架空の事例をもとに人手で作成しました。誤りの分析には開発用と表記ゆれ確認用のデータを使い、最終評価ではモデルと設定を確定してから集計します。

[`sample.txt`](samples/sample.txt) はアプリに同梱する業務引継書です。[`annotations.jsonl`](samples/annotations.jsonl) には16件の注釈例があります。サンプルと[回帰テスト用の38件](tests/fixtures/regression.jsonl) は、学習用や評価用のファイル一覧から除外しています。

## Python での読み込み

[manifest.json](manifest.json) の `splits` に、リポジトリのルートを基準とした相対パスをまとめています。`train` は4ファイルのリストで、`development`、`formats`、`holdout` はそれぞれ1ファイルです。次の例では Python の標準ライブラリで開発用データから注釈と該当箇所を取り出します。

```python
import json
from pathlib import Path

splits = json.loads(Path("manifest.json").read_text(encoding="utf-8"))["splits"]
with Path(splits["development"]).open(encoding="utf-8") as source:
    document = json.loads(next(source))
    for span in document["spans"]:
        print(span["label"], document["text"][span["start"]:span["end"]])
```

## データ形式

UTF-8 の JSONL 形式で、1行に1文書を記録します。`start` と `end` は `text` の先頭を0とする Unicode コードポイント単位の位置です。範囲には `start` を含み、`end` は含みません。マスク対象がない場合は `spans` を空配列にします。

```json
{"text":"担当：山田太郎さん","spans":[{"start":3,"end":7,"label":"private_person"}]}
```

[labels.json](labels.json) に氏名、住所、電話番号、メールアドレス、日付、URL、識別番号、認証情報の8種類のラベルと置換記号を定義しています。氏名には役職や敬称を含めません。公的な識別番号と顧客番号には共通の `account_number` を使います。

## 検証と生成

Python 3.11 以上と [uv](https://docs.astral.sh/uv/) を使い、リポジトリのルートで実行します。

```sh
uv run python scripts/validate_jsonl.py
uv run python scripts/validate_jsonl.py samples/annotations.jsonl tests/fixtures/regression.jsonl
uv run python -m unittest discover -s tests
```

生成物は `generated/` に保存され、同梱データには影響しません。次のコマンドで開発用と最終評価用のデータを `generated/benchmark/v1/` に再生成し、連絡記録の例を `generated/records.jsonl` に2,500件出力します。

```sh
uv run python scripts/make_benchmark.py
uv run python scripts/gen_synthetic_records_jp.py -n 2500 --seed 16 --out generated/records.jsonl
```

## 出典とライセンス

コードと同梱の合成データには [MIT ライセンス](LICENSE) が適用されます。

- 住所の生成には[日本郵便の郵便番号データ](https://www.post.japanpost.jp/zipcode/download.html) の町域名を使います。
- 固有表現の変換には Stockmark の [ner-wikipedia-dataset](https://github.com/stockmarkteam/ner-wikipedia-dataset)（CC BY-SA 3.0）を使います。

外部データとその加工結果には各提供元の利用条件が適用されます。
