# Dashboard

| File | Use |
|---|---|
| `bluestock_mf_dashboard.html` | Interactive four-page dashboard. Opens in any browser, offline. |
| `bluestock_mf_dashboard.pbix` | Power BI dashboard with the data inside: 28 measures, 4 pages and a drill-through page. Double-click to open. |
| `powerbi/bluestock_mf.pbip` | The same dashboard as a Power BI project (text files, for version control) |
| `streamlit_app.py` | Streamlit version |
| `Dashboard.pdf`, `screenshots/` | Export of the web version |

## Refresh it with new data
The `.pbix` opens without any setup. To reload the CSV files on your computer:
1. Run `python run_pipeline.py`.
2. In Power BI Desktop, go to **Transform data > Edit parameters** and set `DataFolder` to the full path of your `data\processed\` folder, ending with `\`.
3. Click **Refresh**.

Drill through: on the Fund performance page, right-click a scheme in the table and choose **Drill through > Scheme detail**.

To rebuild the web version: `python dashboard/build_web_dashboard.py`
