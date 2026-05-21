#!/usr/bin/env python3
import csv
import json
import math
import random
import re
import time
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
HEADER_PATH = ROOT / "lotto_prediction.h"
CSV_PATH = DATA_DIR / "lotto_645_history.csv"
REPORT_PATH = DATA_DIR / "analysis_report.md"
API_URL = "https://www.dhlottery.co.kr/common.do?method=getLottoNumber&drwNo={draw_no}"
ROTTERY_RESULTS_URL = "https://lottery.io.kr/lotto/results"
ROTTERY_DRAW_URL = "https://lottery.io.kr/lotto/results/{draw_no}"
ROTTERY_YEAR_URL = "https://lottery.io.kr/lotto/results/{year}"


def fetch_url(url):
    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://www.google.com/",
        },
    )
    with urlopen(request, timeout=10) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_draw_from_official(draw_no):
    try:
        text = fetch_url(API_URL.format(draw_no=draw_no))
    except Exception:
        return None
    if not text.lstrip().startswith("{"):
        return None
    payload = json.loads(text)
    if payload.get("returnValue") != "success":
        return None
    numbers = [int(payload[f"drwtNo{i}"]) for i in range(1, 7)]
    return {
        "draw_no": int(payload["drwNo"]),
        "date": payload["drwNoDate"],
        "n1": numbers[0],
        "n2": numbers[1],
        "n3": numbers[2],
        "n4": numbers[3],
        "n5": numbers[4],
        "n6": numbers[5],
        "bonus": int(payload["bnusNo"]),
    }


def fetch_draw_from_rottery(draw_no):
    try:
        text = fetch_url(ROTTERY_DRAW_URL.format(draw_no=draw_no))
    except Exception:
        return None
    description_match = re.search(
        rf'content="제\s*{draw_no}\s*회 로또 당첨번호\s*([\d,\s]+)\s*\+\s*보너스\s*(\d+)',
        text,
    )
    date_match = re.search(r'"datePublished":"(\d{4}-\d{2}-\d{2})"', text)
    if not description_match or not date_match:
        return None

    numbers_text, bonus = description_match.groups()
    numbers = [int(part.strip()) for part in numbers_text.split(",")]
    if len(numbers) != 6:
        return None

    return {
        "draw_no": draw_no,
        "date": date_match.group(1),
        "n1": numbers[0],
        "n2": numbers[1],
        "n3": numbers[2],
        "n4": numbers[3],
        "n5": numbers[4],
        "n6": numbers[5],
        "bonus": int(bonus),
    }


def fetch_draw(draw_no):
    rottery = fetch_draw_from_rottery(draw_no)
    if rottery is not None:
        return rottery
    return fetch_draw_from_official(draw_no)


def fetch_year_draws(year):
    text = fetch_url(ROTTERY_YEAR_URL.format(year=year))
    text = re.sub(r"<!--.*?-->", "", text)
    draws = []
    blocks = re.findall(r'href="/lotto/results/(\d+)">(.*?)</a>', text, re.S)

    for draw_no_text, block in blocks:
        draw_no = int(draw_no_text)
        date_match = re.search(r"(\d{1,2})월\s*(\d{1,2})일", block)
        if not date_match:
            continue

        numbers = [int(value) for value in re.findall(r'shadow-md\s*">(\d+)</div>', block)]
        if len(numbers) < 7:
            continue

        month, day = date_match.groups()
        draws.append(
            {
                "draw_no": draw_no,
                "date": f"{year:04d}-{int(month):02d}-{int(day):02d}",
                "n1": numbers[0],
                "n2": numbers[1],
                "n3": numbers[2],
                "n4": numbers[3],
                "n5": numbers[4],
                "n6": numbers[5],
                "bonus": numbers[6],
            }
        )

    return draws


def find_latest_draw():
    text = fetch_url(ROTTERY_RESULTS_URL)
    text = re.sub(r"<!--.*?-->", "", text)
    match = re.search(r"총\s*([\d,]+)\s*개\s*결과", text)
    if match:
        return int(match.group(1).replace(",", ""))

    low = 1
    high = 1
    while fetch_draw(high) is not None:
        low = high
        high *= 2
        time.sleep(0.02)

    while low + 1 < high:
        mid = (low + high) // 2
        if fetch_draw(mid) is None:
            high = mid
        else:
            low = mid
        time.sleep(0.02)
    return low


def crawl_history(latest_draw):
    rows_by_draw = {}
    for year in range(2002, date.today().year + 1):
        for draw in fetch_year_draws(year):
            if 1 <= draw["draw_no"] <= latest_draw:
                rows_by_draw[draw["draw_no"]] = draw
        print(f"Fetched year {year}")
        time.sleep(0.05)

    if len(rows_by_draw) == latest_draw:
        return [rows_by_draw[draw_no] for draw_no in range(1, latest_draw + 1)]

    print(f"Year pages provided {len(rows_by_draw)}/{latest_draw}; filling missing draws individually")
    for draw_no in range(1, latest_draw + 1):
        if draw_no in rows_by_draw:
            continue
        draw = None
        for attempt in range(3):
            draw = fetch_draw(draw_no)
            if draw is not None:
                break
            time.sleep(0.5 * (attempt + 1))
        if draw is None:
            raise RuntimeError(f"Missing draw {draw_no}")
        rows_by_draw[draw_no] = draw
        if draw_no % 50 == 0:
            print(f"Fetched {draw_no}/{latest_draw}")
        time.sleep(0.01)
    return [rows_by_draw[draw_no] for draw_no in range(1, latest_draw + 1)]


def normalize(values):
    min_value = min(values.values())
    max_value = max(values.values())
    if math.isclose(max_value, min_value):
        return {key: 0.5 for key in values}
    return {key: (value - min_value) / (max_value - min_value) for key, value in values.items()}


def analyze(rows):
    numbers_by_draw = [
        [row["n1"], row["n2"], row["n3"], row["n4"], row["n5"], row["n6"]]
        for row in rows
    ]
    latest_draw = rows[-1]["draw_no"]

    frequency = Counter()
    recent_frequency = Counter()
    last_seen = {number: 0 for number in range(1, 46)}
    pair_frequency = Counter()

    recent_window = min(120, len(numbers_by_draw))
    for index, nums in enumerate(numbers_by_draw, start=1):
        frequency.update(nums)
        if index > len(numbers_by_draw) - recent_window:
            recent_frequency.update(nums)
        for number in nums:
            last_seen[number] = index
        for left_index, left in enumerate(nums):
            for right in nums[left_index + 1:]:
                pair_frequency[tuple(sorted((left, right)))] += 1

    overdue = {number: latest_draw - last_seen[number] for number in range(1, 46)}
    normalized_frequency = normalize({n: frequency[n] for n in range(1, 46)})
    normalized_recent = normalize({n: recent_frequency[n] for n in range(1, 46)})
    normalized_overdue = normalize(overdue)

    scores = {}
    for number in range(1, 46):
        scores[number] = (
            normalized_frequency[number] * 0.45
            + normalized_recent[number] * 0.35
            + normalized_overdue[number] * 0.20
        )

    weights = normalize(scores)
    ranked_numbers = sorted(range(1, 46), key=lambda n: weights[n], reverse=True)
    selected = choose_balanced_pick(ranked_numbers, weights, pair_frequency)
    probability = {number: weights[number] / sum(weights.values()) for number in range(1, 46)}

    return {
        "latest_draw": latest_draw,
        "latest_date": rows[-1]["date"],
        "frequency": frequency,
        "recent_frequency": recent_frequency,
        "overdue": overdue,
        "weights": weights,
        "probability": probability,
        "ranked_numbers": ranked_numbers,
        "selected": selected,
    }


def choose_balanced_pick(ranked_numbers, weights, pair_frequency):
    selected = []
    for candidate in ranked_numbers:
        trial = sorted(selected + [candidate])
        odd_count = sum(1 for n in trial if n % 2)
        low_count = sum(1 for n in trial if n <= 22)

        if len(trial) == 6:
            total = sum(trial)
            if not (105 <= total <= 170):
                continue
            if not (2 <= odd_count <= 4):
                continue
            if not (2 <= low_count <= 4):
                continue

        if len(trial) >= 4:
            if odd_count == 0 or low_count == 0:
                continue

        selected.append(candidate)
        if len(selected) == 6:
            break

    if len(selected) < 6:
        selected = ranked_numbers[:6]

    selected = sorted(selected)
    return improve_pair_balance(selected, ranked_numbers, weights, pair_frequency)


def improve_pair_balance(selected, ranked_numbers, weights, pair_frequency):
    def combo_score(combo):
        score = sum(weights[n] for n in combo)
        pair_score = 0
        for left_index, left in enumerate(combo):
            for right in combo[left_index + 1:]:
                pair_score += pair_frequency[tuple(sorted((left, right)))]
        odd_count = sum(1 for n in combo if n % 2)
        low_count = sum(1 for n in combo if n <= 22)
        total = sum(combo)
        balance_penalty = abs(3 - odd_count) * 0.08 + abs(3 - low_count) * 0.06 + abs(138 - total) * 0.002
        return score + pair_score * 0.001 - balance_penalty

    best = selected
    best_score = combo_score(selected)
    pool = ranked_numbers[:18]
    for _ in range(8000):
        candidate = sorted(random.sample(pool, 6))
        odd_count = sum(1 for n in candidate if n % 2)
        low_count = sum(1 for n in candidate if n <= 22)
        total = sum(candidate)
        if not (2 <= odd_count <= 4 and 2 <= low_count <= 4 and 105 <= total <= 170):
            continue
        score = combo_score(candidate)
        if score > best_score:
            best = candidate
            best_score = score
    return best


def write_csv(rows):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["draw_no", "date", "n1", "n2", "n3", "n4", "n5", "n6", "bonus"])
        writer.writeheader()
        writer.writerows(rows)


def write_header(result):
    selected = ", ".join(str(number) for number in result["selected"])
    weights = ", ".join(f"{result['probability'][number]:.8f}f" for number in range(1, 46))
    HEADER_PATH.write_text(
        "\n".join(
            [
                "#pragma once",
                "",
                f'const char LOTTO_DATA_DATE[] = "{date.today().isoformat()}";',
                f'const int LOTTO_LATEST_DRAW = {result["latest_draw"]};',
                f'const char LOTTO_LATEST_DRAW_DATE[] = "{result["latest_date"]}";',
                f"const uint8_t LOTTO_RECOMMENDED[6] = {{{selected}}};",
                f"const float LOTTO_NUMBER_PROBABILITY[45] = {{{weights}}};",
                "",
            ]
        ),
        encoding="utf-8",
    )


def write_report(result):
    top = result["ranked_numbers"][:15]
    lines = [
        "# Lotto 6/45 Analysis Report",
        "",
        f"- Generated: {date.today().isoformat()}",
        f"- Latest draw: {result['latest_draw']} ({result['latest_date']})",
        f"- Recommended numbers: {', '.join(map(str, result['selected']))}",
        "",
        "## Method",
        "",
        "Weighted heuristic per number:",
        "",
        "- 45% all-time frequency",
        "- 35% recent frequency over the latest 120 draws",
        "- 20% overdue score since last appearance",
        "",
        "The final six-number set is selected from high-scoring numbers with odd/even, low/high, sum, and pair-history balance constraints.",
        "",
        "## Top 15 Numbers",
        "",
        "| Rank | Number | Probability Weight | All-Time Hits | Recent Hits | Overdue Draws |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for rank, number in enumerate(top, start=1):
        lines.append(
            f"| {rank} | {number} | {result['probability'][number]:.4%} | "
            f"{result['frequency'][number]} | {result['recent_frequency'][number]} | {result['overdue'][number]} |"
        )
    lines.extend(
        [
            "",
            "## Disclaimer",
            "",
            "Lotto drawings are independent random events. This analysis cannot predict the future; it only creates a transparent, reproducible heuristic pick from historical data.",
            "",
        ]
    )
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main():
    random.seed(645)
    latest_draw = find_latest_draw()
    print(f"Latest draw: {latest_draw}")
    rows = crawl_history(latest_draw)
    result = analyze(rows)
    write_csv(rows)
    write_header(result)
    write_report(result)
    print(f"Recommended: {', '.join(map(str, result['selected']))}")


if __name__ == "__main__":
    main()
