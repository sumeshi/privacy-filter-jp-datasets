# Privacy Filter JP のデータセット

日本語の個人情報を検出するための合成データと生成ツールです。
テキストをマスクしたい方は [Privacy Filter JP の配布ページ](https://github.com/sumeshi/privacy-filter-jp.cpp/releases) へ。
モデルの再学習は [アプリ側の学習ガイド](https://github.com/sumeshi/privacy-filter-jp.cpp/blob/develop/docs/finetuning-jp.md) にまとめています。

## まず 1 件見てみる

各行が 1 文書の UTF-8 JSONL です。範囲は Unicode の文字数で数え、開始位置を含み、終了位置を含みません。
下の例では「山田太郎」が対象です。敬称や項目名は含めません。対象がない行は `"spans":[]` です。

```json
{"text":"担当：山田太郎さん","spans":[{"start":3,"end":7,"label":"private_person"}]}
```

[labels.json](labels.json) に氏名、住所、電話、メール、日付、URL、識別番号、秘密情報の定義と置換記号があります。

## 生成と検証

このリポジトリだけで動きます。Python 3.11 以降でルートから実行してください。
最初のコマンドで同梱の 9,800 件を確認できます。次の 2 行は追加の合成データを手元で作る例です。

```sh
uv run python scripts/validate_jsonl.py --strict-duplicates generated/*.jsonl
uv run python scripts/gen_synthetic_records_jp.py -n 2500 --seed 16 --out generated/records.jsonl
uv run python scripts/validate_jsonl.py generated/records.jsonl
```

検証では文字位置、ラベル、空白だけの範囲、重なりを調べます。
別の定義を使う場合は `--labels PATH`、評価文との重複を調べる場合は `--against PATH ...` を指定します。
自動テストは `uv run python -m unittest discover -s tests` で実行できます。

## どのファイルを使うか

| 目的 | ファイル |
|---|---|
| 同梱データを読む | [generated/](generated/) の日付・識別子、構造化項目、境界事例の 3 ファイル |
| 新しいデータを作る | [scripts/](scripts/) の `gen_synthetic_*_jp.py`。下の表から目的に合う種類を選びます |
| 値の候補を変える | [pii_values.py](scripts/pii_values.py) の人名、電話番号、各種識別子 |
| 形式を確認する | [validate_jsonl.py](scripts/validate_jsonl.py) |
| 評価データを再現する | [make_benchmark_v2.py](scripts/make_benchmark_v2.py) が `generated/benchmark/` に出力。保存先は `--outdir` で変更可能 |

| 生成スクリプトの種類 | 内容 |
|---|---|
| `person`, `boundary` | 漢字・かな・ローマ字の氏名、敬称、連名、住所の境界 |
| `phone_id`, `date_id` | 電話番号の表記ゆれ、国内の識別番号、日付 |
| `structured_pii`, `log_pii` | メール、URL、設定ファイル、認証情報。Bearer は接頭辞を含めて注釈 |
| `records`, `negative` | 引き継ぎ、折り返し連絡、領収書、誤検出しやすい型番や価格 |
| `address`, `docs` | 住所、複数の個人情報を含む業務文書。下記の外部データを使用 |

生成先の既定値は `generated/` です。同梱ファイルを置き換えたくない場合は `--out` で別名を指定してください。
境界データの生成時は `--exclude` で評価ファイルを除外できます。
`challenge2` は最終評価の集計専用です。個別の誤りの確認や調整には `eval2` を使います。

## 外部データと再配布

```sh
uv run python scripts/gen_synthetic_address_jp.py -n 4000 --seed 3
uv run python scripts/gen_synthetic_docs_jp.py -n 3000 --seed 14 --address-file generated/synthetic_address_jp.jsonl
uv run python scripts/convert_stockmark_ner.py --require-entity
```

- 日本郵便の郵便番号データから町域を利用し、番地や部屋番号は合成します。取得済みの CSV は `--ken-all` で渡せます。`docs` は `--address-file` を省くと動作確認用の小さな住所集合を使います。
- Stockmark の [ner-wikipedia-dataset](https://github.com/stockmarkteam/ner-wikipedia-dataset) は CC BY-SA 3.0 です。変換は各自の環境で行います。
- 同梱の合成 JSONL とコードは [MIT](LICENSE) です。外部データの原本、変換結果、住所とそれを使う文書は同梱していません。再配布前に各提供元の条件を確認してください。
