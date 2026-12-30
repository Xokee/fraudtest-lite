#!/usr/bin/env python3
"""Build a coverage-preserving lite subset of the full fraudtest package."""
import csv, json, shutil
from pathlib import Path
from collections import Counter

FULL = Path.home()/"fraudtest_portable/fraudtest"
LITE = Path.home()/"fraudtest_lite_portable/fraudtest"
MIDV_CLASSES = {
 '03_aut_id_old','14_deu_id_new','33_mac_id','19_esp_drvlic','23_fin_drvlic','11_cze_passport','27_hrv_passport','47_usa_bordercrossing',
 '20_esp_id_new','10_cze_id','01_alb_id','29_irn_drvlic','31_jpn_drvlic','38_rou_drvlic','16_deu_passport_new','46_ury_passport','34_mda_passport','41_srb_passport','08_chn_homereturn','49_usa_ssn82'}
FIELDS = ["case_id","source","dataset","split","format","category","doc","label","truth","expected","kind","forgery","variant","condition","view","level","group","files","file","image_path","preview_path","mask","mask_path","source_path","pair","prompt","is_back","template","style","post","capture","save","field"]

def rows(p): return [json.loads(l) for l in Path(p).read_text(encoding='utf-8').splitlines()]
def write_rows(p, rs):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rs),encoding='utf-8')

# Select MIDV classes and fraudkit groups
allrows = rows(FULL/'manifests/all_cases.jsonl')
midv_rows=[r for r in allrows if r['source']=='midv' and r['group'] in MIDV_CLASSES]
fk=[r for r in allrows if r['source']=='fraudkit']
sel=set()
for sp,tpl in [('dev','layout0'),('test','layout3')]:
    rr=[r for r in fk if r['dataset']=='poa' and r['split']==sp and r.get('template')==tpl]
    for d in sorted({r['doc'] for r in rr}): sel.add(sorted({r['group'] for r in rr if r['doc']==d})[0])
for sp in ('dev','test'):
    rr=[r for r in fk if r['dataset']=='idpro' and r['split']==sp]
    for d in sorted({r['doc'] for r in rr}): sel.add(sorted({r['group'] for r in rr if r['doc']==d})[0])
for sp in ('dev','test'):
    rr=[r for r in fk if r['dataset']=='idrules' and r['split']==sp and not r.get('is_back')]
    for f in sorted({str(r.get('forgery')) for r in rr}): sel.add(sorted({r['group'] for r in rr if str(r.get('forgery'))==f})[0])
def mkey(r):
    d=r['doc']; f=r.get('forgery') or ''
    if d in ('bank','electricity','tax') and f in ('pdf_edit','pdf_overlay','full_generated'): return ('pdf',d,f)
    if d in ('id','license','bill') and f in ('local_edit','recapture_sim'): return ('img',d,f)
    if d in ('id','license','bill') and not f: return ('blank',d,'')
    if d in ('float','copymove','exif') and f in ('floating','copy_move','exif_editor'): return ('supp',d,f)
    return None
for sp in ('dev','test'):
    rr=[r for r in fk if r['dataset']=='matrix' and r['split']==sp and not r.get('is_back')]
    for k in sorted({mkey(r) for r in rr if mkey(r)}):
        gs=sorted({r['group'] for r in rr if mkey(r)==k})
        if gs: sel.add(gs[0])
fk_rows=[r for r in allrows if r['source']=='fraudkit' and r['group'] in sel]
lite_rows=midv_rows+fk_rows
print('lite midv/fk/total',len(midv_rows),len(fk_rows),len(lite_rows),'groups',len(sel))

# clean lite target
if LITE.exists(): shutil.rmtree(LITE)
LITE.mkdir(parents=True)
for d in ['manifests','splits','methods','tools','preview_assets/fraudkit_pdf','midv500_data','fraudkit']:
    (LITE/d).mkdir(parents=True,exist_ok=True)

# helpers
def cp(src,dst):
    dst=Path(dst); dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dst)
def cptree(src,dst):
    dst=Path(dst); dst.parent.mkdir(parents=True,exist_ok=True); shutil.copytree(src,dst,dirs_exist_ok=True)

# metadata/methods/tools
for f in ['README.md','README_PACKAGE.md','AGENT_README.md','COVERAGE.md','dataset_catalog.json']:
    if (FULL/f).exists(): cp(FULL/f,LITE/f)
for d in ['methods','tools']:
    cptree(FULL/d,LITE/d)
# this builder itself
cp(Path(__file__), LITE/'tools/build_lite.py')

# path adjustments for MIDV rows (ts + masks)
def fix_midv(r):
    r=dict(r)
    for k in ['image_path','preview_path']:
        if isinstance(r.get(k),str): r[k]=r[k].replace('midv500_data/ts_dev/','midv500_data/ts_lite_dev/').replace('midv500_data/ts_test/','midv500_data/ts_lite_test/')
    if isinstance(r.get('mask_path'),str): r['mask_path']=r['mask_path'].replace('midv500_data/prepared_v1/','midv500_data/prepared_lite/')
    if isinstance(r.get('pair'),str): r['pair']=r['pair'].replace('prepared_v1_dev','prepared_lite_dev').replace('prepared_v1_test','prepared_lite_test')
    if isinstance(r.get('source_testset'),str): r['source_testset']=r['source_testset'].replace('prepared_v1','prepared_lite')
    return r
lite_rows=[fix_midv(r) for r in lite_rows]

# MIDV: prepared_lite
prep=[r for r in rows(FULL/'manifests/midv_prepared.jsonl') if r['group'] in MIDV_CLASSES]
for r in prep:
    for k in ['image_path','preview_path']: r[k]=r[k].replace('midv500_data/prepared_v1/','midv500_data/prepared_lite/')
    if r.get('mask_path'): r['mask_path']=r['mask_path'].replace('midv500_data/prepared_v1/','midv500_data/prepared_lite/')
write_rows(LITE/'manifests/midv_prepared.jsonl',prep)
# condition map
cm=json.load(open(FULL/'midv500_data/prepared_v1/condition_map.json'))
c2=dict(cm); c2['assignment']={k:v for k,v in cm['assignment'].items() if k in MIDV_CLASSES}
(LITE/'midv500_data/prepared_lite').mkdir(parents=True,exist_ok=True)
json.dump(c2,open(LITE/'midv500_data/prepared_lite/condition_map.json','w'),ensure_ascii=False,indent=1)
write_rows(LITE/'midv500_data/prepared_lite/manifest.jsonl',prep)
for r in prep:
    src_img=str(r['image_path']).replace('prepared_lite','prepared_v1')
    cp(FULL/src_img,LITE/r['image_path'])
    if r.get('mask_path'):
        src_mask=str(r['mask_path']).replace('prepared_lite','prepared_v1')
        cp(FULL/src_mask,LITE/r['mask_path'])
# MIDV ts subsets
for sp,src in [('dev','ts_dev'),('test','ts_test')]:
    key=rows(FULL/'midv500_data'/src/'key.jsonl')
    litekey=[r for r in key if r['pair'].split('/')[1] in MIDV_CLASSES] if key and str(key[0].get('pair','')).count('/')>=1 else key
    # pair format may be prepared_v1_dev/<class>/... ; fallback by class in pair
    litekey=[r for r in key if any(c in str(r.get('pair','')) for c in MIDV_CLASSES)]
    out=LITE/'midv500_data'/('ts_lite_'+sp); out.mkdir(parents=True)
    write_rows(out/'key.jsonl',litekey)
    for r in litekey:
        for fn in r['files']: cp(FULL/'midv500_data'/src/'blind'/fn,out/'blind'/fn)
    # results subset
    for rf in (FULL/'midv500_data'/src).glob('results*.csv'):
        rr=list(csv.DictReader(open(rf,encoding='utf-8',errors='ignore')))
        ids={str(r['id']) for r in litekey}
        keep=[r for r in rr if str(r.get('id')) in ids]
        if keep:
            with open(out/rf.name,'w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=rr[0].keys()); w.writeheader(); w.writerows(keep)
    print('MIDV',sp,'key',len(litekey),'files',sum(len(r['files']) for r in litekey))
# MIDV scripts
for x in ['midv_tool.py','midv_split.py','make_lean_midv.py','build_testset.py','eval.py','run_local.py','prompt_midv.txt','prompt_midv_v2.txt','AI_GUIDE.md','pack_sample.py']:
    if (FULL/'midv500_data'/x).exists(): cp(FULL/'midv500_data'/x,LITE/'midv500_data'/x)
# prepared dev/test manifests
for sp in ['dev','test']:
    rr=rows(FULL/f'midv500_data/prepared_v1_{sp}/manifest.jsonl')
    rr=[r for r in rr if r['group'] in MIDV_CLASSES]
    for r in rr:
        for k in ['image_path','preview_path']:
            if r.get(k): r[k]=r[k].replace('midv500_data/prepared_v1/','midv500_data/prepared_lite/')
        if r.get('mask_path'): r['mask_path']=r['mask_path'].replace('midv500_data/prepared_v1/','midv500_data/prepared_lite/')
    write_rows(LITE/f'midv500_data/prepared_lite_{sp}/manifest.jsonl',rr)

# fraudkit source subset
for r in fk_rows:
    sp=r['source_path']
    if sp.startswith('fraudkit/'):
        cp(FULL/sp,LITE/sp)
        if r.get('mask_path'): cp(FULL/r['mask_path'],LITE/r['mask_path'])
# fraudkit source manifests
for ds in ['poa','idpro','idrules','matrix']:
    rr=rows(FULL/f'fraudkit/data/{ds}/manifest.jsonl')
    rr=[r for r in rr if r['group'] in sel]
    write_rows(LITE/f'fraudkit/data/{ds}/manifest.jsonl',rr)
# fraudkit derived split manifests
for sp in ['dev','test']:
    rr=rows(FULL/f'fraudkit_{sp}/manifest.jsonl')
    rr=[r for r in rr if r['group'] in sel]
    write_rows(LITE/f'fraudkit_{sp}/manifest.jsonl',rr)
# fraudkit source tools/docs/README
for x in ['tools','docs']:
    cptree(FULL/'fraudkit'/x,LITE/'fraudkit'/x)
if (FULL/'fraudkit/README.md').exists(): cp(FULL/'fraudkit/README.md',LITE/'fraudkit/README.md')
# fk blinds subset
for sp,src in [('dev','fk_dev_blind'),('test','fk_test_blind')]:
    key=rows(FULL/src/'key.jsonl')
    litekey=[r for r in key if r.get('pair') and r['pair'].split('/')[1] in sel]
    out=LITE/src; out.mkdir(parents=True,exist_ok=True)
    write_rows(out/'key.jsonl',litekey)
    for r in litekey:
        for fn in r['files']: cp(FULL/src/'blind'/fn,out/'blind'/fn)
    print('fk',sp,'key',len(litekey),'files',sum(len(r['files']) for r in litekey))
# manifests
for name in ['all_cases','all_dev','all_test','midv_dev','midv_test','fraudkit_all','fraudkit_dev','fraudkit_test']:
    if name=='all_cases': rr=lite_rows
    elif name=='all_dev': rr=[r for r in lite_rows if r['split']=='dev']
    elif name=='all_test': rr=[r for r in lite_rows if r['split']=='test']
    elif name.startswith('midv_'): rr=[r for r in lite_rows if r['source']=='midv' and r['split']==name.split('_')[1]]
    else: rr=[r for r in lite_rows if r['source']=='fraudkit' and (name=='fraudkit_all' or r['split']==name.split('_')[1])]
    write_rows(LITE/f'manifests/{name}.jsonl',rr)
# preview builder for lite
prev=Path(FULL/'tools/build_preview.py').read_text(encoding='utf-8')
prev=prev.replace('OUT = HOME / "fraudtest"',f'OUT = Path("{LITE}")').replace('MIDV = HOME / "midv500_data"',f'MIDV = Path("{LITE}/midv500_data")')
(LITE/'tools/build_preview.py').write_text(prev,encoding='utf-8')
print('lite rows',len(lite_rows),'split',Counter(r['split'] for r in lite_rows),'source',Counter(r['source'] for r in lite_rows))
print('DONE data; total files',sum(1 for p in LITE.rglob('*') if p.is_file()))
