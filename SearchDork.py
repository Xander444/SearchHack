import argparse
import csv
import json
import math
import re
import tkinter as tk
import webbrowser
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import quote_plus

APP_FILENAME = "SearchDork.py"

SEARCH_ENGINES = {
    "google": "https://www.google.com/search?q={query}",
    "bing": "https://www.bing.com/search?q={query}",
    "duckduckgo": "https://duckduckgo.com/?q={query}",
}

SITE_PRESETS = {
    "github": ["github.com"],
    "linkedin": ["linkedin.com"],
    "reddit": ["reddit.com"],
    "x": ["x.com", "twitter.com"],
    "youtube": ["youtube.com"],
    "vimeo": ["vimeo.com"],
    "dailymotion": ["dailymotion.com"],
    "tiktok": ["tiktok.com"],
    "wikipedia": ["wikipedia.org"],
    "stackoverflow": ["stackoverflow.com"],
    "medium": ["medium.com"],
    "substack": ["substack.com"],
    "huggingface": ["huggingface.co"],
    "arxiv": ["arxiv.org"],
    "scholar": ["scholar.google.com"],
    "news": ["news.google.com"],
    "code": ["github.com", "gitlab.com", "bitbucket.org"],
    "docs": ["docs.", "help.", "support.", "developer.", "developers."],
    "video": ["youtube.com", "vimeo.com", "dailymotion.com", "tiktok.com"],
    "podcasts": ["open.spotify.com", "podcasts.apple.com", "soundcloud.com"],
    "press": ["prnewswire.com", "businesswire.com", "globenewswire.com"],
    "localnews": [
        "patch.com",
        "news.google.com",
        "yahoo.com",
        "abcnews.go.com",
        "cbsnews.com",
        "nbcnews.com",
        "foxnews.com",
        "cnn.com",
        "apnews.com",
        "reuters.com"
    ],
}

LOCATION_PRESETS = {
    "local": ["map", "directory", "listing", "review", "hours", "address", "contact"],
    "news": ["local news", "city council", "press release", "community update", "breaking", "neighborhood"],
    "business": ["business", "company", "services", "near me", "reviews", "directory"],
    "jobs": ["jobs", "careers", "hiring", "onsite", "hybrid", "remote"],
    "government": ["site:.gov", "municipal", "county", "state", "public notice", "agency"],
    "education": ["site:.edu", "school", "district", "university", "campus"],
    "media": ["news", "tv", "radio", "newspaper", "community paper", "bulletin"],
    "events": ["events", "calendar", "festival", "meeting", "announcement"],
}

TRUST_HINTS = {
    ".gov": 8,
    ".edu": 7,
    ".org": 4,
    "github.com": 6,
    "arxiv.org": 6,
    "scholar.google.com": 5,
    "wikipedia.org": 3,
    "apnews.com": 5,
    "reuters.com": 5,
    "news.google.com": 4,
    "youtube.com": 2,
    "vimeo.com": 2,
    "reddit.com": 1,
    "x.com": 1,
    "twitter.com": 1,
    "tiktok.com": 1,
}

SAFE_TEMPLATES = {
    "general": "{term}",
    "exact": '"{term}"',
    "title": 'intitle:"{term}"',
    "url": 'inurl:{term}',
    "documents_pdf": '{term} filetype:pdf',
    "documents_docx": '{term} filetype:docx',
    "documents_pptx": '{term} filetype:pptx',
    "documents_xlsx": '{term} filetype:xlsx',
    "news": '{term} news',
    "profiles": '"{term}" profile OR bio OR about',
    "repositories": '"{term}" repository OR repo OR code OR source',
    "discussions": '"{term}" forum OR discussion OR thread OR community',
    "jobs": '"{term}" jobs OR careers OR hiring',
    "research": '"{term}" research OR paper OR study OR benchmark',
    "docs": '"{term}" documentation OR docs OR guide OR manual',
    "releases": '"{term}" release OR changelog OR roadmap OR version',
    "tutorials": '"{term}" tutorial OR walkthrough OR example',
    "policy": '"{term}" policy OR compliance OR legal OR privacy',
    "official": '"{term}" official',
    "videos": '"{term}" video OR interview OR livestream OR webcast OR presentation',
    "youtube_deep": 'site:youtube.com "{term}"',
    "video_transcripts": '"{term}" transcript OR captions OR subtitles OR closed captions OR transcript pdf',
    "youtube_transcripts": 'site:youtube.com "{term}" transcript OR captions OR subtitles',
    "podcasts": '"{term}" podcast OR episode OR audio interview',
    "press": '"{term}" press release OR newsroom OR media',
    "local": '"{term}" {location}',
    "local_business": '"{term}" {location} business OR services OR company',
    "local_news": '"{term}" {location} news OR press release OR update OR neighborhood',
    "local_news_station": '"{term}" {location} tv OR radio OR newspaper OR station',
    "local_community": '"{term}" {location} community OR bulletin OR patch OR local paper',
    "local_jobs": '"{term}" {location} jobs OR careers OR hiring',
    "local_gov": '"{term}" {location} site:.gov OR municipal OR county OR city',
    "local_education": '"{term}" {location} site:.edu OR school OR district OR university',
    "local_events": '"{term}" {location} event OR calendar OR meeting OR festival',
}

TARGET_TYPE_TEMPLATES = {
    "phrase": ["general", "exact", "title", "documents_pdf", "research", "discussions", "docs", "videos", "video_transcripts", "press"],
    "company": ["official", "exact", "news", "jobs", "docs", "policy", "releases", "videos", "press"],
    "person": ["exact", "profiles", "news", "discussions", "official", "videos", "podcasts"],
    "project": ["official", "exact", "repositories", "research", "docs", "releases", "tutorials", "videos", "video_transcripts"],
    "domain": ["general", "title", "docs", "policy", "releases", "press"],
}

LOCATION_TEMPLATE_KEYS = ["local", "local_business", "local_news", "local_news_station", "local_community", "local_jobs", "local_gov", "local_education", "local_events"]
ALLOWED_FILETYPES = {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "csv", "txt", "md"}
STOPWORDS = {
    "the", "a", "an", "and", "or", "to", "for", "of", "in", "on", "with", "by", "at", "from", "is", "are"
}


@dataclass
class SearchResult:
    category: str
    engine: str
    query: str
    url: str
    score: float
    rationale: str


class QueryBuilder:
    def __init__(self, term: str, target_type: str = "phrase"):
        self.term = normalize_term(term)
        self.target_type = target_type if target_type in TARGET_TYPE_TEMPLATES else "phrase"
        self.include_terms: list[str] = []
        self.exclude_terms: list[str] = []
        self.sites: list[str] = []
        self.filetypes: list[str] = []
        self.location = ""
        self.location_mode = ""
        self.in_title_only = False
        self.exact = False
        self.prefer_official = False
        self.prefer_primary_sources = False
        self.require_all_keywords = False
        self.max_site_filters = 8

    def add_include_terms(self, values: list[str]) -> None:
        self.include_terms.extend(clean_list(values))

    def add_exclude_terms(self, values: list[str]) -> None:
        self.exclude_terms.extend(clean_list(values))

    def add_sites(self, values: list[str]) -> None:
        for site in clean_list(values):
            preset = SITE_PRESETS.get(site.lower())
            if preset:
                self.sites.extend(preset)
            else:
                self.sites.append(site)
        self.sites = dedupe(self.sites)[: self.max_site_filters]

    def add_filetypes(self, values: list[str]) -> None:
        for value in clean_list(values):
            ft = value.lower().lstrip(".")
            if ft in ALLOWED_FILETYPES:
                self.filetypes.append(ft)
        self.filetypes = dedupe(self.filetypes)

    def set_location(self, location: str, mode: str = "") -> None:
        self.location = normalize_term(location)
        self.location_mode = mode.strip().lower()

    def apply_modes(
        self,
        exact: bool = False,
        in_title_only: bool = False,
        prefer_official: bool = False,
        prefer_primary_sources: bool = False,
        require_all_keywords: bool = False,
    ) -> None:
        self.exact = exact
        self.in_title_only = in_title_only
        self.prefer_official = prefer_official
        self.prefer_primary_sources = prefer_primary_sources
        self.require_all_keywords = require_all_keywords

    def build_base_queries(self) -> list[tuple[str, str]]:
        template_keys = TARGET_TYPE_TEMPLATES[self.target_type][:]
        queries = [(key, SAFE_TEMPLATES[key].format(term=self.term, location=self.location)) for key in template_keys]

        if self.location:
            location_keys = LOCATION_TEMPLATE_KEYS[:]
            if self.location_mode in LOCATION_PRESETS:
                extra_words = " OR ".join(LOCATION_PRESETS[self.location_mode])
                queries.append(("location_focus", f'"{self.term}" {self.location} {extra_words}'))
            for key in location_keys:
                queries.append((key, SAFE_TEMPLATES[key].format(term=self.term, location=self.location)))
            queries.append(("localnews_search", f'"{self.term}" "{self.location}" (site:patch.com OR site:news.google.com OR site:reuters.com OR site:apnews.com)'))
            queries.append(("local_video", f'"{self.term}" "{self.location}" (site:youtube.com OR site:vimeo.com)'))
            queries.append(("local_transcripts", f'"{self.term}" "{self.location}" transcript OR captions OR subtitles'))

        if self.prefer_primary_sources:
            queries.append(("primary_sources", f'"{self.term}" whitepaper OR documentation OR specification OR RFC'))
        return queries

    def discriminate(self, query: str) -> str:
        parts = [query]

        if self.require_all_keywords:
            parts.extend(split_keywords(self.term))

        if self.include_terms:
            parts.extend(self.include_terms)

        if self.exclude_terms:
            parts.extend(format_exclusion(term) for term in self.exclude_terms)

        if self.sites:
            site_parts = []
            for site in self.sites:
                if site.endswith("."):
                    site_parts.append(f"site:{site}*")
                else:
                    site_parts.append(f"site:{site}")
            parts.append("(" + " OR ".join(site_parts) + ")")

        if self.filetypes:
            file_parts = [f"filetype:{ft}" for ft in self.filetypes]
            parts.append("(" + " OR ".join(file_parts) + ")")

        if self.prefer_official:
            parts.append("official OR documentation OR docs")

        final_query = " ".join(parts)

        if self.exact and f'"{self.term}"' not in final_query:
            final_query = final_query.replace(self.term, f'"{self.term}"', 1)

        if self.in_title_only and not final_query.startswith("intitle:"):
            final_query = f'intitle:{final_query}'

        return compact_spaces(final_query)

    def build_queries(self) -> list[tuple[str, str, float, str]]:
        queries: list[tuple[str, str, float, str]] = []
        for category, query in self.build_base_queries():
            final_query = self.discriminate(query)
            score, rationale = score_query(
                final_query,
                target_type=self.target_type,
                prefer_primary_sources=self.prefer_primary_sources,
                prefer_official=self.prefer_official,
                has_location=bool(self.location),
            )
            queries.append((category, final_query, score, rationale))
        deduped = dedupe_queries(queries)
        return sorted(deduped, key=lambda item: item[2], reverse=True)


def normalize_term(term: str) -> str:
    return compact_spaces(term.strip())



def compact_spaces(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()



def clean_list(values: list[str] | None) -> list[str]:
    if not values:
        return []
    cleaned = []
    for item in values:
        if not item:
            continue
        for part in item.split(","):
            part = compact_spaces(part)
            if part:
                cleaned.append(part)
    return cleaned



def split_keywords(text: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9_.-]+", text.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]



def format_exclusion(term: str) -> str:
    return f'-"{term}"' if " " in term else f'-{term}'



def dedupe(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out



def dedupe_queries(rows: list[tuple[str, str, float, str]]) -> list[tuple[str, str, float, str]]:
    best = {}
    for category, query, score, rationale in rows:
        key = query.lower()
        current = best.get(key)
        if current is None or score > current[2]:
            best[key] = (category, query, score, rationale)
    return list(best.values())



def domain_trust_score(query: str) -> int:
    score = 0
    for hint, value in TRUST_HINTS.items():
        if hint in query:
            score += value
    return score



def keyword_focus_score(query: str) -> float:
    terms = re.findall(r'"[^"]+"|\b[a-zA-Z0-9_.-]+\b', query)
    if not terms:
        return 0.0
    counts = Counter(terms)
    repetition_penalty = sum(v - 1 for v in counts.values() if v > 1)
    diversity_bonus = min(len(counts), 8)
    return diversity_bonus - repetition_penalty * 0.5



def score_query(query: str, target_type: str, prefer_primary_sources: bool, prefer_official: bool, has_location: bool) -> tuple[float, str]:
    score = 10.0
    reasons = []

    exact_count = query.count('"') // 2
    site_count = query.count("site:")
    filetype_count = query.count("filetype:")
    exclusion_count = len(re.findall(r"(?:^|\s)-", query))
    has_intitle = "intitle:" in query
    has_or = " OR " in query

    score += exact_count * 2.2
    if exact_count:
        reasons.append("exact matching")

    score += min(site_count, 4) * 2.5
    if site_count:
        reasons.append("site scoping")

    score += min(filetype_count, 3) * 1.7
    if filetype_count:
        reasons.append("document targeting")

    score += min(exclusion_count, 5) * 1.2
    if exclusion_count:
        reasons.append("noise reduction")

    if has_intitle:
        score += 2.0
        reasons.append("title focus")

    if has_or:
        score += 0.8
        reasons.append("source breadth")

    trust = domain_trust_score(query)
    score += min(trust, 10)
    if trust:
        reasons.append("higher-trust sources")

    focus = keyword_focus_score(query)
    score += max(min(focus, 6), -3)

    word_count = len(split_keywords(query))
    if word_count < 2:
        score -= 3
    elif word_count <= 8:
        score += 1.5
        reasons.append("good specificity")
    elif word_count > 18:
        score -= math.log(word_count)
        reasons.append("slightly verbose")

    if has_location:
        score += 2.0
        reasons.append("location targeting")

    if prefer_primary_sources and any(token in query.lower() for token in ["whitepaper", "specification", "rfc", "documentation"]):
        score += 2.5
        reasons.append("primary-source bias")

    if prefer_official and "official" in query.lower():
        score += 1.5
        reasons.append("official-source bias")

    if target_type == "person" and any(token in query.lower() for token in ["bio", "profile", "about"]):
        score += 1.2
    if target_type == "project" and any(token in query.lower() for token in ["repo", "repository", "source", "release", "changelog"]):
        score += 1.5
    if target_type == "company" and any(token in query.lower() for token in ["careers", "policy", "legal", "privacy"]):
        score += 1.0

    return round(score, 2), ", ".join(dedupe(reasons)) or "broad coverage"



def build_links(builder: QueryBuilder, engines: list[str]) -> list[SearchResult]:
    results: list[SearchResult] = []
    selected_engines = [engine for engine in engines if engine in SEARCH_ENGINES]
    if not selected_engines:
        selected_engines = list(SEARCH_ENGINES.keys())

    for category, query, score, rationale in builder.build_queries():
        encoded = quote_plus(query)
        for engine in selected_engines:
            results.append(
                SearchResult(
                    category=category,
                    engine=engine,
                    query=query,
                    url=SEARCH_ENGINES[engine].format(query=encoded),
                    score=score,
                    rationale=rationale,
                )
            )
    return sorted(results, key=lambda item: (item.score, item.category, item.engine), reverse=True)



def print_links(results: list[SearchResult]) -> None:
    if not results:
        print("No results generated.")
        return

    print(f"\nGenerated search links from {APP_FILENAME}\n")
    last_category = None
    for item in results:
        if item.category != last_category:
            print(f"=== {item.category.upper()} ===")
            last_category = item.category
        print(f"[{item.engine}] score={item.score}")
        print(f"Why: {item.rationale}")
        print(f"Query: {item.query}")
        print(item.url)
        print()



def open_links(results: list[SearchResult], max_links: int) -> None:
    for item in results[:max_links]:
        webbrowser.open_new_tab(item.url)



def save_html(results: list[SearchResult], term: str, filename: str = "search_results.html") -> str:
    rows = []
    for item in results:
        rows.append(
            f"<tr><td>{item.category}</td><td>{item.engine}</td><td>{item.score}</td><td>{item.rationale}</td><td><code>{item.query}</code></td><td><a href=\"{item.url}\" target=\"_blank\">Open</a></td></tr>"
        )

    html = f"""
<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\">
  <title>Search links for {term}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 32px; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #ddd; padding: 10px; text-align: left; vertical-align: top; }}
    th {{ background: #f5f5f5; }}
    code {{ white-space: pre-wrap; }}
  </style>
</head>
<body>
  <h1>{APP_FILENAME} results for: {term}</h1>
  <table>
    <thead>
      <tr>
        <th>Category</th>
        <th>Engine</th>
        <th>Score</th>
        <th>Why it ranked well</th>
        <th>Query</th>
        <th>Link</th>
      </tr>
    </thead>
    <tbody>
      {''.join(rows)}
    </tbody>
  </table>
</body>
</html>
"""
    Path(filename).write_text(html, encoding="utf-8")
    return filename



def save_json(results: list[SearchResult], filename: str = "search_results.json") -> str:
    Path(filename).write_text(json.dumps([asdict(r) for r in results], indent=2), encoding="utf-8")
    return filename



def save_csv(results: list[SearchResult], filename: str = "search_results.csv") -> str:
    with open(filename, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["category", "engine", "score", "rationale", "query", "url"])
        writer.writeheader()
        for item in results:
            writer.writerow(asdict(item))
    return filename



def export_results(results: list[SearchResult], term: str, html: bool, json_out: bool, csv_out: bool) -> list[str]:
    saved = []
    if html:
        saved.append(save_html(results, term))
    if json_out:
        saved.append(save_json(results))
    if csv_out:
        saved.append(save_csv(results))
    return saved



def run_search_from_inputs(
    term: str,
    target_type: str,
    engines: list[str],
    sites: list[str],
    include_terms: list[str],
    exclude_terms: list[str],
    filetypes: list[str],
    location: str,
    location_mode: str,
    exact: bool,
    title_only: bool,
    prefer_official: bool,
    prefer_primary: bool,
    require_all_keywords: bool,
    top_n: int,
) -> list[SearchResult]:
    builder = QueryBuilder(term, target_type)
    builder.add_include_terms(include_terms)
    builder.add_exclude_terms(exclude_terms)
    builder.add_sites(sites)
    builder.add_filetypes(filetypes)
    builder.set_location(location, location_mode)
    builder.apply_modes(
        exact=exact,
        in_title_only=title_only,
        prefer_official=prefer_official,
        prefer_primary_sources=prefer_primary,
        require_all_keywords=require_all_keywords,
    )
    results = build_links(builder, [e.lower() for e in engines])
    return results[:top_n] if top_n and top_n > 0 else results


class SearchDorkUI:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(APP_FILENAME)
        self.root.geometry("1200x760")

        self.term_var = tk.StringVar()
        self.target_type_var = tk.StringVar(value="phrase")
        self.location_var = tk.StringVar()
        self.location_mode_var = tk.StringVar(value="")
        self.site_var = tk.StringVar()
        self.include_var = tk.StringVar()
        self.exclude_var = tk.StringVar()
        self.filetype_var = tk.StringVar()
        self.top_var = tk.StringVar(value="25")

        self.exact_var = tk.BooleanVar(value=False)
        self.title_var = tk.BooleanVar(value=False)
        self.official_var = tk.BooleanVar(value=False)
        self.primary_var = tk.BooleanVar(value=False)
        self.require_var = tk.BooleanVar(value=False)

        self.engine_vars = {
            "google": tk.BooleanVar(value=True),
            "bing": tk.BooleanVar(value=True),
            "duckduckgo": tk.BooleanVar(value=True),
        }

        self.results: list[SearchResult] = []
        self._build_ui()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        controls = ttk.LabelFrame(outer, text="Search Builder", padding=10)
        controls.pack(fill="x")

        ttk.Label(controls, text="Term").grid(row=0, column=0, sticky="w")
        ttk.Entry(controls, textvariable=self.term_var, width=40).grid(row=0, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(controls, text="Target Type").grid(row=0, column=2, sticky="w")
        ttk.Combobox(controls, textvariable=self.target_type_var, values=sorted(TARGET_TYPE_TEMPLATES.keys()), state="readonly", width=14).grid(row=0, column=3, sticky="w", padx=6)

        ttk.Label(controls, text="Location").grid(row=1, column=0, sticky="w")
        ttk.Entry(controls, textvariable=self.location_var, width=40).grid(row=1, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(controls, text="Location Mode").grid(row=1, column=2, sticky="w")
        ttk.Combobox(controls, textvariable=self.location_mode_var, values=[""] + sorted(LOCATION_PRESETS.keys()), state="readonly", width=14).grid(row=1, column=3, sticky="w", padx=6)

        ttk.Label(controls, text="Sites / presets").grid(row=2, column=0, sticky="w")
        ttk.Entry(controls, textvariable=self.site_var, width=40).grid(row=2, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(controls, text="Include").grid(row=2, column=2, sticky="w")
        ttk.Entry(controls, textvariable=self.include_var, width=28).grid(row=2, column=3, sticky="ew", padx=6, pady=4)

        ttk.Label(controls, text="Exclude").grid(row=3, column=0, sticky="w")
        ttk.Entry(controls, textvariable=self.exclude_var, width=40).grid(row=3, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(controls, text="Filetypes").grid(row=3, column=2, sticky="w")
        ttk.Entry(controls, textvariable=self.filetype_var, width=28).grid(row=3, column=3, sticky="ew", padx=6, pady=4)

        ttk.Label(controls, text="Top N").grid(row=4, column=0, sticky="w")
        ttk.Entry(controls, textvariable=self.top_var, width=8).grid(row=4, column=1, sticky="w", padx=6, pady=4)

        engine_frame = ttk.Frame(controls)
        engine_frame.grid(row=4, column=2, columnspan=2, sticky="w")
        ttk.Label(engine_frame, text="Engines:").pack(side="left")
        for engine, var in self.engine_vars.items():
            ttk.Checkbutton(engine_frame, text=engine, variable=var).pack(side="left", padx=4)

        flags = ttk.Frame(controls)
        flags.grid(row=5, column=0, columnspan=4, sticky="w", pady=(8, 4))
        ttk.Checkbutton(flags, text="Exact", variable=self.exact_var).pack(side="left", padx=4)
        ttk.Checkbutton(flags, text="Title only", variable=self.title_var).pack(side="left", padx=4)
        ttk.Checkbutton(flags, text="Prefer official", variable=self.official_var).pack(side="left", padx=4)
        ttk.Checkbutton(flags, text="Prefer primary", variable=self.primary_var).pack(side="left", padx=4)
        ttk.Checkbutton(flags, text="Require all keywords", variable=self.require_var).pack(side="left", padx=4)

        buttons = ttk.Frame(controls)
        buttons.grid(row=6, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Button(buttons, text="Generate", command=self.generate).pack(side="left", padx=4)
        ttk.Button(buttons, text="Open Top 5", command=lambda: self.open_selected_top(5)).pack(side="left", padx=4)
        ttk.Button(buttons, text="Open Videos", command=self.open_video_results).pack(side="left", padx=4)
        ttk.Button(buttons, text="Export HTML", command=lambda: self.export_gui("html")).pack(side="left", padx=4)
        ttk.Button(buttons, text="Export JSON", command=lambda: self.export_gui("json")).pack(side="left", padx=4)
        ttk.Button(buttons, text="Export CSV", command=lambda: self.export_gui("csv")).pack(side="left", padx=4)

        for col in range(4):
            controls.columnconfigure(col, weight=1)

        result_box = ttk.LabelFrame(outer, text="Generated Links", padding=8)
        result_box.pack(fill="both", expand=True, pady=(12, 0))

        columns = ("category", "engine", "score", "rationale", "query", "url")
        self.tree = ttk.Treeview(result_box, columns=columns, show="headings", height=22)
        for col, width in {
            "category": 120,
            "engine": 90,
            "score": 70,
            "rationale": 220,
            "query": 340,
            "url": 320,
        }.items():
            self.tree.heading(col, text=col.title())
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, side="left")
        self.tree.bind("<Double-1>", self.open_selected_row)

        scroll = ttk.Scrollbar(result_box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(fill="y", side="right")

    def selected_engines(self) -> list[str]:
        engines = [name for name, var in self.engine_vars.items() if var.get()]
        return engines or ["google"]

    def generate(self) -> None:
        term = self.term_var.get().strip()
        if not term:
            messagebox.showwarning(APP_FILENAME, "Enter a term or phrase first.")
            return

        try:
            top_n = int(self.top_var.get().strip() or "0")
        except ValueError:
            top_n = 25

        self.results = run_search_from_inputs(
            term=term,
            target_type=self.target_type_var.get(),
            engines=self.selected_engines(),
            sites=clean_list([self.site_var.get()]),
            include_terms=clean_list([self.include_var.get()]),
            exclude_terms=clean_list([self.exclude_var.get()]),
            filetypes=clean_list([self.filetype_var.get()]),
            location=self.location_var.get(),
            location_mode=self.location_mode_var.get(),
            exact=self.exact_var.get(),
            title_only=self.title_var.get(),
            prefer_official=self.official_var.get(),
            prefer_primary=self.primary_var.get(),
            require_all_keywords=self.require_var.get(),
            top_n=top_n,
        )

        for row in self.tree.get_children():
            self.tree.delete(row)
        for item in self.results:
            self.tree.insert("", "end", values=(item.category, item.engine, item.score, item.rationale, item.query, item.url))

    def open_selected_row(self, _event=None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        item = self.tree.item(selection[0], "values")
        if item and len(item) >= 6:
            webbrowser.open_new_tab(item[5])

    def open_selected_top(self, count: int) -> None:
        if not self.results:
            self.generate()
        open_links(self.results, count)

    def open_video_results(self) -> None:
        if not self.results:
            self.generate()
        video_rows = [r for r in self.results if "video" in r.category or "youtube" in r.category or "transcript" in r.category]
        open_links(video_rows or self.results, 5)

    def export_gui(self, mode: str) -> None:
        if not self.results:
            self.generate()
        if not self.results:
            return

        term = self.term_var.get().strip() or "search"
        suffix = {"html": ".html", "json": ".json", "csv": ".csv"}[mode]
        path = filedialog.asksaveasfilename(
            title=f"Save {mode.upper()}",
            defaultextension=suffix,
            initialfile=f"{term.replace(' ', '_')}_results{suffix}",
            filetypes=[(mode.upper(), f"*{suffix}"), ("All Files", "*.*")],
        )
        if not path:
            return

        if mode == "html":
            save_html(self.results, term, path)
        elif mode == "json":
            save_json(self.results, path)
        else:
            save_csv(self.results, path)
        messagebox.showinfo(APP_FILENAME, f"Saved {path}")

    def run(self) -> None:
        self.root.mainloop()



def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=f"{APP_FILENAME}: focused public-research search launcher with UI and location-aware queries.")
    parser.add_argument("term", nargs="?", default="", help="Word or phrase to research")
    parser.add_argument("--target-type", choices=sorted(TARGET_TYPE_TEMPLATES.keys()), default="phrase")
    parser.add_argument("--engine", action="append", default=[], help="Search engine: google, bing, duckduckgo")
    parser.add_argument("--site", action="append", default=[], help="Site or preset: github, reddit, linkedin, arxiv, youtube, video, podcasts, localnews, example.com")
    parser.add_argument("--include", action="append", default=[], help="Extra required words or phrases")
    parser.add_argument("--exclude", action="append", default=[], help="Words or phrases to exclude")
    parser.add_argument("--filetype", action="append", default=[], help="Allowed filetype: pdf, docx, pptx, xlsx, csv, txt, md")
    parser.add_argument("--location", default="", help="Location string such as city, state, country, or neighborhood")
    parser.add_argument("--location-mode", choices=[""] + sorted(LOCATION_PRESETS.keys()), default="", help="Optional location emphasis preset")
    parser.add_argument("--exact", action="store_true", help="Force exact phrase matching")
    parser.add_argument("--title-only", action="store_true", help="Bias toward title matches")
    parser.add_argument("--prefer-official", action="store_true", help="Bias toward official sources")
    parser.add_argument("--prefer-primary", action="store_true", help="Bias toward documentation, specs, whitepapers, and RFC-like sources")
    parser.add_argument("--require-all-keywords", action="store_true", help="Inject normalized keywords from the input term")
    parser.add_argument("--top", type=int, default=0, help="Only keep the top N generated links")
    parser.add_argument("--open", type=int, default=0, help="Open the top N links in your browser")
    parser.add_argument("--html", action="store_true", help="Export HTML")
    parser.add_argument("--json", action="store_true", help="Export JSON")
    parser.add_argument("--csv", action="store_true", help="Export CSV")
    parser.add_argument("--ui", action="store_true", help="Launch the desktop UI")
    return parser.parse_args()



def main() -> None:
    args = parse_args()

    if args.ui or not args.term:
        SearchDorkUI().run()
        return

    results = run_search_from_inputs(
        term=args.term,
        target_type=args.target_type,
        engines=[e.lower() for e in args.engine] if args.engine else list(SEARCH_ENGINES.keys()),
        sites=args.site,
        include_terms=args.include,
        exclude_terms=args.exclude,
        filetypes=args.filetype,
        location=args.location,
        location_mode=args.location_mode,
        exact=args.exact,
        title_only=args.title_only,
        prefer_official=args.prefer_official,
        prefer_primary=args.prefer_primary,
        require_all_keywords=args.require_all_keywords,
        top_n=args.top,
    )

    print_links(results)

    saved = export_results(results, args.term, args.html, args.json, args.csv)
    for path in saved:
        print(f"Saved: {path}")

    if args.open and args.open > 0:
        open_links(results, args.open)
        print(f"Opened top {args.open} links in your browser.")


if __name__ == "__main__":
    main()
