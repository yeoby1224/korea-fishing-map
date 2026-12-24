#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""조석예보(고·저조) 수집 → data/tides.json

국립해양조사원 조석예보(고, 저조) 오픈 API(공공데이터포털 15156018)를 불러
data/ports.json 에 검증된 obsCode 예보지점마다 오늘·내일·모레의 만조·간조를 담습니다.

  DATA_GO_KR_KEY=발급키 python3 scripts/fetch_tides.py

· 인증키는 환경변수 DATA_GO_KR_KEY 에서만 읽습니다(코드에 적지 않습니다).
  이미 URL 인코딩된 키(% 포함)는 그대로 쓰고, 디코딩 키는 여기서 인코딩합니다.
· 응답의 예측일시(predcDt) 날짜를 기준으로 날짜별로 나눕니다 —
  그래서 API가 요청일(reqDate)을 무시하고 오늘만 돌려주더라도 다른 날짜 값을
  잘못 채우지 않습니다.
· 키가 없거나 인증 오류면 0이 아닌 값으로 끝나 CI(워크플로)가 바로 알 수 있습니다.

참고 — 바다낚시지수(생활해양예보지수 `fcstFishingv2`)는 아직 넣지 않았습니다.
data.go.kr 활용가이드에서 같은 키로 쓸 수 있는 오퍼레이션 이름·파라미터를 확인한 뒤
이 파일 아래쪽 `fetch_fishing_index()` 자리에 이어 붙이면 됩니다.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
API_BASE = 'https://apis.data.go.kr/1192136/tideFcstHghLw/GetTideFcstHghLwApiService'
SOURCE = ('국립해양조사원 조석예보(고·저조) — 공공데이터포털 '
          '(https://www.data.go.kr/data/15156018/openapi.do)')
LICENSE = '공공누리 제1유형(출처표시)'
KST = dt.timezone(dt.timedelta(hours=9))


class ApiError(RuntimeError):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


def key_for_url(key):
    """이미 인코딩된 키(% 포함)는 그대로, 아니면 인코딩해서 돌려줍니다."""
    key = key.strip()
    if '%' in key:
        return key
    return urllib.parse.quote(key, safe='')


def fetch_day(key_q, obs_code, ymd, timeout=10):
    """하루치(요청일) 조석예보 항목 목록을 돌려줍니다. 없으면 []."""
    # serviceKey 는 이미 인코딩/그대로 쓸 수 있게 처리했으므로 다시 인코딩하지 않고
    # 직접 붙입니다. 나머지 파라미터만 인코딩합니다.
    params = urllib.parse.urlencode({
        'obsCode': obs_code,
        'reqDate': ymd,
        'pageNo': 1,
        'numOfRows': 20,
        'type': 'json',
    })
    url = API_BASE + '?serviceKey=' + key_q + '&' + params
    req = urllib.request.Request(url, headers={'User-Agent': 'korea-fishing-map/1.0 (tide fetch)'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', 'replace') if hasattr(e, 'read') else ''
        try:
            j = json.loads(body)
        except Exception:
            raise ApiError('HTTP %s %s' % (e.code, body[:120]))
        raise api_error_from(j, 'HTTP %s' % e.code)
    try:
        j = json.loads(body)
    except Exception:
        raise ApiError('JSON 이 아님: %s' % body[:160])

    if 'OpenAPI_ServiceResponse' in j:
        raise api_error_from(j, '')

    resp = j.get('response') if isinstance(j.get('response'), dict) else j
    head = resp.get('header') or {}
    code = str(head.get('resultCode', ''))
    if code not in ('00', '0'):
        if code == '03':      # NODATA_ERROR — 그 날짜 자료 없음
            return []
        raise ApiError('API 오류 %s %s' % (code, head.get('resultMsg', '')), code)
    items = ((resp.get('body') or {}).get('items') or {})
    raw = items.get('item') if isinstance(items, dict) else items
    if raw is None:
        return []
    if isinstance(raw, dict):
        raw = [raw]
    return raw if isinstance(raw, list) else []


def api_error_from(j, prefix=''):
    hdr = ((j.get('OpenAPI_ServiceResponse') or {}).get('cmmMsgHeader') or {})
    code = str(hdr.get('returnReasonCode', ''))
    msg = hdr.get('returnAuthMsg') or hdr.get('errMsg') or 'unknown'
    # 30 = 등록되지 않은 서비스키, 31 = 기간만료 키 등 — 바로 실패로 처리
    raise ApiError('%s 인증 오류 %s: %s' % (prefix, code, msg), code)


def events_by_date(items):
    """응답 항목 → {YYYY-MM-DD: [{'t':'HH:MM','cm':28,'k':'H'|'L'}, ...]}"""
    out = {}
    for it in items:
        if not isinstance(it, dict):
            continue
        dts = str(it.get('predcDt') or '')
        # 'YYYY-MM-DD HH:MM' (분 단위). 초가 붙어도 앞 16자만 씁니다.
        m = len(dts) >= 16 and dts[4] == '-' and dts[7] == '-'
        if not m:
            continue
        day = dts[:10]
        hm = dts[11:16]
        if not (len(hm) == 5 and hm[2] == ':' and hm[:2].isdigit() and hm[3:].isdigit()):
            continue
        try:
            cm = int(round(float(it.get('predcTdlvVl'))))
        except (TypeError, ValueError):
            continue
        try:
            extr = int(it.get('extrSe'))
        except (TypeError, ValueError):
            continue
        # 극치구분: 1=오전 고조, 2=오전 저조, 3=오후 고조, 4=오후 저조
        k = 'H' if extr in (1, 3) else 'L'
        out.setdefault(day, []).append({'t': hm, 'cm': cm, 'k': k})
    for day in out:
        # 같은 시각 중복 제거 후 시각순
        seen = set()
        ev = []
        for e in sorted(out[day], key=lambda e: (e['t'], e['k'])):
            sig = (e['t'], e['k'])
            if sig in seen:
                continue
            seen.add(sig)
            ev.append(e)
        out[day] = ev
    return out


def spring_neap(ev, p25, p75):
    """그날 조차(최고 만조 − 최저 간조)를 지점의 연중 25/75 백분위와 비교."""
    highs = [e['cm'] for e in ev if e['k'] == 'H']
    lows = [e['cm'] for e in ev if e['k'] == 'L']
    if not highs or not lows:
        return None, None
    rng = max(highs) - min(lows)
    if p75 and rng >= p75:
        sn = '사리'
    elif p25 and rng <= p25:
        sn = '조금'
    else:
        sn = '보통'
    return rng, sn


def fetch_fishing_index(*args, **kwargs):
    """(나중에) 생활해양예보지수 9종 — 바다낚시지수 `fcstFishingv2`.

    아직 넣지 않았습니다: 같은 data.go.kr 키로 쓰는 API지만 오퍼레이션 이름과
    파라미터(예보 구역 코드 등)를 활용가이드에서 확인한 뒤 추가해야 합니다.
    추측한 이름으로 부르지 않습니다.
    """
    raise NotImplementedError('fcstFishingv2 오퍼레이션은 data.go.kr 활용가이드 확인 후 추가')


def main():
    ap = argparse.ArgumentParser(description='국립해양조사원 조석예보 수집 → data/tides.json')
    ap.add_argument('--days', type=int, default=3, help='오늘부터 며칠(기본 3: 오늘·내일·모레)')
    ap.add_argument('--ports', default=os.path.join(ROOT, 'data', 'ports.json'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'data', 'tides.json'))
    ap.add_argument('--only', action='append', default=None, help='특정 obsCode 만 (테스트용, 여러 번 가능)')
    ap.add_argument('--sleep', type=float, default=0.08, help='호출 사이 쉼(초)')
    args = ap.parse_args()

    key = os.environ.get('DATA_GO_KR_KEY', '').strip()
    if not key:
        print('DATA_GO_KR_KEY 환경변수가 없습니다. data.go.kr 에서 발급한 인증키를 넣어 주세요.', file=sys.stderr)
        return 2
    key_q = key_for_url(key)

    with open(args.ports, encoding='utf-8') as f:
        ports_doc = json.load(f)
    ports = ports_doc.get('ports') or []
    if args.only:
        only = set(args.only)
        ports = [p for p in ports if p.get('code') in only]
    if not ports:
        print('ports.json 에 수집할 예보지점이 없습니다.', file=sys.stderr)
        return 2

    now = dt.datetime.now(KST)
    today = now.date()
    date_list = [(today + dt.timedelta(days=i)) for i in range(max(1, args.days))]
    ymd_list = [d.strftime('%Y%m%d') for d in date_list]
    date_set = set(d.strftime('%Y-%m-%d') for d in date_list)

    harbors = {}
    calls = 0
    fails = 0
    empty_days = 0
    fatal = None

    for pi, p in enumerate(ports):
        code = p.get('code')
        if not code:
            continue
        found = {}
        for ymd in ymd_list:
            calls += 1
            try:
                items = fetch_day(key_q, code, ymd)
            except ApiError as e:
                # 일시적 서버/게이트웨이 오류(HTTP 5xx, 05 등)는 한 번 더 시도
                if e.code in ('05', '04', '01') or 'HTTP 5' in str(e):
                    time.sleep(0.8)
                    try:
                        items = fetch_day(key_q, code, ymd)
                    except ApiError as e2:
                        fails += 1
                        print('  ! %s %s: %s' % (code, ymd, e2), file=sys.stderr)
                        continue
                    except Exception as e2:
                        fails += 1
                        print('  ! %s %s: %s' % (code, ymd, type(e2).__name__), file=sys.stderr)
                        continue
                else:
                    fails += 1
                    # 인증 오류(30·31 등)는 키 문제라 계속 불러도 소용없음 → 바로 실패
                    if e.code in ('30', '31'):
                        fatal = 'obsCode=%s ymd=%s — %s' % (code, ymd, e)
                        break
                    print('  ! %s %s: %s' % (code, ymd, e), file=sys.stderr)
                    continue
            except Exception as e:   # 네트워크 오류 등 — 그 날짜만 건너뜀
                fails += 1
                print('  ! %s %s: %s' % (code, ymd, type(e).__name__), file=sys.stderr)
                continue
            by_day = events_by_date(items)
            for day, ev in by_day.items():
                if day in date_set and ev:
                    found[day] = ev
            if not by_day:
                empty_days += 1
            if args.sleep:
                time.sleep(args.sleep)
        if fatal:
            break

        days_out = {}
        for day in sorted(found):
            ev = found[day]
            rng, sn = spring_neap(ev, p.get('p25'), p.get('p75'))
            days_out[day] = {'events': ev, 'range': rng, 'springNeap': sn}
        if days_out:
            harbors[code] = {'name': p.get('name', ''), 'days': days_out}
        if (pi + 1) % 10 == 0:
            print('  ... %d/%d 지점 (성공 %d, 실패 %d)' % (pi + 1, len(ports), len(harbors), fails), flush=True)

    if fatal:
        print('인증키 오류로 중단했습니다: ' + fatal, file=sys.stderr)
        return 1
    if calls and fails == calls:
        print('모든 호출이 실패했습니다 (%d건).' % calls, file=sys.stderr)
        return 1
    if not harbors:
        print('받은 조석 자료가 없습니다 (호출 %d건, 실패 %d건).' % (calls, fails), file=sys.stderr)
        return 1

    # 날짜가 있는 지점들의 공통 수집 날짜 목록
    got_dates = sorted(set(d for h in harbors.values() for d in h['days']))
    doc = {
        'schema': 1,
        'status': 'ok',
        'updated': now.replace(microsecond=0).isoformat(),
        'source': SOURCE,
        'license': LICENSE,
        'note': '국립해양조사원 조석예보(예측값)입니다. 실제 조위는 바람·기압에 따라 다를 수 있습니다. 사리·보통·조금은 그 지점 연중 조차의 25/75 백분위(p25·p75) 기준입니다.',
        'days': got_dates,
        'harbors': harbors,
    }

    tmp = args.out + '.tmp'
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')
    os.replace(tmp, args.out)

    n_days = sum(len(h['days']) for h in harbors.values())
    print('OK — 예보지점 %d/%d곳 · 날짜 %d건(%s) · 호출 %d 실패 %d · → %s'
          % (len(harbors), len(ports), n_days, ', '.join(got_dates), calls, fails, args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
