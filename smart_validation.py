"""Conservative province comparison and independent trade verification.
Evidence is bound to the exact legacy snapshot and candidate multiset.
Never count a staged or unverified month as published.
"""
from collections import Counter
from hashlib import sha256
from datetime import datetime, timedelta
import json
from recovery_journal import atomic, encode

VERSION=1
# A verified moderate decrease may reflect upstream corrections. An extreme
# decrease or empty province is still a manual hold, even with repeat responses.
DROP_LIMIT=.8
EXTREME_LIMIT=.5

def digest(obj):
    return sha256(encode(obj)).hexdigest()

def normalized(r):
    # Preserve multiplicity. Ignore only enrichment from rent (not trade).
    return [*r[:9],*r[10:14]]

def trade_digest(rows):
    return digest(sorted((normalized(r) for r in rows),key=lambda r:json.dumps(r,ensure_ascii=False)))

def compare_key(r):
    # Diagnostic only: old CSV lacks IDs and cancellation state. No deletion
    # or deduplication is based on this potentially ambiguous identity.
    return (r[0],r[1],r[2],r[3],round(r[4],2),r[5],r[6],r[7],r[8])

def compare_provinces(legacy,parts,district):
    old={};new={}
    for r in legacy:old.setdefault(r[0],[]).append(r)
    for p in parts.values():
        for r in p['rows']:new.setdefault(r[0],[]).append(r)
    output=[]
    for province in sorted(set(old)|set(new)|{a[0] for a in district.values()}):
        a,b=old.get(province,[]),new.get(province,[])
        ca,cb=Counter(map(compare_key,a)),Counter(map(compare_key,b))
        n,m=len(a),len(b)
        ratio=m/n if n else None
        output.append({'province':province,'legacy':n,'candidate':m,
                       'delta':m-n,'ratio':round(ratio,6) if ratio is not None else None,
                       'legacyComparableRepeats':n-len(ca),'candidateComparableRepeats':m-len(cb),
                       'matchedComparable':sum((ca&cb).values()),
                       'legacyCancelUnknown':sum(r[10] is None for r in a),
                       'candidateCancelled':sum(r[10] is True for r in b),
                       'candidateActive':sum(r[10] is False for r in b),
                       'suspicious':n>=10 and m<n*DROP_LIMIT,
                       'extreme':n>=10 and m<n*EXTREME_LIMIT,
                       'noCandidateRows':not m,
                       'districts':sum(x[0]==province for x in district.values())})
    return output

def validate_legacy(legacy,parts,district,report_path,fetch,can_call,stamp):
    """Re-read all configured districts only in flagged provinces.
    A complete independently read and identical multiset confirms the candidate.
    If changed, request another independent read before replacing staged rows.
    Save each verification atomically; an interruption can resume safely.
    """
    base=digest(legacy)
    try:report=json.loads(report_path.read_text(encoding='utf-8'))
    except (OSError,ValueError):report={}
    if report.get('version')!=VERSION or report.get('legacyHash')!=base:
        report={'version':VERSION,'legacyHash':base,'evidence':{}}
    evidence=report.setdefault('evidence',{})
    initial=compare_provinces(legacy,parts,district)
    suspicious={r['province'] for r in initial if r['suspicious']}
    severe={r['province'] for r in initial if r['extreme']}
    codes=[c for c,a in sorted(district.items()) if a[0] in suspicious]
    # Preserve first comparison across retries; final comparison uses current data.
    report.setdefault('initialComparison',initial)
    report.update(state='verifying',updatedAt=stamp(),comparison=initial,requiredDistricts=codes)
    atomic(report_path,report)
    attempts=0;verified_now=0
    for code in codes:
        part=parts.get(code)
        if part is None:continue
        sig=trade_digest(part['rows'])
        ev=evidence.get(code,{})
        fresh_evidence=True
        if district[code][0] in severe:
            try:fresh_evidence=datetime.fromisoformat(stamp())-datetime.fromisoformat(ev['checkedAt'])<timedelta(hours=12)
            except (KeyError,ValueError,TypeError):fresh_evidence=False
        if ev.get('verified') and ev.get('hash')==sig and fresh_evidence:continue
        if not can_call():break
        try:
            attempts+=1
            candidate=fetch(code,part)
            if candidate.get('tradePending') or candidate.get('tradeError') or not candidate.get('tradeAt'):
                raise ValueError(candidate.get('tradeError') or '재검증 응답 없음')
            if part['rows'] and not candidate['rows']:
                raise ValueError('기존 후보 거래 존재, 재확인 0건')
            new_sig=trade_digest(candidate['rows'])
            if new_sig!=sig:
                if not can_call():raise ValueError('다른 응답 — 다음 실행에서 재검증')
                attempts+=1
                again=fetch(code,candidate)
                if again.get('tradePending') or again.get('tradeError') or not again.get('tradeAt') or trade_digest(again['rows'])!=new_sig:
                    raise ValueError('독립 재조회 결과 불일치 — 기존 후보 보존')
                candidate=again
            parts[code]=candidate
            evidence[code]={'verified':True,'hash':new_sig,'count':len(candidate['rows']),'checkedAt':stamp(),
                            'method':'stage-match' if new_sig==sig else 'two-fresh-matches'}
            verified_now+=1
        except Exception as e:
            evidence[code]={'verified':False,'hash':sig,'error':str(e)[:140],'checkedAt':stamp()}
        atomic(report_path,report)
    final=compare_provinces(legacy,parts,district)
    missing=[c for c in codes if not (evidence.get(c,{}).get('verified') and evidence[c].get('hash')==trade_digest(parts.get(c,{'rows':[]})['rows']))]
    extreme=[x['province'] for x in final if x['extreme']]
    # A new suspicious province may arise from updated candidate data.
    new_flags={x['province'] for x in final if x['suspicious']}-suspicious
    empty=not any(p['rows'] for p in parts.values())
    approved=not missing and not extreme and not new_flags and not empty
    reason=('independent-api-confirmed' if approved else 'extreme-drop' if extreme or empty else 'recheck-pending')
    report.update(state='verified' if approved else 'held',reason=reason,updatedAt=stamp(),
                  comparison=final,pendingDistricts=missing,extremeProvinces=extreme,
                  zeroRegionWarnings=[x['province'] for x in final if x['noCandidateRows'] and x['districts']],
                  requiredDistricts=codes)
    atomic(report_path,report)
    return {'state':report['state'],'reason':reason,'suspectProvinces':sorted(suspicious),
            'requiredDistricts':len(codes),'verifiedDistricts':len(codes)-len(missing),
            'pendingDistricts':len(missing),'extremeProvinces':extreme,
            'attempts':attempts,'verifiedNow':verified_now,'comparison':final,
            'zeroRegionWarnings':report['zeroRegionWarnings']}
