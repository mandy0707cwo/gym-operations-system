from copy import deepcopy
from datetime import date
import unittest

from member_prepaid_report import COLUMNS, period_rows, purchase_id_matches
from test_confirmed_queries import QueryUITests


START = date(2026, 12, 1)
END = date(2026, 12, 15)
PURCHASES = [{"id":"p1","member_id":"m1","purchase_date":"2026-11-01","total_amount":15840,
              "purchase_code":"20261101-001","coach_id":"c1","total_sessions":10,"course_name":"虛構課程"}]
PAYMENTS = [{"id":f"p{i}","purchase_id":"p1","paid_date":day,"amount":5280,"net_amount":net}
            for i,(day,net) in enumerate([("2026-11-30",5029),("2026-12-01",5029),("2026-12-15",5028)],1)]
USAGES = [{"id":f"u{i}","purchase_id":"p1","usage_date":day,"deducted_amount":1050,"deducted_net_amount":1000,
           "actual_usage_date":"2026-11-30","coach_id":"c1","session_seq":i}
          for i,day in enumerate(["2026-11-30","2026-12-01","2026-12-15","2026-12-16"],1)]
NAMES={"m1":"虛構會員甲"}
CODES={"p1":"20261101-001"}


class PeriodReportTests(unittest.TestCase):
    def calculate(self, tax="未稅", terms=(), **data):
        return period_rows(data.get("purchases",PURCHASES),data.get("payments",PAYMENTS),
                           data.get("usages",USAGES),terms,NAMES,CODES,
                           data.get("start",START),data.get("end",END),tax)

    def test_two_cutoffs_installment_rounding_and_posting_date(self):
        before=deepcopy((PURCHASES,PAYMENTS,USAGES))
        net=self.calculate()[0]
        gross=self.calculate("含稅")[0]
        self.assertEqual(tuple(net),COLUMNS)
        self.assertEqual(list(net.values()),["虛構會員甲","20261101-001",4029,2000,12086])
        self.assertEqual(list(gross.values())[2:],[4230,2100,12690])
        self.assertEqual((PURCHASES,PAYMENTS,USAGES),before)

    def test_refund_reversal_keeps_original_opening_but_restores_closing(self):
        term={"id":"t","purchase_id":"p1","termination_date":"2026-11-30","termination_type":"refund",
              "reversed_at":"2026-12-15T08:00:00+08:00","fee_net_amount":100,"refund_net_amount":3929}
        row=self.calculate(terms=[term])[0]
        self.assertEqual(row["期初預收金額"],0)
        self.assertEqual(row["期末預收餘額"],12086)

    def test_expired_and_corrected_posting_date(self):
        term={"id":"t","purchase_id":"p1","termination_date":"2026-11-30","correction_posted_on":"2026-12-01",
              "termination_type":"expired","recognized_net_amount":4029}
        row=self.calculate(terms=[term],payments=PAYMENTS[:1],usages=USAGES[:1])[0]
        self.assertEqual(list(row.values())[2:],[4029,0,0])

    def test_zero_balances_no_activity_omitted_and_invalid_period_rejected(self):
        self.assertEqual(self.calculate(payments=[],usages=[]),[])
        with self.assertRaisesRegex(ValueError,"開始日期"):
            self.calculate(start=END,end=START)

    def test_purchase_id_case_spacing_and_fallback(self):
        self.assertTrue(purchase_id_matches("p1",CODES," 1101-00 "))
        self.assertTrue(purchase_id_matches("AB12",{},"ab12"))
        self.assertFalse(purchase_id_matches("p1",CODES,"-002"))


class MemberReportUITests(unittest.TestCase):
    def app(self, *args, **kwargs):
        return QueryUITests.app(self,*args,**kwargs)

    def test_date_form_role_and_query(self):
        tables={"purchases":PURCHASES,"purchase_payments":PAYMENTS,"session_usages":USAGES,
                "members":[{"id":"m1","member_name":NAMES["m1"]}]}
        state=dict(general_query_main_tab="會員預收銷課總表",tables=tables)
        denied=self.app(role="coach",**state)
        self.assertEqual(list(denied.session_state["reads"]),[])
        app=self.app(**state)
        self.assertNotIn("purchase_payments",app.session_state["reads"])
        app.date_input(key="member_prepaid_start").set_value(END)
        app.date_input(key="member_prepaid_end").set_value(START)
        app.button[0].click().run()
        self.assertIn("開始日期",app.error[0].value)
        self.assertNotIn("purchase_payments",app.session_state["reads"])
        app.date_input(key="member_prepaid_start").set_value(START)
        app.date_input(key="member_prepaid_end").set_value(END)
        app.button[0].click().run()
        self.assertEqual(len(app.exception),0)
        frame=app.dataframe[0].value
        self.assertEqual(list(frame.columns),list(COLUMNS))
        self.assertEqual(frame.iloc[0].tolist(),["虛構會員甲","20261101-001",4029,2000,12086])
        app.selectbox(key="member_prepaid_tax").set_value("含稅")
        app.button[0].click().run()
        self.assertEqual(app.dataframe[0].value.iloc[0].tolist()[2:],[4230,2100,12690])

    def test_coach_search_intersects_name_and_preserves_ownership(self):
        other=dict(PURCHASES[0],id="p2",purchase_code="20261101-002",coach_id="c2")
        balances=[{"purchase_id":p["id"],"member_name":NAMES["m1"],"coach_id":p["coach_id"],
                   "total_sessions":10,"remaining_sessions":8,"status":"active","expiry_date":"2027-01-01"}
                  for p in [PURCHASES[0],other]]
        tables={"purchases":[*PURCHASES,other],"purchase_balances":balances,"session_usages":USAGES}
        for view,id_key,name_key in [
            ("會員課程查詢","member_course_purchase_id","member_course_name_filter"),
            ("銷課明細查詢","usage_detail_purchase_id","usage_detail_member"),
        ]:
            with self.subTest(view=view):
                app=self.app("coach",role="coach",coach_query_view_usage=view,tables=tables)
                self.assertEqual(app.segmented_control[0].options[1],"銷課明細查詢")
                app.text_input(key=id_key).set_value("1101-001")
                app.text_input(key=name_key).set_value("虛構會員")
                app.button[0].click().run()
                self.assertEqual(len(app.exception),0)
                self.assertEqual(set(app.dataframe[0].value["購買_ID"]),{"20261101-001"})
                app.text_input(key=id_key).set_value("20261101-002")
                app.button[0].click().run()
                self.assertEqual(len(app.dataframe),0)
                app.text_input(key=id_key).set_value("20261101-001")
                app.text_input(key=name_key).set_value("查無會員")
                app.button[0].click().run()
                self.assertEqual(len(app.dataframe),0)
