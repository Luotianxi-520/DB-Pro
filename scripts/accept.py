"""Exercise public HTTP operations and verify MySQL rows in a fresh isolated instance."""
import os,time,datetime,tempfile,pathlib,subprocess,concurrent.futures,json,platform,statistics
os.environ.update(DB_PORT='13317',PORT='18081')
import local
local.local=pathlib.Path(tempfile.mkdtemp(prefix='verification-',dir=local.local))
local.config=local.local/'credentials.json'
local.secret=local.demo_credentials()
local.config.write_text(json.dumps(local.secret))
from client import Client,admin,seed,backdate
from local import sql,secret
out=pathlib.Path('reports');out.mkdir(exist_ok=True)
evidence={}
def record(k,v):evidence[k]=v;print(k,flush=True)
def run():
    proc=local.start()
    assert secret['admin']=='123456'
    a=Client().login('admin','123456')
    assert a.call('me')['role']=='ADMIN'
    initial=sql("select hash from account where login='admin'")
    assert initial.startswith('$2')
    anon=Client()
    anon.call('stats',status=401);anon.call('login',{'login':'admin','password':'wrong'},401)
    cat,book,c,(r1,r2)=seed(a)
    proc.terminate()
    proc.wait(timeout=15)
    local.start()
    a=admin()
    assert sql("select hash from account where login='admin'")==initial
    assert len(a.call('list/copies'))==10
    a.act('reader-add',400,login='shortpw',password='123456',name='测试',code='SHORT')
    def reader(i):return Client().login('reader'+str(i),secret['demo'])
    u,v=reader(1),reader(2)
    u.call('logout',{});u.call('me',status=401);u=reader(1)
    assert sql("select left(hash,4) from account where login='reader1'").startswith('$2')
    record('U01','演示管理员固定密码登录及重启后散列、馆藏验证通过，读者短密码被拒绝，错误凭证、匿名访问和退出后访问均返回 401；检查密码散列前缀。')
    temp=a.act('reader-add',login='delete-me',code='TMP',name='测试',password=secret['demo'])
    a.act('reader-add',409,login='duplicate',code='TMP',name='测试',password=secret['demo']);assert sql("select count(*) from account where login='duplicate'")=='0'
    a.act('reader-edit',id=r1,name='读者甲',contact='test')
    assert u.call('list/readers')[0]['contact']=='test'
    u.call('list/readers?readerId='+str(r2),status=403);u.act('reader-edit',403,id=r2,name='test');a.act('reader-disable',id=temp)
    anon.call('login',{'login':'delete-me','password':secret['demo']},401);a.act('reader-delete',id=temp)
    assert sql('select count(*) from reader where id='+str(temp))=='0'
    record('U02','重复读者号整笔回滚，联系方式更新、越权拒绝、停用及无历史删除已验证。')
    a.act('copy-add',409,book_id=book,barcode='LIB-001');a.act('copy-retire',id=c[-1])
    b=u.call('list/books?categoryId='+str(cat))[0];assert (b['total'],b['available'])==(9,9)
    assert len(u.call('list/copies?q=LIB-001'))==1
    record('U03',{'馆藏数':10,'报废后总册数':b['total'],'在馆数':b['available']})
    a.act('category-edit',id=cat,name='数据库');assert u.call('list/books')[0]['category']=='数据库'
    assert u.call('list/categories')[0]['books']==1
    a.act('category-delete',409,id=cat);empty=a.act('category-add',code='EMPTY',name='空类');a.act('category-delete',id=empty)
    record('U04','分类改名、多表查询、被引用删除拒绝、空分类删除通过。')
    def apply(user,copy):return user.act('apply',id=copy)
    def approve(lid):a.act('approve',id=lid)
    def race(ids):
        import threading
        gate=threading.Barrier(2)
        def worker(i):
            session=admin();gate.wait(timeout=10)
            try:session.act('approve',id=i);return (i,200)
            except AssertionError as ex:
                assert ex.args[0][1]==409,ex
                return (i,409)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:results=list(pool.map(worker,ids))
        assert sorted(status for _,status in results)==[200,409],results
        return next(i for i,status in results if status==200),next(i for i,status in results if status==409)
    first=apply(u,c[0]);u.act('apply',409,id=c[0]);second=apply(v,c[0])
    win,lose=race([first,second]);a.act('reject',id=lose,reason='已被借出')
    a.act('copy-retire',409,id=c[0]);a.act('return',barcode='LIB-001')
    loans=[apply(u,x) for x in c[:4]]
    for lid in loans:approve(lid)
    win,lose=race([apply(u,x) for x in c[4:6]])
    assert u.call('stats')['outstanding']==5
    a.act('reader-delete',409,id=r1);a.act('reject',id=lose,reason='超过额度')
    record('U05',{'同册并发批准结果':[200,409],'最后额度并发批准结果':[200,409],'最终在借数':5})
    ids=[]
    for days,lid in enumerate(loans[:3]):
        backdate(sql,lid,days);a.act('return',id=lid);a.act('return',409,id=lid)
        rows=sql(f'select amount from fine where loan_id={lid}')
        assert rows==['','0.50','1.00'][days],rows
        if days:ids.append(int(sql(f'select id from fine where loan_id={lid}')))
    backdate(sql,loans[3],1)
    sql(f"alter table fine add constraint verify_rollback check (loan_id <> {loans[3]})")
    try:a.act('return',409,id=loans[3])
    finally:sql('alter table fine drop check verify_rollback')
    state=sql(f"select l.state,x.state from loan l join copy x on x.id=l.copy_id where l.id={loans[3]}")
    assert state=='OUT\tOUT';a.act('return',id=loans[3])
    record('U06',{'逾期0/1/2天':['无罚单','0.50','1.00'],'写入失败后单与册':state,'重复归还':409})
    f=ids[-1];a.act('fine-edit',400,id=f,amount='-1',reason='负数');v.act('fine-pay',403,id=f)
    assert not v.call('list/fines')
    a.act('fine-edit',id=f,amount='0.50',reason='复核');a.act('fine-pay',id=f);a.act('fine-pay',409,id=f)
    a.act('fine-edit',id=ids[0],amount='0',reason='免收')
    assert sql(f"select state from fine where id={ids[0]}")=='WAIVED'
    assert sql(f"select before_amount,after_amount,reason from fine_change where fine_id={f}")=='1.00\t0.50\t复核'
    assert len(u.call('list/changes'))==2
    a.act('return',id=win)
    for row in u.call('list/fines?state=UNPAID'):a.act('fine-pay',id=row['id'])
    a.act('reader-delete',id=r1);assert sql(f'select count(*) from loan where reader_id={r1}')!='0'
    u.call('me',status=401)
    record('U07','更正 1.00→0.50、经办人记录、缴纳、免收和终态保护通过；有历史注销保留原单。')
    lid=apply(v,c[1]);approve(lid);backdate(sql,lid,2)
    lid2=apply(v,c[2]);approve(lid2);backdate(sql,lid2,2);a.act('return',id=lid2)
    assert a.call('stats')=={'outstanding':1,'overdue':1,'unpaid':1}
    assert len(a.call('list/loans?overdue=1'))==1
    sql(f"insert into loan(reader_id,copy_id,state,applied,borrowed,due,returned) with recursive n(i) as (select 1 union all select i+1 from n where i<100) select {r2},{c[0]},'RETURNED',curdate()-interval 80 day,curdate()-interval 80 day,curdate()-interval 50 day,curdate()-interval 51 day from n a cross join n b")
    assert len(a.call('list/loans?page=2'))==20
    # Include enough live overdue rows and catalogue titles to measure full result pages.
    for i in range(21):
        sql(f"""insert into account(login,hash,role) select 'perf-{i}',hash,'READER' from account where id={r2};
        set @uid=last_insert_id();
        insert into reader(id,code,name) values(@uid,'PERF-{i}','Sample');
        insert into book(isbn,title,author,publisher,category_id) values('TEST-{i}','Sample {i}','Test','Test',{cat});
        insert into copy(barcode,book_id,state) values('PERF-{i}',last_insert_id(),'OUT');
        insert into loan(reader_id,copy_id,state,applied,approved_by,decided,borrowed,due)
        values(@uid,last_insert_id(),'OUT',curdate()-interval 40 day,1,curdate()-interval 40 day,curdate()-interval 40 day,curdate()-interval 10 day)""")
    assert a.call('stats')=={'outstanding':22,'overdue':22,'unpaid':1}
    for i in range(21):
        a.act('category-add',code=f'ORDER-{i:02}',name=f'Ordering {i:02}')
    sql(f"""insert into fine(loan_id,days_late,rate,original,amount,state,created,settled,settled_by)
        select id,1,0.50,0.50,0.50,'PAID',curdate(),curdate(),1 from loan
        where reader_id={r2} and state='RETURNED' and approved_by is null order by id limit 21;
        insert into fine_change(fine_id,before_amount,after_amount,reason,actor,changed)
        select f.id,1.00,0.50,'Ordering fixture',1,curdate() from fine f join loan l on l.id=f.loan_id
        where l.reader_id={r2} and l.approved_by is null and f.state='PAID'""")
    for path, expected in (
        ('list/readers', sql('select id from reader order by id')),
        ('list/readers?q=PERF', sql("select id from reader where code like 'PERF-%' order by id")),
        ('list/categories', sql('select id from category order by id')),
        ('list/categories?q=Ordering', sql("select id from category where code like 'ORDER-%' order by id")),
        ('list/loans', sql('select id from loan order by id')),
        ('list/loans?q=PERF&state=OUT&overdue=1&from=2000-01-01&to=2099-12-31',
         sql("select l.id from loan l join copy x on x.id=l.copy_id where x.barcode like 'PERF-%' and l.state='OUT' and l.due<curdate() order by l.id")),
        ('list/fines', sql('select id from fine order by id')),
        ('list/fines?q=R002&state=PAID', sql(f"select f.id from fine f join loan l on l.id=f.loan_id where l.reader_id={r2} and f.state='PAID' order by f.id")),
        ('list/changes', sql('select id from fine_change order by id')),
        ('list/changes?q=R002', sql(f'select h.id from fine_change h join fine f on f.id=h.fine_id join loan l on l.id=f.loan_id where l.reader_id={r2} order by h.id')),
        ('list/books', sql('select id from book order by id')),
        (f'list/books?q=Sample&categoryId={cat}', sql("select id from book where title like 'Sample %' order by id")),
        ('list/copies', sql('select id from copy order by id')),
        ('list/copies?q=PERF&state=OUT', sql("select id from copy where barcode like 'PERF-%' and state='OUT' order by id")),
    ):
        ids=[int(i) for i in expected.splitlines()]
        assert len(ids)>20
        joiner='&' if '?' in path else '?'
        for page in (1,2):
            rows=a.call(f'{path}{joiner}page={page}')
            assert [row['id'] for row in rows]==ids[(page-1)*20:page*20], (path,page)
    perf={}
    for path in ('list/books','list/loans?overdue=1'):
        timings=[]
        for _ in range(10):
            t=time.perf_counter();assert len(a.call(path))==20;timings.append(round((time.perf_counter()-t)*1000,2))
        assert max(timings)<2000
        perf[path]=timings
    record('U08',{'借阅记录':sql('select count(*) from loan'),'统计':a.call('stats'),'毫秒':perf,'执行计划':sql("explain select b.id,(select count(*) from copy x where x.book_id=b.id and state='AVAILABLE') from book b order by b.id asc limit 20; explain select l.id from loan l join reader r on r.id=l.reader_id join copy x on x.id=l.copy_id join book b on b.id=x.book_id where l.state='OUT' and l.due<curdate() order by l.id asc limit 20")})
    subprocess.run(['node','scripts/browser.cjs'],check=True,env={**os.environ,'TEST_READER':secret['demo']})
    record('U09','Edge 验证主题、模块切换过渡与减少动态效果，以及双角色列表顺序、筛选后翻页、借出、归还和读者回查。')
if __name__=='__main__':
    try:run()
    finally:
        (out/'acceptance.json').write_text(json.dumps({'time':str(datetime.datetime.now()),'platform':platform.platform(),'cpu':platform.processor(),'mysql':sql('select version()'),'results':evidence},ensure_ascii=False,indent=2),encoding='utf8')
        if (local.local/'app.pid').exists():
            subprocess.run(['taskkill','/PID',(local.local/'app.pid').read_text(),'/F'],capture_output=True)
        subprocess.run([str(local.mysqlbin/'mysqladmin.exe'),'--no-defaults','-h127.0.0.1','-P13317','-uroot','shutdown'],env={**os.environ,'MYSQL_PWD':secret['root']},capture_output=True)
