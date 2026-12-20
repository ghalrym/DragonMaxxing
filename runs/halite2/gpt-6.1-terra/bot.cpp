#include "hlt/hlt.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
using namespace std; using namespace hlt;
struct V { double x,y; V operator-(V b)const{return{x-b.x,y-b.y};} V operator+(V b)const{return{x+b.x,y+b.y};} V operator*(double s)const{return{x*s,y*s};} };
double norm(V a){return hypot(a.x,a.y);} V loc(Location a){return {a.pos_x,a.pos_y};}
double closest(V p,V v){double d=v.x*v.x+v.y*v.y; double t=d?max(0.,min(1.,-(p.x*v.x+p.y*v.y)/d)):0;return norm(p+v*t);}
int main(){auto meta=initialize("DragonTerra"); int me=meta.player_id,turn=0; vector<Move> moves; for(;;){auto start=chrono::steady_clock::now(); auto map=in::get_map(); if(!cin)break; moves.clear(); vector<Ship> mine, enemy; for(auto &kv:map.ships) for(auto&s:kv.second) (kv.first==me?mine:enemy).push_back(s); vector<V> velocity(mine.size(),{0,0}); vector<int> reserved(map.planets.size());
 for(size_t i=0;i<mine.size();i++){auto &s=mine[i]; if(s.docking_status!=ShipDockingStatus::Undocked)continue; V p=loc(s.location); double nearest=1e9; const Ship* foe=nullptr; for(auto &e:enemy){double d=norm(p-loc(e.location)); if(d<nearest){nearest=d;foe=&e;}}
 int pi=-1; double best=1e9; for(int k=0;k<(int)map.planets.size();k++){auto &pl=map.planets[k]; if((pl.owned&&pl.owner_id!=me)||pl.docked_ships.size()+reserved[k]>=pl.docking_spots)continue; double d=norm(p-loc(pl.location))-pl.radius; double danger=1e9; for(auto&e:enemy) danger=min(danger,norm(loc(pl.location)-loc(e.location))-pl.radius); double score=d+reserved[k]*5+(danger<20?30:0)-min(4u,pl.docking_spots)*1.2; if(score<best){best=score;pi=k;}}
 bool fight=foe && (nearest<24 || pi<0); V target; double desired=0; if(fight){ target=loc(foe->location); desired=foe->docking_status==ShipDockingStatus::Undocked?3.8:2.0; }else if(pi>=0){auto &pl=map.planets[pi]; reserved[pi]++; if(s.can_dock(pl) && nearest>18){moves.push_back(Move::dock(s.entity_id,pl.entity_id)); continue;} target=loc(pl.location); desired=pl.radius+3.5; }else continue;
 V diff=target-p; double dist=norm(diff), angle=atan2(diff.y,diff.x); int speed=min(7,max(0,(int)ceil(dist-desired))); if(fight && nearest<5) speed=0;
 bool found=false; for(int step=0;step<91&&!found;step++){int off=step==0?0:((step+1)/2)*(step%2?1:-1)*3; int deg=((int)round(angle*180/M_PI)+off+720)%360; double a=deg*M_PI/180; for(int sp=speed;sp>=1;sp--){V v={sp*cos(a),sp*sin(a)},end=p+v; if(end.x<0.6||end.y<0.6||end.x>map.map_width-0.6||end.y>map.map_height-0.6)continue; bool ok=true; for(auto &pl:map.planets){if(closest(p-loc(pl.location),v)<pl.radius+0.65){ok=false;break;}} if(!ok)continue; for(size_t j=0;j<mine.size();j++){if(j==i)continue; if(closest(p-loc(mine[j].location),v-velocity[j])<1.05){ok=false;break;}} if(!ok)continue; for(auto&e:enemy){if(closest(p-loc(e.location),v)<1.1){ok=false;break;}} if(ok){velocity[i]=v;moves.push_back(Move::thrust(s.entity_id,sp,deg));found=true;break;}} }
 }
 if(!out::send_moves(moves))break; auto ms=chrono::duration<double,milli>(chrono::steady_clock::now()-start).count();  turn++; }
}
