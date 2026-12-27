# Words

One word for each thing, used in the code, the docs and the tickets. A word in brackets is an older one for the same thing: use the first one.

| Word | What it means |
|---|---|
| front end | The dash app at http://localhost:8050, for AlphaStream and AlphaStream Next. Its Map, Issues, Models and Requirements tabs read this repo. Its box on the system picture says Dashboard (Dash). (dashboard) |
| status page | This repo's own page at http://localhost:8060: what the warehouse holds and how new it is. (dashboard, app) |
| live warehouse | The DuckDB file inside Docker. Only the engine opens it. |
| copy | `data/warehouse.duckdb`, swapped in at the end of each job. Everything else reads it. |
| the map | The warehouse's map of itself: each table, what it is built from, its key and its filters. The front end's Map tab draws it. (catalog) |
| map version | A dated copy of the map, kept each time what the Map tab draws changes. (history) |
| filter | A value that decides which rows a table holds, such as the pool's exchanges. Each one lives in `src/engine/targets.py`. (target) |
| setting | A value that differs between machines, in `.env`. |
| fetch | Getting a source's files and keeping them exactly as received. "Pull" means only a pull request. (pull, download) |
| load | Putting fetched files into the raw tables. |
| bar | One stock's open, high, low, close and volume for one session, as traded. |
| build | Making a layer from the one below it. |
| models build | The private models repo's own build, which the engine runs on the live warehouse once a daily run succeeds (`models-build`). Its tables and their entries on the map stay in that repo. |
| keep | Saving something that never changes again, such as a map version or a defect's rows. |
| daily run | The run at 13:00: the fetches, the builds and the backup. (nightly) |
| bad figure | A figure in a filing that cannot be right. They are kept in `clean.bad_figures`. |
| faulty record | A company's quarter whose figure is wrong, or blank where its reports do not explain it. The checks on the numbers keep each one in `clean.faulty_records`, with its ticket and its action: fixable, look or remove record. A blank the reports explain, such as a bank's inventory, is expected, not faulty. |
| look | A faulty record's action when a name like its figure's, which the clean layer never reads, is filed for the quarter. It stays faulty until someone looks at it. A name looked at and found to be another line, or a part of one, no longer counts. |
| remove record | Leave a company's quarter out of anything that needs the faulty figure. A wrong figure is emptied. |
| remove ticker | Take a company out altogether. Only proposed, for a company faulty in at least half its quarters for at least half the core figures. Kevin confirms each one. |
| printed page | A report's page as people read it. It settles the sign of a figure filed with both signs. |
| data file | A report's own file of its figures, each tagged with its name, period and unit, filed with it. The SEC's tables are made from these files. One is read only for a report filed since 2012 whose figures the tables hold none of, and only for the period that report covers. And one is read for its retained earnings under a name of the company's own, for a report the tables hold whose balance sheet there gives none, or for its average share counts under the company's own names, for a report the tables hold whose statements there give an EPS and no count. |
| data problem | Rows that are wrong, which a fix closes. |
| defect | The ticket for one data problem. The rows it had before the fix are kept in the `defects` schema. (problem, issue, bug) |
| trial | Staging rebuilt with a fix's code and compared with production cell by cell. The front end's Try fix button asks for one. |
| unit tests | This repo's tests, in `tests/`. `make check` runs them with the lint. |
| requirement tests | The tests in alphastream-allure, one or more for each requirement. |
