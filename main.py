import json,os,sys,http.client
from urllib.parse import urlparse
MV,KV,MATE,INF,CAP=100,130,100000,10**9,12000
DR,DF=(1,1,-1,-1),(-1,1,-1,1)
ST,JP=[-1]*128,[-1]*128
for q in range(32):
 r,f=q>>2,((q&3)<<1)|(q>>2&1)
 for d in range(4):
  r1,f1=r+DR[d],f+DF[d]
  if 0<=r1<8 and 0<=f1<8:
   ST[q*4+d]=(r1<<2)+(f1>>1);r2,f2=r1+DR[d],f1+DF[d]
   if 0<=r2<8 and 0<=f2<8:JP[q*4+d]=(r2<<2)+(f2>>1)
ADV=(0,1,3,6,10,16,24,0);MAN,KNG=[0]*32,[0]*32
for q in range(32):
 r=q>>2;f=((q&3)<<1)|(r&1);v=ADV[r]
 if 1<=r<=6 and 2<=f<=5:v+=3
 if f in(0,7):v-=2
 if r==0:v+=8 if f in(2,6) else 4 if f==4 else 0
 MAN[q]=v;KNG[q]=3*(min(f,7-f)+min(r,7-r))-4
SQ={}
for q in range(32):
 r=q>>2;f=((q&3)<<1)|(r&1);SQ["abcdefgh"[f]+str(r+1)]=q
CR=(0xF0000000,15);S=[0,0,0,0,0,0];U=[];TT={};H=[[0]*1024,[0]*1024]
K=[[-1]*4 for _ in range(64)];N=0;AB=False
def load(p,g):
 s,sd,q=p.split();b=w=k=0
 for i,c in enumerate(s):
  bit=1<<i
  if c in"bB":b|=bit
  elif c in"wW":w|=bit
  if c in"BW":k|=bit
 S[:]=[b,w,k,0 if sd=="b" else 1,int(q),g];U.clear()
def add(fr,to,caps,crown,out):
 i=len(out)-1
 while i>=0 and out[i][0]==fr:
  if out[i][1]==to and out[i][2]==caps:return
  i-=1
 out.append((fr,to,caps,crown))
def jumps(sq,king,a,z,occ,them,taken,start,out,side):
 found=False;cm=CR[side];base=sq*4
 for d in range(a,z+1):
  land=JP[base+d]
  if land<0 or occ&(1<<land):continue
  mb=1<<ST[base+d]
  if not them&mb:continue
  found=True;t=taken|mb
  if not king and cm&(1<<land):add(start,land,t,1,out)
  else:jumps(land,king,a,z,occ&~mb,them&~mb,t,start,out,side)
 if not found and taken:add(start,sq,taken,0,out)
def generate():
 b,w,k,side=S[0],S[1],S[2],S[3];us=b if side==0 else w;them=w if side==0 else b;occ=us|them;out=[];pcs=us
 while pcs:
  bit=pcs&-pcs;sq=bit.bit_length()-1;pcs^=bit;king=(k&bit)!=0
  a=0 if king or side==0 else 2;z=3 if king else a+1
  jumps(sq,king,a,z,occ^bit,them,0,sq,out,side)
 if out:return out
 cm=CR[side];pcs=us
 while pcs:
  bit=pcs&-pcs;sq=bit.bit_length()-1;pcs^=bit;king=(k&bit)!=0
  a=0 if king or side==0 else 2;z=3 if king else a+1;base=sq*4
  for d in range(a,z+1):
   to=ST[base+d]
   if to<0 or occ&(1<<to):continue
   add(sq,to,0,0 if king or not cm&(1<<to) else 1,out)
 return out
def make(m):
 fr,to,caps,crown=m[:4];b,w,k,side,quiet,gply=S;U.append((b,w,k,side,quiet,gply));bf,bt=1<<fr,1<<to
 if side==0:b=(b&~bf&~caps)|bt;w&=~caps
 else:w=(w&~bf&~caps)|bt;b&=~caps
 was=k&bf;k=(k&~caps&~bf)|(bt if crown or was else 0)
 S[:]=[b,w,k,side^1,0 if caps else quiet+1,gply+1]
def unmake():
 S[:]=U.pop()
def evaluate():
 b,w,k,side=S[0],S[1],S[2],S[3];mat=pos=0;pcs=b
 while pcs:
  bit=pcs&-pcs;sq=bit.bit_length()-1;pcs^=bit
  if k&bit:mat+=KV;pos+=KNG[sq]
  else:mat+=MV;pos+=MAN[sq]
 pcs=w
 while pcs:
  bit=pcs&-pcs;sq=bit.bit_length()-1;pcs^=bit
  if k&bit:mat-=KV;pos-=KNG[31-sq]
  else:mat-=MV;pos-=MAN[31-sq]
 n=b.bit_count()+w.bit_count();score=mat+pos+mat*(24-n)//80
 return score if side==0 else -score
def tkey():
 return(S[0],S[1],S[2],S[3],S[4])
def tot(sc,ply):
 return sc+(ply if sc>90000 else -ply if sc<-90000 else 0)
def frm(sc,ply):
 return sc+(-ply if sc>90000 else ply if sc<-90000 else 0)
def mscore(m,tt,ply):
 fr,to,caps,crown=m[:4]
 if tt and fr==tt[0] and to==tt[1] and caps==tt[2]:return 1000000
 if caps:
  s=10000+(80 if crown else 0);kk,left=S[2],caps
  while left:
   bit=left&-left;left^=bit;s+=KV if kk&bit else MV
  return s
 s=H[S[3]][fr*32+to];kl=K[ply]
 if kl[0]==fr and kl[1]==to:s+=4000
 elif kl[2]==fr and kl[3]==to:s+=3000
 if S[2]&(1<<fr):s+=KNG[to if S[3]==0 else 31-to]
 else:s+=((to>>2) if S[3]==0 else 7-(to>>2))*5
 return s
def order(ms,ply):
 e=TT.get(tkey());tt=None if e is None else(e[3],e[4],e[5])
 r=[(-mscore(m,tt,ply),i,m) for i,m in enumerate(ms)];r.sort()
 return[m for _,_,m in r]
def cut(m,ply,depth):
 fr,to,caps,_=m[:4]
 if caps:return
 H[S[3]][fr*32+to]+=depth*depth;kl=K[ply]
 if kl[0]==fr and kl[1]==to:return
 kl[2],kl[3],kl[0],kl[1]=kl[0],kl[1],fr,to
def negamax(depth,alpha,beta,ply):
 global N,AB
 N+=1
 if N>CAP or ply>64:AB=True;return 0
 if S[4]>=40:return 0
 ms=generate()
 if not ms:return -MATE+S[5]
 if S[5]>=400:return 0
 if depth<=0 and ms[0][2]==0:return evaluate()
 a0,best,bm=alpha,-INF,ms[0];key=None
 if depth>0:
  key=tkey();e=TT.get(key)
  if e and e[0]>=depth:
   fl,st=e[1],frm(e[2],ply)
   if fl==0 or(fl==1 and st>=beta)or(fl==2 and st<=alpha):return st
 ms=order(ms,ply if ply<64 else 63);ch=depth-1
 for i,m in enumerate(ms):
  make(m)
  if i==0 or depth<=1:sc=-negamax(ch,-beta,-alpha,ply+1)
  else:
   sc=-negamax(ch,-alpha-1,-alpha,ply+1)
   if not AB and alpha<sc<beta:sc=-negamax(ch,-beta,-alpha,ply+1)
  unmake()
  if AB:return 0
  if sc>best:best,bm=sc,m
  if sc>alpha:
   alpha=sc
   if alpha>=beta:cut(m,ply if ply<64 else 63,depth);break
 if depth>0 and key is not None:
  fl=1 if best>=beta else 0 if best>a0 else 2
  TT[key]=(depth,fl,tot(best,ply),bm[0],bm[1],bm[2])
 return best
def parse(text):
 p=[SQ[text[i:i+2]] for i in range(0,len(text),2)];caps=0
 for a,b in zip(p,p[1:]):
  ra,rb=a>>2,b>>2
  if abs(ra-rb)==2:
   fa,fb=((a&3)<<1)|(ra&1),((b&3)<<1)|(rb&1);rm,fm=(ra+rb)>>1,(fa+fb)>>1
   caps|=1<<((rm<<2)+(fm>>1))
 fr=p[0];crown=0 if S[2]&(1<<fr) else 1 if CR[S[3]]&(1<<p[-1]) else 0
 return(fr,p[-1],caps,crown,text)
def choose(position,legal,gply):
 global N,AB
 if len(legal)<=1:return legal[0]
 load(position,gply);root=[parse(t) for t in legal]
 for h in H:
  for i in range(1024):h[i]>>=1
 for kl in K:kl[:]=[-1,-1,-1,-1]
 best,N=legal[0],0
 for depth in range(1,24):
  AB=False;alpha,beta=-INF,INF;ms=order(list(root),0);top,bm=-INF,ms[0]
  for i,m in enumerate(ms):
   make(m)
   if i==0:sc=-negamax(depth-1,-beta,-alpha,1)
   else:
    sc=-negamax(depth-1,-alpha-1,-alpha,1)
    if not AB and alpha<sc<beta:sc=-negamax(depth-1,-beta,-alpha,1)
   unmake()
   if AB:break
   if sc>top:top,bm=sc,m
   if sc>alpha:alpha=sc
  if AB:break
  best=bm[4];TT[tkey()]=(depth,0,tot(top,0),bm[0],bm[1],bm[2])
  if abs(top)>MATE-500 or N>=CAP:break
 return best
def main():
 u=os.environ.get("MAKEFUN_ENV_URL") or sys.exit("MAKEFUN_ENV_URL is not set")
 p=urlparse(u);port=p.port or(443 if p.scheme=="https" else 80)
 Kind=http.client.HTTPSConnection if p.scheme=="https" else http.client.HTTPConnection
 def conn():return Kind(p.hostname,port,timeout=30)
 c,base=conn(),(p.path or "").rstrip("/")
 def post(path,body):
  nonlocal c;data=json.dumps(body,separators=(",",":")).encode()
  for _ in range(2):
   try:
    c.request("POST",base+path,data,{"content-type":"application/json"});r=c.getresponse();raw=r.read()
   except Exception:
    c.close();c=conn();continue
   if r.status==400:return None
   if r.status!=200:sys.exit(f"{path}: HTTP {r.status} {raw.decode(errors='replace')}")
   return json.loads(raw)
  sys.exit(path+" failed")
 while True:
  g=post("/game",{})
  if g["status"]=="done":break
  while g["status"]=="your_move":
   legal=g["legal_moves"];pick=choose(g["position"],legal,g["plies"])
   for mv in[pick]+[m for m in legal if m!=pick]:
    g=post("/move",{"game":g["game"],"move":mv})
    if g is not None:break
   else:sys.exit("no legal move accepted")
  print(f"game {g['game']}: {g['outcome']} by {g['reason']}",file=sys.stderr)
 print(f"done: {g.get('wins')} won, {g.get('draws')} drawn, {g.get('losses')} lost",file=sys.stderr)
if __name__=="__main__":main()
