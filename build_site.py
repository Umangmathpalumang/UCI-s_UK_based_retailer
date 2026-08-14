import duckdb
import json
import pandas as pd
import plotly.graph_objects as go
from jinja2 import Template
from datetime import datetime, timezone

DB_PATH = "/home/ubuntu/analytics-pipeline/warehouse.duckdb"
OUT_PATH = "/home/ubuntu/analytics-pipeline/site/index.html"

GBP_TO_INR = 127.5

BG = "#0E1117"
CARD_BG = "#161B24"
CARD_BORDER = "#242B38"
TEXT = "#FFFFFF"
MUTED = "#8A93A6"
ACCENT = "#5B8DEF"

SEGMENT_COLORS = {
    "Champions": "#5B8DEF", "Loyal Customers": "#4CC9A0", "At Risk": "#E9A23B",
    "Needs Attention": "#B08BEF", "Lost": "#4A5568",
}

COUNTRY_FIX = {
    "RSA": "South Africa", "EIRE": "Ireland",
    "Channel Islands": None, "Unspecified": None, "European Community": None,
}


def chart_layout(fig, height=380):
    fig.update_layout(
        paper_bgcolor=BG, plot_bgcolor=BG,
        font=dict(color=TEXT, family="Inter, sans-serif", size=12),
        margin=dict(l=10, r=10, t=10, b=10), height=height,
    )
    return fig


def to_div(fig, div_id=None):
    kwargs = {}
    if div_id:
        kwargs["div_id"] = div_id
    return fig.to_html(include_plotlyjs="cdn", full_html=False, config={"displayModeBar": False}, **kwargs)


def money(gbp):
    inr = gbp * GBP_TO_INR
    return f"&pound;{gbp:,.0f} <span class='inr'>(&#8377;{inr:,.0f})</span>"


def build():
    con = duckdb.connect(DB_PATH, read_only=True)
    dim_customers = con.execute("select * from marts.dim_customers").fetchdf()
    rfm = con.execute("select * from marts.mart_customer_rfm").fetchdf()
    monthly = con.execute("select * from marts.mart_monthly_revenue").fetchdf()
    top_products = con.execute("select * from marts.mart_top_products limit 15").fetchdf()
    country_perf = con.execute("select * from marts.mart_country_performance").fetchdf()

    trend_by_grain = {}
    for grain in ["day", "week", "month"]:
        gdf = con.execute(f"""
            select date_trunc('{grain}', invoice_date) as period,
                sum(case when not is_cancellation then quantity * unit_price else 0 end) as revenue
            from staging.stg_retail_transactions
            where invoice_date is not null
            group by 1 order by 1
        """).fetchdf()
        trend_by_grain[grain] = {
            "x": gdf["period"].dt.strftime("%Y-%m-%d").tolist(),
            "y": gdf["revenue"].round(2).tolist(),
        }
    con.close()

    total_revenue = monthly["revenue"].sum()
    total_customers = len(dim_customers)
    total_orders = int(dim_customers["total_orders"].sum())
    avg_order_value = total_revenue / total_orders if total_orders else 0
    total_returns = monthly["returns_value"].sum()
    return_rate = total_returns / (total_revenue + total_returns) * 100 if (total_revenue + total_returns) else 0
    repeat_rate = (dim_customers["total_orders"] > 1).mean() * 100

    trend_fig = go.Figure()
    trend_fig.add_trace(go.Scatter(
        x=trend_by_grain["month"]["x"], y=trend_by_grain["month"]["y"], mode="lines+markers",
        line=dict(color=ACCENT, width=3), marker=dict(size=6),
        fill="tozeroy", fillcolor="rgba(91,141,239,0.12)", name="Revenue",
    ))
    trend_fig.update_layout(
        xaxis=dict(gridcolor=CARD_BORDER, rangeslider=dict(visible=True, thickness=0.08), type="date"),
        yaxis=dict(gridcolor=CARD_BORDER),
    )
    trend_html = to_div(chart_layout(trend_fig, 380), div_id="trendChart")

    seg_rev = rfm.groupby("customer_segment")["lifetime_revenue"].sum().reset_index().sort_values("lifetime_revenue")
    seg_fig = go.Figure(go.Bar(
        x=seg_rev["lifetime_revenue"], y=seg_rev["customer_segment"], orientation="h",
        marker=dict(color=[SEGMENT_COLORS.get(s, ACCENT) for s in seg_rev["customer_segment"]]),
    ))
    seg_fig.update_layout(xaxis=dict(gridcolor=CARD_BORDER), yaxis=dict(gridcolor="rgba(0,0,0,0)"))
    seg_html = to_div(chart_layout(seg_fig, 320))

    seg_counts = rfm["customer_segment"].value_counts()
    donut_fig = go.Figure(go.Pie(
        labels=seg_counts.index, values=seg_counts.values, hole=0.6,
        marker=dict(colors=[SEGMENT_COLORS.get(s, ACCENT) for s in seg_counts.index]),
        textfont=dict(color=TEXT, size=12),
    ))
    donut_fig.update_layout(
        showlegend=True,
        legend=dict(font=dict(color=TEXT, size=11), orientation="h", yanchor="bottom", y=-0.15),
        annotations=[dict(text=str(total_customers), x=0.5, y=0.54, font=dict(size=24, color=TEXT), showarrow=False),
                     dict(text="customers", x=0.5, y=0.44, font=dict(size=11, color=MUTED), showarrow=False)],
    )
    donut_html = to_div(chart_layout(donut_fig, 320))

    tp = top_products.sort_values("total_revenue", ascending=True)
    prod_fig = go.Figure(go.Bar(
        x=tp["total_revenue"], y=tp["description"].fillna(tp["stock_code"]),
        orientation="h", marker=dict(color=ACCENT),
    ))
    prod_fig.update_layout(xaxis=dict(gridcolor=CARD_BORDER), yaxis=dict(gridcolor="rgba(0,0,0,0)"))
    prod_html = to_div(chart_layout(prod_fig, 420))

    cp = country_perf.sort_values("revenue", ascending=True)
    country_fig = go.Figure(go.Bar(
        x=cp["revenue"], y=cp["country"], orientation="h", marker=dict(color="#4CC9A0"),
    ))
    country_fig.update_layout(xaxis=dict(gridcolor=CARD_BORDER), yaxis=dict(gridcolor="rgba(0,0,0,0)"))
    country_html = to_div(chart_layout(country_fig, 280))

    map_df = country_perf.copy()
    map_df["map_country"] = map_df["country"].apply(lambda c: COUNTRY_FIX.get(c, c))
    map_df = map_df.dropna(subset=["map_country"])
    map_fig = go.Figure(go.Choropleth(
        locations=map_df["map_country"], locationmode="country names", z=map_df["revenue"],
        colorscale=[[0, "#161B24"], [1, "#5B8DEF"]], marker_line_color=CARD_BORDER, marker_line_width=0.5,
        colorbar=dict(tickfont=dict(color=TEXT, size=10), outlinewidth=0),
    ))
    map_fig.update_geos(bgcolor=BG, showframe=False, showcoastlines=False, projection_type="natural earth")
    map_html = to_div(chart_layout(map_fig, 380))

    cust_cols = rfm[["customer_id", "country", "customer_segment", "total_orders", "lifetime_revenue"]].copy()
    cust_cols["lifetime_revenue"] = cust_cols["lifetime_revenue"].round(2)
    cust_cols = cust_cols.sort_values("lifetime_revenue", ascending=False)
    customers_json = json.dumps(cust_cols.to_dict(orient="records"))
    segments_list = sorted(rfm["customer_segment"].unique().tolist())
    countries_list = sorted(rfm["country"].dropna().unique().tolist())
    trend_json = json.dumps(trend_by_grain)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    template = Template(HTML_TEMPLATE)
    html = template.render(
        total_revenue_html=money(total_revenue),
        total_customers=f"{total_customers:,}",
        total_orders=f"{total_orders:,}",
        avg_order_value_html=money(avg_order_value),
        total_returns_html=money(total_returns),
        return_rate=f"{return_rate:.1f}",
        repeat_rate=f"{repeat_rate:.1f}",
        trend_html=trend_html, seg_html=seg_html, donut_html=donut_html,
        prod_html=prod_html, country_html=country_html, map_html=map_html,
        customers_json=customers_json, segments_list=segments_list, countries_list=countries_list,
        trend_json=trend_json,
        gbp_to_inr=GBP_TO_INR,
        generated_at=generated_at,
    )

    import os
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w") as f:
        f.write(html)
    print(f"Wrote {OUT_PATH}")


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Retail Analytics &middot; RFM Customer Insights</title>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; }
  body { background-color: #0E1117; color: #FFFFFF; font-family: 'Inter', sans-serif; margin: 0; padding: 32px 40px 60px 40px; }
  .hero-title { font-size: 32px; font-weight: 800; margin-bottom: 4px; }
  .hero-sub { color: #8A93A6; font-size: 14px; margin-bottom: 24px; }
  .kpi-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 16px; margin-bottom: 28px; }
  .kpi-card { background-color: #161B24; border: 1px solid #242B38; border-radius: 14px; padding: 16px 18px; box-shadow: 0 4px 14px rgba(0,0,0,0.25); }
  .kpi-label { color: #8A93A6; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 6px; }
  .kpi-value { font-size: 24px; font-weight: 800; }
  .kpi-value .inr { font-size: 13px; font-weight: 600; color: #8A93A6; display: block; margin-top: 2px; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; }
  .panel { background-color: #161B24; border: 1px solid #242B38; border-radius: 14px; padding: 18px 20px; }
  .section-title { font-size: 16px; font-weight: 700; margin-bottom: 10px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
  .footer { color: #8A93A6; font-size: 12px; margin-top: 30px; }
  .fx-note { color: #8A93A6; font-size: 11px; margin: -18px 0 20px 0; }
  .table-controls { display: flex; gap: 10px; margin-bottom: 14px; flex-wrap: wrap; }
  .table-controls input, .table-controls select {
    background-color: #0E1117; border: 1px solid #242B38; color: #FFFFFF; border-radius: 8px;
    padding: 8px 12px; font-family: 'Inter', sans-serif; font-size: 13px;
  }
  .table-controls input { flex: 1; min-width: 180px; }
  table.cust-table { width: 100%; border-collapse: collapse; font-size: 13px; }
  table.cust-table th { text-align: left; color: #8A93A6; font-weight: 600; padding: 8px 10px; border-bottom: 1px solid #242B38; cursor: pointer; user-select: none; }
  table.cust-table th:hover { color: #FFFFFF; }
  table.cust-table td { padding: 8px 10px; border-bottom: 1px solid #1A2029; }
  table.cust-table tbody tr:hover { background-color: #1A2029; }
  .segment-pill { display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 11px; font-weight: 600; }
  .table-meta { color: #8A93A6; font-size: 12px; margin-top: 10px; }
  .table-wrap { max-height: 420px; overflow-y: auto; }
  .toggle-group { display: flex; gap: 4px; background-color: #0E1117; border: 1px solid #242B38; border-radius: 8px; padding: 3px; }
  .toggle-btn {
    background: none; border: none; color: #8A93A6; font-family: 'Inter', sans-serif; font-size: 12px; font-weight: 600;
    padding: 5px 12px; border-radius: 6px; cursor: pointer;
  }
  .toggle-btn.active { background-color: #5B8DEF; color: #FFFFFF; }
  .range-presets { display: flex; gap: 6px; }
  .range-btn {
    background: none; border: 1px solid #242B38; color: #8A93A6; font-family: 'Inter', sans-serif; font-size: 11px;
    padding: 4px 10px; border-radius: 6px; cursor: pointer;
  }
  .range-btn:hover, .range-btn.active { border-color: #5B8DEF; color: #FFFFFF; }
  @media (max-width: 900px) {
    .grid-2 { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>
  <div class="hero-title">Retail Analytics &middot; RFM Customer Insights</div>
  <div class="hero-sub">UCI Online Retail dataset &middot; transformed with dbt + DuckDB &middot; static site, rebuilt hourly &middot; self-managed VPS</div>

  <div class="kpi-row">
    <div class="kpi-card"><div class="kpi-label">Total Revenue</div><div class="kpi-value">{{ total_revenue_html|safe }}</div></div>
    <div class="kpi-card"><div class="kpi-label">Customers</div><div class="kpi-value">{{ total_customers }}</div></div>
    <div class="kpi-card"><div class="kpi-label">Orders</div><div class="kpi-value">{{ total_orders }}</div></div>
    <div class="kpi-card"><div class="kpi-label">Avg Order Value</div><div class="kpi-value">{{ avg_order_value_html|safe }}</div></div>
    <div class="kpi-card"><div class="kpi-label">Returns Value</div><div class="kpi-value">{{ total_returns_html|safe }}</div></div>
    <div class="kpi-card"><div class="kpi-label">Return Rate</div><div class="kpi-value">{{ return_rate }}%</div></div>
    <div class="kpi-card"><div class="kpi-label">Repeat Customers</div><div class="kpi-value">{{ repeat_rate }}%</div></div>
  </div>
  <div class="fx-note">INR figures are an approximate reference conversion (&pound;1 &#8776; &#8377;{{ gbp_to_inr }}) &mdash; the source dataset's real currency is GBP.</div>

  <div class="panel" style="margin-bottom:24px;">
    <div class="section-title">
      <span>Revenue trend</span>
      <div style="display:flex; gap:14px; align-items:center; flex-wrap:wrap;">
        <div class="toggle-group" id="grainToggle">
          <button class="toggle-btn" data-grain="day">Day</button>
          <button class="toggle-btn" data-grain="week">Week</button>
          <button class="toggle-btn active" data-grain="month">Month</button>
        </div>
        <div class="range-presets" id="rangePresets">
          <button class="range-btn" data-range="30">Last 30d</button>
          <button class="range-btn" data-range="90">Last 90d</button>
          <button class="range-btn active" data-range="all">All time</button>
        </div>
      </div>
    </div>
    {{ trend_html|safe }}
  </div>

  <div class="grid-2">
    <div class="panel">
      <div class="section-title">Revenue by customer segment (RFM)</div>
      {{ seg_html|safe }}
    </div>
    <div class="panel">
      <div class="section-title">Customers by segment</div>
      {{ donut_html|safe }}
    </div>
  </div>

  <div class="panel" style="margin-bottom:24px;">
    <div class="section-title">Revenue by country (map)</div>
    {{ map_html|safe }}
  </div>

  <div class="grid-2">
    <div class="panel">
      <div class="section-title">Top products by revenue</div>
      {{ prod_html|safe }}
    </div>
    <div class="panel">
      <div class="section-title">Revenue by country (chart)</div>
      {{ country_html|safe }}
    </div>
  </div>

  <div class="panel" style="margin-bottom:24px;">
    <div class="section-title">Customers &mdash; search, filter, sort (interactive)</div>
    <div class="table-controls">
      <input type="text" id="custSearch" placeholder="Search by customer ID or country...">
      <select id="segFilter">
        <option value="">All segments</option>
        {% for s in segments_list %}<option value="{{ s }}">{{ s }}</option>{% endfor %}
      </select>
      <select id="countryFilter">
        <option value="">All countries</option>
        {% for c in countries_list %}<option value="{{ c }}">{{ c }}</option>{% endfor %}
      </select>
    </div>
    <div class="table-wrap">
      <table class="cust-table" id="custTable">
        <thead>
          <tr>
            <th data-key="customer_id">Customer ID</th>
            <th data-key="country">Country</th>
            <th data-key="customer_segment">Segment</th>
            <th data-key="total_orders">Orders</th>
            <th data-key="lifetime_revenue">Lifetime Revenue (&pound;)</th>
          </tr>
        </thead>
        <tbody id="custTableBody"></tbody>
      </table>
    </div>
    <div class="table-meta" id="tableMeta"></div>
  </div>

  <div class="footer">
    Architecture: UCI dataset &rarr; DuckDB (raw) &rarr; dbt (staging + marts + RFM segmentation) &rarr;
    Python/Plotly static site generator (systemd timer, hourly) &rarr; this static HTML page (client-side JS for search/filter/sort/date-grain, no server calls).
    Last generated: {{ generated_at }}
  </div>

<script>
  const ALL_CUSTOMERS = {{ customers_json|safe }};
  const TREND_DATA = {{ trend_json|safe }};
  const SEGMENT_COLORS = {
    "Champions": "#5B8DEF", "Loyal Customers": "#4CC9A0", "At Risk": "#E9A23B",
    "Needs Attention": "#B08BEF", "Lost": "#4A5568"
  };
  let sortKey = "lifetime_revenue";
  let sortDir = -1;

  function renderTable() {
    const q = document.getElementById('custSearch').value.trim().toLowerCase();
    const seg = document.getElementById('segFilter').value;
    const country = document.getElementById('countryFilter').value;
    let rows = ALL_CUSTOMERS.filter(r => {
      const matchesQ = !q || String(r.customer_id).includes(q) || String(r.country).toLowerCase().includes(q);
      const matchesSeg = !seg || r.customer_segment === seg;
      const matchesCountry = !country || r.country === country;
      return matchesQ && matchesSeg && matchesCountry;
    });
    rows.sort((a, b) => {
      const av = a[sortKey], bv = b[sortKey];
      if (typeof av === "number") return (av - bv) * sortDir;
      return String(av).localeCompare(String(bv)) * sortDir;
    });
    const shown = rows.slice(0, 300);
    const tbody = document.getElementById('custTableBody');
    tbody.innerHTML = shown.map(r => {
      const color = SEGMENT_COLORS[r.customer_segment] || "#5B8DEF";
      return `<tr>
        <td>${r.customer_id}</td>
        <td>${r.country}</td>
        <td><span class="segment-pill" style="background-color:${color}22; color:${color};">${r.customer_segment}</span></td>
        <td>${r.total_orders}</td>
        <td>&pound;${r.lifetime_revenue.toLocaleString()}</td>
      </tr>`;
    }).join("");
    document.getElementById('tableMeta').textContent =
      `Showing ${shown.length} of ${rows.length} matching customers (${ALL_CUSTOMERS.length} total)` +
      (rows.length > 300 ? " \u2014 refine your search to see more specific results" : "");
  }

  document.getElementById('custSearch').addEventListener('input', renderTable);
  document.getElementById('segFilter').addEventListener('change', renderTable);
  document.getElementById('countryFilter').addEventListener('change', renderTable);
  document.querySelectorAll('table.cust-table th').forEach(th => {
    th.addEventListener('click', () => {
      const key = th.getAttribute('data-key');
      if (sortKey === key) { sortDir *= -1; } else { sortKey = key; sortDir = 1; }
      renderTable();
    });
  });
  renderTable();

  const trendDiv = document.getElementById('trendChart');
  document.querySelectorAll('#grainToggle .toggle-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#grainToggle .toggle-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const grain = btn.getAttribute('data-grain');
      const data = TREND_DATA[grain];
      Plotly.restyle(trendDiv, { x: [data.x], y: [data.y] });
    });
  });

  document.querySelectorAll('#rangePresets .range-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#rangePresets .range-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const range = btn.getAttribute('data-range');
      if (range === 'all') {
        Plotly.relayout(trendDiv, { 'xaxis.autorange': true });
      } else {
        const days = parseInt(range, 10);
        const activeGrain = document.querySelector('#grainToggle .toggle-btn.active').getAttribute('data-grain');
        const xs = TREND_DATA[activeGrain].x;
        const lastDate = new Date(xs[xs.length - 1]);
        const startDate = new Date(lastDate);
        startDate.setDate(startDate.getDate() - days);
        Plotly.relayout(trendDiv, {
          'xaxis.range': [startDate.toISOString().slice(0, 10), xs[xs.length - 1]],
          'xaxis.autorange': false,
        });
      }
    });
  });
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
