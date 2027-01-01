# Roadmap

Themes guide the work; finishing something useful comes before matching the theme.

| Month | Theme |
| --- | --- |
| January | Programming fundamentals and developer utilities |
| February | Modern frontend engineering |
| March | Backend systems and API architecture |
| April | Databases and data engineering |
| May | AI and LLM applications |
| June | Automation and agentic workflows |
| July | Defensive security and secure development |
| August | System design and distributed systems |
| September | Three.js, WebGL and interactive experiences |
| October | SaaS engineering and scalable applications |
| November | Performance and infrastructure |
| December | Production-ready projects and the annual review |

## Open work

- [ ] dupefind: detect files that change during a scan and report them instead of comparing stale hashes
- [ ] A retry helper with backoff and jitter, plus notes on when retrying makes an outage worse
- [ ] A secret scanner for staged changes, with a measured false-positive rate
- [ ] An LRU/TTL cache built from scratch, with property-style tests

## Done

- [x] dupefind: size, then head, then full-content comparison (1 January)
- [x] verify_day: remote check, streak and calendar kept separate (1 January)
- [x] dupefind: benchmark that builds its own data, including the case where dupefind loses (1 January)
