"""會員預收銷課總表的唯讀計算：依購買單與兩個截止日核算。"""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from financial_calculations import decimal_value
from finance_reporting import ledger_balance, payment_allocations, usage_net
from termination_reporting import effective_terminations


COLUMNS = ("會員", "購買_ID", "期初預收金額", "銷課金額", "期末預收餘額")
ZERO = Decimal("0")


def purchase_id_matches(purchase_id, codes, keyword):
    """搜尋畫面顯示的固定編號；缺碼時與畫面一樣使用原始 ID。"""
    return keyword.strip().casefold() in str(codes.get(purchase_id, purchase_id)).casefold()


def period_rows(purchases, payments, usages, terminations, names, codes, start, end, tax_mode):
    if start > end:
        raise ValueError("開始日期不可晚於結束日期。")
    if tax_mode not in ("未稅", "含稅"):
        raise ValueError("不支援的稅別。")
    first, last = start.isoformat(), end.isoformat()
    previous = start - timedelta(days=1)
    period_purchases = [row for row in purchases if row["purchase_date"] <= last]
    ids = {row["id"] for row in period_purchases}

    def through_end(rows, date_key):
        return [row for row in rows if row["purchase_id"] in ids and row[date_key] <= last]

    payments = through_end(payments, "paid_date")
    usages = through_end(usages, "usage_date")
    terminations = through_end(terminations, "termination_date")
    opening_terms = {x["purchase_id"]: x for x in effective_terminations(terminations, previous)}
    closing_terms = {x["purchase_id"]: x for x in effective_terminations(terminations, end)}

    def amounts(rows, date_key, amount):
        prior, current = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
        touched = set()
        for row in rows:
            target = prior if row[date_key] < first else current
            pid = row["purchase_id"]
            target[pid] += decimal_value(amount(row))
            if target is current:
                touched.add(pid)
        return prior, current, touched

    if tax_mode == "未稅":
        payments = payment_allocations(period_purchases, payments)
        payment_value = lambda row: row["_net_amount"]
        usage_value = usage_net
    else:
        payment_value = lambda row: row["amount"]
        usage_value = lambda row: row["deducted_amount"]
    paid_before, paid_now, paid_ids = amounts(payments, "paid_date", payment_value)
    used_before, used_now, used_ids = amounts(usages, "usage_date", usage_value)

    result = []
    for purchase in period_purchases:
        pid = purchase["id"]
        opening_term, closing_term = opening_terms.get(pid), closing_terms.get(pid)
        opening = ledger_balance(paid_before[pid], used_before[pid], opening_term, tax_mode)
        closing = ledger_balance(paid_before[pid] + paid_now[pid],
                                 used_before[pid] + used_now[pid], closing_term, tax_mode)
        if not (opening or closing or pid in paid_ids or pid in used_ids or opening_term != closing_term):
            continue  # 無餘額、無本期變動的歷史單據不列入總表。
        result.append(dict(zip(COLUMNS, (names.get(purchase.get("member_id"), ""),
                                        codes.get(pid, pid), opening, used_now[pid], closing))))
    return result
