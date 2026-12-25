"""Independent recomputation of results/secbench_alert5 from local row-level files; standard library only, no src import."""
import csv,json,random,collections
R=json.load(open('results/secbench_alert5/results.json')); P=json.load(open('configs/secbench_alert5_protocol.json'))
lab=[r['Label']=='Attack' for r in json.load(open('data/external/secalertbench/42a84889/secalertbench.json'))]
G=collections.defaultdict(list)
for r in csv.DictReader(open('data/interim/secbench_alert5/decisions.csv')): G[r['part'],r['model'],r['arm']].append(r)
assert len(G)==16; n=0; D={}
for (part,m,a),rs in G.items():
    assert len(rs)=={'cal':704,'test':400}[part] and len({r['alert_id'] for r in rs})==len(rs)
    y=[lab[int(r['alert_id'][4:])] for r in rs]; assert [int(r['attack']) for r in rs]==[int(v) for v in y]
    if m=='qwen3':
        ans={j['alert_id']:j for j in map(json.loads,open(f'data/interim/secbench_alert5/{part}_{a}.jsonl'))}
        for r in rs:
            j=ans[r['alert_id']]; na=j['source']=='llm' and not j['is_true_positive']
            assert (int(r['closed_default'])==1)==na and (not na or abs(float(r['score'])+j['confidence'])<1e-9)
    sc=[float(r['score']) for r in rs]; t=float(rs[0]['threshold'])
    if part=='cal':
        miss=lambda c: sum(v and s<=c for s,v in zip(sc,y))
        ok=[c for c in sorted({s for s in sc if s<float('inf')}) if miss(c)<=.05*sum(y)]
        assert {s for s in sc if s<t}=={s for s in sc if ok and s<=ok[-1]}
        c=R['calibration'][f'{m}_{a}']; assert c['attacks_closed']==sum(v and s<t for s,v in zip(sc,y)); n+=1
    else:
        for rule in ('default','calibrated'):
            cl=[int(r['closed_'+rule]) for r in rs]; e=R['test_arms'][f'{m}_{rule}_{a}']
            assert (sum(cl),sum(c for c,v in zip(cl,y) if v))==(e['closed'],e['attacks_closed']); n+=1
            D[m,rule,a]=[(r['alert_id'],r['template_id'],v,c) for r,v,c in zip(rs,y,cl)]
W=dict(remove_attack_type=(-1,1,0,0),remove_kill_chain=(-1,0,1,0),remove_both=(-1,0,0,1),interaction=(1,-1,-1,1)); A=list(P['arms'])
rng=random.Random(7); worst=0; B=[]
for m in('svm','qwen3'):
    for rule in('default','calibrated'):
        for e,w in W.items():
            T=collections.defaultdict(lambda:[0,0,0,0])
            for rows in zip(*(D[m,rule,a] for a in A)):
                assert len({x[0] for x in rows})==1; v=rows[0][2]; d=sum(k*x[3] for k,x in zip(w,rows)); q=T[rows[0][1]]
                q[0]+=d;q[1]+=1;q[2]+=d*v;q[3]+=v
            L=list(T.values()); s=[sum(c) for c in zip(*L)]; E=R['effects'][f'{m}_{rule}_{e}']
            assert abs(s[0]/s[1]-E['coverage']['diff'])<1e-12 and abs(s[2]/s[3]-E['attack_closure_share']['diff'])<1e-12; n+=2
            bs=[]
            for _ in range(4000):
                z=[sum(c) for c in zip(*rng.choices(L,k=len(L)))]; bs.append((z[0]/z[1],z[2]/z[3]))
            for i,k in enumerate(('coverage','attack_closure_share')):
                b=sorted(x[i] for x in bs); worst=max(worst,abs(b[99]-E[k]['ci95'][0]),abs(b[3899]-E[k]['ci95'][1]))
print('independent checks passed',n,'max |CI95 endpoint difference|',round(worst,4))
for a in A:
  for m in('svm','qwen3'):
    k=[(int(r['closed_calibrated']),int(r['attack']),r['template_id']) for r in G['cal',m,a]]; c=collections.Counter(t for x,v,t in k if v); b=c.most_common(1)[0][0]
    print(m,a,'cal misses in dominant template',sum(x for x,v,t in k if v and t==b),'elsewhere',sum(x for x,v,t in k if v and t!=b),'/',sum(v for x,v,t in k if t!=b))
