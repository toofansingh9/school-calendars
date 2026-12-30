# Region calendar JSON (one file per region)  — school-calendars/<country>/data/<slug>.json

{
 "slug": "kent",
 "name": "Kent",
 "kind": "local-authority",
 "parent": "England",
 "year": "2026-27",
 "source_url": "https://www.kent.gov.uk/...",
 "source_title": "Kent County Council – school term dates 2026-27",
 "checked": "2026-12-30",
 "status": "verified",
 "terms": [
  {"name": "Autumn term", "start": "2026-09-02", "end": "2026-12-18",
   "half_term": {"start": "2026-10-26", "end": "2026-10-30"}}
 ],
 "holidays": [
  {"name": "Christmas holiday", "start": "2026-12-21", "end": "2027-01-01"}
 ],
 "training_days": [
  {"date": "2026-09-01", "note": "INSET (schools may vary)"}
 ],
 "notes": "Dates are the council's recommended pattern; academies may differ."
}

Field rules
- slug: ascii kebab, unique within the country. name: official region name.
- kind: uk → local-authority | nation; canada → province | school-board; australia → state.
- parent: nation/province/state the region sits in; "" for a top-level region.
- year: academic year label ("2026-27"; Australia uses the calendar year "2027").
- source_url: the OFFICIAL page or PDF (council / school board / ministry / education department). Never a third-party site, never Wikipedia.
- checked: the date you read the source. status: verified = dates read on the official page; tentative = the official page calls them proposed/draft; missing = official 2026-27 dates not published yet (then use the latest published year, set "year" to it, and say so in notes).
- terms: in order, ISO dates, inclusive. half_term optional (UK); omit if none.
- holidays: closures between/within terms, in order. training_days: INSET / PD / pupil-free days only if the source lists them, else [].
- notes: 1–2 plain sentences, only facts from the source.
- ISO dates only. Every date must appear on the source page. "w/c 26 Oct" → Mon–Fri dates. Valid JSON, no comments.
