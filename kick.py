"""깃허브 예약 실행이 늦거나 빠질 때 대신 깨워 주는 스크립트 (맥 launchd kr.yoonseul.kick 이 10분마다 실행).

- 한국장: 평일 한국시간 18:25가 지났는데 코스피가 오늘 18:03 이후로 업데이트되지 않았으면 update.yml(kr) 실행
- 미국장: 화~토 한국시간 06:35가 지났는데 S&P 500 이 오늘 06:15 이후로 업데이트되지 않았으면 update.yml(us) 실행
- 프리장: 미국 동부 평일 04:20~09:40 에 premarket.json 이 25분 넘게 묵었으면 premarket.yml 실행
이미 돌고 있거나 최근에 돈 실행이 있으면 다시 깨우지 않는다. 맥이 켜져 있어야 동작한다.
"""
import datetime as dt, json, subprocess
from zoneinfo import ZoneInfo

REPO = 'Yoonheelucia/market-watch'
KST, ET = ZoneInfo('Asia/Seoul'), ZoneInfo('America/New_York')


def gh(*a):
    return subprocess.run(['gh', *a], capture_output=True, text=True, timeout=120).stdout


def remote(path):
    return json.loads(gh('api', f'repos/{REPO}/contents/{path}', '-H', 'Accept: application/vnd.github.raw'))


def recent(wf, minutes):
    """최근 minutes 분 안에 만들어졌거나 아직 도는 실행이 있나"""
    runs = json.loads(gh('run', 'list', '-R', REPO, '-w', wf, '-L', '5', '--json', 'status,createdAt') or '[]')
    now = dt.datetime.now(dt.timezone.utc)
    return any(r['status'] != 'completed' or now - dt.datetime.fromisoformat(r['createdAt'].replace('Z', '+00:00')) < dt.timedelta(minutes=minutes)
               for r in runs)


def kick(wf, *args):
    print(dt.datetime.now(KST).strftime('%F %H:%M'), '깨움:', wf, *args, flush=True)
    gh('workflow', 'run', wf, '-R', REPO, *args)


def main():
    now = dt.datetime.now(KST)
    try:
        data = remote('docs/data.json')
        upd = {m['id']: dt.datetime.strptime(m.get('updated', data['updated']).replace(' KST', ''), '%Y-%m-%d %H:%M').replace(tzinfo=KST)
               for m in data['markets']}
        for region, mid, days, (h, m) in (('kr', 'kospi', range(0, 5), (18, 3)), ('us', 'sp500', range(1, 6), (6, 15))):
            due = now.replace(hour=h, minute=m, second=0, microsecond=0)
            if now.weekday() in days and now >= due + dt.timedelta(minutes=22) and upd[mid] < due and not recent('update.yml', 40):
                kick('update.yml', '-f', f'region={region}')
    except Exception as e:
        print('데이터 확인 실패', e, flush=True)
    et = now.astimezone(ET)
    if et.weekday() < 5 and dt.time(4, 20) <= et.time() <= dt.time(9, 40):
        try:
            pre = remote('docs/premarket.json')
            t = dt.datetime.fromisoformat(f"{pre['date']}T{pre['et']}").replace(tzinfo=ET)
            stale = et - t > dt.timedelta(minutes=25)
        except Exception:
            stale = True
        if stale and not recent('premarket.yml', 18):
            kick('premarket.yml')


if __name__ == '__main__':
    main()
