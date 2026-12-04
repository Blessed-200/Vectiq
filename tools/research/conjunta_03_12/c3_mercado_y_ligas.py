import numpy as np, pandas as pd
pd.set_option('display.width',250)
b=pd.read_pickle('b.pkl'); real=pd.read_pickle('real.pkl')
r=real[real.result.isin(['W','L'])]; days=sorted(b.day.unique()); lab={d:pd.to_datetime(d*86400+10*3600,unit='s').strftime('%d/%m') for d in days}
print('ROI % POR DÍA de las alertas reales [n]')
t=r.groupby(['rule','day']).u.agg(['mean','size']); 
print(pd.DataFrame({lab[d]:[f"{t.loc[(k,d),'mean']*100:+.0f}[{int(t.loc[(k,d),'size'])}]" if (k,d) in t.index else '-' for k in ['ST3','ST5','ST0']] for d in days if d>=days[1]},index=['ST3','ST5','ST0']).to_string())
l=b[b.result.isin(['W','L'])]
# R5 y R12: etapa k, solapes con ST5 y con otras
for rr in ['R5','R12','R7','R13']:
    g=l[l.rule==rr]
    print(f'\n{rr}: ROI por etapa k y fase'); print(g.groupby(['k',g.fase.str[0]]).u.agg(n='size',roi=lambda x:x.mean()*100).round(0).unstack().to_string())
    st5g=set(real[real.rule=='ST5'].game_id); g=g.assign(en_st5=g.game_id.isin(st5g))
    print('  con alerta ST5 en el partido:',g.groupby(['en_st5',g.fase.str[0]]).u.agg(n='size',roi=lambda x:x.mean()*100).round(0).unstack().to_string().replace('\n','\n  '))
# ligas fase B
print('\nFASE B ROI por liga (todas las reglas juntas, 1 apuesta por regla)')
B=l[l.fase.str.startswith('B')]
print(B.groupby('league').u.agg(n='size',roi=lambda x:x.mean()*100).round(0).sort_values('n',ascending=False).head(8).to_string())
# franja horaria (hora Cuba = UTC-5 en dic) de fase B vs A
l=l.assign(hc=((l.ts_ms/3.6e6-5)%24).astype(int)); l['franja']=pd.cut(l.hc,[-1,5,11,17,23],labels=['00-05','06-11','12-17','18-23'])
print('\nROI por franja (hora Cuba) y fase, todas las reglas'); print(l.groupby(['franja','fase']).u.agg(n='size',roi=lambda x:x.mean()*100).round(1).unstack().to_string())
