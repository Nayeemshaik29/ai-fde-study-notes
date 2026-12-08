# Known gaps

Checked on 2026-12-08, after all chapters were written.

## Result

| Check | Result |
|---|---|
| Chapters 00 to 23 | 24 of 24 written |
| Planned sub-topics | Each one appears in its chapter. This was a keyword search: it shows the topic is present, not that the depth is enough |
| Technical chapters 01 to 17 and 19: required parts | Present |
| Project chapters 20 to 22: required parts | Present |
| Mermaid diagrams | 58 of 58 render (mermaid-cli with Chrome). GitHub or your editor may use a different Mermaid version |
| Relative links | All point to existing files. External links were not all re-tested |
| Python examples and tests | Re-run at the end: scripts exit cleanly; tests pass (chapter 2: 11, chapter 4: 5, projects: 8, 15, 7). Server scripts and shell labs were run when written; shell labs only syntax-checked at the end |

## Gaps: not tested

| Gap | Where |
|---|---|
| **No Azure, AWS or GCP resource was created.** Every cloud command and deployment is untested | 06 to 10, 16, 17, 20 to 22 |
| KQL queries and Sentinel ingestion | 04, 06, 10, 14, 15, 21 |
| Kubernetes YAML parses but was not applied | 09 |
| Hosted model providers; all AI results come from a small local model | 11 to 15, 20 to 22 |
| Production rerankers (only a teaching reranker was run) | 12 |
| Vector databases other than pgvector (described only) | 12 |
| MCP over HTTP and the MCP inspector | 13 |
| Docker Hub or cloud registry push | 05 |

## Gaps: not covered or only light

| Gap | What to do |
|---|---|
| No first-hand FDE interview reports found; only prep sites | Ask people who interviewed; ask recruiters for the format |
| Data-structure and algorithm practice is only mentioned | Add daily practice in Python if your target companies use it |
| No web front end for the projects. FDE demos often need one | Add a small page after Project 1 |
| PDF, Word and SharePoint ingestion | Project 1 hands-on task 3 |
| JavaScript or TypeScript (some postings ask for it) | Learn basics after the 3 months |
| Fine-tuning is explained as a choice, with no lab | Not needed first |
| Kubernetes is introduced, not taught in depth | Learn more if a job asks |
| Voice and image (multimodal) applications | Only touched in a design case |
| Project chapters, 00, 18 and 23 have no separate Java comparison | Not required for them |
| Legal and compliance points (for example India's data protection law) are not legal advice | Confirm with a qualified person |
