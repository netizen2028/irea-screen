import email.utils
import html
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data.json")

RSS_SOURCES = [
    (
        "中文热点聚合",
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote("具身智能 OR 人形机器人")
        + "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans",
        "行业动态",
    ),
    (
        "Global Embodied AI",
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote('"humanoid robot" OR "embodied AI" OR "physical AI" funding')
        + "&hl=en-US&gl=US&ceid=US:en",
        "全球前沿",
    ),
    ("The Robot Report", "https://www.therobotreport.com/feed/", "国际产业"),
    ("TechCrunch Robotics", "https://techcrunch.com/category/robotics/feed/", "海外创投"),
]


def parse_pub_date(pub_str: str):
    if not pub_str:
        return datetime.now(timezone.utc) - timedelta(days=3)
    try:
        dt = email.utils.parsedate_to_datetime(pub_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return datetime.now(timezone.utc) - timedelta(days=3)


def fetch_rss(source_name: str, url: str, default_tag: str, limit: int = 6):
    items = []
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; IREA-Updater/2.0)"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    tz_bj = timezone(timedelta(hours=8))

    for node in root.findall(".//item")[:limit]:
        raw_title = html.unescape((node.findtext("title") or "").strip())
        if not raw_title:
            continue
        # Google News 标题末尾通常带有 " - 媒体名"，拆出来作为信源
        clean_title = raw_title
        real_source = source_name
        if " - " in raw_title and "news.google.com" in url:
            parts = raw_title.rsplit(" - ", 1)
            clean_title, real_source = parts[0].strip(), parts[1].strip()

        dt_bj = parse_pub_date((node.findtext("pubDate") or "").strip()).astimezone(tz_bj)
        items.append({
            "title": clean_title,
            "tag": default_tag,
            "source": real_source,
            "date": dt_bj.strftime("%Y.%m.%d"),
            "ts": dt_bj.timestamp(),
        })
    return items


def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    fetched = []
    for name, url, tag in RSS_SOURCES:
        try:
            fetched.extend(fetch_rss(name, url, tag))
        except Exception as exc:
            print(f"[WARN] 抓取 {name} 失败: {exc}")

    # 按时间从新到旧排序并去重
    seen = set()
    unique_items = []
    for item in sorted(fetched, key=lambda x: x["ts"], reverse=True):
        key = item["title"][:24].lower()
        if key in seen:
            continue
        seen.add(key)
        unique_items.append(item)

    if unique_items:
        new_hot = []
        for idx, item in enumerate(unique_items[:10], start=1):
            new_hot.append({
                "rank": idx,
                "title": item["title"],
                "tag": item["tag"],
                "source": item["source"],
                "date": item["date"],
                "heat": max(80, 100 - idx * 2),
            })
        data["hotNews"] = new_hot

        # 同步刷新顶部跑马灯前 3 条为当日最新
        if len(unique_items) >= 3:
            data["marquee"][0] = {"pill": "今日热点", "cls": "cyan", "text": f"{unique_items[0]['title']}（{unique_items[0]['source']}）"}
            data["marquee"][1] = {"pill": "最新动态", "cls": "", "text": f"{unique_items[1]['title']}（{unique_items[1]['source']}）"}
            data["marquee"][2] = {"pill": "全球追踪", "cls": "amber", "text": f"{unique_items[2]['title']}（{unique_items[2]['source']}）"}

    tz_bj = timezone(timedelta(hours=8))
    data["updatedAt"] = datetime.now(tz_bj).strftime("%Y-%m-%d %H:%M (UTC+8)")

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Updated data.json at {data['updatedAt']} with {len(unique_items)} items.")


if __name__ == "__main__":
    main()
