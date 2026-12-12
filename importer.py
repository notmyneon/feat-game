import argparse, csv, json, re, time, unicodedata
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

MB='https://musicbrainz.org/ws/2/'
KW='https://kworb.net/spotify/'
session=requests.Session()
last_mb=0.0

def key(s):
    s=unicodedata.normalize('NFKD',s.casefold())
    return ''.join(c for c in s if c.isalnum())

def title_key(s):
    # Strip feature descriptors only; retain remix, live, instrumental etc.
    s=re.sub(r'\s*[\[(](?:feat\.?|ft\.?|featuring|with)\s+[^\])]+[\])]', '', s, flags=re.I)
    return key(s)

def get(url, params=None, mb=False):
    global last_mb
    for attempt in range(4):
        if mb:
            time.sleep(max(0,1.15-(time.monotonic()-last_mb)))
            last_mb=time.monotonic()
        r=session.get(url,params=params,timeout=45)
        if r.status_code not in (429,500,502,503,504):
            r.raise_for_status(); return r
        time.sleep(2**(attempt+1))
    r.raise_for_status()

def music(endpoint, **params):
    return get(MB+endpoint, {'fmt':'json',**params}, True).json()

def browse(endpoint, field, **params):
    out=[]
    while True:
        page=music(endpoint,limit=100,offset=len(out),**params)
        batch=page.get(field,[]); out.extend(batch)
        if len(batch)<100 or len(out)>=page.get(field[:-1]+'-count',float('inf')): return out

def kw_url(artist):
    soup=BeautifulSoup(get(KW+'artists.html').text,'html.parser')
    matches={urljoin(KW,a['href']) for a in soup.select('a[href]') if key(a.get_text(strip=True))==key(artist) and re.search(r'artist/[A-Za-z0-9]+_songs\.html',a['href'])}
    if len(matches)!=1: raise ValueError('Kworb artist not uniquely found; supply --kworb-url from the artist songs page.')
    return matches.pop()

def parse_kworb(html):
    soup=BeautifulSoup(html,'html.parser'); rows=[]
    for tr in soup.select('tr'):
        cells=tr.find_all('td',recursive=False)
        if len(cells)<3: continue
        link=cells[0].find('a',href=re.compile(r'open\.spotify\.com/track/'))
        count=cells[1].get_text(strip=True).replace(',','')
        if link and count.isdigit():
            rows.append({'title':link.get_text(strip=True),'streams':int(count),'url':link['href'],'guest':cells[0].get_text(strip=True).startswith('*')})
    if not rows: raise ValueError('No song stream rows found on Kworb. Check URL or table format.')
    date=re.search(r'Last updated:\s*(\d{4}[/\-]\d{2}[/\-]\d{2})',soup.get_text(' ',strip=True))
    return rows,date.group(1).replace('/','-') if date else None

def match(title,rows):
    k=title_key(title)
    candidates=[r for r in rows if not r['guest'] and title_key(r['title'])==k]
    unique={r['url']:r for r in candidates}
    if len(unique)==1: return next(iter(unique.values())), 'matched'
    return None,'ambiguous' if unique else 'missing'

def credits(obj):
    return obj.get('artist-credit') or []

def build(release,rows,source,date):
    lead={a['artist']['id'] for a in credits(release)}
    if not lead: raise ValueError('Release has no lead artist credits')
    tracks=[]; answers={}; issues=[]
    for medium in release.get('media',[]):
        for track in medium.get('tracks',[]):
            title=track['title']; recording=track.get('recording',{})
            ac=credits(track) or credits(recording)
            guests={a['artist']['id']:a for a in ac if a['artist']['id'] not in lead}
            if not ac: issues.append(title+': missing artist credits')
            # Track artist credit is edition-specific. Do not infer features from writing/production credits.
            row,status=match(title,rows)
            info={'title':title,'features':[a['name'] for a in guests.values()], 'status':status,'streams':row['streams'] if row else None,'spotify_track':row['url'] if row else None}
            tracks.append(info)
            if guests and not row: issues.append(title+': '+status+' stream match')
            for aid,a in guests.items():
                entry=answers.setdefault(aid,{'artist':a['artist']['name'],'aliases':[],'tracks':[]})
                entry['aliases']=sorted(set(entry['aliases']+[a['name'],a['artist']['name']]))
                entry['tracks'].append({'title':title,'streams':info['streams']})
    for a in answers.values():
        counts=[t['streams'] for t in a['tracks'] if t['streams'] is not None]
        # Do not score an artist if any appearance is missing: it could be the lowest-streamed one.
        a['streams']=min(counts) if counts and len(counts)==len(a['tracks']) else None
    ranks=sorted({a['streams'] for a in answers.values() if a['streams'] is not None})
    for a in answers.values():
        a['points']=None if a['streams'] is None else (100 if len(ranks)==1 else round(100-90*ranks.index(a['streams'])/(len(ranks)-1)))
    return {'album':release['title'],'artist':', '.join(a['name'] for a in credits(release)), 'release_date':release.get('date'), 'release_id':release['id'],'cover_url':f"https://coverartarchive.org/release/{release['id']}/front-500",'credits_source':f"https://musicbrainz.org/release/{release['id']}",'stream_source':source,'stream_date':date,'approved':False,'review_issues':issues,'tracks':tracks,'answers':sorted(answers.values(),key=lambda a:(a['streams'] is None,a['streams'] or 0,a['artist']))}

def select_release(group):
    releases=browse('release','releases',**{'release-group':group['id'],'inc':'media'})
    candidates=[r for r in releases if r.get('status')=='Official' and r.get('media') and all(m.get('format')=='Digital Media' for m in r['media']) and key(r['title'])==key(group['title'])]
    if not candidates: raise ValueError('No standard digital release; choose release manually')
    # Earliest standard digital edition; ties prefer fewer tracks and deterministic ID.
    return min(candidates,key=lambda r:(r.get('date') or '9999',sum(m.get('track-count',9999) for m in r['media']),r['id']))['id']

def main():
    p=argparse.ArgumentParser();p.add_argument('--artist',required=True);p.add_argument('--album',default='');p.add_argument('--release-id',default='');p.add_argument('--kworb-url',default='');p.add_argument('--contact',required=True,help='Contact email or project URL for MusicBrainz user agent');p.add_argument('--max-albums',type=int,default=8);p.add_argument('--out',default='output');args=p.parse_args()
    session.headers['User-Agent']=f'FeatPersonalImporter/0.1 ({args.contact})'
    source=args.kworb_url or kw_url(args.artist)
    rows,date=parse_kworb(get(source).text)
    print(f'Kworb: {len(rows)} songs; snapshot {date}',flush=True)
    if args.release_id:
        selected=[(args.album or args.release_id,args.release_id)]
    else:
        name=args.artist.replace('\\','\\\\').replace('"','\\"')
        artists=music('artist',query=f'artist:"{name}"',limit=25).get('artists',[])
        exact=[a for a in artists if key(a['name'])==key(args.artist)]
        if len(exact)!=1: raise ValueError('MusicBrainz artist not uniquely identified; supply --release-id')
        groups=browse('release-group','release-groups',artist=exact[0]['id'],type='album')
        groups=[g for g in groups if g.get('primary-type')=='Album' and not g.get('secondary-types') and (not args.album or key(g['title'])==key(args.album))]
        groups.sort(key=lambda g:(g.get('first-release-date') or '',g['title']),reverse=True)
        if not groups: raise ValueError('No matching studio albums found')
        selected=[]
        for group in groups[:args.max_albums]:
            try: selected.append((group['title'],select_release(group)))
            except ValueError as e: print('REVIEW:',group['title'],e,flush=True)
    albums=[]
    for label,rid in selected:
        release=music('release/'+rid,inc='recordings+artist-credits')
        if not any(key(a['name'])==key(args.artist) or key(a['artist']['name'])==key(args.artist) for a in credits(release)): raise ValueError('Selected release does not match requested artist')
        album=build(release,rows,source,date);albums.append(album)
        print(f"{album['album']}: {len(album['answers'])} candidate features, {len(album['review_issues'])} issues",flush=True)
    if not albums: raise ValueError('No albums imported')
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    (out/'albums.json').write_text(json.dumps(albums,ensure_ascii=False,indent=2),encoding='utf-8')
    with (out/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Album','Track','Candidate features','Streams','Match','Spotify URL','Credits source'])
        for a in albums:
            for t in a['tracks']:w.writerow([a['album'],t['title'],'; '.join(t['features']),t['streams'],t['status'],t['spotify_track'],a['credits_source']])
    print('Saved draft albums.json and review.csv. No albums approved automatically.')

if __name__=='__main__': main()
