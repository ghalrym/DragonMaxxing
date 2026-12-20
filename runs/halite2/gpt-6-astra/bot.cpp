#include <bits/stdc++.h>
using namespace std;
struct V {double x=0,y=0; V operator+(V b)const{return{x+b.x,y+b.y};} V operator-(V b)const{return{x-b.x,y-b.y};} V operator*(double k)const{return{x*k,y*k};}};
double dot(V a,V b){return a.x*b.x+a.y*b.y;} double norm(V a){return sqrt(dot(a,a));} double dist(V a,V b){return norm(a-b);} V unit(V a){return a*(1/max(1e-9,norm(a)));}
double segment(V a,V b,V p){V v=b-a; double t=clamp(dot(p-a,v)/max(1e-12,dot(v,v)),0.,1.);return dist(a+v*t,p);}
struct S{int id,owner,hp,status,planet;V p,v;bool planned=false;};
struct P{int id,hp,slots,owner,used,assigned=0;double r;V p;};
unordered_map<int,V> previous; vector<S>s;vector<P>p;int me,w,h,turn=0; V dirs[360];
bool parse(string line){istringstream in(line);int n; if(!(in>>n))return false;s.clear();p.clear();for(int i=0;i<n;i++){int owner,k;in>>owner>>k;for(int j=0;j<k;j++){S a;double vx,vy;int progress,cool;in>>a.id>>a.p.x>>a.p.y>>a.hp>>vx>>vy>>a.status>>a.planet>>progress>>cool;a.owner=owner;s.push_back(a);}}in>>n;for(int i=0;i<n;i++){P a;int prod,res,owned,owner;in>>a.id>>a.p.x>>a.p.y>>a.hp>>a.r>>a.slots>>prod>>res>>owned>>owner>>a.used;a.owner=owned?owner:-1;for(int j=0;j<a.used;j++){int id;in>>id;}p.push_back(a);}return bool(in);}
int main(){ios::sync_with_stdio(false);cin.tie(nullptr);string line;if(!(cin>>me>>w>>h))return 0;getline(cin,line);if(!getline(cin,line)||!parse(line))return 0;for(int a=0;a<360;a++)dirs[a]={cos(a*M_PI/180),sin(a*M_PI/180)};cout<<"Astra Vanguard"<<endl;
while(getline(cin,line)&&parse(line)){
auto begin=chrono::steady_clock::now();turn++; for(auto &ship:s){auto it=previous.find(ship.id);if(ship.owner!=me && !ship.status && it!=previous.end()){ship.v=ship.p-it->second;if(norm(ship.v)>7.01)ship.v={};}previous[ship.id]=ship.p;} vector<int>mine,enemies,free;int docked=0;for(int i=0;i<(int)s.size();i++){if(s[i].owner==me){mine.push_back(i);if(s[i].status==0)free.push_back(i);else docked++;}else enemies.push_back(i);}
vector<double>near(s.size(),1e9);for(int i:mine)for(int j:enemies)if(!s[j].status)near[i]=min(near[i],dist(s[i].p,s[j].p));
stable_sort(free.begin(),free.end(),[&](int a,int b){return near[a]<near[b];});
vector<int> attacks(s.size());ostringstream out;
for(int i:free){S &a=s[i];V target=a.p;bool combat=false;int victim=-1;double best=1e20;
// Prioritize threats near our production, with balanced target allocation.
for(int j:enemies){double d=dist(a.p,s[j].p);double score=d+(s[j].status? -13.:0.)+attacks[j]*5.;if(!s[j].status){double asset=1e9;for(int k:mine)if(s[k].status)asset=min(asset,dist(s[k].p,s[j].p));if(asset<25)score-=max(0.,25-asset)*.7;}
if(score<best){best=score;victim=j;}}
int planet=-1;double ps=1e20;
for(int k=0;k<(int)p.size();k++){P &b=p[k];if((b.owner!=-1&&b.owner!=me)||b.used+b.assigned>=b.slots)continue;double d=max(0.,dist(a.p,b.p)-b.r-3.);V landing=b.p+unit(a.p-b.p)*(b.r+3.);double danger=1e9;for(int j:enemies)if(!s[j].status)danger=min(danger,dist(landing,s[j].p));if(danger<25 && near[i]<32)continue;double score=d+2.5*b.assigned+ (b.used==0?-3.:0.) + .035*dist(b.p,{w*.5,h*.5});if(danger<d+20)score+=18;if(score<ps){ps=score;planet=k;}}
bool expand=planet>=0 && (victim<0||near[i]>26) && (docked<3||ps<best*.85+5 || docked<int(mine.size()*.48));
if(expand){P &b=p[planet];b.assigned++;if(dist(a.p,b.p)<=b.r+4. && near[i]>28){out<<"d "<<a.id<<' '<<b.id<<' ';a.planned=true;continue;}target=b.p+unit(a.p-b.p)*(b.r+3.0);}
else if(victim>=0){combat=true;attacks[victim]++;S &e=s[victim];V ep=e.p+e.v*.65;target=ep+unit(a.p-ep)*(e.status?4.3:3.0);}
else if(planet>=0){P &b=p[planet];b.assigned++;target=b.p+unit(a.p-b.p)*(b.r+3.);}
vector<int> close,foes,friends,planets;
for(int j=0;j<(int)s.size();j++)if(j!=i&&dist(a.p,s[j].p)<24){close.push_back(j);if(s[j].owner==me&&!s[j].status)friends.push_back(j);else if(s[j].owner!=me)foes.push_back(j);}
for(int k=0;k<(int)p.size();k++)if(dist(a.p,p[k].p)<p[k].r+15)planets.push_back(k);
// Route around a blocking planet using a tangent waypoint.
V route=target;double first=1e20;int block=-1;for(int k=0;k<(int)p.size();k++){double r=p[k].r+.85;if(segment(a.p,target,p[k].p)<r&&dist(target,p[k].p)>r){double d=dist(a.p,p[k].p);if(d<first){first=d;block=k;}}}
if(block>=0){P &b=p[block];double d=dist(a.p,b.p),r=b.r+1.2;double theta=atan2(a.p.y-b.p.y,a.p.x-b.p.x),off=acos(clamp(r/max(r,d),0.,1.));double bs=1e20;for(int sign:{-1,1}){double ang=theta+sign*(off+.22);V v=b.p+V{cos(ang),sin(ang)}*(r+.6);double sc=dist(a.p,v)+dist(v,target);if(sc<bs){bs=sc;route=v;}}}
int base=(int)round(atan2(route.y-a.p.y,route.x-a.p.x)*180/M_PI+360)%360;double localSupport=1;for(int j:friends)if(dist(a.p,s[j].p)<13)localSupport+=s[j].hp/255.;double opposition=0;for(int j:foes)if(!s[j].status&&dist(a.p,s[j].p)<18)opposition+=s[j].hp/255.;bool retreat=combat&&opposition>localSupport*1.15;
auto safe=[&](V v){V end=a.p+v;if(end.x<.6||end.y<.6||end.x>w-.6||end.y>h-.6)return false;for(int k:planets)if(segment(a.p,end,p[k].p)<p[k].r+.6)return false;for(int j:close){S &b=s[j];V bv=b.v;if(segment(a.p-b.p,a.p-b.p+v-bv,{0,0})<1.04)return false;}return true;};
double bv=-1e30;V move{};int speed=0,angle=0;
for(int step=0;step<73;step++){int offset=step==0?0:((step+1)/2)*5*(step%2?1:-1);int ang=(base+offset+720)%360;for(int speed0=7;speed0>=0;speed0--){if(speed0==0&&step)continue;V v=dirs[ang]*speed0;if(!safe(v))continue;V end=a.p+v;double score=-dist(end,route)-.015*abs(offset);if(combat&&!foes.empty()){
double danger=0,reward=0;for(int j:foes){S &e=s[j];double d=dist(end,e.p+e.v*.65);if(e.status){if(d<5.)reward+=2.;continue;}double support=1;for(int k:friends)if(dist(s[k].p+s[k].v,e.p)<12)support+=.8;double exposure=max(0.,12.-d)/7.;danger+=exposure/support;if(d<5.)reward+=2.;}
score+=reward;score-=danger*(retreat?16.:3.);if(retreat){double closest=50;for(int j:foes)if(!s[j].status)closest=min(closest,dist(end,s[j].p));score+=2.0*min(closest,14.);}
}if(score>bv){bv=score;move=v;speed=speed0;angle=ang;}}
}
a.v=move;a.planned=true;if(speed)out<<"t "<<a.id<<' '<<speed<<' '<<angle<<' ';
}
cout<<out.str()<<endl;double ms=chrono::duration<double,milli>(chrono::steady_clock::now()-begin).count();
}return 0;}
