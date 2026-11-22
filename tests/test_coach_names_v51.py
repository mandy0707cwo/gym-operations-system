"""姓名顯示不改財務值、權限或 ID；全部虛構資料。"""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from coach_performance_ui import coach_label, performance_chart
from coach_performance import CoachPerformance, hours_changes
from test_coach_visibility_v50 import UITests, sample, START, END


class NamesTests(unittest.TestCase):
    def test_label_never_includes_account(self):
        self.assertEqual(coach_label({'username':'smc001','display_name':'黃友宏'}),'黃友宏')
        self.assertEqual(coach_label({'username':'smc001','display_name':' 黃友宏 ','active':False}),'黃友宏（已停用）')
        for value in [None,'','  ']:
            self.assertEqual(coach_label({'username':'smc001','display_name':value}),'未命名教練')

    def test_names_do_not_change_source_or_totals(self):
        data=sample(); before=deepcopy(data)
        engine=CoachPerformance(data,START,END)
        totals={c['id']:engine.totals(c['id']) for c in engine.coaches}
        for c in engine.coaches: coach_label(c)
        self.assertEqual(data,before)
        self.assertEqual(totals,{c['id']:engine.totals(c['id']) for c in engine.coaches})

    def test_duplicate_names_get_separate_bars_and_name_only_tooltip(self):
        rows=[{'教練':'同名教練','value':100},{'教練':'同名教練','value':200}]
        spec=performance_chart(rows,'教練','成交金額','value','money','測試').to_dict()
        x=spec['encoding']['x']
        self.assertEqual(x['field'],'_coach_slot')
        self.assertEqual(x['sort'],['0','1'])
        self.assertEqual(x['title'],'教練')
        self.assertIn('labelExpr',x['axis'])
        self.assertEqual(spec['encoding']['tooltip'][0]['field'],'教練')
        data=next(iter(spec['datasets'].values()))
        self.assertEqual([r['數值'] for r in data],[100,200])
        self.assertEqual([r['教練'] for r in data],['同名教練','同名教練'])

    def test_unique_names_and_month_trend_unchanged(self):
        rows=[{'教練':'甲','value':1},{'教練':'乙','value':2}]
        spec=performance_chart(rows,'教練','工時','value','hours','測試').to_dict()
        self.assertEqual(spec['encoding']['x']['sort'],['甲','乙'])
        spec=performance_chart([{'月份':'2026-11','value':1}],'月份','工時','value','hours','甲',trend=True).to_dict()
        self.assertEqual(spec['encoding']['x']['field'],'月份')

    def test_same_names_keep_distinct_work_hour_ids(self):
        coaches=[{'id':'c1','username':'smc001','display_name':'同名教練'},
                 {'id':'c2','username':'smc002','display_name':'同名教練'}]
        edits=[{'coach_id':'c1','hours':100},{'coach_id':'c2','hours':150}]
        changes=hours_changes(START,coaches,[],edits)
        self.assertEqual([(r['coach_id'],r['minutes']) for r in changes],[('c1',6000),('c2',9000)])


class NameUITests(UITests):
    def test_work_hours_editor_names_only(self):
        import coach_performance_ui as ui
        original=ui.st.expander
        def expanded(label,*args,**kwargs):
            if kwargs.get('key')=='performance_hours_panel':kwargs['expanded']=True
            return original(label,*args,**kwargs)
        with patch.object(ui.st,'expander',expanded):
            app=self.app()
            next(x for x in app.selectbox if x.label=='工時月份').set_value(10)
            next(b for b in app.button if b.label=='載入／重新載入工時').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        frames=[f.value for f in app.dataframe if '教練' in f.value]
        self.assertTrue(frames)
        self.assertEqual(frames[0]['教練'].tolist(),['停用有績效（已停用）','啟用無資料'])
        self.assertNotIn('save_coach_monthly_work_hours',app.session_state['reads'])


if __name__=='__main__': unittest.main()
