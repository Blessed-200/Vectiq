import pandas as pd, numpy as np, datetime as dt
S=pd.read_pickle('S_dia.pkl')   # alertas ST del día 03/12 con u, ats
t0=pd.Timestamp('2026-12-04 06:00')   # primera fila de la conjunta
pk=S.cum.values.argmax(); 
pre=S[(S.index>pk)&(S.t<t0)]; post=S[(S.t>=t0)]
print('PICO %s cum %.1f'%(S.t.iloc[pk],S.cum.iloc[pk]))
print('pico→06:00 (antes de la conjunta): %d alertas, acierto %.2f, %.1f u'%(len(pre),(pre.u>0).mean(),pre.u.sum()))
print('06:00→cierre (con conjunta viva): %d alertas, acierto %.2f, %.1f u'%(len(post),(post.u>0).mean(),post.u.sum()))
# la liga/tipo en la caída
D=S.iloc[pk+1:]
print('ritmo de alertas ST por hora antes (00-06) %.1f / después (06-10) %.1f'%(len(S[(S.t>='2026-12-04 00:00')&(S.t<t0)])/6,len(S[S.t>=t0])/4.3))
print(S.assign(w=S.u>0).groupby(S.t>=t0).agg(n=('u','size'),roi=('u','mean')).round(3))
