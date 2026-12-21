"""Validate the running demo and package only distributable course files."""
import json,csv,pathlib,zipfile,xml.etree.ElementTree as ET
from client import admin,Client
from local import secret,sql
P=pathlib.Path
reports=P('reports')
r=json.loads((reports/'acceptance.json').read_text('utf8'))
assert list(r['results'])==[f'U{i:02}' for i in range(1,10)]
assert admin().call('me')['role']=='ADMIN'
assert Client().login('reader1',secret['demo']).call('me')['role']=='READER'
with zipfile.ZipFile(next(reports.glob('*.docx'))) as z:
    assert z.testzip() is None
    for name in z.namelist():
        if name.endswith(('.xml','.rels')):ET.fromstring(z.read(name))
with next(reports.glob('*.csv')).open(encoding='utf-8-sig') as f:
    dictionary=list(csv.reader(f))
assert len(dictionary)-1==int(sql('select count(*) from information_schema.columns where table_schema=database()'))
u=r['results']['U08']
print('rows:',u['借阅记录'],'max milliseconds:',{k:max(v) for k,v in u['毫秒'].items()})
rows=['# 课程设计交付与验收记录','','版本 1.0。验收时间 '+r['time']+'。测试库与演示库分开。','','|用例|关联需求|结果与证据|','|---|---|---|']
mapping=['F01 / N1','F02 / R5、R6','F03 / R5、R6','F04 / R5','F05 / R1、N2','F06、F07 / R2、R3、N2','F07 / R4、R6、N1','R6 / N3','F01—F07 / N4']
for i,(key,v) in enumerate(r['results'].items()):
    desc=v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)
    if key=='U08':desc=f"{u['借阅记录']} 张借阅单。两项首 20 条分页查询各测 10 次，最大耗时分别为 "+'、'.join(str(max(x)) for x in u['毫秒'].values())+' 毫秒。'
    rows.append('|'+key+'|'+mapping[i]+'|通过。'+desc+'|')
rows+=['','## 提交目录','','|材料|位置|分工建议|','|---|---|---|','|需求、权限与流程|需求文档.md、待做清单.md、报告第一章|A|','|概念结构与实体关系|reports/er.png、报告第二章|A|','|逻辑结构、物理设计、SQL|报告第三章、reports/数据字典.csv、src/main/resources/schema.sql、scripts/verification.sql|B|','|七模块界面、接口、运行包|src/main、target/library-1.0.jar、README.md|A/B/C 按原清单分工|','|测试源码与证据|scripts/accept.py、scripts/browser.cjs、reports/acceptance.json、reports/reader-*.png|C 统筹|','|报告与答辩|reports/图书管理系统课程设计报告.docx，第七章含三人演示提纲|三人|','','组员姓名、实际人工评审与现场答辩由小组据实填写。']
(reports/'交付清单.md').write_text('\n'.join(rows)+'\n','utf8')
files=[P(f) for f in ['pom.xml','package.json','package-lock.json','.gitignore','README.md','需求文档.md','待做清单.md','target/library-1.0.jar']]
for directory in ['src','scripts','reports']:
    files.extend(p for p in P(directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
dest=P('图书管理系统-提交包.zip')
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
    for f in files:z.write(f,f.as_posix())
with zipfile.ZipFile(dest) as z:
    assert z.testzip() is None
    assert not any('.local' in p.split('/') or p.endswith('credentials.json') for p in z.namelist())
print('Verified',len(files),'files;',dest.stat().st_size,'bytes')
