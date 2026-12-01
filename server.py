import json,time,random,threading,ssl,argparse,uuid
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
import os
os.chdir(Path(__file__).parent)
lock=threading.RLock(); players={}; targets=[]; end=0; phase='lobby'; event=''; nextboss=0; last= time.monotonic()
def tick():
 global phase,last,nextboss,event
 while True:
  time.sleep(.04)
  with lock:
   now=time.monotonic(); dt=min(now-last,.1); last=now
   if phase!='play': continue
   if now>=end: phase='done'; targets.clear(); continue
   for t in targets[:]:
    t['x']+=t['v']*dt
    if t['x']<.04 or t['x']>.96: t['v']*=-1; t['x']=max(.04,min(.96,t['x']))
    if t['until']<now: targets.remove(t)
   while len([t for t in targets if t['kind']!=4])<8:
    k=random.choices([0,1,2,3,5],[40,25,15,10,10])[0]; spawn(k,now)
   if now>=nextboss:
    spawn(4,now); nextboss=now+random.uniform(15,25); event='המלך אנטיוכוס הגיע!'
def spawn(k,now):
 targets.append(dict(id=uuid.uuid4().hex,x=random.uniform(.1,.9),y=random.uniform(.28,.82),kind=k,v=random.choice([-1,1])*[.10,.14,.24,.30,.55,.13][k],until=now+(3 if k==4 else random.uniform(5,12)),r=[.055,.05,.05,.04,.027,.055][k]))
class H(SimpleHTTPRequestHandler):
 def reply(self,obj,status=200):
  b=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def do_GET(self):
  if urlparse(self.path).path=='/state':
   with lock: self.reply(dict(phase=phase,left=max(0,int(end-time.monotonic())),players=[{k:v for k,v in p.items() if k not in ('id','shot')} for p in players.values()],targets=targets,event=event))
  elif urlparse(self.path).path in ('/','/index.html'): super().do_GET()
  else: self.send_error(404)
 def do_POST(self):
  global phase,end,event,nextboss
  try: d=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
  except Exception: return self.reply({},400)
  with lock:
   a=self.path; now=time.monotonic()
   if a=='/join':
    if len(players)>=20 or phase=='play': return self.reply({'error':'המשחק מלא או כבר התחיל'},409)
    i=uuid.uuid4().hex; players[i]=dict(id=i,name=str(d.get('name',''))[:24] or 'שחקן',score=0,x=.5,y=.5,color=f'hsl({len(players)*137.5%360},85%,65%)',shot=0); return self.reply(players[i])
   if a in ('/start','/reset'):
    if d.get('pin')!=args.pin: return self.reply({'error':'קוד מנחה שגוי'},403)
    targets.clear(); event=''; phase='lobby' if a=='/reset' else 'play'; end=now+max(15,min(600,int(d.get('duration',180)))); nextboss=now+8
    for p in players.values(): p['score']=0
    if a=='/reset': players.clear()
    return self.reply({'ok':True})
   p=players.get(d.get('id'))
   if not p:return self.reply({'error':'יש להצטרף מחדש'},404)
   p['x']=max(0,min(1,float(d.get('x',.5)))); p['y']=max(0,min(1,float(d.get('y',.5))))
   if a=='/shoot' and phase=='play' and now-p['shot']>.25:
    p['shot']=now
    hits=[t for t in targets if ((t['x']-p['x'])/t['r'])**2+((t['y']-p['y'])/(t['r']*1.5))**2<=1]
    if hits:
     t=min(hits,key=lambda t:abs(t['x']-p['x'])); targets.remove(t); p['score']+=[10,25,50,100,500,-50][t['kind']]; event=p['name']+(' פגע באנטיוכוס! +500' if t['kind']==4 else ' | '+str(p['score'])+' נקודות')
   return self.reply(p)
 def log_message(self,*a): pass
parser=argparse.ArgumentParser(); parser.add_argument('--port',type=int,default=int(os.environ.get('PORT','8080'))); parser.add_argument('--cert'); parser.add_argument('--key'); parser.add_argument('--pin',default=os.environ.get('HOST_PIN','3210')); args=parser.parse_args(); server=ThreadingHTTPServer(('0.0.0.0',args.port),H)
if args.cert:
 ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(args.cert,args.key); server.socket=ctx.wrap_socket(server.socket,server_side=True)
threading.Thread(target=tick,daemon=True).start(); print('Server running on port',args.port,flush=True); server.serve_forever()
