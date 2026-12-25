"""Which companies each environment holds, in one place, the way the old system's ingestion_targets.py did it.

dev      TICKERS_SUB: a few companies with their full history, so the pipeline rebuilds in seconds.
staging  TICKERS_FULL: the pool, ordinary companies on Nasdaq or NYSE and dead ones that once were (pool.py).
prod     TICKERS_FULL as well.

An entry is a ticker, or a CIK number for a company that no longer has one. Edit, then: make seed ENV=dev

The filters live here too: each choice that decides which rows the warehouse holds, as one value. The code that
applies a filter reads its value from this file, and the Map tab's Details view shows each one as a where on the
table it applies to (src/engine/catalog.py)."""

import logging

import duckdb

from engine import config

ALL = None  # every company the SEC has
POOL = "pool"  # the companies the model may pick from: src/engine/pool.py

# Small ticker subset for local development
TICKERS_SUB = [
    "AAPL",
    "MSFT",
    "NET",
    1418091,  # Twitter, delisted in 2022: keeps the delisted path in dev
]

# Tradable universe for staging and production
TICKERS_FULL = POOL

# ---- Filters ----
# The types of company in the pool. Of: spac, fund, no_reports, foreign, reit, bank, ordinary (src/engine/pool.py).
# A new value applies when the history is loaded again: make job JOB=sec-reload-history
POOL_TYPES = ("ordinary",)
# The exchanges a company in the pool trades on, or once did. Applies when the history is loaded again
POOL_EXCHANGES = ("Nasdaq", "NYSE")
# Companies left out of the pool, by CIK, each with its name: they report in another currency. The clean layer reads
# US dollars only, so their money figures would be blank. Kevin, 25 December 2026: 11 report in Canadian dollars, 3 in
# Chinese yuan, 2 in euros and 1 in pounds. Applies when the history is loaded again
POOL_OTHER_CURRENCY = {
    16875: "Canadian Pacific Kansas City",
    1737927: "Canopy Growth",
    1507964: "Corvus Gold",
    895728: "Enbridge",
    49938: "Imperial Oil",
    1506932: "Lone Pine Resources",
    1319009: "Midway Gold",
    844538: "Notox Technologies",
    1930021: "New Horizon Aircraft",
    795800: "NexMetals Mining",
    1345111: "Tim Hortons",
    1494558: "Ambow Education",
    1261888: "ChinaCast Education",
    28367: "Cogo Group",
    1041934: "EDAP TMS",
    1068084: "Private Media Group",
    1270400: "Virgin Media",
}
# The reports the numbers are read from. Their amendments count too. Applies at the next build of the clean layer
REPORT_FORMS = ("10-K", "10-Q")
# The first month end the ranks take. Before it most of the pool had no numbers yet: the SEC's own tables began with
# the biggest companies in 2009 and reached the rest in 2011, so an earlier rank compares big companies only.
# Move it back once older numbers fill the pool. Applies at the next build of the features layer
RANKS_FROM = "2012-09-30"
# A member is another member's subsidiary, never ranked, from the first year in which it files at least this share of
# its reports together with one company that usually holds their figures, its parent, and in every year after: Alabama
# Power files its reports with Southern Company. It stays in the pool and is fetched (src/engine/pool.py).
# Applies at the next build of the clean layer, and the ranks after it
SUBSIDIARY_SHARE = 0.5
# Members that report another member's figures, each with that member, by CIK: never ranked, from their first day in
# the pool. They stay in it and are fetched. Carnival plc reports Carnival Corporation's combined figures, and became
# its subsidiary when Carnival unified the two in May 2026. Applies at the next build of the clean layer, and the ranks
POOL_DUPLICATES = {1125259: 815097}
# Companies Kevin took out of the ranks, by CIK, each with its name: never ranked, from their first day in the pool.
# They stay in it, keep being fetched and keep their figures. #188: each faulty with no fix in at least half its quarters
# for at least half the core figures (faulty.py), ticked on #188 and confirmed by Kevin on 24 December 2026. Applies at
# the next build of the clean layer, and the ranks after it
RANKS_TAKEN_OUT = {
    2141406: "Accelevation Holdings",
    749254: "Access to Money",
    1076167: "Adolor",
    745651: "Advanced Battery Technologies",
    1848898: "African Agriculture Holdings",
    1331427: "AgFeed Industries",
    2096362: "AIAI Holdings",
    1844744: "Alight",
    3952: "Allied Defense Group",
    890634: "Allied Healthcare International",
    3982: "Allis Chalmers Energy",
    1441649: "American Smooth Wave Ventures",
    1128495: "Anadys Pharmaceuticals",
    823876: "Apogee Technology",
    6879: "Appalachian Power",
    1071941: "Arcadia Resources",
    1103390: "Ardea Biosciences",
    1693664: "ARMO BioSciences",
    1325460: "ATS",
    1354213: "Big Bear Mining",
    1381325: "BigBand Networks",
    810084: "Bioject Medical Technologies",
    1203957: "Bionovo",
    818813: "Bitstream",
    1326003: "BlackRock Capital Investment",
    1336047: "Boardwalk Pipeline Partners",
    718916: "Burlington Coat Factory Warehouse",
    808064: "C&D Technologies",
    16104: "Cagle's",
    16875: "Canadian Pacific Kansas City",
    1737927: "Canopy Growth",
    1125259: "Carnival UK",
    1287668: "China CGame",
    1271940: "China Fire & Security Group",
    1311369: "China Infrastructure Investment",
    1070045: "China Integrated Energy",
    787251: "China North East Petroleum Holdings",
    1260625: "China Security & Surveillance Technology",
    1261888: "ChinaCast Education",
    919628: "CKE Restaurants",
    1089819: "Cleco Corporate Holdings",
    28367: "Cogo Group",
    200155: "Colorado Interstate Gas",
    1345122: "Compass Group Diversified Holdings",
    1069353: "Conexant Systems",
    934306: "Conversion Services International",
    1507964: "Corvus Gold",
    1228068: "Crestwood Holdings",
    1389030: "Crestwood Midstream Partners",
    1377720: "CyberDefender",
    1627606: "DAVIDsTEA",
    1552797: "Delek Logistics Partners",
    1603286: "Dominion Energy Midstream Partners",
    717724: "Dress Barn",
    853695: "DRI",
    1379378: "Duncan Energy Partners",
    1034088: "Eclipsys",
    31986: "El Paso Natural Gas",
    1410838: "El Paso Pipeline Partners",
    32198: "EMS Technologies",
    1591763: "Enable Midstream Partners",
    895728: "Enbridge",
    1398664: "Encore Energy Partners",
    32878: "Energy Conversion Devices",
    811271: "Entech Solar",
    1324592: "Enterprise GP Holdings",
    1072806: "EOS Preferred",
    1856236: "European Wax Center",
    912365: "Evergreen Energy",
    2082247: "FedEx Freight Holding",
    1486640: "Flagship Global",
    1397919: "Foodfest International 2000",
    1011308: "Footstar",
    2017526: "Freenome",
    1376668: "General Automotive",
    1061322: "Global Crossing",
    1478085: "Graham Packaging",
    828750: "GSI Commerce",
    1589061: "Gyrodyne",
    1266719: "Harbin Electric",
    1619739: "Hess Midstream Operations",
    1168478: "Hewitt Associates",
    941713: "Highwoods Realty Limited Partnership",
    91741: "HPT SN Holding",
    1297203: "HS3 Technologies",
    1410240: "Hughes Telematics",
    902622: "Icagen",
    49938: "Imperial Oil",
    1274913: "Inhibitex",
    1660484: "Innocoll Holdings",
    1378846: "interclick",
    930553: "ISTA Pharmaceuticals",
    2127043: "Jersey Mike's Subs",
    1523404: "JP Energy Partners",
    1335294: "KeyOn Communications Holdings",
    1047699: "King Pharmaceuticals",
    1018332: "L-1 Identity Solutions",
    1606965: "Las Vegas Resort Investment Company",
    1506932: "Lone Pine Resources",
    1519632: "LRR Energy",
    60751: "Lubrizol",
    945235: "M&F Worldwide",
    892025: "Martek Biosciences",
    1139463: "MedCath",
    1024022: "Media Sciences International",
    884497: "MedQuist",
    64978: "Merck Sharp & Dohme",
    1051829: "Merrill Lynch Preferred Capital Trust III",
    1051830: "Merrill Lynch Preferred Capital Trust IV",
    1052636: "Merrill Lynch Preferred Capital Trust V",
    1038363: "Metals USA",
    1131907: "Micromet",
    928576: "MidAmerican Energy",
    1319009: "Midway Gold",
    1406588: "Mining Global",
    66904: "Mississippi Power",
    1111118: "Motor Sport Country Club Holdings",
    40730: "Motors Liquidation",
    1839132: "Movella Holdings",
    902739: "NBCUniversal Media",
    1089638: "Ness Technologies",
    1268236: "New Generation Biofuels Holdings",
    1930021: "New Horizon Aircraft",
    795800: "NexMetals Mining",
    1504461: "NGL Energy Partners",
    1169055: "Noble Finance",
    1647513: "Noble Midstream Partners",
    72633: "North European Oil Royalty Trust",
    844538: "Notox Technologies",
    1852551: "Nova Minerals",
    1043873: "NovaDel Pharma",
    864233: "O'Charley's",
    1439724: "Oakridge International",
    2130606: "Obsidian Therapeutics",
    1516007: "Oiltanking Partners",
    1107216: "Orchid Cellmark",
    1354030: "Organic Sales & Marketing",
    874691: "OSI Restaurant Partners",
    1481506: "PAA Natural Gas Storage",
    1372041: "PAETEC Holding",
    1377469: "Pegasus Tel",
    788885: "Pennichuck",
    1076405: "Pepsi Bottling Group",
    1301081: "Pharmasset",
    1050180: "Phase Forward",
    1366826: "Piedmont Mining",
    1407463: "Pioneer Southwest Energy Partners",
    1070423: "Plains All American Pipeline",
    1581990: "Plains GP Holdings",
    755806: "Poniard Pharmaceuticals",
    2083125: "Presidio Production",
    1113668: "Princeton Review",
    1045610: "Prologis, L.P.",
    81100: "Puget Sound Energy",
    1144945: "PVR Partners",
    1502012: "QR Energy",
    845818: "Radiant Systems",
    2028293: "Rain Enhancement Technologies",
    1489744: "Raystream",
    1338613: "Regency Energy Partners",
    1030484: "Renaissance Learning",
    2118032: "Research Alliance Corp III",
    1943705: "Revelyst",
    1490630: "Rhino Resource Partners",
    1527622: "Rose Rock Midstream",
    1389305: "RSC Holdings",
    1070380: "Saba Software",
    934936: "SCOLR Pharma",
    1575051: "Sisecam Resources",
    94610: "Smurfit-Stone Container",
    1313536: "Sotherly Hotels LP",
    1547638: "Southcross Energy Partners",
    92232: "Southern Natural Gas",
    1549922: "Summit Midstream Partners",
    1092367: "Sycamore Networks",
    780127: "Synovis Life Technologies",
    1405197: "Talecris Biotherapeutics Holdings",
    1161976: "Talen Energy Supply",
    1479920: "TBS International",
    944136: "TC Global",
    1771077: "Telemynd",
    1813658: "Tempo Automation Holdings",
    97142: "Tennessee Gas Pipeline",
    1376986: "Tennessee Valley Authority",
    879575: "Terra Nitrogen",
    1345111: "Tim Hortons",
    1532750: "Titan Energy",
    98720: "Toreador Resources",
    1319229: "TransMontaigne Partners",
    1607250: "Transocean Partners",
    1328910: "Tronox",
    930184: "Valeant Pharmaceuticals International",
    1583103: "Valero Energy Partners",
    1376556: "Vaughan Foods",
    933954: "Versatech USA",
    1270400: "Virgin Media",
    715073: "Wegener",
    1349365: "WiFi Wireless",
    1324518: "Williams Partners",
    1585644: "Windstream Services",
    1095266: "Workstream",
    1024520: "World Heart",
    1030058: "WorldGate Communications",
    5187: "Wyeth",
    1401306: "Xinde Technology",
    1583744: "Zenith Energy Logistics Partners",
    1823575: "ZeroFox Holdings",
    1442101: "Zhong Ya International",
    887568: "Zoll Medical",
    1003022: "Zoran",
}


def tickers() -> list | str | None:
    """This environment's list, POOL, or ALL for every company."""
    env = config.environment()
    chosen = TICKERS_SUB if env == "dev" else TICKERS_FULL
    shown = "every company" if chosen is ALL else "the pool" if chosen == POOL else chosen
    logging.info("TARGETS: ENV=%r | TICKERS=%s", env, shown)
    return chosen


def resolve(con: duckdb.DuckDBPyConnection, raw: str = "raw") -> list[int] | None:
    """This environment's companies as CIKs, through the ticker lists and company records in that raw schema,
    the pool's members, or None for every company. An entry that matches nothing stops everything and is named. Nothing is guessed."""
    chosen = tickers()
    if chosen is ALL:
        return None
    if chosen == POOL:
        from engine import pool  # here, not at the top: the pool reads this file's filters

        return sorted(pool.members(con))
    known = con.execute(
        f"""select distinct upper(ticker), cik from (
                select ticker, cik from {raw}.sec_tickers
                union all select unnest(tickers), cik from {raw}.sec_companies)
            where ticker is not null"""
    ).fetchall()
    by_ticker: dict[str, set[int]] = {}
    for ticker, cik in known:
        by_ticker.setdefault(ticker, set()).add(cik)
    companies = {cik for (cik,) in con.execute(f"select distinct cik from {raw}.sec_companies").fetchall()}
    ciks, unknown = set(), []
    for entry in chosen:
        if isinstance(entry, int) and entry in companies:
            ciks.add(entry)
        elif isinstance(entry, str) and entry.upper() in by_ticker:
            ciks |= by_ticker[entry.upper()]
        else:
            unknown.append(str(entry))
    if unknown:
        raise RuntimeError(f"No company matches {', '.join(unknown)} in TICKERS_SUB. Fix src/engine/targets.py.")
    return sorted(ciks)
