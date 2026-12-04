import re
src=open('d8.py').read().split("grid=[.5")[0]
exec(src)
def ev2(Ms,a,seed):
    global rng; rng=np.random.default_rng(seed); return ev(Ms,np.array(a),N=1500)
print('mult ST0 (ST3=ST5=1)   | todo: gan cola gan/|cola| | 1ª mitad | 2ª mitad')
for m in (1,1.25,1.5,2):
    r=[ev2(Ms,(1,1,m),3) for Ms in (M,M[:half],M[half:])]
    print(' x%.2f  '%m,' | '.join('%.0f %.1f %.1f'%(g,c,g/abs(c)) for g,c in r))
print('mult ST5 (resto 1)')
for m in (.5,.75,1,1.25):
    r=[ev2(Ms,(1,m,1),3) for Ms in (M,M[:half],M[half:])]
    print(' x%.2f  '%m,' | '.join('%.0f %.1f %.1f'%(g,c,g/abs(c)) for g,c in r))
print('mult ST3 (resto 1)')
for m in (.75,1,1.25,1.5):
    r=[ev2(Ms,(m,1,1),3) for Ms in (M,M[:half],M[half:])]
    print(' x%.2f  '%m,' | '.join('%.0f %.1f %.1f'%(g,c,g/abs(c)) for g,c in r))
