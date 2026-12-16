# AlphaStream Next

AlphaStream Next is a data system. It reads public filings and ranks each item it follows among the others.

This repository holds its pipeline. The pipeline fetches new filings every day and cleans them into figures for each item and each quarter. From those figures it builds ratios and ranks. Each figure is used only from the moment it became public, so a test on a past date cannot see it early.

Tests check the data against written requirements. A web app, called the front end below, shows all of it.

AlphaStream Next is a new system, started after [AlphaStream](https://github.com/kevinccorcoran/elt-canonical-data). AlphaStream worked from daily data alone, and its selections showed no proven edge. AlphaStream Next starts from the filings instead.

## Status

The pipeline is built. It runs every day on one Mac.

It follows about 7,200 items, including the ones that are no longer active. It holds 6.8 million filings, and its ranks go back to 2012.

Measures built on this data come next, in a private repository. No selections are made yet.

## System architecture

![What runs where: the data sources on the left, one Mac in the middle and the front end on the right](docs/pictures/system_architecture.png)

The picture reads left to right. Data comes in from two sources, goes through the pipeline and ends in the front end.

The line colors are the front end's key: red dashed lines start a job, green lines bring data in or keep it, blue lines build the next layer, and purple lines show it to you. A faded box is not built yet.

| Part | What it does |
|---|---|
| **Data sources** | Public filings, and an inflation index that puts old dollars and new dollars on one scale. Both are fetched every day. |
| **Pipeline** | A scheduler starts the jobs once a day. They load the data into the warehouse, the database that holds every table, and build its layers. |
| **Data folder** | The raw files as received, the dated versions of the lineage map, and a copy of the warehouse. Everything outside the pipeline reads that copy. |
| **Tests** | Check the copy against the requirements. |
| **Models** | The measures built on this data, from a private repository. Not built yet, so the box is faded. |
| **Fix runner** | Runs what the front end asks for, one at a time. It tries a fix for a data problem on a full copy first. Once the fix is confirmed, it merges it and rebuilds the tables with it. |
| **Front end** | Shows the job runs, the tables, the data problems and the test results. |
| **Code and tickets** | This repository's code, and one ticket for each data problem in its [issues](https://github.com/kevinccorcoran/alphastream-next/issues). A fix is merged here. |
| **Backup** | The raw files and the lineage map's versions go off site every day. Every layer of the warehouse but Defects can be rebuilt from them. |

## Lineage

![Where the data comes from: the tables of each layer and the arrows between them](docs/pictures/lineage.png)

Lineage shows where each table comes from. Each box is a table, and an arrow runs from a table to what is built from it. The system keeps this map itself and saves it again on every run.

| Layer | What it holds |
|---|---|
| **Raw** | The data exactly as received. |
| **Clean** | Each item's figures for each quarter. A figure corrected later keeps both versions. |
| **Features** | The ratios, and each item's rank among the others. |
| **Report** | Views for reading only, with each quarter's newest figures. |
| **Defects** | The rows that had a data problem, kept as they were before the fix. |

## Requirements

![The Requirements view: 67 requirements in seven fields, with what each test found](docs/pictures/requirements.png)

A requirement says one thing that must hold. One of them is "Ranks use figures at most 210 days old". Each requirement has a test, or will have one. They are grouped by field of knowledge.

In 2026 Q4 there are 67 requirements. 8 pass. 7 are known problems, each with a ticket. 52 have no test yet.

A defect is a ticket for a data problem. 28 have been filed and 20 are open.

## Repositories

The code is in four repositories.

- **alphastream-next** (this one, public). It fetches the data, builds the tables and runs the daily job.
- **alphastream-next-models** (private). The measures built on this data, and their tests.
- **dash** (private). The front end, for AlphaStream and AlphaStream Next.
- **alphastream-allure** (private). The tests behind the requirements.

## Timeline

### Data
- **2026 Q4.** Public filings are chosen as the source. They are cleaned into figures for each item and each quarter. Each item is ranked among the others every month, back to 2012. Checks find figures that cannot be right, and each problem becomes a ticket.

### Pipeline
- **2026 Q4.** The jobs run once a day on a schedule. A fix for a data problem is tried on a full copy before it goes live.

### Front end
- **2026 Q4.** The first views show the state of the data, where each table comes from, the data problems and the requirements.

### Infra
- **2026 Q4.** Every part is packaged so it runs the same way on any machine. Today that machine is one Mac, with two test copies beside production. The raw files go off site every day. This repository becomes public.

### Dev tools
- **2026 Q4.** Python for the code, DuckDB for the warehouse and Dagster for the schedule. The same checks run before every change. The tests are grouped into written requirements.

### Next
- Build the measures on this data, in the private repository.
- Write down the rules for judging each test before it runs.
- Write the tests for the requirements that have none yet.
- Choose a source for daily data.

## Documentation

- [Running it](docs/running.md)
- [Contributing](CONTRIBUTING.md)
- [Words used here](docs/words.md)
- [The rules it is built on](CLAUDE.md)
