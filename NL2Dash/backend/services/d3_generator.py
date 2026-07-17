import json
import logging
from typing import Dict, Any, List

logger = logging.getLogger("NL2Dash.D3Generator")

class D3DashboardGenerator:
    """
    Given tabular SQL results from the Orchestrator, dynamically builds a stand-alone
    HTML string wrapping D3.js to render a complete, interactive Power BI-style dashboard.
    """

    @staticmethod
    def generate(title: str, sql_results: List[Dict[str, Any]]) -> str:
        """
        sql_results: list of dicts:
        [
           {
             "purpose": "Monthly Trends",
             "columns": ["Month", "Sales"],
             "rows": [["Jan", 100], ["Feb", 150]], ...
           }
        ]
        """
        # Convert sql_results into a format suitable for D3 injection
        d3_data = []
        for res in sql_results:
            if not res.get("success"):
                continue

            columns = res.get("columns", [])
            rows = res.get("rows", [])
            purpose = res.get("purpose", "Analytics")
            
            # Simple heuristic matching for chart type based on column types/counts
            chart_type = "table"
            if len(columns) == 1 and len(rows) == 1:
                chart_type = "kpi"
            elif len(columns) >= 2 and len(rows) > 1 and len(rows) <= 30:
                # likely categorical x and metric y
                chart_type = "bar" if len(columns) == 2 else "multibar"
            elif len(columns) == 2 and len(rows) > 30:
                chart_type = "line"

            formatted_data = []
            for r in rows:
                formatted_data.append(dict(zip(columns, r)))
                
            d3_data.append({
                "title": purpose,
                "type": chart_type,
                "columns": columns,
                "data": formatted_data
            })

        # Inject this structured data directly into the HTML payload via literal JS substitution
        d3_payload = json.dumps(d3_data)

        # Build raw HTML wrapping D3.js v7 and simple CSS for Power BI aesthetic
        html_template = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{title}</title>
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <style>
        :root {{
            --bg-body: #F3F2F1;
            --bg-card: #FFFFFF;
            --text-main: #323130;
            --text-muted: #605E5C;
            --border: #EDEBE9;
            --accent: #0078D4;
            --color-1: #118DFF;
            --color-2: #12239E;
            --color-3: #E66C37;
            --color-4: #6B007B;
        }}
        body {{
            font-family: 'Segoe UI', system-ui, sans-serif;
            background: var(--bg-body);
            color: var(--text-main);
            margin: 0; padding: 20px;
            box-sizing: border-box;
            background-color: var(--bg-body);
        }}
        .header {{ align-items: center; padding-bottom: 20px; }}
        h1 {{ margin: 0; font-size: 1.5rem; font-weight: 600; color: #201F1E; }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 16px;
        }}
        .card {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 4px;
            padding: 16px;
            box-shadow: 0 1.6px 3.6px 0 rgba(0,0,0,0.13), 0 0.3px 0.9px 0 rgba(0,0,0,0.11);
            display: flex;
            flex-direction: column;
            overflow: hidden;
        }}
        .card-header {{ font-size: 0.9rem; font-weight: 600; margin-bottom: 12px; color: var(--text-muted); }}
        .chart-container {{ flex: 1; min-height: 250px; position: relative; }}
        
        /* KPI specific */
        .kpi-value {{ font-size: 2.5rem; font-weight: 300; color: var(--text-main); }}
        .kpi-label {{ font-size: 0.85rem; color: var(--text-muted); text-transform: uppercase; }}
        
        /* Table specific */
        table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
        th {{ text-align: left; padding: 8px; border-bottom: 2px solid var(--border); color: var(--text-muted); }}
        td {{ padding: 8px; border-bottom: 1px solid var(--border); }}
        tr:hover td {{ background: #F8F8F8; }}
        
        /* Tooltip */
        .tooltip {{
            position: absolute; text-align: center; padding: 6px 10px; font-size: 0.8rem; font-weight: 600;
            background: #fff; border: 1px solid var(--border); box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            pointer-events: none; opacity: 0; transition: opacity 0.2s; border-radius: 3px; z-index: 100;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>{title}</h1>
    </div>
    <div id="dashboard" class="grid"></div>
    <div id="tooltip" class="tooltip"></div>

    <script>
        const payload = {d3_payload};
        const container = d3.select("#dashboard");
        const tooltip = d3.select("#tooltip");

        const colorScale = d3.scaleOrdinal(["var(--color-1)", "var(--color-2)", "var(--color-3)", "var(--color-4)"]);

        payload.forEach((widget, i) => {{
            const card = container.append("div").attr("class", "card");
            card.append("div").attr("class", "card-header").text(widget.title);
            const chartDiv = card.append("div").attr("class", "chart-container").attr("id", "chart-" + i);

            if (widget.type === 'kpi') {{
                const val = widget.data[0][widget.columns[0]];
                chartDiv.append("div").attr("class", "kpi-value").text(val);
                chartDiv.append("div").attr("class", "kpi-label").text(widget.columns[0]);
            }} 
            else if (widget.type === 'table') {{
                const table = chartDiv.append("table");
                const thead = table.append("thead");
                const tbody = table.append("tbody");
                
                thead.append("tr").selectAll("th").data(widget.columns).enter().append("th").text(d => d);
                
                const rows = tbody.selectAll("tr").data(widget.data.slice(0, 100)).enter().append("tr");
                rows.selectAll("td").data(row => widget.columns.map(c => row[c])).enter().append("td").text(d => d);
            }} 
            else if (widget.type === 'bar') {{
                const margin = {{top: 20, right: 20, bottom: 60, left: 60}};
                const width = chartDiv.node().getBoundingClientRect().width || 300;
                const height = 250;
                
                const svg = chartDiv.append("svg")
                    .attr("width", "100%")
                    .attr("height", "100%")
                    .attr("viewBox", `0 0 ${{width}} ${{height}}`)
                    .append("g")
                    .attr("transform", `translate(${{margin.left}},${{margin.top}})`);
                
                const innerWidth = width - margin.left - margin.right;
                const innerHeight = height - margin.top - margin.bottom;
                
                const xCol = widget.columns[0];
                const yCol = widget.columns[1];
                
                const x = d3.scaleBand().domain(widget.data.map(d => d[xCol])).range([0, innerWidth]).padding(0.2);
                const y = d3.scaleLinear().domain([0, d3.max(widget.data, d => +d[yCol])]).nice().range([innerHeight, 0]);
                
                svg.append("g")
                   .attr("transform", `translate(0,${{innerHeight}})`)
                   .call(d3.axisBottom(x))
                   .selectAll("text")
                   .attr("transform", "rotate(-45)")
                   .style("text-anchor", "end")
                   .style("color", "var(--text-muted)");
                
                svg.append("g").call(d3.axisLeft(y).ticks(5)).style("color", "var(--text-muted)");
                
                // Add grid lines
                svg.append("g").attr("class", "grid")
                   .call(d3.axisLeft(y).tickSize(-innerWidth).tickFormat("")).attr("opacity", 0.1);
                
                svg.selectAll(".bar")
                   .data(widget.data)
                   .enter().append("rect")
                   .attr("class", "bar")
                   .attr("x", d => x(d[xCol]))
                   .attr("y", d => y(+d[yCol]))
                   .attr("width", x.bandwidth())
                   .attr("height", d => innerHeight - y(+d[yCol]))
                   .attr("fill", colorScale(0))
                   .on("mousemove", (event, d) => {{
                       tooltip.style("opacity", 1)
                              .style("left", (event.pageX + 10) + "px")
                              .style("top", (event.pageY - 20) + "px")
                              .html(`<b>${{d[xCol]}}</b>: ${{d[yCol]}}`);
                   }})
                   .on("mouseout", () => {{ tooltip.style("opacity", 0); }});
            }}
            else {{
                // Fallback table for multibar/line unhandled perfectly
                const table = chartDiv.append("table");
                const thead = table.append("thead");
                const tbody = table.append("tbody");
                thead.append("tr").selectAll("th").data(widget.columns).enter().append("th").text(d => d);
                const rows = tbody.selectAll("tr").data(widget.data.slice(0, 50)).enter().append("tr");
                rows.selectAll("td").data(row => widget.columns.map(c => row[c])).enter().append("td").text(d => d);
            }}
        }});
    </script>
</body>
</html>
"""
        return html_template
