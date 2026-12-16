# AlphaStream Next

AlphaStream Next is a data system built on public filings. It is a new system, started after [AlphaStream](https://github.com/kevinccorcoran/elt-canonical-data).

It fetches new filings every day and keeps them exactly as received. It cleans them into one table of figures for each item and each quarter. A figure that is corrected later keeps both versions, each with the moment it became public. From those figures it builds ratios and ranks each item among the others. Tests check the data against written requirements. A web app, called the front end below, shows all of it.

AlphaStream worked from daily data alone, and its selections showed no proven edge. AlphaStream Next starts from the filings instead.

## Status

The data part is built. It runs every day at 13:00 on one Mac.

It follows about 7,200 items, including the ones that are no longer active. It holds 6.8 million filings and 257,000 quarters of figures. The ranks go back to September 2012.

Each number is used only from the moment it became public. So a test that stands on a past date cannot see what was filed after it. The build stops if any ratio breaks that rule.

Measures built from these figures come next. They live in a private repository. No selections are made yet.

## System architecture

![What runs where: the data sources on the left, one Mac in the middle and the front end on the right](docs/pictures/system_architecture.png)

The picture reads left to right. Data comes in from two sources, goes through one Mac and ends in the front end. The front end drew this picture on 16 December 2026 from a file kept with the code. A test fails the build when the picture no longer matches what runs.

| Part | What it does |
|---|---|
| **Data sources** | Public filings and an inflation index. Both are fetched every day. |
| **Pipeline** | A scheduler starts the jobs every day at 13:00. The jobs load the data into the live warehouse, the database that holds every table. Then they build its layers: raw, clean and features. |
| **Data folder** | The raw files as received, and a copy of the warehouse. Each job ends by swapping in a new copy. |
| **Tests** | Checks that read the copy. The front end shows what they found. |
| **Front end** | The run history, a status page, a query tool and the web app. None of them opens the live warehouse, so none can hold up a job. |
| **Tickets** | One ticket for each data problem. They are this repository's [issues](https://github.com/kevinccorcoran/alphastream-next/issues). |
| **Backup** | The raw files go off site every day, encrypted. The warehouse can be rebuilt from them. |

Each color of line is one kind of step. Red starts a job. Green brings data in or keeps it. Blue builds the next layer. Purple shows it in the front end.

## Lineage

![Where the data comes from: the tables of each layer and the arrows between them](docs/pictures/lineage.png)

Lineage shows where each table comes from. Each box is a table, and a dashed box is a saved query. An arrow runs from a table to what is built from it. The front end drew this picture on 16 December 2026 from the warehouse's own map. Every job saves that map again and checks it against the data.

| Layer | What it holds |
|---|---|
| **Raw** | The filings data and the inflation index, exactly as received. |
| **Clean** | Each item's quarters, every version as it became public. |
| **Features** | Ratios as they could be known at each moment, and each item's rank among the others. |
| **Report** | Views for looking only, with each quarter's newest numbers. The measures never read them. |
| **Defects** | Each problem a fix closed, as the rows that had it before the fix. They are kept once and never changed. |

## Requirements

![The Requirements view: 67 requirements in seven fields, with what each test found](docs/pictures/requirements.png)

A requirement says one thing that must hold, with a number where it can. One of them is "Ranks use figures at most 210 days old". Each requirement has a test, or will have one. The requirements are grouped by field of knowledge.

On 16 December 2026 there are 67 requirements. 8 pass. 7 are known problems, each with a ticket. 52 have no test yet.

A defect is a ticket for a data problem. 28 have been filed and 20 are open. A fix is tried on a full copy first and compared with production cell by cell. The rows that had the problem are kept as they were before the fix.

## Repositories

The code is in four repositories.

- **alphastream-next** (this one, public). It fetches the data, builds the tables and runs the daily job. It also holds the rules the system is built on.
- **alphastream-next-models** (private). The measures built on this data, and their tests.
- **dash** (private). The front end, for AlphaStream and AlphaStream Next.
- **alphastream-allure** (private). The test suite behind the requirements.

## Timeline

All dates are in 2026.

### Data
- **2 November.** The work starts with a written set of data rules.
- **3 November.** Public filings are chosen as the source. The first daily fetch runs.
- **11 November.** The clean tables and the first ratios are in place. The set of items is fixed, and it keeps the ones that are no longer active.
- **25 November.** Checks find figures that cannot be right. A sign is turned back only when the report itself shows it was turned.
- **30 November.** Each item is ranked among the others at every month's end, from September 2012. Old dollars and new dollars are put on one scale.
- **1 December.** A figure filed with both signs is settled by the report's printed page.
- **2 December.** Each fix keeps the rows that had its problem, as they were before.

### Pipeline
- **3 November.** A scheduler is chosen to run the jobs.
- **11 November.** One run a day, at 13:00. A missed day is caught up on the next run.
- **25 November.** A fix is tried on a full copy first and compared with production cell by cell.
- **30 November.** The warehouse keeps a dated version of its map each time the map changes.

### Front end
- **11 November.** A status page shows every table and how new its data is.
- **23 November.** The Map view draws every table and where it comes from.
- **25 November.** Data problems are listed as tickets. A fix can be tried and put live from the same view.
- **2 December.** The Requirements view shows each requirement and what its test found.

### Infra
- **11 November.** Every part runs in containers on one Mac. Staging and dev copies run beside production. The raw files go off site every day.
- **16 December.** This repository becomes public. The measures stay in a private one.

### Dev tools
- **2 November.** Python for the code and DuckDB for the warehouse.
- **3 November.** Dagster for the schedule.
- **11 November.** Docker runs every part. The same checks run before every change, on the Mac and on GitHub.
- **24 November.** Each table's rules are written in plain words beside its code.
- **2 December.** The tests are grouped into requirements.

### Next
- Build the measures on this data, in the private repository.
- Write each test down before it runs: what it must beat, which years it may use and when it is read.
- Write tests for the 52 requirements that have none yet.
- Choose a source for daily data.

## Documentation

- [Running it](docs/running.md)
- [Contributing](CONTRIBUTING.md)
- [The rules it is built on](CLAUDE.md)
