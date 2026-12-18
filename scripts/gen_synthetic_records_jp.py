#!/usr/bin/env python3
"""Fictional Japanese handovers, contact records, exports and lookalikes."""
import argparse
import json
from pathlib import Path
import random

import pii_values as pv
from gen_synthetic_docs_jp import _build

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "generated/synthetic_records_jp.jsonl"


def roster(rng):
    names = rng.sample(pv.SURNAMES, rng.randint(3, 6))
    key = rng.choice(["出席者", "同席者", "参加者", "面談担当", "出席"])
    sep = rng.choice(["、", "，", ", ", " / ", "・"])
    parts = [(rng.choice(["引継ぎメモ\n", "連絡会（敬称略）\n", ""]) + key +
              rng.choice(["：", ": ", "　"]), None)]
    for i, (name, _, _) in enumerate(names):
        if i:
            parts.append((sep, None))
        parts.append((name, "private_person"))
        if i == 0 and rng.random() < .4:
            parts.append(("（司会）", None))
    parts.extend([("\n次の確認は", None), (rng.choice(names)[0], "private_person"),
                  (rng.choice(["さんに依頼。", "氏が担当。", "様にお願いしました。"]), None)])
    return _build(parts)


def callback(rng):
    name = pv.random_person(rng, rng.choice(["surname", "kanji_space", "kanji"]))
    key = rng.choice(["電話", "電話番号", "TEL", "折り返し先", "緊急連絡先", "連絡先"])
    number = pv.random_phone_jp(rng, fmt=rng.choice(["none", "space", "zenkaku", "paren"]))
    return _build([(name, "private_person"), ("様の" + key + rng.choice(["：", " = ", ": "]), None),
                   (number, "private_phone"), (rng.choice(["\n不在時は ", "。予備の宛先は "]), None),
                   (pv.random_email(rng), "private_email"), (" へ。", None)])


def receipt(rng):
    field, kind = rng.choice([("会員番号", "member"), ("契約番号", "contract"), ("受付番号", "receipt"),
                              ("申請ID", "app"), ("顧客ID", "cust"), ("受付ID", "receipt")])
    ref = pv.random_generic_id(rng, kind)
    parts = [(rng.choice(["【照会履歴】\n", "再発行の依頼\n", "取込確認\n"]) + field +
              rng.choice(["=", ": ", "：", "　"]), None), (ref, "account_number"),
             ("\n日時：", None), (pv.random_date_jp(rng, "recent"), "private_date"),
             (f" {rng.randrange(24):02d}:{rng.randrange(60):02d} 受付済み", None)]
    if rng.random() < .5:
        parts.extend([("\n照会時に「", None), (ref, "account_number"), ("」をお伝えください。", None)])
    return _build(parts)


def config(rng):
    key = rng.choice(["X-API-Key", "client_secret", "refresh_token", "apiKey",
                      "認証トークン", "シークレットキー", "仮パスワード"])
    value = f"demo_{rng.getrandbits(64):016x}" + rng.choice(["==", "/+7", "-test", ""])
    line = rng.choice(['{{"{}": "{}","enabled":true}}', "{}={}; mode=test", "{}：{}（更新済）",
                       "{}: '{}' # temporary", "検証用の{}は「{}」です。"]).format(key, value)
    start = line.index(value)
    return _build([(line[:start], None), (value, "secret"), (line[start+len(value):], None)])


def negative(rng):
    field, unit = rng.choice([("電話番号の桁数", "桁"), ("パスワードの長さ", "文字"),
                              ("会員番号の最大長", "桁"), ("参加者数", "名"), ("電話帳の件数", "件"),
                              ("トークンの有効期間", "秒"), ("認証の再試行回数", "回")])
    prefix = rng.choice(["仕様変更", "レビュー用", "動作テスト", "上限設定"])
    text = f"{prefix}｜{field}" + rng.choice(["：", " = ", ": "]) + f"{rng.randint(1, 32)}{unit}"
    return {"text": text, "spans": []}


def generate(n, seed):
    rng = random.Random(seed)
    rows = {}
    makers = (roster, callback, receipt, config, negative)
    for _ in range(10 * n):
        if len(rows) == n:
            break
        row = makers[len(rows) % len(makers)](rng)
        rows[row["text"]] = row
    if len(rows) != n:
        raise ValueError(f"could only generate {len(rows)} distinct records")
    result = list(rows.values())
    rng.shuffle(result)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-n", type=int, default=2500)
    ap.add_argument("--seed", type=int, default=16)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    rows = generate(args.n, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=f)
