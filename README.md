# AlphaStream Next

AlphaStream Next is a data system. It reads public filings and ranks the items it follows. It is a new system that comes after [AlphaStream](https://github.com/kevinccorcoran/elt-canonical-data).

This repository holds its pipeline. The pipeline fetches new filings once a day. Tests check the data against written requirements. The front end is a web app that shows the data and the test results.

## Status

The pipeline is built. It runs once a day on one Mac. It follows about 7,200 items and holds 6.8 million filings. Its ranks go back to 2012. Tests cover 15 of its 67 requirements.

The models are the next step. They will choose items from this data. None is built yet.

## System architecture

![What runs where: the data sources on the left, one Mac in the middle and the front end on the right](docs/pictures/system_architecture.png)

The picture reads left to right. Data goes from three sources through the pipeline to the front end.

The pipeline and the front end run in five Docker containers. A small whale marks each one.

Green lines bring data in or keep it. Blue lines build the next layer. Purple lines show it to you. A faded box is not built yet.

| Part | What it does |
|---|---|
| **Data sources** | Public filings, an inflation index, and each stock's daily prices and volume. |
| **Pipeline** | A scheduler starts the jobs once a day. They load the data into the warehouse and build its layers. |
| **Data folder** | The raw files, the lineage map's versions and a copy of the warehouse for reading. |
| **Models** | The models will choose items from this data. They are not built yet. |
| **Front end** | Shows the job runs, the tables, the data problems and the test results. |
| **Code and tickets** | This repository's code and the [tickets](https://github.com/kevinccorcoran/alphastream-next/issues) for its data problems. |
| **Backup** | The raw files and the lineage map's versions go off site once a day. |

## Lineage

![Where the data comes from: the tables of each layer and the arrows between them](docs/pictures/lineage.png)

Lineage shows where each table comes from. Each box is a table. An arrow runs from a table to what is built from it. The system keeps this map itself.

| Layer | What it holds |
|---|---|
| **Raw** | The data as received. |
| **Clean** | Each item's figures for each quarter. |
| **Features** | The ratios and each item's rank among the others. |
| **Report** | Views for reading only, with each quarter's newest figures. |
| **Defects** | The rows that had a data problem, kept as they were before the fix. |

## Requirements

![The Requirements view: 67 requirements in seven fields, with what each test found](docs/pictures/requirements.png)

A requirement says one thing that must hold. They are grouped by field of knowledge.

In 2026 Q4 there are 67 requirements. 8 pass. 7 are known problems. 52 have no test yet.

A defect is a ticket for a data problem. 28 have been filed and 20 are open.

## Repositories

The code is in four repositories.

- **alphastream-next** (this one, public). It fetches the data, builds the tables and runs the daily job.
- **alphastream-next-models** (private). The models will be built here.
- **dash** (private). The front end for AlphaStream and AlphaStream Next.
- **alphastream-allure** (private). The tests behind the requirements.

## Timeline

### Data
- **2026 Q4.** Public filings are chosen as the source. They are cleaned into figures for each item and each quarter. The items are ranked every month back to 2012. Checks find figures that cannot be right. Problems are filed as tickets. Daily prices and volume are chosen too: every US stock's bars, fetched each day, and the old system's copy back to 2003.

### Pipeline
- **2026 Q4.** The jobs run once a day. A fix is tried on a full copy before it goes live.

### Front end
- **2026 Q4.** The first views show the data's state, its lineage, its problems and the requirements.

### Infra
- **2026 Q4.** The pipeline and the front end are packaged as containers. They run on one Mac. Production has two test copies. The raw files go off site once a day. This repository becomes public.

### Dev tools
- **2026 Q4.** Python for the code, DuckDB for the warehouse and Dagster for the schedule. The same checks run before every change. The tests are grouped into written requirements.

### Next
- Build the models.
- Write down how each model will be judged before it is tested.
- Write the tests for the requirements that have none yet.

## Documentation

- [Running it](docs/running.md)
- [Contributing](CONTRIBUTING.md)
- [Words used here](docs/words.md)
- [The rules it is built on](CLAUDE.md)
