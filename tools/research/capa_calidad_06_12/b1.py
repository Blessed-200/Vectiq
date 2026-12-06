import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
pd.set_option('display.width',230)
T=pd.read_pickle('T.pkl'); T['u']=np.where(T.y==1,T.cuota-1,-1.0)
# ---------- B) margen de las pérdidas y rung alternativo (la "espera otra línea")
def rungs(s):
    try: return sorted([tuple(map(float,x.split('/'))) for x in s.split('|')])
    except Exception: return []
rows=[]
for r in T.itertuples():
    if r.ns>2 or pd.isna(r.total_final): continue
    esc=getattr(r,f'escalera_k{r.ns}'); rg=rungs(esc if isinstance(esc,str) else '')
    if len(rg)<2: continue
    ls=[x[0] for x in rg]; 
    if min(abs(np.array(ls)-r.linea))>0.01: continue
    i=int(np.argmin(abs(np.array(ls)-r.linea)))
    for off in (-1,0,1):
        j=i+off
        if 0<=j<len(rg):
            l,o,un=rg[j]; px=un if r.lado=='under' else o; win=(r.total_final<l) if r.lado=='under' else (r.total_final>l)
            rows.append((r.estrategia,r.tipo,off,px,win,r.game_id))
Rg=pd.DataFrame(rows,columns=['e','tipo','off','px','win','g']); Rg['u']=np.where(Rg.win,Rg.px-1,-1.0)
print('## Misma apuesta en el escalón de línea vecino (off -1 = línea menor/cuota mayor, +1 = línea mayor/cuota menor); solo boletos con los 3 escalones')
ok=Rg.groupby(['e','g']).off.transform('nunique')==3
V=Rg[ok]; print(V.pivot_table(index='e',columns='off',values='u',aggfunc=['mean','count']).round(3).to_string())
L=T[(T.y==0)&T.total_final.notna()].copy(); L['marg']=np.where(L.lado=='under',L.total_final-L.linea,L.linea-L.total_final)
print('\n## Margen con el que se pierden las apuestas (puntos): % de pérdidas por ≤1,≤2,≤3,≤5 puntos'); print(L.groupby('tipo').marg.apply(lambda m: pd.Series({'<=1':(m<=1).mean(),'<=2':(m<=2).mean(),'<=3':(m<=3).mean(),'<=5':(m<=5).mean(),'mediana':m.median()})).round(2).to_string())
# ---------- A) mapa de lo que sangra: segmentos definidos con el pasado (<24/11) y probados después
T['grupo']=np.where(T.tipo=='sombra','R',T.estrategia)
T['hbl']=(T.hora//3*3).astype(int)
feats=['linea','cuota','x_centro','mov1','rem','pts','m_last','p_last','pl_min','pace','min_desde_inicio','conc_prev','centro_now','hora']
cats=['pais','hbl','ns','lado','fem']
cut='2026-11-24'; segs=[]
for gr in ('ST0','ST3','ST5','R'):
    D=T[T.grupo==gr]
    for f in feats:
        v=D[f]
        if v.notna().sum()<400 or v.nunique()<4: continue
        try: b=pd.qcut(v,6,duplicates='drop')
        except Exception: continue
        for k,idx in D.groupby(b,observed=True).groups.items(): segs.append((gr,f,k,idx))
    for f in cats:
        for k,idx in D.groupby(f).groups.items(): segs.append((gr,f,k,idx))
out=[]
for gr,f,k,idx in segs:
    x=T.loc[idx]; a=x[x.dia_cuba<cut]; b=x[x.dia_cuba>=cut]
    if len(a)<120 or len(b)<40: continue
    out.append(dict(grupo=gr,feat=f,seg=str(k),n_tr=len(a),roi_tr=100*a.u.mean(),n_te=len(b),roi_te=100*b.u.mean(),idx=idx))
S=pd.DataFrame(out); print('\n## segmentos explorados:',len(S))
base={gr:(100*T[(T.grupo==gr)&(T.dia_cuba<cut)].u.mean(),100*T[(T.grupo==gr)&(T.dia_cuba>=cut)].u.mean()) for gr in ('ST0','ST3','ST5','R')}; print('ROI base (train/test):',{k:(round(a,1),round(b,1)) for k,(a,b) in base.items()})
S['gap_tr']=S.roi_tr-S.grupo.map(lambda g:base[g][0])
bleed=S[(S.roi_tr<=S.grupo.map(lambda g:base[g][0])-8)].sort_values('gap_tr')
print('\nSegmentos que sangraban en el pasado (ROI train ≥8 pts bajo la base) y qué hicieron después:'); print(bleed.drop(columns='idx').round(1).head(24).to_string(index=False))
print('\nde esos',len(bleed),'segmentos: ROI test medio %.1f vs base test medio %.1f ; fracción con ROI test < base: %.2f'%(bleed.roi_te.mean(),bleed.grupo.map(lambda g:base[g][1]).mean(),(bleed.roi_te<bleed.grupo.map(lambda g:base[g][1])).mean()))
# lo mismo al revés: segmentos que brillaban
good=S[(S.roi_tr>=S.grupo.map(lambda g:base[g][0])+10)]; print('segmentos que brillaban:',len(good),'ROI test medio %.1f vs base %.1f ; fracción por encima de la base: %.2f'%(good.roi_te.mean(),good.grupo.map(lambda g:base[g][1]).mean(),(good.roi_te>good.grupo.map(lambda g:base[g][1])).mean()))
bleed.drop(columns='idx').to_pickle('bleed.pkl'); S.to_pickle('S.pkl')
