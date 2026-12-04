import pandas as pd,numpy as np
pd.set_option('display.width',250)
B=pd.read_pickle('B_full.pkl').sort_values('ats').reset_index(drop=True); G=pd.read_pickle('G2.pkl')
u=B.u.values; cum=np.cumsum(u); pk=np.maximum.accumulate(cum); dd=cum-pk
# episodios: desde un máximo hasta el mínimo antes de recuperar ese máximo, profundidad >= 14 u
eps=[]; i=0; n=len(u)
while i<n:
    if dd[i]<0:
        s=i-1 if i>0 else 0                      # índice del pico
        j=i
        while j<n and cum[j]<cum[s]: j+=1
        seg=slice(s+1,min(j,n)); tr=s+1+int(np.argmin(cum[s+1:min(j,n)])) 
        depth=cum[tr]-cum[s]
        if depth<=-14: eps.append((s,tr,j))
        i=j
    else: i+=1
rows=[]
base_roi=B.u.mean()
for s,tr,j in eps:
    x=B.iloc[s+1:tr+1]; run=B.iloc[max(0,s-200):s+1]
    t_s,t_e=B.t.iloc[s+1],B.t.iloc[tr]; g=G[(G.t>=t_s)&(G.t<=t_e)]
    rows.append(dict(inicio=t_s.strftime('%d/%m %H:%M'),fin=t_e.strftime('%d/%m %H:%M'),horas=round((t_e-t_s).total_seconds()/3600,1),alertas=len(x),caida=round(cum[tr]-cum[s],1),acierto=round((x.u>0).mean(),2),
        ST0=round(x[x.leg=='ST0'].u.sum(),1),ST3=round(x[x.leg=='ST3'].u.sum(),1),ST5=round(x[x.leg=='ST5'].u.sum(),1),res_mercado=round(g.res1.mean(),1),n_part=len(g),
        subida_previa_200=round(run.u.sum(),1),recup_alertas=(j-tr) if j<n else None,
        z=round((x.u.mean()-base_roi)/(1.04/np.sqrt(len(x))),1)))
E=pd.DataFrame(rows); print(E.to_string(index=False)); print('\nmercado normal: res1 medio',round(G.res1.mean(),1),'| ROI base alertas',round(base_roi,3))
print('episodios >=14u:',len(E),'en',round((B.t.max()-B.t.min()).days),'días; mediana alertas',E.alertas.median(),'mediana horas',E.horas.median(),'mediana res_mercado',E.res_mercado.median())
print('subida previa media (200 alertas antes del pico): %.1f u ; normal en 200 alertas: %.1f u'%(E.subida_previa_200.mean(),200*base_roi))
E.to_pickle('episodios.pkl')
