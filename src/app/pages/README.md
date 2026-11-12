# Pages

Each file here is one page of the dashboard. It joins the menu on its own.

## Add one

1. Copy `pool_3d.py` to a new file, for example `margins.py`.
2. In its `register_page` line, set the name in the menu, the address and the place in the menu (`order`).
3. Change the query and the chart. Plotly Express draws most charts in one line:
   https://plotly.com/python/plotly-express/ . Start every id on the page with the page's name, so two pages never share one.
4. Run `make viz` and open http://localhost:8070. It shows dev's data and reloads each time you save.
   `make viz VIZ=prod` shows production's data instead, read only.
5. When it looks right: `make check`, then a pull request. After the merge, a deploy shows it in production.

Pages read the copy through `warehouse.query`, never the live warehouse.
