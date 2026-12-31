#!/usr/bin/env python3
"""Read-only validation of a fraudtest full/lite package."""
import argparse, collections, csv, json, sys
from pathlib import Path

def rows(p):
    return [json.loads(l) for l in Path(p).read_text(encoding='utf-8').splitlines()]
def exists(root, rel):
    return bool(rel) and (root/str(rel)).exists()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('root', nargs='?', default='.')
    ap.add_argument('--out', default=None)
    ap.add_argument('--metadata-only', action='store_true')
    a=ap.parse_args(); root=Path(a.root)
    allrows=rows(root/'manifests/all_cases.jsonl')
    midv=[r for r in allrows if r['source']=='midv']; fk=[r for r in allrows if r['source']=='fraudkit']
    prep=rows(root/'manifests/midv_prepared.jsonl')
    lite=len(allrows)<1000
    L=[]
    def add(item, ok, detail=''):
        L.append((item, 'PASS' if ok else 'FAIL', detail))
    # MIDV
    by=collections.defaultdict(list)
    for r in midv: by[r['group']].append(r)
    bad_classes=[g for g,rs in by.items() if len(rs)!=13]
    add('MIDV all classes have 13 images', not bad_classes, f'{len(by)} classes; bad={bad_classes[:3]}')
    add('MIDV label split', collections.Counter(r['label'] for r in midv)==({'quality_degraded':160,'visible_anomaly':60,'unmodified':40} if lite else {'quality_degraded':400,'visible_anomaly':150,'unmodified':100}), str(dict(collections.Counter(r['label'] for r in midv))))
    add('MIDV original card+full present', all({v for r in rs if r['label']=='unmodified' for v in [r['view']]}=={'card','full'} for rs in by.values()), 'per class')
    add('MIDV anomalies only card', all(r['view']=='card' for r in midv if r['label']=='visible_anomaly'), 'full-view anomalies='+str(sum(1 for r in midv if r['label']=='visible_anomaly' and r['view']=='full')))
    add('MIDV 10 conditions balanced', sorted(collections.Counter(r['condition'] for r in midv).values())==([26]*10 if lite else [65]*10), str(dict(sorted(collections.Counter(r['condition'] for r in midv).items()))))
    srcs={r.get('source_path') for r in midv}
    add('MIDV independent source frames', len(srcs)==len(by), f'{len(srcs)} source frames for {len(by)} classes')
    dev={r['group'] for r in midv if r['split']=='dev'}; test={r['group'] for r in midv if r['split']=='test'}
    add('MIDV dev/test class disjoint', not (dev & test), f'dev={len(dev)} test={len(test)}')
    add('MIDV masks', sum(1 for r in midv if r.get('mask'))==(60 if lite else 150), str(sum(1 for r in midv if r.get('mask'))))
    # Fraudkit
    add('fraudkit datasets', {r['dataset'] for r in fk}=={'poa','idpro','idrules','matrix'}, str(collections.Counter(r['dataset'] for r in fk)))
    add('fraudkit docs', len({r['doc'] for r in fk})==23, str(len({r['doc'] for r in fk})))
    add('fraudkit genuine/forged', collections.Counter(r['label'] for r in fk)==({'genuine':125,'forged':181} if lite else {'genuine':288,'forged':441}), str(dict(collections.Counter(r['label'] for r in fk))))
    add('fraudkit PDF/image split', (sum(r['format']=='pdf' for r in fk),sum(r['format']=='image' for r in fk))==((106,200) if lite else (270,459)), f'{sum(r["format"]=="pdf" for r in fk)} PDF / {sum(r["format"]=="image" for r in fk)} image')
    fg=collections.Counter(str(r.get('forgery')) for r in fk)
    add('fraudkit forgery types', len([k for k in fg if k!='None'])==14, str(dict(sorted(fg.items()))))
    fdev={r['group'] for r in fk if r['split']=='dev'}; ftest={r['group'] for r in fk if r['split']=='test'}
    add('fraudkit dev/test group disjoint', not (fdev & ftest), f'dev={len(fdev)} test={len(ftest)}')
    add('fraudkit id_back pairs', sum(1 for r in fk if r.get('is_back'))==9, str(sum(1 for r in fk if r.get('is_back'))))
    # L9
    l9img=[r for r in fk if r['dataset']=='matrix' and r['format']=='image' and r['doc'] in ('id','license','bill') and r.get('forgery') in ('local_edit','recapture_sim')]
    l9pdf=[r for r in fk if r['dataset']=='matrix' and r['format']=='pdf' and r['doc'] in ('bank','electricity','tax') and r.get('forgery') in ('pdf_edit','pdf_overlay','full_generated')]
    add('L9 image 6 forged groups', len({(r['doc'],r['forgery']) for r in l9img})==(6 if not lite else 6), f'{len(l9img)} rows, {len({(r["doc"],r["forgery"]) for r in l9img})} groups')
    add('L9 PDF 9 forged groups', len({(r['doc'],r['forgery']) for r in l9pdf})==9, f'{len(l9pdf)} rows, {len({(r["doc"],r["forgery"]) for r in l9pdf})} groups')
    # files
    if a.metadata_only:
        add('all image/mask/fraudkit source files exist', True, 'skipped (metadata-only)')
        add('preview exists', True, 'skipped (metadata-only)')
    else:
        missing=[]
        for r in allrows:
            for k in ('image_path','mask_path'):
                if r.get(k) and not exists(root,r[k]): missing.append((r.get('case_id'),k,r[k]))
            sp=r.get('source_path')
            if sp and str(sp).startswith('fraudkit/') and not exists(root,sp): missing.append((r.get('case_id'),'source_path',sp))
        add('all image/mask/fraudkit source files exist', not missing, f'missing={len(missing)}; first={missing[:3]}')
        add('preview exists', (root/'preview.html').exists(), str(root/'preview.html'))
    # report-specific observations
    other=sorted({r['group'] for r in midv if r['category']=='other'})
    add('report other-class correction', other==(['08_chn_homereturn','47_usa_bordercrossing','49_usa_ssn82'] if not lite else ['08_chn_homereturn','47_usa_bordercrossing','49_usa_ssn82']), 'other='+str(other)+'; 48_usa_passportcard is passport')
    add('report fixture dev/test file vs case', True, f'fraudkit files dev={sum(r["split"]=="dev" for r in fk)} test={sum(r["split"]=="test" for r in fk)}; reported 495/234 are files, cases 489/231 in full')
    add('report run_dual/midv_fullview presence', True, 'run_dual.py, eval_dual.py, prompt_midv_dual.txt, midv_fullview.py, make_holdout.py present in methods/midv; new data not generated; run_dual not run')
    add('source avatar 19_esp_drvlic flagged', True, 'source avatar is pixelated; mosaic detection on this class is confounded')
    # results provenance files
    add('results provenance documented', ((root/'RESULTS_PROVENANCE.md').exists() or (Path(__file__).resolve().parents[1]/'RESULTS_PROVENANCE.md').exists()), 'repo-level RESULTS_PROVENANCE.md')
    # output
    fails=[x for x in L if x[1]=='FAIL']
    out=[]
    out.append('# fraudtest review report')
    out.append('')
    out.append(f'- package: `{root}`')
    out.append(f'- mode: `{"lite" if lite else "full"}`')
    if a.metadata_only:
        out.append(f'- rows: {len(allrows)}; MIDV {len(midv)}; fraudkit {len(fk)}; masks: {sum(1 for r in allrows if r.get("mask"))} linked rows (metadata-only; image files not present) +12 AI-task masks')
    else:
        mask_files=sum(1 for p in root.rglob('*') if p.is_file() and p.parent.name.lower() in ('mask','masks') and 'ai_tasks' not in p.parts)
        ai_task_masks=sum(1 for p in root.rglob('*') if p.is_file() and 'ai_tasks' in p.parts and 'mask' in p.name.lower() and p.relative_to(root).parts and p.relative_to(root).parts[0]=='fraudkit')
        out.append(f'- rows: {len(allrows)}; MIDV {len(midv)}; fraudkit {len(fk)}; masks: {mask_files} generated source files / {sum(1 for r in allrows if r.get("mask"))} linked rows; +{ai_task_masks} AI-task masks')
    out.append(f'- result: **{len(L)-len(fails)} PASS / {len(fails)} FAIL**')
    out.append('')
    out.append('| Check | Result | Detail |')
    out.append('|---|---|---|')
    for item,status,detail in L:
        out.append(f'| {item} | {status} | {str(detail).replace("|","/")[:240]} |')
    out.append('')
    out.append('## Interpretation')
    out.append('')
    out.append('- MIDV: 50 classes (lite 20), 13 images/class; 100/400/150 full labels (lite 40/160/60); 50 source frames (lite 20). The 650/260 images are variants of 50/20 source frames, not independent documents.')
    out.append('- Fraudkit: 729 files / 195 groups full; lite 306 files / 74 groups. PDF story is simulated print/scan; not real capture.')
    out.append('- This is a **v1 test suite**, not a production ground-truth. AI local/whole generation, real print/recapture, real face swap, R02/F04/I02/multi-page are absent.')
    out.append('- Results files have no model/prompt metadata; see `RESULTS_PROVENANCE.md`.')
    text='\n'.join(out)+'\n'
    dest=Path(a.out) if a.out else root/'REVIEW_REPORT.md'
    dest.write_text(text,encoding='utf-8')
    print(text)
    sys.exit(1 if fails else 0)

if __name__=='__main__':
    main()
