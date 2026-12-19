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


# Paired examples for the optional context experiment. A value occurs once in
# a public context and once in a personal context. Do not infer labels from its shape.
CONTEXTS = {
    "private_date": (
        ["定期便の運賃改定は{}からです。", "一般向けの仕様書を{}に公開しました。",
         "資料の最終更新：{}", "地域の防災訓練は{}に行われます。",
         "【告知】{}は全館休業となります。", "新しい時刻表は{}から有効です。",
         "{}に新しい橋が開通しました。", "販売終了：{}\n在庫限りとなります。"],
        ["本人の再診予約は{}です。", "ご契約者が住所を変更したのは{}です。",
         "私が申込書を出したのは{}です。", "希望する面接日は{}です。",
         "ご本人への回答期限：{}", "{}に保護者の同意を得ました。",
         "この方は{}に入院しました。", "個人面談の希望欄に「{}」と記入済み。"]),
    "account_number": (
        ["取扱部品の型式は{}です。", "倉庫の棚札には{}と表示しています。",
         "カタログ管理用の品番：{}", "製品の外装にロット{}と印字されています。",
         "検品の際は部材コード「{}」を参照してください。"],
        ["患者の受付番号は{}です。", "契約者の登録IDは{}のままです。",
         "お客様のカードに記載の会員番号：{}", "本人確認に使った顧客コードは{}です。",
         "お問い合わせの受付番号「{}」で照会します。"]),
    "private_person": (
        ["{}商会のカタログを取り寄せました。", "工場見学の会場は{}食品株式会社です。",
         "{}文具店で封筒を購入しました。", "出荷元：株式会社{}製作所",
         "株式会社{}印刷から納品がありました。", "次の停車駅は{}台です。"],
        ["この件は{}さんに引き継ぎました。", "ご注文者は{}様です。",
         "{}氏に聞き取りを行いました。", "講師の{}先生に連絡済みです。",
         "面談相手：{}さん", "営業担当の{}と申します。"]),
}


def _context_date(rng):
    year, month, day = rng.randint(2020, 2029), rng.randint(1, 12), rng.randint(1, 28)
    return rng.choice([f"{year}年{month}月{day}日", f"{year}/{month:02d}/{day:02d}",
                       f"{year}-{month:02d}-{day:02d}", f"{month}月{day}日",
                       f"令和{year - 2018}年{month}月{day}日"])


def context_pairs(n, seed):
    if n < 2 or n % 2:
        raise ValueError("context records require a positive even count")
    rng = random.Random(seed)
    rows, seen = [], set()
    for _ in range(n * 20):
        if len(rows) == n:
            rng.shuffle(rows)
            return rows
        label = ("private_date", "account_number", "private_date", "private_person")[len(rows) // 2 % 4]
        if label == "private_date":
            value = _context_date(rng)
        elif label == "account_number":
            value = rng.choice(["", "M-", "S", "K-"]) + str(rng.randint(100000, 9999999))
        else:
            value = pv.random_person(rng, "surname")
        public, personal = CONTEXTS[label]
        context = rng.choice(["", "", "", "共有メモ\n", "【確認事項】", "お知らせです。"])
        if rng.random() < .35:
            context += rng.choice(["全店休業日", "時刻表の改定", "システム更新予定", "全社休業日"]) + "：" + _context_date(rng) + "\n"
        left, right = rng.choice(personal).split("{}")
        negative = {"text": context + rng.choice(public).format(value), "spans": []}
        positive = _build([(context + left, None), (value, label), (right, None)])
        if positive["text"] in seen or negative["text"] in seen:
            continue
        rows.extend((negative, positive))
        seen.update((negative["text"], positive["text"]))
    raise ValueError("exhausted unique context pairs")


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
    ap.add_argument("--context", action="store_true", help="generate matched personal and public contexts")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if args.out is None:
        args.out = DEFAULT_OUT.with_name("context.jsonl") if args.context else DEFAULT_OUT
    rows = context_pairs(args.n, args.seed) if args.context else generate(args.n, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=f)
