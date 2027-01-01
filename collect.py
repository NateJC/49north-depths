"""Save the latest official Base and Summit depths for each Pacific day."""
import html
import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
SOURCE = "https://www.ski49n.com/mountain-info/expanded-conditions"
FILE = Path(__file__).with_name("depths.json")


def parse(page, now):
    # The site's banner can show a different update time than the snow table.
    stats = re.search(r"""<section\b[^>]*class=["'][^"']*\bmountain-stats\b[^"']*["'][^>]*>(.*?)</section>""",
                      page, re.I | re.S)
    if stats:
        page = stats[1]
    text = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", page)).split())
    stamps = set(re.findall(r"Last updated:\s*(\d+/\d+/\d+ at \d+:\d+[ap]m)", text, re.I))
    if len(stamps) != 1:
        raise ValueError("Missing or conflicting resort report times")
    date = datetime.strptime(stamps.pop(), "%m/%d/%y at %I:%M%p").replace(tzinfo=PACIFIC)
    if date > now + timedelta(minutes=10):
        raise ValueError("Resort report dated in the future")
    table = re.search(r"\bNew Snow Base (.{1,250}?) Summit (.{1,250}?) Weather Conditions\b", text, re.I)
    if not table:
        raise ValueError("Missing resort snow table")

    def inches(row):
        values = re.findall(r'\bSnow Depth (\d{1,3})\s*["″]', row, re.I)
        if len(values) != 1 or int(values[0]) > 600:
            raise ValueError("Invalid or missing snow depth in inches")
        return int(values[0])

    return {"date": int(date.timestamp()), "base": inches(table[1]), "summit": inches(table[2])}


def day(row):
    return datetime.fromtimestamp(row["date"], PACIFIC).date().isoformat()


def update(archive, reading, now):
    if archive["source"] != SOURCE or archive["units"] != "in":
        raise ValueError("Unexpected archive source or units")
    records = {day(row): row for row in archive["reports"]}
    if len(records) != len(archive["reports"]):
        raise ValueError("Duplicate day in archive")
    key = day(reading)
    if key not in records or reading["date"] >= records[key]["date"]:
        records[key] = reading
    archive["reports"] = [records[k] for k in sorted(records)]
    # A successful check of an unchanged report must never create a new depth.
    archive["lastCheckedDay"] = now.astimezone(PACIFIC).date().isoformat()
    return archive


def fetch():
    request = Request(SOURCE, headers={"User-Agent": "49NorthDepthArchive/1.0", "Cache-Control": "no-cache"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                page = response.read(1_000_000).decode("utf-8")
            return parse(page, datetime.now(PACIFIC))
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(15 * (attempt + 1))


if __name__ == "__main__":
    archive = json.loads(FILE.read_text(encoding="utf-8"))
    reading = fetch()
    update(archive, reading, datetime.now(PACIFIC))
    temporary = FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(archive, indent=2) + "\n", encoding="utf-8")
    temporary.replace(FILE)
    print("Latest published report", day(reading), reading["base"], reading["summit"])
