#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <iostream>
#include <numeric>
#include <sstream>
#include <unordered_map>
#include <vector>
using namespace std;
struct V {
    double x=0,y=0;
    V operator+(V b)const{return {x+b.x,y+b.y};}
    V operator-(V b)const{return {x-b.x,y-b.y};}
    V operator*(double k)const{return {x*k,y*k};}
    double dot(V b)const{return x*b.x+y*b.y;}
    double len()const{return sqrt(dot(*this));}
    V unit()const{return *this*(1/max(1e-12,len()));}
};
double dist(V a,V b){return (a-b).len();}
double closest(V rel,V delta){
    double t=clamp(-rel.dot(delta)/max(1e-12,delta.dot(delta)),0.,1.);
    V d=rel+delta*t; return d.dot(d);
}
struct Ship {int id,team,hp,state; V p,velocity,move; int assigned=0;};
struct Planet {int id,owner,free,capacity,assigned=0; V p; double r,danger=1000;};
array<V,360> dirs;
int width,height,me,players,turn;
bool rush=false;
unordered_map<int,V> previous;
struct Game {
    vector<Ship> ships;
    vector<int> mine,foes,fleet;
    vector<Planet> planets;
    int miners=0;
    Game(string line){
        istringstream in(line); int teams,n,id,skip;
        in>>teams;
        if(!turn) players=teams;
        for(int i=0;i<teams;i++){
            in>>id>>n;
            for(int j=0;j<n;j++){
                Ship s{}; double vx,vy;
                in>>s.id>>s.p.x>>s.p.y>>s.hp>>vx>>vy>>s.state>>skip>>skip>>skip;
                s.team=id;
                if(previous.count(s.id)) s.velocity=s.p-previous[s.id];
                int idx=ships.size();
                (id==me?mine:foes).push_back(idx);
                if(id==me && !s.state) fleet.push_back(idx);
                ships.push_back(s);
            }
        }
        previous.clear(); for(auto &s:ships)previous[s.id]=s.p;
        miners=mine.size()-fleet.size();
        in>>n;
        for(int i=0;i<n;i++){
            Planet p{}; int owned,docked;
            in>>p.id>>p.p.x>>p.p.y>>skip>>p.r>>p.capacity>>skip>>skip>>owned>>p.owner>>docked;
            if(!owned)p.owner=-1;
            p.free=p.capacity-docked;
            while(docked--)in>>skip;
            for(int k:foes) if(!ships[k].state)p.danger=min(p.danger,dist(p.p,ships[k].p)-p.r);
            planets.push_back(p);
        }
    }
    void move(Ship& s,V target){
        // Aim past the nearest blocking planet along a tangent, preserving progress around large planets.
        V path=target-s.p, aim=target;
        double first=1e9;
        for(const auto& p:planets){
            V to=p.p-s.p; double projection=to.dot(path.unit()),d=to.len(), r=p.r+1.15;
            if(projection<=0 || projection>=path.len() || closest(s.p-p.p,path)>=r*r || projection>=first)continue;
            double a=atan2(to.y,to.x), side=(path.x*to.y-path.y*to.x)>0?-1:1;
            a+=side*(asin(min(1.,r/max(d,0.001)))+0.035);
            aim=s.p+V{cos(a),sin(a)}*max(7.,d);
            first=projection;
        }
        V v=aim-s.p;
        int base=lround(atan2(v.y,v.x)*180/M_PI);
        int speed=clamp(int(lround(v.len())),0,7);
        vector<int> near;
        vector<const Planet*> nearby;
        for(int k=0;k<(int)ships.size();k++){
            const Ship& o=ships[k];
            if(s.id!=o.id && dist(s.p,o.p)<15.2)near.push_back(k);
        }
        for(auto &p:planets)if(dist(s.p,p.p)<p.r+8)nearby.push_back(&p);
        for(int spread=0;spread<=150;spread+=5){
            for(int sign:{1,-1}){
                if(!spread && sign<0)continue;
                int a=(base+spread*sign+720)%360;
                for(int mag=speed;mag>=max(1,speed-(spread%15==0?4:1));--mag){
                    V delta=dirs[a]*mag,end=s.p+delta;
                    if(end.x<0.55||end.y<0.55||end.x>=width-0.55||end.y>=height-0.55)continue;
                    bool ok=true;
                    for(auto p:nearby) if(closest(s.p-p->p,delta)<pow(p->r+0.53,2)){ok=false;break;}
                    if(!ok)continue;
                    for(int k:near){
                        auto &o=ships[k]; V rel=s.p-o.p; V dv=delta-o.move;
                        // Initial ships can touch; allow trajectories that separate at once.
                        if(closest(rel,dv)<1.035 && !(rel.dot(dv)>0.001 && rel.dot(rel)>=0.9999)){ok=false;break;}
                    }
                    if(ok){s.move=delta; cout<<"t "<<s.id<<" "<<mag<<" "<<a<<" ";return;}
                }
            }
        }
    }
    V engagement(const Ship& s,V goal,int enemy){
        // Compare stopping points against a pursuit and a continuation of enemy velocity.
        // Reward friendly guns that can join the same volley and penalize concentrated fire.
        vector<int> attackers, allies;
        for(int k:foes)if(!ships[k].state && dist(s.p,ships[k].p)<22)attackers.push_back(k);
        if(attackers.empty())return goal;
        for(int k:fleet)if(ships[k].id!=s.id && dist(s.p,ships[k].p)<22)allies.push_back(k);
        if(attackers.size()>18 || allies.size()>24)return goal;
        V best=goal;
        double bestScore=-1e9;
        for(int step=0;step<25;step++){
            V end=s.p+(step==24?V{}:dirs[step*15]*7);
            if(end.x<1||end.y<1||end.x>width-1||end.y>height-1)continue;
            double hit=0,risk=0;
            for(int k:attackers){
                auto &e=ships[k];
                V advance=e.p+(s.p-e.p).unit()*min(7.,max(0.,dist(s.p,e.p)-3.0));
                V prediction=e.p+e.velocity;
                double range=min(dist(end,advance),dist(end,prediction));
                double exposure=clamp((9.-range)/4.,0.,1.);
                if(exposure<=0)continue;
                double cover=1;
                for(int j:allies){
                    auto &a=ships[j];
                    V v=a.move;
                    if(v.dot(v)<0.1)v=(e.p-a.p).unit()*min(6.,max(0.,dist(a.p,e.p)-3.));
                    cover+=clamp((9.-dist(a.p+v,advance))/5.,0.,1.);
                }
                risk+=exposure/cover;
                hit=max(hit,exposure*min(1.7,cover*0.6));
            }
            if(ships[enemy].state && dist(end,ships[enemy].p)<5)hit=max(hit,1.);
            double score=-dist(end,goal)+hit*7-risk*(s.hp<90?15:10);
            if(score>bestScore){bestScore=score;best=end;}
        }
        return best;
    }
    void play(){
        auto start=chrono::steady_clock::now();
        if(foes.empty()||fleet.empty())return;
        if(turn==0 && players==2){
            double gap=1e9;
            for(int k:foes) gap=min(gap,dist(ships[fleet.front()].p,ships[k].p));
            rush=gap<=102;
        }
        if(turn>34 || (turn>12 && fleet.size()<3))rush=false;
        vector<double> priority(ships.size(),1e6),home(ships.size(),1e6);
        for(int k:foes)for(int j:mine)if(ships[j].state)
            home[k]=min(home[k],dist(ships[k].p,ships[j].p));
        for(int i:fleet){
            for(int k:foes) priority[i]=min(priority[i],dist(ships[i].p,ships[k].p));
        }
        stable_sort(fleet.begin(),fleet.end(),[&](int i,int j){return priority[i]<priority[j];});
        // Preserve placement if our last few ships face several established fleets.
        array<int,4> populations{};
        for(int k:foes)populations[ships[k].team]++;
        int survivors=count_if(populations.begin(),populations.end(),[](int n){return n>0;});
        bool evacuate=players==4 && survivors>=2 && turn>40 && !miners && mine.size()<=3
            && *max_element(populations.begin(),populations.end())>int(mine.size()*5);
        int settlers=0;
        for(int i:fleet){
            if(chrono::duration<double>(chrono::steady_clock::now()-start).count()>1.35)break;
            Ship &s=ships[i]; int enemy=foes[0],mobile=-1;
            double best=1e9,nearest=1e9;
            for(int k:foes){
                Ship &e=ships[k];double d=dist(s.p,e.p);
                double value=d+(e.state?-14:0)+min(25,5*e.assigned)-max(0.,35-home[k])*0.75;
                if(value<best){best=value;enemy=k;}
                if(!e.state && d<nearest){nearest=d; mobile=k;}
            }
            int friends=0,threats=0; V center{};
            for(int j:fleet)if(dist(s.p,ships[j].p)<21){friends++;center=center+ships[j].p;}
            for(int k:foes)if(!ships[k].state && dist(s.p,ships[k].p)<25)threats++;
            if(evacuate && nearest<40){
                V escape=s.p;double bestClearance=-1e9;
                for(int a=0;a<360;a+=15){
                    V end=s.p+dirs[a]*24;
                    if(end.x<1 || end.x>width-1 || end.y<1 || end.y>height-1)continue;
                    double clearance=1e6;
                    for(int k:foes)if(!ships[k].state)clearance=min(clearance,dist(end,ships[k].p));
                    if(clearance>bestClearance){escape=end;bestClearance=clearance;}
                }
                move(s,escape);continue;
            }
            Planet *colony=nullptr;
            double price=1e9;
            for(auto &p:planets){
                if((p.owner!=-1&&p.owner!=me)||p.free<=p.assigned)continue;
                double d=dist(s.p,p.p)-p.r;
                double v=d+max(0.,55-p.danger)*1.1-1.7*min(6,p.capacity)+1.8*p.assigned;
                if(v<price){price=v;colony=&p;}
            }
            bool safe=nearest>51 || (nearest>32 && friends>=threats+4);
            // A rearward planet can safely sustain the opening defense with one miner.
            if(colony && !miners && !settlers && !rush && fleet.size()>=3 && nearest>34
                && colony->danger>45 && dist(s.p,colony->p)<colony->r+12)safe=true;
            bool develop=colony && !rush && safe && (miners+settlers<3 || (price<best*0.85+14 && (fleet.size()>3 || nearest>65)));
            if(develop){
                settlers++;colony->assigned++;
                if(dist(s.p,colony->p)<=colony->r+3.98)cout<<"d "<<s.id<<" "<<colony->id<<" ";
                else move(s,colony->p+(s.p-colony->p).unit()*(colony->r+2.65));
                continue;
            }
            Ship &e=ships[enemy]; e.assigned++;
            V target=e.p+e.velocity*(e.state?0:0.55);
            target=target+(s.p-target).unit()*(e.state?3.8:2.6);
            if(mobile>=0 && nearest<18 && threats>friends && !rush && home[mobile]>17){
                V rally=s.p+(s.p-ships[mobile].p).unit()*15;
                double cost=1e9;
                for(int j:fleet){
                    double d=dist(s.p,ships[j].p);
                    if(d<7 || dist(ships[j].p,ships[mobile].p)<nearest+3)continue;
                    if(d<cost){cost=d;rally=ships[j].p;}
                }
                target=rally;
            }else if(!e.state && threats && friends>1 && dist(center*(1./friends),s.p)>5 && nearest>12 && nearest<32){
                target=target+(center*(1./friends)-s.p)*1.2;
            }
            if(!rush && nearest<21 && dist(s.p,target)>0.8)target=engagement(s,target,enemy);
            move(s,target);
        }
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    for(int a=0;a<360;a++)dirs[a]={cos(a*M_PI/180),sin(a*M_PI/180)};
    if(!(cin>>me>>width>>height))return 0;
    string line;getline(cin,line);if(!getline(cin,line))return 0;
    cout<<"Meridian"<<endl;
    while(getline(cin,line)){Game game(line);game.play();cout<<endl;turn++;}
}
