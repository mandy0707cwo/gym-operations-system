"""固定 v50 為來源，只打包明確修改；不打包憑證、正式資料或本機備份。"""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parents[1]/'output/教練績效停用顯示_20261121_v1.13.50'
OUT=ROOT.parents[1]/'output/教練績效姓名_20261122_v1.13.51'
CHANGED=['VERSION','app.py','coach_performance_ui.py','performance_demo.py',
         'tests/test_coach_visibility_v50.py','CHANGELOG.md','SYSTEM_DOCUMENTATION.md','README.md']
ADDED=['tests/test_coach_names_v51.py','verify_coach_names_v51.py','package_coach_names_v51.py','UPGRADE_v1.13.51.md']

if __name__=='__main__':
    result=json.loads((OUT/'驗證結果.json').read_text(encoding='utf-8'))
    assert result['result']['successful']
    baseline=json.loads((BASE/'source_manifest.json').read_text(encoding='utf-8'))
    archive=BASE/baseline['archive']
    assert sha256(archive.read_bytes()).hexdigest()==baseline['archive_sha256']
    with ZipFile(archive) as z: files={n:z.read(n) for n in z.namelist()}
    original=files['app.py'].decode('utf-8-sig').replace('\r\n','\n')
    assert (ROOT/'app.py').read_text(encoding='utf-8-sig')==original.replace('or "v1.13.50"','or "v1.13.51"')
    before={n:sha256(files[n]).hexdigest() if n in files else None for n in CHANGED+ADDED}
    for name in CHANGED+ADDED:files[name]=(ROOT/name).read_bytes()
    archive=OUT/'gym-operations-system_v1.13.51_local_candidate.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED) as z:
        for name,value in sorted(files.items()):z.writestr(name,value)
    payload=OUT/'local_app_patch_v1.13.51.zip'
    with ZipFile(payload,'w',ZIP_DEFLATED) as z:
        for name in CHANGED+ADDED:z.writestr(name,files[name])
    report={'version':'v1.13.51','status':'local_candidate_not_deployed','cloud_modified':False,
       'archive':archive.name,'archive_sha256':sha256(archive.read_bytes()).hexdigest(),
       'payload':payload.name,'payload_sha256':sha256(payload.read_bytes()).hexdigest(),
       'files':{n:{'before':before[n],'after':sha256(files[n]).hexdigest()} for n in CHANGED+ADDED},
       'source_files':len(files),'database_migration_required':False,
       'source_sha256':{n:sha256(v).hexdigest() for n,v in sorted(files.items())}}
    compose=Path('C:/GymSystem/supabase/docker-compose.app.yml').read_bytes()
    assert compose.count(b'gym-operations:onprem-v1.13.50')==1
    report['compose_app_before_sha256']=sha256(compose).hexdigest()
    (OUT/'source_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_sha256','files')},ensure_ascii=False))
