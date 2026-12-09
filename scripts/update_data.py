import html
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data.json")

RSS_SOURCES = [
    ("The Robot Report", "https://www.therobotreport.com/feed/"),
    ("TechCrunch Robotics", "https://techcrunch.com/category/robotics/feed/"),
]

KEYWORDS = re.compile(
    r"(humanoid|embodied|physical ai|robotics|robot|funding|raises|series|agibot|unitree|figure|tesla|optimus|agile|neura|skild)",
    re.I,
)


def fetch_rss(source_name: str, url: str, limit: int = 8):
    items = []
    req = urllib.request.Request(url, headers={"User-Agent": "IREA-Screen-Updater/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    for node in root.findall(".//item")[:limit]:
        title = html.unescape((node.findtext("title") or "").strip())
        pub_date = (node.findtext("pubDate") or "").strip()
        if not title:
            continue
        if KEYWORDS.search(title):
            items.append({
                "title": title,
                "source": source_name,
                "date": pub_date[:16] if pub_date else "最新",
            })
    return items


def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    fetched = []
    for name, url in RSS_SOURCES:
        try:
            fetched.extend(fetch_rss(name, url))
        except Exception as exc:
            print(f"[WARN] 抓取 {name} 失败: {exc}")

    if fetched:
        existing_cn = [n for n in data.get("hotNews", []) if any("\u4e00" <= ch <= "\u9fff" for ch in n.get("title", ""))]
        merged = []
        for idx, item in enumerate(fetched[:5], start=1):
            merged.append({
                "rank": idx,
                "title": item["title"],
                "tag": "全球动态",
                "source": item["source"],
                "date": item["date"],
                "heat": max(86, 100 - idx * 2),
            })
        for item in existing_cn:
            if len(merged) >= 10:
                break
            item_copy = dict(item)
            item_copy["rank"] = len(merged) + 1
            item_copy["heat"] = max(78, 94 - len(merged) * 2)
            merged.append(item_copy)
        data["hotNews"] = merged

        # 同步更新顶部跑马灯前两条为当日抓取动态
        if len(data.get("marquee", [])) >= 2 and fetched:
            data["marquee"][0] = {
                "pill": "今日快讯",
                "cls": "cyan",
                "text": f"{fetched[0]['title']}（{fetched[0]['source']}）",
            }

    tz_bj = timezone(timedelta(hours=8))
    data["updatedAt"] = datetime.now(tz_bj).strftime("%Y-%m-%d %H:%M (UTC+8)")

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Updated data.json at {data['updatedAt']} with {len(fetched)} new RSS items.")


if __name__ == "__main__":
    main()
