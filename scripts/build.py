import csv
import io
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_URL = os.environ.get("DATA_URL", "https://justinterviewed.com/data/questions.json")
SITE = "https://justinterviewed.com"
TAG = "?utm_source=github&utm_medium=repo&utm_campaign=interview-questions"
WRITEUP = {"free": "Free", "members": "Members", "none": ""}
CSV_HEAD = ["company", "title", "type", "rounds", "first_hand_reports", "last_reported", "write_up", "url"]
MAX_BYTES = 20 * 1024 * 1024


def fail(message):
    print(f"build: {message}. Nothing was changed.", file=sys.stderr)
    sys.exit(1)


def fetch():
    request = urllib.request.Request(
        DATA_URL,
        headers={"user-agent": "justinterviewed-public-list/1.0", "accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status != 200:
                fail(f"the data file answered {response.status}")
            body = response.read(MAX_BYTES + 1)
    except Exception as error:
        fail(f"could not read {DATA_URL}: {error}")
    if len(body) > MAX_BYTES:
        fail("the data file is too large")
    try:
        return json.loads(body)
    except ValueError:
        fail("the data file is not JSON")


def check(data):
    try:
        companies = data["companies"]
        questions = data["questions"]
        updated = data["updated"]
        assert isinstance(companies, list) and isinstance(questions, list)
        assert isinstance(updated, str) and len(updated) == 10
        slugs = set()
        for company in companies:
            assert isinstance(company["name"], str) and isinstance(company["slug"], str)
            assert company["slug"].replace("-", "").isalnum()
            slugs.add(company["slug"])
        for question in questions:
            assert question["company_slug"] in slugs
            assert question["title"] is None or isinstance(question["title"], str)
            assert isinstance(question["type"], str)
            assert isinstance(question["rounds"], list)
            assert isinstance(question["first_hand_reports"], int)
            assert question["last_reported"] is None or isinstance(question["last_reported"], str)
            assert question["writeup"] in WRITEUP
            assert isinstance(question["url"], str) and question["url"].startswith(SITE + "/")
    except (KeyError, TypeError, AssertionError):
        fail("the data file does not have the expected fields")
    if not questions:
        fail("the data file lists no questions")


def previous_count():
    path = os.path.join(ROOT, "data", "questions.csv")
    if not os.path.exists(path):
        return 0
    with open(path, newline="", encoding="utf-8") as file:
        return max(sum(1 for _ in csv.reader(file)) - 1, 0)


def text(value):
    return value.replace("|", "/").replace("\n", " ")


def link(question):
    title = question["title"] if question["title"] is not None else "Title shown to members"
    return f"[{text(title)}]({question['url']}{TAG})"


def last(question):
    return question["last_reported"] or ""


def recent_key(question):
    return (last(question), question["first_hand_reports"])


def company_link(company):
    return f"[{text(company['name'])}](companies/{company['slug']}.md)"


def readme(data, by_company):
    companies = data["companies"]
    questions = data["questions"]
    names = {company["slug"]: company for company in companies}
    total = len(questions)
    reports = sum(question["first_hand_reports"] for question in questions)
    written = sum(1 for question in questions if question["writeup"] != "none")
    free = sum(1 for question in questions if question["writeup"] == "free")
    newest = max((last(question) for question in questions), default="")
    lines = [
        "# Real interview questions by company",
        "",
        f"Questions candidates were asked in interviews at {len(companies)} tech and AI companies, with how many people reported each one and when. Every title opens the question's page on [JustInterviewed]({SITE}/{TAG}).",
        "",
        f"**{total:,} questions, {reports:,} first-hand reports, {written:,} full write-ups ({free:,} free to read). Newest report: {newest}. Data as of {data['updated']}.**",
        "",
        "[Recently reported](#recently-reported) | [Most reported](#most-reported) | [Companies](#companies) | [How the list is made](#how-the-list-is-made) | [Data](#data)",
        "",
        "## Recently reported",
        "",
        "The 25 most recently reported questions, most reported first within a month.",
        "",
        "| Reported | Company | Question | Type | Reports | Write-up |",
        "| :-- | :-- | :-- | :-- | --: | :-- |",
    ]
    for question in sorted(questions, key=recent_key, reverse=True)[:25]:
        company = names[question["company_slug"]]
        lines.append(
            f"| {last(question)} | {company_link(company)} | {link(question)} | {text(question['type'])} | {question['first_hand_reports']} | {WRITEUP[question['writeup']]} |"
        )
    lines += [
        "",
        "## Most reported",
        "",
        "The 20 questions with the most first-hand reports.",
        "",
        "| Reports | Company | Question | Type | Last reported | Write-up |",
        "| --: | :-- | :-- | :-- | :-- | :-- |",
    ]
    most = sorted(questions, key=lambda question: (question["first_hand_reports"], last(question)), reverse=True)
    for question in most[:20]:
        company = names[question["company_slug"]]
        lines.append(
            f"| {question['first_hand_reports']} | {company_link(company)} | {link(question)} | {text(question['type'])} | {last(question)} | {WRITEUP[question['writeup']]} |"
        )
    lines += [
        "",
        "## Companies",
        "",
        "| Company | Questions | First-hand reports | Newest report | Free write-up |",
        "| :-- | --: | --: | :-- | :-- |",
    ]
    for company in companies:
        own = by_company[company["slug"]]
        frees = "<br>".join(link(question) for question in own if question["writeup"] == "free")
        lines.append(
            f"| {company_link(company)} | {len(own)} | {sum(question['first_hand_reports'] for question in own)} | {max((last(question) for question in own), default='')} | {frees} |"
        )
    lines += [
        "",
        "## How the list is made",
        "",
        "- A question is listed when a candidate who sat the interview described it. The report count is the number of separate first-hand accounts, each with the month of the interview.",
        "- Reports of the same question are merged into one entry, so a count of 12 means twelve candidates, not twelve pages.",
        "- A write-up states the problem part by part, says which parts come from reports and which were filled in, and has a solution that passes its tests. One write-up per company is free; the rest are for members.",
        "- This repository holds titles, types, counts and dates only. It has no problem statements and no solutions.",
        "- The list is rebuilt every day from the site's public data file.",
        "",
        "## Data",
        "",
        "Every row in one file: [data/questions.csv](data/questions.csv).",
        "",
        "Interviewed recently? Add what you were asked in the comments on the question's page, or post it in [r/JustInterviewed](https://www.reddit.com/r/JustInterviewed/).",
        "",
    ]
    return "\n".join(lines)


def company_page(company, own):
    lines = [
        f"# {company['name']} interview questions",
        "",
        f"{len(own)} questions candidates reported at {company['name']}, most recently reported first. Titles open the question's page on [JustInterviewed]({SITE}/companies/{company['slug']}{TAG}).",
        "",
        "| Question | Type | Round | Reports | Last reported | Write-up |",
        "| :-- | :-- | :-- | --: | :-- | :-- |",
    ]
    for question in sorted(own, key=recent_key, reverse=True):
        lines.append(
            f"| {link(question)} | {text(question['type'])} | {text(', '.join(question['rounds']))} | {question['first_hand_reports']} | {last(question)} | {WRITEUP[question['writeup']]} |"
        )
    lines += ["", "[All companies](../README.md)", ""]
    return "\n".join(lines)


def table(data):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_HEAD)
    names = {company["slug"]: company["name"] for company in data["companies"]}
    for question in data["questions"]:
        writer.writerow(
            [
                names[question["company_slug"]],
                question["title"] or "",
                question["type"],
                "; ".join(question["rounds"]),
                question["first_hand_reports"],
                last(question),
                question["writeup"],
                question["url"],
            ]
        )
    return out.getvalue()


def main():
    data = fetch()
    check(data)
    before = previous_count()
    if len(data["questions"]) < before / 2:
        fail(f"the data file lists {len(data['questions'])} questions, fewer than half of the {before} listed now")
    by_company = {company["slug"]: [] for company in data["companies"]}
    for question in data["questions"]:
        by_company[question["company_slug"]].append(question)
    files = {"README.md": readme(data, by_company), os.path.join("data", "questions.csv"): table(data)}
    for company in data["companies"]:
        files[os.path.join("companies", f"{company['slug']}.md")] = company_page(company, by_company[company["slug"]])
    os.makedirs(os.path.join(ROOT, "companies"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    keep = {name for name in files if name.startswith("companies")}
    for name in sorted(os.listdir(os.path.join(ROOT, "companies"))):
        path = os.path.join("companies", name)
        if name.endswith(".md") and path not in keep:
            os.remove(os.path.join(ROOT, path))
    for name, content in files.items():
        path = os.path.join(ROOT, name)
        current = None
        if os.path.exists(path):
            with open(path, encoding="utf-8", newline="") as file:
                current = file.read()
        if current != content:
            with open(path, "w", encoding="utf-8", newline="") as file:
                file.write(content)
    print(f"build: {len(data['questions'])} questions from {len(data['companies'])} companies, data as of {data['updated']}.")


if __name__ == "__main__":
    main()
