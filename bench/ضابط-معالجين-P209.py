from pathlib import Path
import json,sys,statistics
r=Path(sys.argv[1]);runs=[]
for tag,cpu in [('a',1),('b',2),('c',2),('d',1)]:
    o=json.loads((r/(tag+'.json')).read_text())
    assert o['actual_answers']==264 and o['matched_batch_answers']==240
    o.update({'tag':tag,'vcpu':cpu});runs.append(o)
summary={}
for mode in ['singles','seq','par2','par4','slide2','slide4']:
    summary[mode]={}
    for cpu in (1,2):
        times=[a['elapsed_us']/1000 for run in runs if run['vcpu']==cpu for a in run['arms'] if a['tag'].split('-')[0]==mode]
        med=statistics.median(times)
        summary[mode][str(cpu)]={'ms':times,'median_ms':med,'median_answers_per_sec':round(24000/med,3)}
o={'actual_answers':sum(r['actual_answers'] for r in runs),'matched_batch_answers':sum(r['matched_batch_answers'] for r in runs),'initrd_sha256':'bbf1825ab62e2b2d457b667b2a56d6da3f47d5b3e4765a1a25bdc8d4fffa0787','runs':runs,'summary':summary}
Path(sys.argv[2]).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
