import json, http.cookiejar, urllib.request, urllib.error
from local import web, secret
class Client:
    def __init__(self):
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(self,path,body=None,status=200):
        data=None if body is None else json.dumps({k:str(v) for k,v in body.items()}).encode()
        req=urllib.request.Request(f'http://127.0.0.1:{web}/api/'+path,data,{'Content-Type':'application/json'})
        try:res=self.opener.open(req,timeout=15)
        except urllib.error.HTTPError as ex:res=ex
        with res:
            value=json.load(res)
            assert res.status==status,(path,res.status,status,value)
            return value
    def login(self,name,pw):self.call('login',dict(login=name,password=pw));return self
    def act(self,op,status=200,**kw):return self.call('do/'+op,kw,status).get('id')
def admin():return Client().login('admin',secret['admin'])
def seed(a):
    cat=a.act('category-add',code='CS',name='计算机科学')
    book=a.act('book-add',isbn='9780000000002',title='数据库系统基础',author='课程组',publisher='教学资料',published='2025-01-01',category_id=cat)
    copies=[a.act('copy-add',book_id=book,barcode=f'LIB-{i:03}') for i in range(1,11)]
    readers=[a.act('reader-add',code=f'R{i:03}',name=n,contact='',login=f'reader{i}',password=secret['demo']) for i,n in [(1,'林同学'),(2,'周同学')]]
    return cat,book,copies,readers
def backdate(sql,loan,days):
    sql(f"update loan set applied=curdate()-interval {days+31} day,decided=curdate()-interval {days+30} day,borrowed=curdate()-interval {days+30} day,due=curdate()-interval {days} day where id={int(loan)}")
if __name__=='__main__':
    from local import sql
    a=admin()
    if sql('select count(*) from category')=='0':
        _,_,c,_=seed(a)
        u=Client().login('reader1',secret['demo'])
        for ix in range(3):
            lid=u.act('apply',id=c[ix])
            if ix<2:a.act('approve',id=lid)
            if ix==0:
                backdate(sql,lid,2)
                a.act('return',id=lid)
