#include "aghoa2.h"
#include <map>
#include <chrono>
// usage: aghoa SUITE D BUDGET RUNS F1,F2,.. ALG[:k=v:k=v] OUTFILE   (one process per algorithm)
// OUTFILE: float64 rows  func run final_error seconds curve[200]
int main(int c,char**v){int suite=atoi(v[1]),d=atoi(v[2]);long B=atol(v[3]);int R=atoi(v[4]);vector<int>fs;for(char*t=strtok(strdup(v[5]),",");t;t=strtok(0,","))fs.push_back(atoi(t));
  string al=v[6];Opt o;{vector<string>q;char*s=strdup(v[6]);for(char*t=strtok(s,":");t;t=strtok(0,":"))q.push_back(t);al=q[0];for(size_t i=1;i<q.size();i++){auto e=q[i].find('=');o.kv.push_back({q[i].substr(0,e),atof(q[i].c_str()+e+1)});}}
  string sn=o.get("pair",0)>0?string("lsrtde"):al; /* pair=1: same seeds as L-SRTDE */ uint64_t ah=1469598103934665603ULL;for(char ch:sn)ah=(ah^ch)*1099511628211ULL;
  FILE*f=fopen(v[7],"wb");FILE*ft=al=="aghoa2s"?fopen((string(v[7])+".tau").c_str(),"w"):0;
  for(int fn:fs)for(int k=0;k<R;k++){uint64_t seed=ah^(uint64_t)(suite*1000003ULL+fn*10007ULL+d*101ULL)*0x9e3779b97f4a7c15ULL;seed+=k*7919ULL+(uint64_t)o.get("seed",0)*1000000007ULL;Rng r(seed);Problem P(suite,fn,d,B);auto t0=std::chrono::steady_clock::now();
    if(al=="pso")run_pso(P,r);else if(al=="de")run_de(P,r);else if(al=="abc")run_abc(P,r);else if(al=="gwo")run_gwo(P,r);else if(al=="hho")run_hho(P,r);else if(al=="aghoa1")run_aghoa1(P,r);
    else if(al=="lshade")run_shade(P,r,false);else if(al=="jso")run_shade(P,r,true);else if(al=="lsrtde")run_lsrtde(P,r);else if(al=="ipop")run_ipop(P,r,o.get("lm",1));else if(al=="aghoa2s")run_aghoa2s(P,r,o);else if(al=="aghoa2")run_aghoa2(P,r,o);else return 2;
    double s=std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count();double e=P.best;if(suite>=17&&e<1e-8)e=0;double row[4]={(double)fn,(double)k,e,s};fwrite(row,8,4,f);while(P.ci<P.NC)P.curve[P.ci++]=(float)P.best;if(ft)fprintf(ft,"%d %d %.6f %.17g %.17g\n",fn,k,P.tau,P.ftau,P.best);double cu[200];for(int i=0;i<200;i++)cu[i]=P.curve[i];fwrite(cu,8,200,f);}
  fclose(f);if(ft)fclose(ft);return 0;}
