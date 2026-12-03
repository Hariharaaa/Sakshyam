"""Processing stages. Each teammate owns one module; the backend runner calls them in order.

    extract.py   Harishram B       article -> dict (fixed schema)       [LLM + rule fallback]
    privacy.py   Harishram B       sensitive detection, name stripping
    locate.py    Guruyugan Karthik report -> lat/lng, precision, station, H3
    merge.py     Harishram B       reports -> events, independent origins, evidence label
    detect.py    Guruyugan Karthik weekly counts -> EWMA + Poisson candidates
    passport.py  Harishram B       candidate -> passport checks -> held / pending_review
    runner.py    Harish Ram S      orchestration and storage (backend)

Implementations marked PLACEHOLDER are simple working defaults so the system runs end to end.
Replace the body, keep the function signature and return shape.
"""
