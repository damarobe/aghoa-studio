// run_aghoa2s : AGHOA-II as reported in the paper (hunters first, bees take over when the hunters collapse).
// run_aghoa2  : AGHOA-II/c, the concurrent variant with entropic mirror-ascent allocation.
// The hunter move follows L-SRTDE (Stanovov & Semenkin 2024; released under GPL-3.0).
#pragma once
#include "baselines.h"
struct Opt{std::vector<std::pair<string,double>>kv;double get(const char*k,double d)const{for(auto&p:kv)if(p.first==k)return p.second;return d;}};

void run_aghoa2(Problem&P,Rng&r,const Opt&o){
  const int d=P.d,N0=(int)(o.get("n",20)*d),H=5,lam0=4+(int)(3*log(d));
  const double s0=o.get("s",0.5),smin=0.2,smax=0.8,eta=o.get("eta",0.3),nu=0.02,t0=o.get("t0",0.1);
  const bool inject=o.get("inj",1)>0,adapt=o.get("ad",1)>0,aware=o.get("ba",1)>0;
  int N=N0,k=0,slot=0;double SR=0.5;
  // population: raiders (Fr, FF) and marks (T, FT)
  Pop X,Fr,T;Vec F0,FF,FT;initpop(P,r,N,X,F0);
  for(int i:argsort(F0)){Fr.push_back(X[i]);FF.push_back(F0[i]);}
  T=Fr;FT=FF;
  Vec MC(H,1.0),sc,sd,u(d),dv(d),bx(d);
  // bee ball
  CMA bee;bool active=false,retired=false;int lam=(int)(o.get("lm",10)*lam0);
  double quota=0,bbest=INFINITY,z=0,share=s0;
  while(!P.done()){
    // ---------------- hunters: one generation of N raids ----------------
    auto o1=argsort(FT),o2=argsort(FF);
    Vec cw(N);double S=0;for(int i=0;i<N;i++){S+=exp(-3.0*i/N);cw[i]=S;}
    const int np=max(2,(int)(N*0.7*exp(-7*SR)));const double mF=0.4+tanh(5*SR)*0.25;
    sc.clear();sd.clear();const double g0=P.best;const long fe0=P.fe;
    for(int it=0;it<N;it++){
      int c=r.i(N),h=r.i(H),p,a,b;
      do p=o1[r.i(np)];while(p==c);
      do{double q=r.u()*S;a=o2[min(N-1,(int)(std::lower_bound(cw.begin(),cw.end(),q)-cw.begin()))];}while(a==p);
      do b=o1[r.i(N)];while(b==p||b==a);
      double F;do F=mF+0.02*r.n();while(F<0||F>1);
      const double cr=clip(MC[h]+0.05*r.n(),0,1);const int jr=r.i(d);int ac=0;
      for(int j=0;j<d;j++)dv[j]=F*(T[p][j]-Fr[c][j])+F*(Fr[a][j]-T[b][j]);
      for(int j=0;j<d;j++){
        if(j==jr||r.u()<cr){double v=Fr[c][j]+dv[j];if(v<P.lo[j]||v>P.hi[j])v=r.u(P.lo[j],P.hi[j]);u[j]=v;ac++;}
        else u[j]=Fr[c][j];}
      const double f=P(u.data());
      if(f<=FF[c]){sd.push_back(fabs(FF[c]-f));sc.push_back((double)ac/d);T.push_back(u);FT.push_back(f);Fr[slot]=u;FF[slot]=f;slot=(slot+1)%N;}}
    SR=(double)sc.size()/N;
    const int Nn=max(4,(int)((4.0-N0)/P.maxFE*P.fe+N0));
    while(N>Nn){int w=std::max_element(FF.begin(),FF.end())-FF.begin();Fr.erase(Fr.begin()+w);FF.erase(FF.begin()+w);N--;}
    if(slot>=N)slot=0;
    if(sc.size()){double w=0,m1=0,m2=0;for(double q:sd)w+=q;
      if(w>0){for(size_t i=0;i<sc.size();i++){m1+=sd[i]*sc[i];m2+=sd[i]*sc[i]*sc[i];}MC[k]=0.5*(MC[k]+(fabs(m1/w)>1e-8?m2/m1:1.0));}
      k=(k+1)%H;}
    {auto q=argsort(FT);Pop T2(N);Vec F2(N);for(int i=0;i<N;i++){T2[i]=T[q[i]];F2[i]=FT[q[i]];}T.swap(T2);FT.swap(F2);}
    const double g1=P.best;
    // ---------------- bees: spend the matching quota ----------------
    if(share>0&&!retired&&P.prog()>=t0){
      quota+=(P.fe-fe0)*share/(1-share);
      while(quota>=lam&&!P.done()&&!retired){
        if(!active){Vec m(d);for(int j=0;j<d;j++)m[j]=r.u(P.lo[j],P.hi[j]);bee.init(m,0.3*(P.hi[0]-P.lo[0]),lam,true);active=true;bbest=INFINITY;}
        const long f0=P.fe;const bool go=bee.step(P,r);quota-=P.fe-f0;
        const int bi=std::min_element(bee.Fs.begin(),bee.Fs.end())-bee.Fs.begin();
        if(bee.Fs[bi]<bbest){bbest=bee.Fs[bi];for(int j=0;j<d;j++)bx[j]=clip(bee.Xs[bi][j],P.lo[j],P.hi[j]);}
        if(!go){ // the ball has collapsed: report, then plan the next one
          if(inject){int w=std::max_element(FT.begin(),FT.end())-FT.begin();if(bbest<FT[w]){T[w]=bx;FT[w]=bbest;}}
          active=false;double ln=min(2.0*lam,10.0*N0);
          if(aware){ln=min(ln,floor((P.maxFE-P.fe)*share/max(1L,bee.g)));if(ln<lam0){retired=true;ln=lam0;}}
          lam=(int)ln;}}}
    if(adapt){const double rH=g1<g0,rB=P.best<g1;z=(1-nu)*z+eta*(rB-rH);share=smin+(smax-smin)/(1+exp(-z));}
  }}

// ---------------------------------------------------------------------------------------------
// AGHOA-II. Hunters run exactly as L-SRTDE until raiders and marks have collapsed to one point or
// one value; every evaluation left at that moment is given to the bees.
void run_aghoa2s(Problem&P,Rng&r,const Opt&o){
  const int d=P.d,N0=20*d,H=5,lam0=4+(int)(3*log(d));
  const double tolx=o.get("tx",1e-10),tolf=o.get("tf",1e-12);const bool noBees=o.get("nobees",0)>0;
  int N=N0,k=0,slot=0;double SR=0.5;
  Pop X,Fr,T;Vec F0,FF,FT;initpop(P,r,N,X,F0);
  for(int i:argsort(F0)){Fr.push_back(X[i]);FF.push_back(F0[i]);}
  T=Fr;FT=FF;
  Vec MC(H,1.0),sc,sd,u(d);
  // ---- phase 1: hunters
  while(!P.done()){
    auto o1=argsort(FT),o2=argsort(FF);
    Vec cw(N);double S=0;for(int i=0;i<N;i++){S+=exp(-3.0*i/N);cw[i]=S;}
    const int np=max(2,(int)(N*0.7*exp(-7*SR)));const double mF=0.4+tanh(5*SR)*0.25;
    sc.clear();sd.clear();
    for(int it=0;it<N;it++){
      int c=r.i(N),h=r.i(H),p,a,b;
      do p=o1[r.i(np)];while(p==c);
      do{double q=r.u()*S;a=o2[min(N-1,(int)(std::lower_bound(cw.begin(),cw.end(),q)-cw.begin()))];}while(a==p);
      do b=o1[r.i(N)];while(b==p||b==a);
      double F;do F=mF+0.02*r.n();while(F<0||F>1);
      const double cr=clip(MC[h]+0.05*r.n(),0,1);const int jr=r.i(d);int ac=0;
      for(int j=0;j<d;j++){
        if(j==jr||r.u()<cr){double v=Fr[c][j]+F*(T[p][j]-Fr[c][j])+F*(Fr[a][j]-T[b][j]);if(v<P.lo[j]||v>P.hi[j])v=r.u(P.lo[j],P.hi[j]);u[j]=v;ac++;}
        else u[j]=Fr[c][j];}
      const double f=P(u.data());
      if(f<=FF[c]){ // as in the released L-SRTDE code, the gain is read after the slot has been overwritten
        sd.push_back(slot==c?0.0:fabs(FF[c]-f));sc.push_back((double)ac/d);T.push_back(u);FT.push_back(f);Fr[slot]=u;FF[slot]=f;slot=(slot+1)%N;}}
    SR=(double)sc.size()/N;
    const int Nn=max(4,(int)((4.0-N0)/P.maxFE*P.fe+N0));
    while(N>Nn){int w=std::max_element(FF.begin(),FF.end())-FF.begin();Fr.erase(Fr.begin()+w);FF.erase(FF.begin()+w);N--;}
    if(slot>=N)slot=0;
    if(sc.size()){double w=0,m1=0,m2=0;for(double q:sd)w+=q;
      if(w>0){for(size_t i=0;i<sc.size();i++){m1+=sd[i]*sc[i];m2+=sd[i]*sc[i]*sc[i];}MC[k]=0.5*(MC[k]+(fabs(m1/w)>1e-8?m2/m1:1.0));}
      k=(k+1)%H;}
    {auto q=argsort(FT);Pop T2(N);Vec F2(N);for(int i=0;i<N;i++){T2[i]=T[q[i]];F2[i]=FT[q[i]];}T.swap(T2);FT.swap(F2);}
    if(noBees)continue;
    // collapse test on raiders and marks together
    const double fl=min(FT[0],*std::min_element(FF.begin(),FF.end())),fh=max(FT[N-1],*std::max_element(FF.begin(),FF.end()));
    double wx=0;for(int j=0;j<d;j++){double a=INFINITY,b=-INFINITY;for(int i=0;i<N;i++){a=min(a,min(T[i][j],Fr[i][j]));b=max(b,max(T[i][j],Fr[i][j]));}wx=max(wx,(b-a)/(P.hi[j]-P.lo[j]));}
    if(wx<tolx||fh-fl<tolf*max(1.0,fabs(fl)))break;}
  P.tau=P.prog();P.ftau=P.best;
  // ---- phase 2: bees
  int lam=(int)(o.get("lm",10)*lam0);
  while(!P.done()){
    Vec m(d);for(int j=0;j<d;j++)m[j]=r.u(P.lo[j],P.hi[j]);
    CMA bee;bee.init(m,0.3*(P.hi[0]-P.lo[0]),lam,true);
    while(!P.done()&&bee.step(P,r));
    lam=max(lam0,(int)min(min(2.0*lam,10.0*N0),floor((double)(P.maxFE-P.fe)/max(1L,bee.g))));}
}
