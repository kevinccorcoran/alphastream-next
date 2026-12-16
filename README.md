# AlphaStream Next

AlphaStream Next is a data system. It reads public filings and ranks the items it follows.

This repository holds its pipeline. Every day the pipeline fetches new filings and turns them into figures, ratios and ranks. Each figure is used only from the moment it became public.

Tests check the data against written requirements. The front end is a web app that shows all of it.

AlphaStream Next is a new system that comes after [AlphaStream](https://github.com/kevinccorcoran/elt-canonical-data). AlphaStream chose items from daily data alone. Its choices showed no proven edge. AlphaStream Next starts from the filings.

## Status

The pipeline is built. It runs every day on one Mac.

It follows about 7,200 items. Some are no longer active. It holds 6.8 million filings. Its ranks go back to 2012.

The models are the next step. They will choose items from this data. None is built yet.

## System architecture

![What runs where: the data sources on the left, one Mac in the middle and the front end on the right](docs/pictures/system_architecture.png)

The picture reads left to right. Data goes from two sources through the pipeline to the front end.

The pipeline and the front end run in five Docker containers. A small whale marks each one.

Green lines bring data in or keep it. Blue lines build the next layer. Purple lines show it to you. A faded box is not built yet.

| Part | What it does |
|---|---|
| **Data sources** | Public filings and an inflation index. The index puts old dollars and new dollars on one scale. |
| **Pipeline** | A scheduler starts the jobs once a day. They load the data into the warehouse and build its layers. The warehouse is the database that holds every table. |
| **Data folder** | The raw files, the lineage map's versions and a copy of the warehouse. Everything outside the pipeline reads that copy. |
| **Models** | The models will choose items from this data. They are not built yet. |
| **Front end** | Shows the job runs, the tables, the data problems and the test results. |
| **Code and tickets** | This repository's code and a [ticket](https://github.com/kevinccorcoran/alphastream-next/issues) for each data problem. |
| **Backup** | The raw files and the lineage map's versions go off site every day. |

## Lineage

![Where the data comes from: the tables of each layer and the arrows between them](docs/pictures/lineage.png)

Lineage shows where each table comes from. Each box is a table. An arrow runs from a table to what is built from it. The system keeps this map itself.

| Layer | What it holds |
|---|---|
| **Raw** | The data exactly as received. |
| **Clean** | Each item's figures for each quarter. |
| **Features** | The ratios and each item's rank among the others. |
| **Report** | Views for reading only, with each quarter's newest figures. |
| **Defects** | The rows that had a data problem, kept as they were before the fix. |

## Requirements

![The Requirements view: 67 requirements in seven fields, with what each test found](docs/pictures/requirements.png)

A requirement says one thing that must hold. Each one has a test or will get one. They are grouped by field of knowledge.

In 2026 Q4 there are 67 requirements. 8 pass. 7 are known problems, each with a ticket. 52 have no test yet.

A defect is a ticket for a data problem. 28 have been filed and 20 are open.

## Repositories

The code is in four repositories.

- **alphastream-next** (this one, public). It fetches the data, builds the tables and runs the daily job.
- **alphastream-next-models** (private). The models and their tests.
- **dash** (private). The front end for AlphaStream and AlphaStream Next.
- **alphastream-allure** (private). The tests behind the requirements.

## Timeline

### Data
- **2026 Q4.** Public filings are chosen as the source. They are cleaned into figures for each item and each quarter. Each item is ranked every month back to 2012. Checks find figures that cannot be right. Each problem becomes a ticket.

### Pipeline
- **2026 Q4.** The jobs run once a day. A fix is tried on a full copy before it goes live.

### Front end
- **2026 Q4.** The first views show the data's state, its lineage, its problems and the requirements.

### Infra
- **2026 Q4.** Every part is packaged to run the same way on any machine. Today that machine is one Mac. Two test copies run beside production. The raw files go off site every day. This repository becomes public.

### Dev tools
- **2026 Q4.** Python for the code, DuckDB for the warehouse and Dagster for the schedule. The same checks run before every change. The tests are grouped into written requirements.

### Next
- Build the models.
- Write down how each model will be judged before it is tested.
- Write the tests for the requirements that have none yet.
- Choose a source for daily data.

## Documentation

- [Running it](docs/running.md)
- [Contributing](CONTRIBUTING.md)
- [Words used here](docs/words.md)
- [The rules it is built on](CLAUDE.md)
