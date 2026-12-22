"""Windows project-local MySQL instance, Maven packaging and loopback server."""
import os, pathlib, shutil, subprocess as sp, time, secrets, json, socket, sys, urllib.request
root=pathlib.Path(__file__).resolve().parents[1]
os.chdir(root)
local=root/'.local'
local.mkdir(exist_ok=True)
config=local/'credentials.json'
DEMO_ADMIN = '123456'
def demo_credentials():
    return {'admin': DEMO_ADMIN, **{k:secrets.token_urlsafe(24) for k in ('db','demo','root')}}
if not config.exists():
    config.write_text(json.dumps(demo_credentials()))
secret=json.loads(config.read_text())
port=int(os.environ.get('DB_PORT',13316))
web=int(os.environ.get('PORT',18080))
mysqlbin=pathlib.Path(os.environ.get('MYSQL_BIN','C:/Program Files/MySQL/MySQL Server 8.0/bin'))
def spawn(args,log,env=None):
    with (local/log).open('ab') as stream:
        return sp.Popen(list(map(str,args)),stdout=stream,stderr=stream,stdin=sp.DEVNULL,env=env,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
def sql(statement):
    return sp.run([str(mysqlbin/'mysql.exe'),'--no-defaults','--protocol=tcp','-h127.0.0.1','-P'+str(port),'-ulibrary_app','--default-character-set=utf8mb4','-N','-B','library_course'],input=statement,encoding='utf8',capture_output=True,env={**os.environ,'MYSQL_PWD':secret['db']},check=True).stdout.strip()
def database():
    try:
        if sql('select 1')=='1':return
    except sp.CalledProcessError:pass
    data=local/'mysql-data'
    with socket.socket() as probe:probe.bind(('127.0.0.1',port))
    base=[mysqlbin/'mysqld.exe','--no-defaults','--datadir='+str(data),'--basedir='+str(mysqlbin.parent)]
    if not data.exists():
        sp.run(base+['--initialize-insecure'],check=True)
    init=local/'mysql-init.sql'
    init.write_text("ALTER USER 'root'@'localhost' IDENTIFIED BY '"+secret['root']+"';\nCREATE DATABASE IF NOT EXISTS library_course CHARACTER SET utf8mb4;\nCREATE USER IF NOT EXISTS 'library_app'@'127.0.0.1' IDENTIFIED BY '"+secret['db']+"';\nGRANT ALL ON library_course.* TO 'library_app'@'127.0.0.1';\n")
    proc=spawn(base+['--bind-address=127.0.0.1','--port='+str(port),'--mysqlx=OFF','--default-time-zone=+08:00','--init-file='+str(init),'--console'],'mysql.log')
    for _ in range(120):
        try:
            if sql('select 1')=='1':
                init.unlink(missing_ok=True)
                return
        except sp.CalledProcessError:pass
        if proc.poll() is not None:break
        time.sleep(.5)
    raise RuntimeError('Check .local/mysql.log')
def build():
    maven=os.environ.get('MVN') or shutil.which('mvn') or str(next(pathlib.Path('C:/Program Files/JetBrains').glob('*/plugins/maven/lib/maven3/bin/mvn.cmd')))
    sp.run(['npm.cmd','ci','--no-audit'],check=True)
    sp.run(['npm.cmd','run','build'],check=True)
    sp.run([maven,'-s','scripts/maven-settings.xml','-Dmaven.repo.local='+str(local/'repository'),'-B','-ntp','clean','package'],check=True)
def start():
    database()
    env={**os.environ,'DB_PASSWORD':secret['db'],'SPRING_PROFILES_ACTIVE':'demo'}
    env.pop('LIBRARY_LEGACY_ADMIN', None)
    if secret.get('admin') and secret['admin'] != DEMO_ADMIN:
        env['LIBRARY_LEGACY_ADMIN'] = secret['admin']
    with socket.socket() as probe:probe.bind(('127.0.0.1',web))
    settings=sp.run(['java','-XshowSettings:properties','-version'],capture_output=True,text=True,check=True).stderr
    java_home=next(line.split('=',1)[1].strip() for line in settings.splitlines() if line.strip().startswith('java.home ='))
    proc=spawn([pathlib.Path(java_home)/'bin/java.exe','-jar',root/'target/library-1.0.jar'],'app.log',env)
    (local/'app.pid').write_text(str(proc.pid))
    for _ in range(100):
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{web}/',timeout=3) as response:
                if response.status==200:
                    break
        except OSError:pass
        if proc.poll() is not None:
            raise RuntimeError('Check .local/app.log')
        time.sleep(.5)
    else:
        raise RuntimeError('Check .local/app.log')
    if secret.get('admin') != DEMO_ADMIN:
        # Keep the old credential file intact until the migrated login succeeds.
        payload=json.dumps({'login':'admin','password':DEMO_ADMIN}).encode()
        request=urllib.request.Request(f'http://127.0.0.1:{web}/api/login',payload,
                                       {'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=5) as response:
            if json.load(response)['role'] != 'ADMIN':
                raise RuntimeError('Administrator migration failed')
        secret['admin']=DEMO_ADMIN
        temp=config.with_suffix('.tmp')
        temp.write_text(json.dumps(secret))
        temp.replace(config)
    return proc
if __name__=='__main__':
    {'db':database,'build':build,'start':start}[sys.argv[1]]()
