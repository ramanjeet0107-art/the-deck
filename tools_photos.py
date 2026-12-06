import json,re,time,urllib.parse,subprocess,html
UA="TheDeckApp/1.0 (https://ramanjeet0107-art.github.io/the-deck/; educational news app)"
def get(params):
    url="https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode({**params,"format":"json"})
    for i in range(6):
        time.sleep(2.5+i*3)
        r=subprocess.run(["curl","-s","-m","25","-w","\n%{http_code}","-A",UA,url],capture_output=True,text=True).stdout
        body,code=r.rsplit("\n",1)
        if code=="200":
            try: return json.loads(body)
            except: pass
    return {}
Q={"cng-hike":"CNG filling station India","kfc-merger":"KFC restaurant India","tata-kuno":"Tata Nexon EV","swiggy-2025":"Swiggy delivery",
"jio-free-data":"Reliance Jio logo","zomato-blinkit":"Blinkit","walmart-flipkart":"Flipkart","maggi-crisis":"Maggi noodles",
"nokia-fall":"Nokia 3310","netflix-self-disruption":"Netflix logo","amul-cooperative":"Amul dairy","birla-opus-paints":"paint shop India",
"air-india-turnaround":"Air India Airbus A350","reliance-disney":"Wankhede Stadium","apple-india-manufacturing":"Apple BKC store Mumbai",
"byjus-collapse":"Byju's logo","dmart-model":"DMart store","tata-starbucks":"Tata Starbucks","indigo-low-cost":"IndiGo Airbus A320neo","nykaa-model":"Nykaa store"}
OK=re.compile(r"^(CC0|Public domain|PD.*|CC BY(-SA)? [0-9.]+.*|CC BY(-SA)?)$",re.I)
out={}
for sid,q in Q.items():
    d=get({"action":"query","generator":"search","gsrsearch":q+" filetype:bitmap|drawing","gsrnamespace":6,"gsrlimit":6,"prop":"imageinfo","iiprop":"url|extmetadata|size|mime","iiurlwidth":1280})
    pages=sorted(d.get("query",{}).get("pages",{}).values(),key=lambda p:p.get("index",99))
    pick=None
    for p in pages:
        ii=(p.get("imageinfo") or [{}])[0]; m=ii.get("extmetadata",{})
        lic=html.unescape(re.sub("<[^>]+>","",m.get("LicenseShortName",{}).get("value","")).strip())
        if not OK.match(lic): continue
        if ii.get("mime","") not in ("image/jpeg","image/png","image/svg+xml"): continue
        if ii.get("mime")!="image/svg+xml" and ii.get("width",0)<700: continue
        art=html.unescape(re.sub("<[^>]+>","",m.get("Artist",{}).get("value","Unknown"))).strip() or "Unknown"
        art=re.sub(r"\s+"," ",art)[:60]
        pick={"title":p["title"],"image":ii.get("thumburl") or ii.get("url"),"credit":f"{art} / Wikimedia Commons, {lic}"}
        break
    out[sid]=pick
    print(sid.ljust(26),(pick or {}).get("title","— none")[:70],"|",(pick or {}).get("credit","")[:55],flush=True)
json.dump(out,open("/tmp/photos.json","w"),ensure_ascii=False,indent=1)
