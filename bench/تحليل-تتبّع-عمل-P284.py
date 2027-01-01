"""Count real branch work and cache/data reads; no diagnostic latency claims."""
from pathlib import Path
import sys,re,json,hashlib,collections,statistics,math
root=Path(sys.argv[1]);logs=list(map(Path,sys.argv[2:4]));scoped=len(sys.argv)==5 and sys.argv[4]=='scoped'
modes=('resident',) if scoped else ('strict','cold','resident')
old='a931009ce1f66e879365fbb8b5cda7e7d1cf97004bf0184a068f3d1f8ac2ba36'
H=lambda x:hashlib.sha256(x).digest()
d=(root/f'digest-{old}.rdx').read_bytes();assert H(d).hex()==old
n=int.from_bytes(d[8:12],'big');packs={}
for ident in range(1,n+1):
    b=d[288:320]
    for lv in range(8):
        if b==bytes(32):break
        v=(root/f'map-{b.hex()}.bpm').read_bytes();assert H(b'\x35'+bytes([lv])+v)==b
        k=(ident>>((7-lv)*4))&15;b=v[32*k:32*k+32]
    if b!=bytes(32):
        raw=(root/f'packsha-{b.hex()}.bpk').read_bytes();assert H(raw)==b;packs[ident]=len(raw)
assert len(packs)==80
map_depth=(n-1).bit_length();map_witness_bytes=146+32*map_depth
def trace_rows(body,mode):
    rx=r'\d+(?:,\d+){7}' if mode=='cold' else r'\d+(?:,\d+){4}'
    pending=[];queries=[];pilots=[]
    for line in body.splitlines():
        m=re.fullmatch(r'P284_([A-Z_]+),(\d+),(\d+),(\d+),(\d+)',line)
        if m:
            ev,pid,a,b,c=m.groups();pending.append((ev,*map(int,(pid,a,b,c))));continue
        if line.startswith('PILOT,'):
            pilots.append((line,pending));pending=[];continue
        if re.fullmatch(rx,line):
            r=list(map(int,line.split(',')))
            queries.append((r[:4],pending));pending=[]
    assert len(pilots)==3 and len(queries)==48
    # No data-read or node event may be discarded after the last actual row.
    assert all(e[0] in ('SESSION_CLOSE','SCOPE_CLOSE') for e in pending),pending[:5]
    return queries,pilots
def summary(queries,role):
    counts=collections.Counter();bytes_by=collections.Counter();perpack=collections.defaultdict(collections.Counter);all_branches=[]
    perquery=[]
    for coord,events in queries:
        q=collections.Counter();br=[];raw=0;index=0
        for t,pid,a,b,c in events:
            counts[t]+=1;q[t]+=1
            if t=='BR':
                assert a in packs and b%112==0 and b<packs[a]
                br.append((a,b,c));perpack[a]['branches']+=1
            elif t in ('FULL_READ','FULL_HASH_READ','FULL_HIT','FULL_HASH_HIT'):
                assert a in packs and b==packs[a]
                perpack[a][t]+=1
                if t.endswith('READ'):bytes_by['old_full']+=b;perpack[a]['old_raw_bytes']+=b;raw+=b
            elif t=='RECORD_READ':
                assert b==112;bytes_by['old_record']+=b;perpack[a]['old_raw_bytes']+=b;raw+=b
            elif t in ('OLD_MAP_READ','OLD_HEAD_READ'):
                bytes_by[t]+=b;index+=b
            elif t in ('PART_READ','PART_HIT'):
                assert a in packs and 0<c<=3584 and c==min(3584,packs[a]-b*3584)
                perpack[a][t]+=1
                if t=='PART_READ':
                    perpack[a]['new_raw_bytes']+=c;perpack[a]['new_part_index_bytes']+=77+32*(((packs[a]+3583)//3584-1).bit_length())
            elif t in ('DESC_HIT','DESC_READ'):
                assert a in packs and b==77
                perpack[a][t]+=1
                if t=='DESC_READ':perpack[a]['new_map_index_bytes']+=map_witness_bytes
            elif t=='DISK':
                assert a in (0,1,2) and b>0
                bytes_by[f'new_file{a}']+=b
                if a==2:raw+=b
                else:index+=b
            else:
                assert t in ('SESSION_OPEN','SESSION_CLOSE','SCOPE_OPEN','SCOPE_CLOSE'),t
        assert len(br)==q['BR']
        if role=='reference':
            assert q['BR']==q['FULL_READ']+q['FULL_HIT']+q['RECORD_READ'],(coord,q)
            assert q['RECORD_READ']==q['FULL_HASH_READ']+q['FULL_HASH_HIT'],(coord,q)
        else:
            assert q['BR']==q['PART_READ']+q['PART_HIT'],(coord,q)
            assert q['DESC_READ']+q['DESC_HIT']==q['PART_READ'],(coord,q)
        all_branches.append([coord,sorted(br)])
        perquery.append(dict(coord=coord,branches=len(br),unique_chunks=len({(a,b//3584) for a,b,c in br}),
            unique_packs=len({a for a,b,c in br}),raw=raw,index=index,
            full_reads=q['FULL_READ']+q['FULL_HASH_READ'],part_reads=q['PART_READ']))
    if role=='candidate':
        assert bytes_by['new_file2']==sum(v['new_raw_bytes'] for v in perpack.values())
        assert bytes_by['new_file1']==sum(v['new_part_index_bytes'] for v in perpack.values())
        global_header=bytes_by['new_file0']-sum(v['new_map_index_bytes'] for v in perpack.values())
        assert global_header>=0 and global_header%69==0
    branch_sha=H(json.dumps(all_branches,separators=(',',':')).encode()).hex()
    return dict(counts=dict(counts),bytes=dict(bytes_by),per_pack={str(k):dict(size=packs[k],**v) for k,v in sorted(perpack.items())},
                per_query=perquery,branch_sha=branch_sha)
results={};all_arms=[]
for order,log in zip('ab',logs,strict=True):
    s=log.read_bytes().decode().replace('\r','');assert 'P284_CONTROL_PASS' in s and 'P284_FAIL:' not in s and s.count('HEAD_BEGIN:dbaa2d9067456b93f4a0f5951e9e8d8f71a9471b8ea13ab77c22d905c43cefaf')==1
    arms={}
    for m in re.finditer(r'^ARM_BEGIN:(\S+)\n(.*?)^ARM_END:\1$',s,re.M|re.S):
        tag,body=m.groups();_,mode,role=tag.split('-');q,pilots=trace_rows(body,mode)
        arms[tag]=summary(q,role)
        events=[(ev,*map(int,(pid,a,b,c))) for ev,pid,a,b,c in re.findall(r'P284_([A-Z_]+),(\d+),(\d+),(\d+),(\d+)',body)]
        opens=[(pid,a,b) for ev,pid,a,b,c in events if ev=='SESSION_OPEN']
        pids={pid for ev,pid,a,b,c in events if ev=='BR'}
        scopes=sum(ev=='SCOPE_OPEN' for ev,pid,a,b,c in events)
        if scoped:
            assert len(opens)==len(pids)==1 and opens[0][1:]==(1,1) and scopes>=51,(tag,opens,len(pids),scopes)
        else:assert len(opens)==len(pids)==51 and all(x[1:]==(0,0) for x in opens) and scopes==0,(tag,len(opens),len(pids),scopes)
        rx=r'\d+(?:,\d+){7}' if mode=='cold' else r'\d+(?:,\d+){4}'
        checks=re.findall(r'^verified_pages\n(\d+)\nverified_leaf_bytes\n(\d+)\n(?:P284_[A-Z_]+,\d+,\d+,\d+,\d+\n)*('+rx+r')$',body,re.M)
        verified=[(int(pg),int(b),tuple(map(int,row.split(',')[:4]))) for pg,b,row in checks]
        assert len(verified)==48 and [x[2] for x in verified]==[tuple(coord) for coord,events in q],(tag,len(verified))
        arms[tag]['proof_check_sha']=H(json.dumps(verified,separators=(',',':')).encode()).hex()
        arms[tag]['real_session_shape']=dict(session_opens=len(opens),radix_pids=len(pids),scopes=scopes,open_flags=sorted(set((a,b) for pid,a,b in opens)))
        all_arms.append((order,mode,role,arms[tag]))
    expected=[f'r1-{mode}-{role}' for mode in (modes if order=='a' else modes[::-1]) for role in (('reference','candidate') if order=='a' else ('candidate','reference'))]
    assert list(arms)==expected,(list(arms),expected)
    # Same branch multiset per question across reference/candidate in each mode.
    for mode in modes:
        a,b=arms[f'r1-{mode}-reference'],arms[f'r1-{mode}-candidate']
        assert a['branch_sha']==b['branch_sha'] and a['proof_check_sha']==b['proof_check_sha'],(order,mode,a['branch_sha'],b['branch_sha'])
    results[order]=dict(log_sha=H(log.read_bytes()).hex(),arms=arms)
pooled={}
for mode in modes:
    pooled[mode]={}
    for role in ('reference','candidate'):
        chosen=[a for order,m,r,a in all_arms if mode==m and role==r];q=[v for a in chosen for v in a['per_query']]
        assert len(q)==96
        c=collections.Counter();b=collections.Counter();pp=collections.defaultdict(collections.Counter)
        for a in chosen:
            c.update(a['counts']);b.update(a['bytes'])
            for k,v in a['per_pack'].items():pp[k].update({key:value for key,value in v.items() if key!='size'})
        pooled[mode][role]=dict(queries=len(q),counts=dict(c),bytes=dict(b),medians={k:statistics.median(x[k] for x in q) for k in ('branches','unique_chunks','unique_packs','raw','index','full_reads','part_reads')},per_pack={k:dict(size=packs[int(k)],**v) for k,v in sorted(pp.items(),key=lambda x:int(x[0]))})
    a,b=pooled[mode]['reference'],pooled[mode]['candidate'];assert a['counts']['BR']==b['counts']['BR']
    ids=set(a['per_pack'])|set(b['per_pack']);totals=[]
    for k in sorted(ids,key=int):
        x=a['per_pack'].get(k,{});y=b['per_pack'].get(k,{})
        oldbytes=x.get('old_raw_bytes',0)
        newbytes=sum(y.get(key,0) for key in ('new_raw_bytes','new_part_index_bytes','new_map_index_bytes'))
        totals.append(dict(pack=int(k),size=packs[int(k)],old_raw=oldbytes,new_raw_plus_indexes=newbytes,
                            old_reads=x.get('FULL_READ',0)+x.get('FULL_HASH_READ',0),new_part_reads=y.get('PART_READ',0)))
    pooled[mode]['per_pack_comparison']=totals
print(json.dumps(dict(actual_proofs=192*len(modes),pilots=12*len(modes),scoped=scoped,results=results,pooled=pooled),sort_keys=True,indent=2))
