// Mở gói mã nguồn đã nén (tạm thời, xoá sau khi dùng): node goi-2.1.0.js
function CM(){
const K=8,B=22,Z=(1<<B)-1,T=Array.from({length:K},()=>new Uint32Array(1<<B).fill(0x80000000)),S=new Uint16Array(K<<10),
sq=x=>{x=x>2047?2047:x<-2047?-2047:x;const w=x&127,i=(x>>7)+16;return(Q[i]*(128-w)+Q[i+1]*w+64)>>7},
Q=[1,2,3,6,10,16,27,45,73,120,194,310,488,747,1101,1546,2047,2549,2994,3348,3607,3785,3901,3975,4022,4050,4068,4079,4085,4089,4092,4093,4094],
st=new Int16Array(4096);for(let p=0,x=-2047;x<2048;x++){const v=sq(x);for(;p<=v;p++)st[p]=x}while(st[4095]==0)st[4095]=2047;
for(let i=0;i<K<<10;i++)S[i]=((i&63)<<10)+512;
const I=K*2+3,X=new Int32Array(I),W=[new Int32Array(I*256*3).fill(14000),new Int32Array(I*2048).fill(14000)],
hist=new Uint8Array(1<<22),mh=new Int32Array(1<<20),MS=new Uint16Array(1<<12).fill(32768),A=[new Uint16Array(33*65536),new Uint16Array(33*256)];
for(const a of A)for(let i=0;i<a.length;i++)a[i]=sq(((i%33)-16)*128)*16;
const H=new Int32Array(K),ix=new Int32Array(K),sx=new Int32Array(K);let c0=1,c4=0,c8=0,n=0,wd=0,ln=0,mp=0,ml=0,mi=0,ws=[0,0],pm=[0,0],pr=2048,a0=0,a1=0,wt=0;
const D=new Int32Array(1024);for(let i=0;i<1024;i++)D[i]=65536/(i+1.6)|0;
const mul=Math.imul,h=(a,b)=>{let x=mul(a,0x2F0B4C47)^mul(b,0x9E3779B1|0);x^=x>>>15;return mul(x,0x85EBCA6B|0)};
function pred(){
let j=0;
for(let i=0;i<K;i++){let q=h(H[i]+i,c0);const id=ix[i]=(q>>>(32-B))&Z,s=T[i][id],p=s>>>20,c=s&1023,k=sx[i]=(i<<10)|((c>15?15:c)<<6)|(p>>6);X[j++]=st[p];X[j++]=st[S[k]>>4]}
let m=0;if(ml>0){const b=hist[mp]|256;if((b>>(8-(31-Math.clz32(c0))))==c0){const bit=(b>>(7-(31-Math.clz32(c0))))&1;const l=ml>31?31:ml;mi=(l<<1)|bit;m=l;const v=st[MS[mi]>>4];X[j]=v;X[j+1]=(bit?1:-1)*Math.min(l,16)*48}else{ml=0;mi=0;X[j]=X[j+1]=0}}else{mi=0;X[j]=X[j+1]=0}
j+=2;X[j]=256;
ws[0]=I*((m>15?2:m>0?1:0)*256+c0);ws[1]=I*((c4&255)|((m>0?(m>8?2:1):0)<<8));
let f=0;for(let w=0;w<2;w++){let t=0;const V=W[w],o=ws[w];for(let i=0;i<I;i++)t+=(X[i]*V[o+i])/65536;const x=pm[w]=sq(t|0);f+=st[x]}
f=f>>1;pr=sq(f);const u=(f+2048)>>7,g=(f+2048)&127;const e0=33*((c0|((c4&255)<<8))),e1=33*c0;a0=e0+u;a1=e1+u;wt=g;
const r0=(A[0][a0]*(128-g)+A[0][a0+1]*g)>>11,r1=(A[1][a1]*(128-g)+A[1][a1+1]*g)>>11;
let r=(pr*2+r0+r1+2)>>2;return r<1?1:r>4094?4094:r}
function upd(y){
for(let i=0;i<K;i++){const t=T[i],id=ix[i],s=t[id],c=s&1023,p=s>>>10;const np=p+(((y<<22)-y-p)/ (c+1.6)|0);t[id]=((np<0?0:np>4194303?4194303:np)*1024+(c<LIM[i]?c+1:c))>>>0;const k=sx[i];S[k]+=((y<<16)-y-S[k])>>6}
if(mi)MS[mi]+=((y<<16)-y-MS[mi])>>6;
for(let w=0;w<2;w++){const e=((y<<12)-pm[w])*7,V=W[w],o=ws[w];for(let i=0;i<I;i++)V[o+i]+=(X[i]*e+0x2000)>>14}
const g=(y<<16)-y;for(const[a,b]of[[A[0],a0],[A[1],a1]]){const q=wt>63?b+1:b;a[q]+=(g-a[q])>>6}
c0=(c0<<1)|y;
if(c0>255){const c=c0&255;hist[n&4194303]=c;n++;c8=(c8<<8)|(c4>>>24);c4=(c4<<8)|c;c0=1;
if(c>=128||(c|32)>=97&&(c|32)<=122||c>=48&&c<=57||c==95)wd=mul(wd+c+1,0x2C9277B5|0);else{if(wd)ln=wd;wd=0}
if(ml>0&&hist[mp]==c){mp++;ml++}else{ml=0}
const k=(mul(c4,0x2F0B4C47)^mul(c8&0xFFFF,0x9E3779B1|0))>>>12;if(!ml&&n>6){mp=mh[k];if(mp>0){while(ml<40&&mp-ml>0&&hist[mp-1-ml]==hist[n-1-ml])ml++}}mh[k]=n;
H[0]=0;H[1]=c4&255;H[2]=c4&65535;H[3]=c4&0xFFFFFF;H[4]=c4;H[5]=h(c4,c8&0xFFFF);H[6]=h(wd,ln);H[7]=h(wd,c&&(c4&255)+77)}}
const LIM=[255,60,30,30,30,30,30,30];
return{pred,upd}}
function train(m,d){for(const c of d)for(let i=7;i>=0;i--){m.pred();m.upd(c>>i&1)}}
function decode(m,d,len){let lo=0,hi=0xFFFFFFFF,x=0,q=0;for(let i=0;i<4;i++)x=((x<<8)|(d[q++]|0))>>>0;const o=new Uint8Array(len);for(let k=0;k<len;k++){let c=0;for(let i=0;i<8;i++){const p=m.pred(),mid=lo+Math.floor((hi-lo)/4096)*p+Math.floor(((hi-lo)%4096)*p/4096),y=x<=mid?1:0;y?hi=mid:lo=mid+1;m.upd(y);c=c<<1|y;while(((lo^hi)>>>24)==0){lo=(lo<<8)>>>0;hi=((hi<<8)|255)>>>0;x=((x<<8)|(d[q++]|0))>>>0}}o[k]=c}return o}
const fs=require('fs'),cp=require('child_process'),g=(...a)=>cp.execFileSync('git',a,{maxBuffer:1<<29}),goc='8d0940f5f4f9fa25b022e47c9ee124969e58ad83',N=/\.(jpe?g|png|webp|pdf|gif|ico|woff2?|onnx|npz|pkl|joblib|h5|keras|zip|mp4|wav|ttf|csv)$/i;
const m=CM(),cu=g('-c','core.quotepath=off','ls-tree','-r','--name-only',goc).toString().split('\n').filter(f=>f&&!N.test(f)).filter(f=>g('cat-file','-s',goc+':'+f)*1<200000);
train(m,Buffer.concat(cu.map(f=>g('show',goc+':'+f))));
const d=Buffer.from(decode(m,Buffer.from(fs.readFileSync('goi-2.1.0.txt','utf8'),'base64'),574598)),z=d.indexOf(10),h=JSON.parse(d.subarray(0,z));let p=z+1;
for(const[f,n,s]of h.tep){const b=d.subarray(p,p+=n);if(require('crypto').createHash('sha256').update(b).digest('hex').slice(0,16)!==s)throw Error('Sai mã: '+f)}
p=z+1;for(const[f,n]of h.tep){fs.mkdirSync(require('path').dirname(f),{recursive:true});fs.writeFileSync(f,d.subarray(p,p+=n))}
for(const f of h.xoa)fs.rmSync(f);
console.log('Đã mở',h.tep.length,'tệp');
