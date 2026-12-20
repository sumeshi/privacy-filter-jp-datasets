# Privacy Filter JP Datasets

[English](README.md)

[Privacy Filter JP](https://github.com/sumeshi/privacy-filter-jp.cpp/tree/develop) の学習と評価に使う日本語データと、合成データの生成ツールを収録しています。

## 収録データ

| ファイル | 文書数 | 用途 |
| --- | ---: | --- |
| [train/](train/) | 9,818 | 学習用。基本例18件、氏名・住所3,000件、日付・識別番号2,000件、構造化データ4,800件 |
| [v1/development.jsonl](benchmark/v1/development.jsonl) | 52 | 開発用。敬称付きの氏名や建物名を含む住所など、96か所に注釈 |
| [v1/formats.jsonl](benchmark/v1/formats.jsonl) | 64 | 表記ゆれの確認用。電話番号などの書式が異なる例と、マスク対象のない文書を収録 |
| [v1/holdout.jsonl](benchmark/v1/holdout.jsonl) | 54 | モデル比較用。マスク対象を含む45件（98か所）と含まない9件 |
| [validation/context-v1.jsonl](validation/context-v1.jsonl) | 64 | 文脈の検証用。個人情報を含む32件（42か所）と含まない32件 |

[benchmark/v1/](benchmark/v1/) は架空の事例をもとに作成した評価セットです。`holdout` は複数のモデルの比較に使ってきた公開データです。収録した学習用9,818件と本文が一致する文書はありません。注釈部分をラベルで置き換え、数字、全角・半角、空白、英字の大小を揃えると、54件中1件が学習用と同じ文型になります。

[`sample.txt`](samples/sample.txt) はアプリに同梱する業務引継書です。[`annotations.jsonl`](samples/annotations.jsonl) には16件の注釈例があります。サンプルと[回帰テスト用の38件](tests/fixtures/regression.jsonl) は、学習用や評価用のファイル一覧から除外しています。

## Python での読み込み

[manifest.json](manifest.json) の `splits` に、リポジトリのルートを基準とした相対パスをまとめています。`train` は4ファイルのリストで、その他の項目はそれぞれ1ファイルです。次の例では Python の標準ライブラリで開発用データから注釈と該当箇所を取り出します。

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

リポジトリのルートで [uv](https://docs.astral.sh/uv/) を使って実行します。注釈の範囲とラベル、データ間の本文の重複を検証します。

```sh
uv run scripts/validate_jsonl.py
uv run scripts/validate_jsonl.py samples/annotations.jsonl tests/fixtures/regression.jsonl
uv run -m unittest discover -s tests
```

生成物は `generated/` に保存されます。以下のコマンドは開発用・モデル比較用データを再生成し、連絡記録の例を2,500件作成します。

```sh
uv run scripts/make_benchmark.py
uv run scripts/gen_synthetic_records_jp.py -n 2500 --seed 16 --out generated/records.jsonl
```

### 文脈による判定

同じ日付、姓、番号を使い、個人に関する文と一般向けの文を1組ずつ生成します。たとえば本人の予約日はマスクし、施設の休館日は残します。以下のコマンドで学習用の1,200組を `generated/context.jsonl` に出力します。

```sh
uv run scripts/gen_synthetic_records_jp.py --context -n 2400 --seed 17
```

検証用の `context` は別に書き起こした64件です。学習用の生成にも検証用の作成にも Sumi の文書や注釈は使っていません。

## 追加学習時のモデル選択

```sh
uv run --group parquet scripts/prepare_validation.py
```

検証用の270件を `generated/validation-v1.jsonl` に保存します。初回取得時に元データを `raw/validation-v1/` に保存し、入力と出力の SHA-256 を照合します。この270件は学習中のモデル選択にのみ使い、学習用データや最終評価には含めません。

- NVIDIA（Ogushi ほか）の [Nemotron-PII-Japan](https://huggingface.co/datasets/nvidia/Nemotron-PII-Japan/tree/a074898c902870f2830b521cfac8a1482515374f)（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）から、8分野の合成業務文書246件を抽出しました。マスク対象の注釈がある800字以内の文書に絞り、種類ごとに元データを6等分した各区間から1件ずつ選びました。5文字単位で比較して似た文書を除き、全43種類のうち41種類を採用しました。
- デジタル庁の [lawqa_jp](https://github.com/digital-go-jp/lawqa_jp/tree/fce599797ce9b582045a32a5710d9197e7200959)（[公共データ利用規約 第1.0版](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0)）から、Privacy Filter JP が金融商品取引法、薬機法、借地借家法の条文を8件ずつ抜粋し、個人情報を含まない例として注釈を付けました。設問と解答は使っていません。

[変換処理](scripts/prepare_validation.py)では各行に出典と利用条件を記録し、隣接する姓と名や住所の構成要素をまとめて8種類のラベルに対応付けます。対応が曖昧な範囲は `ignore_spans` に記録し、検証損失の計算から除きます。たとえば生年月日は対象に含め、個人に関する日付かどうかを判別できない一般の日付は除きます。

## 外部評価用データ

[NagaYu の Sumi](https://huggingface.co/datasets/NagaYu/sumi-ja-pii-corpus/tree/c7cc4536f00d78d00504c33ea14cc74931764014)（CC BY-SA 4.0）から業務文書 `test` 2,000件、既存の文章に架空の個人情報を挿入した `ood` 520件、マスク対象のない `negatives` 2,000件を取得します。curl を使用します。

```sh
uv run --group parquet scripts/convert_sumi.py
```

変換先は `generated/sumi/` です。本文、注釈の範囲、出典を保持し、[10種類のラベルを6種類に対応付けます](scripts/convert_sumi.py)。郵便番号と住所はそれぞれ住所として扱い、口座番号、カード番号、会員番号、マイナンバーは識別番号にまとめます。日付の対象は生年月日です。学習用データには含めません。

## 出典とライセンス

コードと同梱の合成データには [MIT ライセンス](LICENSE) が適用されます。

- 住所の生成には[日本郵便の郵便番号データ](https://www.post.japanpost.jp/zipcode/download.html) の町域名を使います。
- 固有表現の変換には Stockmark の [ner-wikipedia-dataset](https://github.com/stockmarkteam/ner-wikipedia-dataset)（CC BY-SA 3.0）を使います。

外部データとその加工結果には各提供元の利用条件が適用されます。
