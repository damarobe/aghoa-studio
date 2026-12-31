#pragma once
#include "core_fast.h"
typedef vector<Vec> Pop;
inline vector<int> argsort(const Vec&f){vector<int>o(f.size());std::iota(o.begin(),o.end(),0);std::stable_sort(o.begin(),o.end(),[&](int a,int b){return f[a]<f[b];});return o;}
inline double clip(double v,double a,double b){return v<a?a:v>b?b:v;}
inline double levy(Rng&r,double b=1.5){static double s=pow(tgamma(1+b)*sin(Pi*b/2)/(tgamma((1+b)/2)*b*pow(2,(b-1)/2)),1/b);double v;do v=fabs(r.n());while(v==0);return s*r.n()/pow(v,1/b);}
inline void initpop(Problem&P,Rng&r,int N,Pop&X,Vec&F){X.assign(N,Vec(P.d));F.assign(N,0);for(int i=0;i<N;i++){for(int j=0;j<P.d;j++)X[i][j]=r.u(P.lo[j],P.hi[j]);F[i]=P(X[i].data());}}

void run_pso(Problem&P,Rng&r){int N=40,d=P.d;Pop X;Vec F;initpop(P,r,N,X,F);Pop V(N,Vec(d,0)),B=X;Vec FB=F;Vec g=P.xb;double fg=P.best;
  while(!P.done()){for(int i=0;i<N;i++){for(int j=0;j<d;j++){double vm=0.2*(P.hi[j]-P.lo[j]);V[i][j]=clip(0.729*V[i][j]+1.49445*r.u()*(B[i][j]-X[i][j])+1.49445*r.u()*(g[j]-X[i][j]),-vm,vm);X[i][j]=clip(X[i][j]+V[i][j],P.lo[j],P.hi[j]);}
      F[i]=P(X[i].data());if(F[i]<FB[i]){FB[i]=F[i];B[i]=X[i];}}
    for(int i=0;i<N;i++)if(FB[i]<fg){fg=FB[i];g=B[i];}}}

void run_de(Problem&P,Rng&r){int N=40,d=P.d;Pop X;Vec F;initpop(P,r,N,X,F);Pop U=X;
  while(!P.done()){for(int i=0;i<N;i++){int a,b,c;do a=r.i(N);while(a==i);do b=r.i(N);while(b==i||b==a);do c=r.i(N);while(c==i||c==a||c==b);int jr=r.i(d);for(int j=0;j<d;j++)U[i][j]=(j==jr||r.u()<0.9)?clip(X[a][j]+0.5*(X[b][j]-X[c][j]),P.lo[j],P.hi[j]):X[i][j];}
    for(int i=0;i<N;i++){double f=P(U[i].data());if(f<=F[i]){F[i]=f;X[i]=U[i];}}}}

void run_abc(Problem&P,Rng&r){int S=20,d=P.d,lim=S*d;Pop X;Vec F;initpop(P,r,S,X,F);vector<int>T(S,0);Vec u;
  auto st=[&](int i){int k;do k=r.i(S);while(k==i);int j=r.i(d);u=X[i];u[j]=clip(u[j]+r.u(-1,1)*(u[j]-X[k][j]),P.lo[j],P.hi[j]);double f=P(u.data());if(f<=F[i]){if(f<F[i])T[i]=0;else T[i]++;F[i]=f;X[i]=u;}else T[i]++;};
  while(!P.done()){for(int i=0;i<S;i++)st(i);Vec q(S);double s=0;for(int i=0;i<S;i++){q[i]=F[i]>=0?1/(1+F[i]):1+fabs(F[i]);s+=q[i];}
    for(int k=0;k<S;k++){double t=r.u()*s;int i=0;while(i<S-1&&(t-=q[i])>0)i++;st(i);}
    int m=std::max_element(T.begin(),T.end())-T.begin();if(T[m]>=lim){for(int j=0;j<d;j++)X[m][j]=r.u(P.lo[j],P.hi[j]);F[m]=P(X[m].data());T[m]=0;}}}

void run_gwo(Problem&P,Rng&r){int N=40,d=P.d;Pop X;Vec F;initpop(P,r,N,X,F);Vec A(d),B(d),D(d);double fa=INFINITY,fb=fa,fd=fa;
  auto lead=[&](){for(int i=0;i<N;i++){if(F[i]<fa){fd=fb;D=B;fb=fa;B=A;fa=F[i];A=X[i];}else if(F[i]>fa&&F[i]<fb){fd=fb;D=B;fb=F[i];B=X[i];}else if(F[i]>fb&&F[i]<fd){fd=F[i];D=X[i];}}};lead();
  while(!P.done()){double a=2*(1-P.prog());for(int i=0;i<N;i++){for(int j=0;j<d;j++){auto h=[&](const Vec&L){double A1=2*a*r.u()-a,C=2*r.u();return L[j]-A1*fabs(C*L[j]-X[i][j]);};X[i][j]=clip((h(A)+h(B)+h(D))/3,P.lo[j],P.hi[j]);}F[i]=P(X[i].data());}lead();}}

void run_hho(Problem&P,Rng&r){int N=40,d=P.d;Pop X;Vec F;initpop(P,r,N,X,F);Vec R=P.xb;double fr=P.best;Vec Y(d),Z(d),m(d);
  while(!P.done()){double E1=2*(1-P.prog());for(int i=0;i<N;i++){double E0=2*r.u()-1,Es=E1*E0;for(int j=0;j<d;j++){m[j]=0;for(int k=0;k<N;k++)m[j]+=X[k][j];m[j]/=N;}
      if(fabs(Es)>=1){double q=r.u();int k=r.i(N);if(q<0.5){double a=r.u(),b=r.u();Vec Xk=X[k];for(int j=0;j<d;j++)X[i][j]=Xk[j]-a*fabs(Xk[j]-2*b*X[i][j]);}else{double a=r.u(),b=r.u();for(int j=0;j<d;j++)X[i][j]=(R[j]-m[j])-a*((P.hi[j]-P.lo[j])*b+P.lo[j]);}}
      else{double q=r.u(),J=2*(1-r.u());if(q>=0.5){if(fabs(Es)<0.5)for(int j=0;j<d;j++)X[i][j]=R[j]-Es*fabs(R[j]-X[i][j]);else for(int j=0;j<d;j++)X[i][j]=(R[j]-X[i][j])-Es*fabs(J*R[j]-X[i][j]);}
        else{bool hard=fabs(Es)<0.5;for(int j=0;j<d;j++)Y[j]=clip(R[j]-Es*fabs(J*R[j]-(hard?m[j]:X[i][j])),P.lo[j],P.hi[j]);double fy=P(Y.data());if(fy<F[i]){X[i]=Y;F[i]=fy;}else{for(int j=0;j<d;j++)Z[j]=clip(Y[j]+r.u()*0.01*levy(r),P.lo[j],P.hi[j]);double fz=P(Z.data());if(fz<F[i]){X[i]=Z;F[i]=fz;}}}}
      for(int j=0;j<d;j++)X[i][j]=clip(X[i][j],P.lo[j],P.hi[j]);}
    for(int i=0;i<N;i++){F[i]=P(X[i].data());if(F[i]<fr){fr=F[i];R=X[i];}}}}

// AGHOA (first version), implemented from its published specification
void run_aghoa1(Problem&P,Rng&r){int N=40,d=P.d,Nh=16,Nb=24,K=4,Ng=6;Pop X;Vec F;initpop(P,r,N,X,F);Pop lo(K,Vec(d)),hi=lo,el=lo;vector<int>cnt(K,0),as(N,0);Vec Dl(d),Dh(d);Vec g=P.xb;double fg=P.best;int stall=0;long t=0;Pop Y(N,Vec(d));Vec FY(N);
  while(P.fe+N<=P.maxFE){double pi=P.prog(),al=0.01*(1-pi),ga=0.05*(1-pi),th=0.15*(1-pi);auto o=argsort(F);
    if(t%10==0){Pop C(K);{vector<int>q(N);std::iota(q.begin(),q.end(),0);for(int k=0;k<K;k++){std::swap(q[k],q[k+r.i(N-k)]);C[k]=X[q[k]];}}
      for(int it=0;it<8;it++){for(int i=0;i<N;i++){double b=INFINITY;for(int k=0;k<K;k++){double s=0;for(int j=0;j<d;j++){double q=X[i][j]-C[k][j];s+=q*q;}if(s<b){b=s;as[i]=k;}}}
        for(int k=0;k<K;k++){Vec s(d,0);int c=0;for(int i=0;i<N;i++)if(as[i]==k){c++;for(int j=0;j<d;j++)s[j]+=X[i][j];}cnt[k]=c;if(c){for(int j=0;j<d;j++)C[k][j]=s[j]/c;}else C[k]=X[r.i(N)];}}
      for(int k=0;k<K;k++)if(cnt[k]){double fb=INFINITY;for(int j=0;j<d;j++){lo[k][j]=INFINITY;hi[k][j]=-INFINITY;}for(int i=0;i<N;i++)if(as[i]==k){if(F[i]<fb){fb=F[i];el[k]=X[i];}for(int j=0;j<d;j++){lo[k][j]=min(lo[k][j],X[i][j]);hi[k][j]=max(hi[k][j],X[i][j]);}}
        for(int j=0;j<d;j++){double w=0.1*(P.hi[j]-P.lo[j]);lo[k][j]=max(P.lo[j],lo[k][j]-w);hi[k][j]=min(P.hi[j],hi[k][j]+w);if(hi[k][j]<=lo[k][j])hi[k][j]=lo[k][j]+1e-12;}}
      int ks=as[o[0]];Dl=lo[ks];Dh=hi[ks];if(cnt[ks]>=2){int js=0;for(int j=1;j<d;j++)if(Dh[j]-Dl[j]>Dh[js]-Dl[js])js=j;Vec c;for(int i=0;i<N;i++)if(as[i]==ks)c.push_back(X[i][js]);std::sort(c.begin(),c.end());int n=c.size();double m=n%2?c[n/2]:0.5*(c[n/2-1]+c[n/2]);if(X[o[0]][js]<=m)Dh[js]=m;else Dl[js]=m;}}
    vector<int>occ;for(int k=0;k<K;k++)if(cnt[k])occ.push_back(k);
    double mu=0,sd=0;for(double f:F)mu+=f/N;for(double f:F)sd+=(f-mu)*(f-mu)/N;sd=sqrt(sd)+1e-12;
    for(int h=0;h<Nh;h++){int i=o[Nb+h],k=occ[h%occ.size()];if(r.u()<0.35)for(int j=0;j<d;j++)Y[i][j]=X[i][j]+al*levy(r)*(P.hi[j]-P.lo[j]);else if(r.u()<0.5)for(int j=0;j<d;j++)Y[i][j]=X[i][j]+r.u()*(el[k][j]-X[i][j])+al*levy(r)*(hi[k][j]-lo[k][j]);else for(int j=0;j<d;j++)Y[i][j]=r.u(lo[k][j],hi[k][j]);}
    for(int b=0;b<Nb;b++){int i=o[b];for(int j=0;j<d;j++){double y=clip(X[i][j]+r.u()*(X[o[0]][j]-X[i][j])+ga*r.n()*(P.hi[j]-P.lo[j]),P.lo[j],P.hi[j]);if(b<Ng)y=clip(y,Dl[j],Dh[j]);Y[i][j]=y;}}
    for(int i=0;i<N;i++){for(int j=0;j<d;j++)Y[i][j]=clip(Y[i][j],P.lo[j],P.hi[j]);FY[i]=P(Y[i].data());}
    for(int q=0;q<N;q++){int i=o[q];bool ok=FY[i]<=F[i];if(!ok&&q>=Nb&&th>0)ok=r.u()<exp(-(FY[i]-F[i])/(sd*th));if(ok){X[i]=Y[i];F[i]=FY[i];}}
    double cb=*std::min_element(F.begin(),F.end());if(cb<fg){fg=cb;stall=0;}else if(++stall>=25){auto oo=argsort(F);int ns=4;for(int s=0;s<ns;s++){int i=oo[N-1-s];for(int j=0;j<d;j++)X[i][j]=r.u(P.lo[j],P.hi[j]);F[i]=P(X[i].data());}stall=0;}
    t++;}}

// L-SHADE (Tanabe & Fukunaga 2014) and jSO (Brest et al. 2017)
void run_shade(Problem&P,Rng&r,bool jso){int d=P.d,N0=jso?(int)round(25*log(d)*sqrt(d)):18*d,N=N0,H=jso?5:6;double arcR=jso?1.0:2.6;Pop X;Vec F;initpop(P,r,N,X,F);Pop A;Vec MF(H,jso?0.3:0.5),MC(H,jso?0.8:0.5);int k=0;if(jso){MF[H-1]=MC[H-1]=0.9;}
  Pop U(N,Vec(d));Vec FU(N),sf(N),sc(N);
  while(!P.done()){double pr=P.prog(),p=jso?0.25-0.125*pr:0.11;auto o=argsort(F);int np=max(2,(int)round(p*N));
    for(int i=0;i<N;i++){int h=r.i(H);double cr=MC[h]<0?0:clip(MC[h]+0.1*r.n(),0,1),f;do f=r.cauchy(MF[h],0.1);while(f<=0);if(f>1)f=1;
      if(jso){if(pr<0.25)cr=max(cr,0.7);else if(pr<0.5)cr=max(cr,0.6);if(pr<0.6&&f>0.7)f=0.7;}
      double fw=jso?(pr<0.2?0.7*f:pr<0.4?0.8*f:1.2*f):f;int pb=o[r.i(np)],a,b;do a=r.i(N);while(a==i);do b=r.i(N+(int)A.size());while(b==i||b==a);const Vec&xb=b<N?X[b]:A[b-N];int jr=r.i(d);sf[i]=f;sc[i]=cr;
      for(int j=0;j<d;j++){double v=X[i][j];if(j==jr||r.u()<cr){v=X[i][j]+fw*(X[pb][j]-X[i][j])+f*(X[a][j]-xb[j]);if(v<P.lo[j])v=0.5*(P.lo[j]+X[i][j]);else if(v>P.hi[j])v=0.5*(P.hi[j]+X[i][j]);}U[i][j]=v;}}
    double sw=0,a1=0,a2=0,b1=0,b2=0;bool any=false;double mxc=0;for(int i=0;i<N;i++){double f=P(U[i].data());if(f<=F[i]){if(f<F[i]){if((int)A.size()<(int)(arcR*N))A.push_back(X[i]);else if(A.size())A[r.i(A.size())]=X[i];double w=F[i]-f;any=true;sw+=w;a1+=w*sf[i];a2+=w*sf[i]*sf[i];b1+=w*sc[i];b2+=w*sc[i]*sc[i];mxc=max(mxc,sc[i]);}F[i]=f;X[i]=U[i];}}
    if(any){double nf=a2/a1;double nc=(MC[k]<0||mxc==0)?-1:b2/b1;if(jso){if(k<H-1){MF[k]=0.5*(MF[k]+nf);MC[k]=nc<0?-1:0.5*(MC[k]+nc);}k=(k+1)%(H-1);}else{MF[k]=nf;MC[k]=nc;k=(k+1)%H;}}
    int Nn=max(4,(int)round(N0+(4.0-N0)*P.prog()));if(Nn<N){auto oo=argsort(F);Pop X2(Nn);Vec F2(Nn);for(int i=0;i<Nn;i++){X2[i]=X[oo[i]];F2[i]=F[oo[i]];}X.swap(X2);F.swap(F2);N=Nn;while((int)A.size()>(int)(arcR*N)){int q=r.i(A.size());A[q]=A.back();A.pop_back();}}}}

// L-SRTDE (Stanovov & Semenkin 2024): port of the authors' released C++ code
void run_lsrtde(Problem&P,Rng&r){int d=P.d,N0=20*d,N=N0,H=5,k=0,pf=0;double SR=0.5;Pop X,Fr,T;Vec F0,FF,FT;initpop(P,r,N,X,F0);for(int i:argsort(F0)){Fr.push_back(X[i]);FF.push_back(F0[i]);}T=Fr;FT=FF;
  Vec MC(H,1.0),sc,sd;Vec u(d);
  while(!P.done()){double mF=0.4+tanh(5*SR)*0.25;auto o1=argsort(FT),o2=argsort(FF);Vec cw(N);double s=0;for(int i=0;i<N;i++){s+=exp(-3.0*i/N);cw[i]=s;}int np=max(2,(int)(N*0.7*exp(-7*SR)));sc.clear();sd.clear();
    for(int it=0;it<N;it++){int c=r.i(N),h=r.i(H),p,a,b;do p=o1[r.i(np)];while(p==c);do{double q=r.u()*s;a=o2[min(N-1,(int)(std::lower_bound(cw.begin(),cw.end(),q)-cw.begin()))];}while(a==p);do b=o1[r.i(N)];while(b==p||b==a);
      double F;do F=mF+0.02*r.n();while(F<0||F>1);double cr=clip(MC[h]+0.05*r.n(),0,1);int jr=r.i(d),ac=0;
      for(int j=0;j<d;j++){if(j==jr||r.u()<cr){double v=Fr[c][j]+F*(T[p][j]-Fr[c][j])+F*(Fr[a][j]-T[b][j]);if(v<P.lo[j]||v>P.hi[j])v=r.u(P.lo[j],P.hi[j]);u[j]=v;ac++;}else u[j]=Fr[c][j];}
      double f=P(u.data());if(f<=FF[c]){T.push_back(u);FT.push_back(f);double old=FF[c];Fr[pf]=u;FF[pf]=f;sc.push_back((double)ac/d);sd.push_back(fabs(old-f));/* released code measures |f(front slot after overwrite)-f| when pf==c */ if(pf==c)sd.back()=0;pf=(pf+1)%N;}}
    SR=(double)sc.size()/N;int Nn=max(4,(int)((4.0-N0)/P.maxFE*P.fe+N0));while(N>Nn){int w=std::max_element(FF.begin(),FF.end())-FF.begin();Fr.erase(Fr.begin()+w);FF.erase(FF.begin()+w);N--;}if(pf>=N)pf=0;
    if(sc.size()){double w=0,m1=0,m2=0;for(double q:sd)w+=q;if(w>0){for(size_t i=0;i<sc.size();i++){m1+=sd[i]*sc[i];m2+=sd[i]*sc[i]*sc[i];}double v=fabs(m1/w)>1e-8?m2/m1:1.0;MC[k]=0.5*(MC[k]+v);}k=(k+1)%H;}
    auto o=argsort(FT);Pop T2(N);Vec F2(N);for(int i=0;i<N;i++){T2[i]=T[o[i]];F2[i]=FT[o[i]];}T.swap(T2);FT.swap(F2);}}

// ---- CMA-ES engine shared by the IPOP baseline and (with different control) the bee caste ----
struct CMA{int d,lam,mu;Vec w,m,pc,ps,C,B,D;double sg,cc,cs,c1,cmu,ds,chi,mue;Vec wn;bool active;long g=0,ge=0;Vec hist;double pen=0;Pop Xs,Ys;Vec Fs;
  void init(const Vec&m0,double s0,int l,bool act){m=m0;sg=s0;d=m.size();lam=l;mu=lam/2;active=act;w.assign(lam,0);double s=0,s2=0;for(int i=0;i<mu;i++){w[i]=log((lam+1)/2.0)-log(i+1.0);s+=w[i];}for(int i=0;i<mu;i++){w[i]/=s;s2+=w[i]*w[i];}mue=1/s2;
    cc=(4+mue/d)/(d+4+2*mue/d);cs=(mue+2)/(d+mue+5);c1=2/((d+1.3)*(d+1.3)+mue);cmu=min(1-c1,2*(0.25+mue+1/mue-2)/((d+2.0)*(d+2)+mue));ds=1+2*max(0.0,sqrt((mue-1)/(d+1))-1)+cs;chi=sqrt(d)*(1-1.0/(4*d)+1.0/(21.0*d*d));
    if(active){double sn=0,sn2=0;for(int i=mu;i<lam;i++){w[i]=log((lam+1)/2.0)-log(i+1.0);sn+=fabs(w[i]);sn2+=w[i]*w[i];}double mm=sn>0?sn*sn/sn2:0;double a1=1+c1/cmu,a2=1+2*mm/(mue+2),a3=(1-c1-cmu)/(d*cmu);double al=min(a1,min(a2,a3));for(int i=mu;i<lam;i++)w[i]=sn>0?w[i]*al/sn:0;}
    pc.assign(d,0);ps.assign(d,0);C.assign(d*d,0);B=C;for(int i=0;i<d;i++)C[i*d+i]=B[i*d+i]=1;D.assign(d,1);g=ge=0;hist.clear();pen=0;Xs.assign(lam,Vec(d));Ys=Xs;Fs.assign(lam,0);}
  void eig(){Vec ev;eigsym(d,C,B,ev);D.resize(d);for(int i=0;i<d;i++)D[i]=sqrt(max(ev[i],1e-300));}
  void sample(Rng&r,int k){Vec z(d);for(int j=0;j<d;j++)z[j]=D[j]*r.n();for(int i=0;i<d;i++){double s=0;for(int j=0;j<d;j++)s+=B[i*d+j]*z[j];Ys[k][i]=s;Xs[k][i]=m[i]+sg*s;}}
  void update(const vector<int>&o){Vec yw(d,0);for(int i=0;i<mu;i++)for(int j=0;j<d;j++)yw[j]+=w[i]*Ys[o[i]][j];for(int j=0;j<d;j++)m[j]+=sg*yw[j];
    auto Ci=[&](const Vec&y,Vec&out){Vec t(d,0);for(int j=0;j<d;j++){double s=0;for(int i=0;i<d;i++)s+=B[i*d+j]*y[i];t[j]=s/D[j];}out.assign(d,0);for(int i=0;i<d;i++)for(int j=0;j<d;j++)out[i]+=B[i*d+j]*t[j];};
    Vec q;Ci(yw,q);double n=0;double a=sqrt(cs*(2-cs)*mue);for(int j=0;j<d;j++){ps[j]=(1-cs)*ps[j]+a*q[j];n+=ps[j]*ps[j];}n=sqrt(n);g++;bool h=n/sqrt(1-pow(1-cs,2.0*g))<(1.4+2.0/(d+1))*chi;a=h?sqrt(cc*(2-cc)*mue):0;for(int j=0;j<d;j++)pc[j]=(1-cc)*pc[j]+a*yw[j];
    double sw=0;Vec wi(lam,0);int L=active?lam:mu;for(int i=0;i<L;i++){sw+=w[i];wi[i]=w[i];if(w[i]<0){Vec t;Ci(Ys[o[i]],t);double nn=0;for(double v:t)nn+=v*v;wi[i]=w[i]*d/(nn+1e-300);}}
    double old=1-c1-cmu*sw+(h?0:c1*cc*(2-cc));for(double&v:C)v*=old;for(int i=0;i<d;i++)for(int j=0;j<=i;j++){double s=c1*pc[i]*pc[j];for(int k=0;k<L;k++)s+=cmu*wi[k]*Ys[o[k]][i]*Ys[o[k]][j];C[i*d+j]+=s;if(i!=j)C[j*d+i]=C[i*d+j];}
    sg*=exp(min(1.0,(cs/ds)*(n/chi-1)));if((g-ge)*(c1+cmu)*d*10>=1){ge=g;eig();}}
  // one generation on P with a quadratic penalty for clipped coordinates; returns false when stopping criteria fire
  bool step(Problem&P,Rng&r,double tolf=1e-12){Vec xc(d),raw(lam),pn(lam);for(int k=0;k<lam;k++){sample(r,k);double q=0;for(int j=0;j<d;j++){xc[j]=clip(Xs[k][j],P.lo[j],P.hi[j]);double e=Xs[k][j]-xc[j];q+=e*e;}raw[k]=P(xc.data());pn[k]=q;if(P.done()&&!std::isfinite(raw[k]))return false;}
    Vec s=raw;std::sort(s.begin(),s.end());double iqr=s[(3*lam)/4]-s[lam/4],tr=0;for(int j=0;j<d;j++)tr+=C[j*d+j]/d;double ga=2*iqr/(sg*sg*tr+1e-300);pen=max(ga,pen*0.9);for(int k=0;k<lam;k++)Fs[k]=raw[k]+(pn[k]>0?pen*pn[k]:0);
    auto o=argsort(Fs);double fb=s[0];update(o);hist.push_back(fb);int hl=10+(int)ceil(30.0*d/lam);
    if(!(sg<1e30)||!(sg>0))return false;double mx=*std::max_element(D.begin(),D.end()),mn=*std::min_element(D.begin(),D.end());if(mx/mn>1e7)return false;if(sg*mx<1e-12*(P.hi[0]-P.lo[0]))return false;
    if((int)hist.size()>=hl){double a=INFINITY,b=-a;for(size_t i=hist.size()-hl;i<hist.size();i++){a=min(a,hist[i]);b=max(b,hist[i]);}if(max(b,s[lam-1])-min(a,s[0])<tolf)return false;if(b-a==0)return false;}
    if(g>100+150.0*(d+3)*(d+3)/sqrt(lam))return false;
    int st=(int)(120+30.0*d/lam);if((int)hist.size()>2*st+20){auto med=[&](size_t a,size_t b){Vec q(hist.begin()+a,hist.begin()+b);std::nth_element(q.begin(),q.begin()+q.size()/2,q.end());return q[q.size()/2];};size_t n=hist.size();if(med(n-20,n)>=med(n-st-20,n-st))return false;}
    return true;}
};
void run_ipop(Problem&P,Rng&r,double lm=1){int d=P.d,lam=(int)(lm*(4+(int)(3*log(d))));while(!P.done()){Vec m(d);for(int j=0;j<d;j++)m[j]=r.u(P.lo[j],P.hi[j]);CMA c;c.init(m,0.3*(P.hi[0]-P.lo[0]),lam,true);while(!P.done()&&c.step(P,r));lam*=2;}}
