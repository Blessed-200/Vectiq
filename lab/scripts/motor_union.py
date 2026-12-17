"""Complemento motor+ST, universo de eventos que se ganan, alertas repetidas del mismo partido (causal)."""
import sys; sys.argv=['x']
exec(open('lab/scripts/motor_unico.py').read().split("print('\\n== VENTANA CIEGA")[0].replace("rep('","(lambda *a:pd.Series(dtype=float))('").replace("print(","(lambda *a,**k:None)("))
print('--- complemento ---')
def rep2(nm,x): 
    import io,contextlib
    rep(nm,x)
base=q(F).copy(); base['k_']=1
for Q in (150,250):
    mt=pd.concat([motor(49,48,Q,None,col='ev'),motor(50,49,Q,None,col='ev')])
    key=set(zip(ev.gid,ev.side)); mt['st_igual']=[(g,'under') in key for g in mt.gid]
    a=mt[mt.st_igual]; b=mt[~mt.st_igual]
    print(f'motor Q{Q}: {len(mt)} picks; coinciden con alguna apuesta ST (mismo partido y lado): {len(a)} ({100*len(a)/len(mt):.0f}%) acierto {100*a.y.mean():.1f}% ROI {100*a.u.mean():+.1f} | NO coinciden: {len(b)} acierto {100*b.y.mean():.1f}% ROI {100*b.u.mean():+.1f}')
    U=pd.concat([base[['t','dia','y','u','price','gid']],b[['t','dia','y','u','price','gid']]])
    rep(f'filtrada sin ST5ini + extras del motor Q{Q}',U)
rep('filtrada sin ST5ini',base)
print('\n--- UNIVERSO: eventos individuales por día y cuántos terminan Under (cada partido = 1 evento) ---')
dd=pd.read_pickle(D+'d.pkl'); dd=dd[dd.side=='under'].copy(); dd['dia']=((dd.t/1000-11*3600)//86400).astype(int)
last=dd.dia.max(); dd=dd[(dd.dia>=dd.dia.min()+1)&(dd.dia<last)]
rows=[]
for k,nm in ((0,'prepartido'),(1,'tras set 1'),(2,'tras set 2'),(3,'tras set 3')):
    x=dd[dd.k==k]
    for rung,f in (('línea más baja',lambda g:g.loc[g.line.idxmin()]),('línea central',lambda g:g.loc[(g.imp-.5).abs().idxmin()]),('línea más alta',lambda g:g.loc[g.line.idxmax()])):
        r=x.groupby('gid',sort=False).apply(f,include_groups=False) if False else x.sort_values('line').groupby('gid').agg(line_min=('line','first'),line_max=('line','last'))
        pick=x.merge(r,on='gid'); 
        if rung=='línea más baja': pick=pick[pick.line==pick.line_min]
        elif rung=='línea más alta': pick=pick[pick.line==pick.line_max]
        else: pick=pick.assign(dist=(pick.imp-.5).abs()).sort_values('dist').drop_duplicates('gid')
        pick=pick.drop_duplicates('gid'); g=pick.groupby('dia').agg(eventos=('y','size'),gana=('y','sum'),cuota=('price','mean'))
        rows.append((nm,rung,g.eventos.mean(),g.gana.mean(),g.gana.min(),g.gana.max(),100*g.gana.sum()/g.eventos.sum(),g.cuota.mean(),100*(pick.y*pick.price-1).mean()))
print(pd.DataFrame(rows,columns=['etapa','línea','eventos/día','ganan/día','mín día','máx día','% gana','cuota','ROI%']).round(1).to_string(index=False))
print('\n--- ALERTAS REPETIDAS (base filtrada sin ST5 iniciado), causal ---')
b=base.sort_values('t').copy(); b['n']=b.groupby('gid').cumcount()+1
b['p1']=b.groupby('gid').p_azul.transform('first'); b['dp']=b.p_azul-b.p1
tot=b.groupby('gid').size(); print('alertas por partido:',tot.value_counts().sort_index().to_dict())
m=b.groupby('gid').agg(n=('y','size'),y1=('y','first'),u1=('u','first'),ysum=('y','sum')); 
print('resultado del PARTIDO (primera apuesta) según cuántas alertas llegaron (ojo: "cuántas llegaron" se sabe después):'); print(m.groupby('n').agg(partidos=('y1','size'),gana_1ra=('y1','mean'),roi_1ra=('u1','mean')).round(3).to_string())
sec=b[b.n==2].dropna(subset=['dp']); sec['bk']=pd.cut(sec.dp,[-1,-0.02,0,0.02,1])
print('\nsegunda alerta: acierto y ROI según cuánto subió/bajó el puntaje respecto a la primera (causal: se ve al llegar):'); print(sec.groupby('bk',observed=True).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
print('\nsegunda alerta por estrategia que la dispara:'); print(sec.groupby('st').agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
fs=b[b.n==1]; print('\nprimera alerta por estrategia:'); print(fs.groupby('st').agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
