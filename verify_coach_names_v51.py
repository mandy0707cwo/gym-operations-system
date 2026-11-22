"""v51 本機合成資料回歸；不讀取正式憑證、不連資料庫。"""
import ast
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo
from verify_termination_reversal_v37 import run

ROOT=Path(__file__).resolve().parent
sys.path.append(str(ROOT.parents[1]/'.deps_finance_v18'))
MODULES=['test_coach_names_v51','test_coach_visibility_v50','test_coach_performance_v49',
         'test_operations_management_v40','test_operations_comparison_v43','test_installment_range_v48',
         'test_workflow_v47','test_prepaid_purchase_query_v45','test_finance_date_order_v44',
         'test_confirmed_queries','test_financial_backup','test_financial_calculations','test_online_finance']

if __name__=='__main__':
    for path in [*ROOT.glob('*.py'),*(ROOT/'tests').glob('*.py')]:
        ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
    assert (ROOT/'VERSION').read_text().strip()=='v1.13.51'
    assert 'or "v1.13.51"' in (ROOT/'app.py').read_text(encoding='utf-8')
    baseline=json.loads((ROOT.parents[1]/'output/教練績效停用顯示_20261121_v1.13.50/source_manifest.json').read_text(encoding='utf-8'))
    unchanged=['coach_performance.py','coach_performance_repository.py','coach_visibility.py',
               'operations_ui.py','supabase/migrations/20261121061449_coach_performance_monthly_hours_v1_13_49.sql']
    for name in unchanged:
        assert sha256((ROOT/name).read_bytes()).hexdigest()==baseline['source_sha256'][name],name
    result=run(MODULES)
    report={'version':'v1.13.51','checked_at_taipei':datetime.now(ZoneInfo('Asia/Taipei')).isoformat(),
            'status':'local_candidate_not_deployed','production_modified':False,'database_modified':False,
            'unchanged':unchanged,'syntax_checked':True,'modules':MODULES,'result':result}
    output=ROOT.parents[1]/'output/教練績效姓名_20261122_v1.13.51'
    output.mkdir(exist_ok=True)
    (output/'驗證結果.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    raise SystemExit(not result['successful'])
