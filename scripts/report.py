"""Generate the course report from the deployed schema and actual acceptance evidence."""
from pathlib import Path
import json,sys,csv,statistics
from local import sql,local
from word_report import Report
from PIL import Image,ImageDraw,ImageFont
out=Path('reports')
data=json.loads((out/'acceptance.json').read_text(encoding='utf8'))
results=data['results'];assert len(results)==9
perf=results['U08']
doc=Report()
def title(t):doc.add_heading(t,1)
def para(t):doc.paragraph(t)
def table(headers,rows):doc.table(headers,rows)
def picture(path,width=15):doc.picture(path,width)
doc.add_heading('数据库课程设计报告',0);para('基于 Spring Boot 与 Vue 的图书管理系统')
para('交付版本 1.0');para('组员 A ________　组员 B ________　组员 C ________');para('实测日期　'+data['time'][:10])
doc.add_page_break()
title('目录')
chapters=['需求分析','概念结构设计','详细设计','系统实现','系统测试','总结与改进','附录　运行与答辩']
for i,s in enumerate(chapters,1):para(str(i)+'　'+s)
doc.add_page_break();title('1　需求分析')
para('以馆藏条码标识实物。读者从目录查找可借馆藏，管理员现场核验后出借，归还时结算逾期金额。系统分别保存申请、审批、归还和金额更正证据。')
table(['需求','管理员','读者'],[
('F01 登录认证','登录及退出工作台','登录与退出个人中心'),('F02 读者管理','建档、修改、停用及注销','查看本人资料和在借数'),('F03 图书信息','书目编辑、馆藏录入与报废','按版本检索、按册查询'),('F04 分类','分类维护、迁移书目后删除','分类检索和计数'),('F05 借阅','检索待审、批准或驳回','申请、查本人记录与应还日'),('F06 归还','按单号或条码归还','查归还结果'),('F07 罚款','核对金额、更正、登记线下缴纳','查本人罚单和更正明细')])
para('R1 待审不占册，批准时每人最多在借 5 册。R2 归还与库存、罚款同一事务。R3 以亚洲上海自然日计，借期为借出日加 30 天，归还日期超过应还日的天数乘 0.50 元。R4 未缴款可更正一次或多次，零金额免收，结清为终态。R5 保留有历史的读者和馆藏，删除空分类或无引用读者。R6 查询按身份限制范围，分别统计在借、逾期和未缴。')
para('N1 验证散列存储、参数化 SQL 与服务端身份范围。N2 验证并发、事务和重复办理。N3 在万条借阅样本下对首 20 条结果各测 10 次。N4 用独立空库、真实浏览器及启动说明验证可复现性。')
title('2　概念结构设计')
para('账号按角色参与业务。读者档案以账号 ID 为标识，管理账号独立承担审批、归还、结清与更正。核心联系见图，属性、可空性与唯一键见随附数据字典。')
img=Image.new('RGB',(1510,530),'white');d=ImageDraw.Draw(img)
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',26)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',20)
nodes={'账号':(110,70),'读者':(410,70),'分类':(110,300),'书目':(410,300),'馆藏册':(710,300),'借阅单':(710,70),'罚款':(1010,70),'更正明细':(1310,70)}
for a,b,card in [('账号','读者','1 : 0..1'),('读者','借阅单','1 : N'),('分类','书目','1 : N'),('书目','馆藏册','1 : N'),('馆藏册','借阅单','1 : N'),('借阅单','罚款','1 : 0..1'),('罚款','更正明细','1 : N')]:
    x,y=nodes[a];xx,yy=nodes[b];d.line((x,y,xx,yy),fill='#34685f',width=4);d.text(((x+xx)//2+4,(y+yy)//2-25),card,font=small,anchor='mm',fill='#214941')
for name,(x,y) in nodes.items():
    d.rounded_rectangle((x-73,y-35,x+73,y+35),9,fill='#e6f1eb',outline='#34685f',width=3);d.text((x,y),name,font=font,anchor='mm',fill='#163d35')
d.text((40,432),'经办关系：管理员账号 1 对多关联审批、归还、结清与金额更正事件。',font=font,fill='#214941')
img.save(out/'er.png');picture(out/'er.png')
title('3　详细设计')
para('每个实体使用稳定主键。登录名、读者号、分类编码、馆藏条码和罚款的借阅单号另设唯一约束。书目属性依赖书目 ID，每册仅引用书目 ID；分类名依赖分类 ID；读者联系方式仅随档案维护。借阅单记录读者与册的历次关系，罚款通过借阅单回查读者和图书。')
para('3NF 分析以单值属性和候选键为基础。账号信息与读者档案分表，分类名、书名和读者姓名均不重复存入借阅单。费率、逾期天数与原金额保留结算快照，当前金额与更正明细由单一事务同步。册状态与在借单的对应关系是有意维护的跨表约束，因此另设并发及回滚测试。')
para('MySQL InnoDB、utf8mb4。金额 DECIMAL(12,2)，日期和时间分别使用 DATE、DATETIME。借阅单用生成列及唯一索引保证同一册最多一张在借单，另一组唯一键限制同人同册重复待审。账号到读者档案允许级联，历史业务外键默认限制删除。')
rows=sql("select table_name,column_name,column_type,is_nullable,coalesce(column_default,'—'),column_key,extra from information_schema.columns where table_schema=database() order by table_name,ordinal_position").splitlines()
meaning=dict(id='主键',login='登录账号',hash='密码散列',role='角色',enabled='启用标志',code='业务编码',name='姓名或分类名称',contact='联系方式',isbn='书目标准号',title='书名',author='作者显示名',publisher='出版社',published='出版日期',category_id='所属分类',barcode='唯一馆藏条码',book_id='所属书目',state='业务状态',reader_id='读者档案',copy_id='馆藏册',applied='申请时间',approved_by='审批账号',decided='审批时间',reason='驳回或更正原因',borrowed='借出时间',due='应还日',returned='归还时间',returned_by='归还经办人',active_copy='在借单唯一册约束',pending_reader='待审单读者唯一组合',loan_id='对应借阅单',days_late='结算逾期天数',rate='结算日费率',original='初始罚款',amount='当前罚款',created='生成时间',settled='结清或免收时间',settled_by='结清经办人',fine_id='罚款单',before_amount='更正前金额',after_amount='更正后金额',actor='更正经办人',changed='更正时间')
with (out/'数据字典.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['数据表','字段','物理类型','允许空值','默认值','索引标记','附加属性','含义'])
    for line in rows:
        fields=line.split('\t');w.writerow(fields+[meaning[fields[1]]])
table(['关系','主要外键或业务键','对应需求'],[('account / reader','reader.id → account.id；登录名、读者号唯一','F01/F02'),('category / book / copy','分类 → 书目 → 馆藏册；分类编码、条码唯一','F03/F04'),('loan','读者、册及审批/归还账号；状态与到期日组合索引','F05/F06'),('fine / fine_change','罚款的借阅单外键唯一；明细保存金额和经办账号','F07')])
title('4　系统实现')
para('Vue 页面按角色提供目录、馆藏、分类、读者、流通、罚款与更正记录。静态资源随 Spring Boot JAR 装载。Controller 从服务器会话取得账号，对读者档案、借阅、罚款、更正历史及统计追加本人范围。SQL 使用 JdbcTemplate 绑定输入，动态列名与操作名由程序限定。')
para('批准借出在 READ COMMITTED 事务中锁住待审单和读者行，使同一读者的额度核对串行执行。条件 UPDATE 把在馆册改为借出，影响行数必须为一。随后登记审批人、借出时间、应还日。归还锁定当前单，更新单与册，按需插入罚款；任何写入错误都会使事务回滚。')
para('主流程为“读者登录 → 申请在馆册 → 管理员批准 → 按条码或单号归还 → 查罚款 → 更正或缴纳 → 读者回查”。驳回和归还为互斥终态。重复归还、重复收费与不可借状态均在服务端拒绝。')
picture(out/'reader-history.png');para('图　Edge 中读者查询本人的借阅与归还记录。')
picture(out/'reader-fines.png');para('图　读者查阅本人的逾期天数、结算费率和当前金额。')
title('5　系统测试')
para('环境为 '+data['platform']+'，CPU 为 '+data['cpu']+'。MySQL '+data['mysql']+'，测试与演示分用独立实例。HTTP 集成覆盖真实事务，Edge 验证界面操作。每轮在空库生成虚构用户和测试记录。')
for key,val in results.items():
    doc.add_heading(key,2)
    if key=='U08':
        stats=perf['统计']
        para(f"最终借阅记录 {perf['借阅记录']} 条，统计结果为在借 {stats['outstanding']}、逾期 {stats['overdue']}、未缴 {stats['unpaid']:.2f} 元。目录和逾期列表均返回 20 条。")
        table(['HTTP 查询','次数','平均毫秒','最大毫秒','目标'],[(k,len(v),round(statistics.mean(v),2),max(v),'≤2000 毫秒') for k,v in perf['毫秒'].items()])
    else:para(val if isinstance(val,str) else '　'.join(k+'：'+str(v) for k,v in val.items()))
para('U06 通过仅在测试库生效的 CHECK 拒绝指定罚单写入，断言单与册均保持 OUT；移除测试约束后重试归还成功。U05 通过两个独立管理员会话及同步屏障同时批准，既检查 HTTP 状态码，也检查借出册数。')
title('6　总结与改进')
para('同册竞争、最后名额竞争和归还中断均经过真实 MySQL 验证。扩大样本后，界面验收改为按条码检索再办理。Windows 启动脚本直接定位真实 JDK 可执行文件，避免启动器 PID 与运行进程不一致。')
para('性能结果反映本机单客户端分页查询。尚未覆盖多机器压力和长期使用产生的数据分布。后续可在并发用户增加后复测索引选择、连接池和慢查询。')
title('7　附录　运行与答辩')
para('部署与凭证位置详见 README.md。脚本 local.py build / start 负责打包和启动，client.py 初始化演示数据，accept.py 使用隔离实例复跑验收。数据字典、建表 SQL、执行计划、截图、前后端源代码分别作为报告附件。')
table(['讲解人','演示内容','对应证据'],[('A','读者申请、权限范围、E-R 基数','需求文档、er.png、U01—U02'),('B','唯一索引、删除规则、执行计划','schema.sql、数据字典、U03—U05、U08'),('C','借出归还、逾期结算、失败回滚','管理员及读者页面、U06—U07、U09')])
doc.save(out/'图书管理系统课程设计报告.docx')
print('Report and data dictionary generated.')
