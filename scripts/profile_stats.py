"""Generate a standalone SVG using the built-in Actions token. No dependencies."""
import base64, json, os, re, urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

assets = Path(__file__).resolve().parents[1] / "assets"
def query(fields):
    request = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query":'query { user(login:"Shrajan04") {'+fields+'} }'}).encode(),
        headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Content-Type":"application/json"})
    with urllib.request.urlopen(request, timeout=45) as response:
        result=json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    return result["data"]["user"]

def streaks(days,today):
    active=sorted(d for d,n in days.items() if n and d<=today)
    last=None
    run=best=0
    for d in active:
        run=run+1 if last and (d-last).days==1 else 1
        best=max(run,best)
        last=d
    return (run if last and (today-last).days<=1 else 0),best

def fetch():
    now=datetime.now(timezone.utc)
    today=now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    first=int(query("createdAt")["createdAt"][:4])
    counts=Counter()
    days={}
    for year in range(first,now.year+1):
        end=min(now,datetime(year,12,31,23,59,59,tzinfo=timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
        c=query(f'contributionsCollection(from:"{year}-01-01T00:00:00Z",to:"{end}")'+
          '{totalCommitContributions totalIssueContributions totalPullRequestContributions contributionCalendar{weeks{contributionDays{date contributionCount}}}}')["contributionsCollection"]
        for label,field in [('Commits','totalCommitContributions'),('Issues','totalIssueContributions'),('Pull requests','totalPullRequestContributions')]:
            counts[label]+=c[field]
        for week in c['contributionCalendar']['weeks']:
            for item in week['contributionDays']:
                d=date.fromisoformat(item['date'])
                days[d]=max(days.get(d,0),item['contributionCount'])
    langs=Counter()
    colors={}
    cursor='null'
    counts['Stars']=counts['Public repositories']=0
    while True:
        page=query('repositories(first:30,after:'+cursor+',privacy:PUBLIC,isFork:false,ownerAffiliations:[OWNER]){pageInfo{hasNextPage endCursor} nodes{stargazerCount languages(first:100,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}')['repositories']
        for repo in page['nodes']:
            counts['Stars']+=repo['stargazerCount']
            counts['Public repositories']+=1
            for edge in repo['languages']['edges']:
                name=edge['node']['name']
                langs[name]+=edge['size']
                colors[name]=edge['node']['color'] or '#888899'
        if not page['pageInfo']['hasNextPage']: break
        cursor=json.dumps(page['pageInfo']['endCursor'])
    top=langs.most_common(6)
    if len(langs)>6: top=top[:5]+[('Other',sum(langs.values())-sum(n for _,n in top[:5]))]
    return [sum(days.values()),*streaks(days,today)],counts,[(k,100*v/sum(langs.values()),colors.get(k,'#9999aa')) for k,v in top],f'Public activity · Updated {today} · Streaks in days'

def render(stats,counts,languages,note):
    out=['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1122" height="670" viewBox="0 0 1122 670"><rect width="1122" height="670" fill="#090c12"/>']
    def label(x,y,s,size=22,color='#f3f4ff',anchor='start'):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="DejaVu Sans, sans-serif" font-size="{size}" font-weight="bold" text-anchor="{anchor}">{escape(str(s))}</text>')
    def rect(x,y,w,h,c):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')
    def art(name,y,h):
        data=base64.b64encode((assets/(name+'.png')).read_bytes()).decode()
        out.append(f'<image x="0" y="{y}" width="1122" height="{h}" xlink:href="data:image/png;base64,{data}"/>')
    art('stats',7,208)
    rect(29,215,1064,106,'#10111f')
    rect(29,321,1064,5,'#56536c')
    for x in [395,727]:rect(x,215,2,86,'#656276')
    for x,n,k,c in zip([227,561,891],stats,['Total Contributions','Current Streak','Longest Streak'],['#76f4ac','#ffda40','#d495ff']):
        label(x,265,n,50,c,'middle')
        label(x,300,k,23,'#ffffff','middle')
    art('panels',341,76)
    for x in [29,561]:
        rect(x,417,531,211,'#10121c')
        rect(x,625,531,3,'#514e63')
    for i,(k,v) in enumerate(counts.items()):
        label(57,453+i*37,k)
        label(526,453+i*37,v,22,'#c7b6ff','end')
    x=589
    for i,(k,v,c) in enumerate(languages):
        if not re.fullmatch('#[0-9a-fA-F]{6}',c):c='#888899'
        w=v*4.75
        rect(x,424,w,16,c)
        x+=w
        rect(590,454+i*28,14,14,c)
        label(618,468+i*28,k[:23],19)
        label(1065,468+i*28,f'{v:.2f}%',19,'#ffffff','end')
    label(561,655,note,16,'#b1b6c8','middle')
    return ''.join(out)+'</svg>'

if __name__=='__main__':
    (assets/'dashboard.svg').write_text(render(*fetch()),encoding='utf8')
