import numpy as np, pandas as pd, plotly.express as px, streamlit as st

FACTORY={"Lot's O' Nuts":["Nutty Crunch","Fudge Mallows","Scrumdiddly"],"Wicked Choccy's":["Milk Chocolate","Triple Dazzle"],
"Sugar Shack":["Laffy Taffy","SweeTARTS","Nerds","Fun Dip","Fizzy"],"Secret Factory":["Gobstopper","Wallpaper","Wonka Gum"],"The Other Factory":["Hair Toffee","Kazookles"]}
ABBR=dict(zip("Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,District of Columbia,Florida,Georgia,Hawaii,Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming".split(","),
"AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()))

def date(v):
    if isinstance(v,str): return pd.to_datetime(v,format="%d-%m-%Y",errors="coerce")
    if pd.isna(v): return pd.NaT
    return pd.Timestamp(v.year,v.day,v.month) if v.day<=12 else pd.Timestamp(v)  # Excel swapped day/month

def load(path="Nassau_Candy_Distributor.xlsx"):
    d=pd.read_excel(path)
    for c in ["Order Date","Ship Date"]: d[c]=d[c].map(date)
    d=d.dropna(subset=["Order Date","Ship Date","State/Province"])
    d["Raw Days"]=(d["Ship Date"]-d["Order Date"]).dt.days
    d=d[d["Raw Days"]>=0].copy()
    # Assumption: ship years carry a fixed offset (904 / 1269 / 1634 days)
    d["Lead Time"]=d["Raw Days"]-np.select([d["Raw Days"]<1000,d["Raw Days"]<1500],[904,1269],1634)
    d["Factory"]=d["Product Name"].map(lambda p: next((f for f,k in FACTORY.items() if any(x in p for x in k)),"Unknown"))
    d["State/Province"]=d["State/Province"].str.strip()
    return d

def routes(d,limit,level="State/Province",min_n=10):
    g=d.assign(Late=d["Lead Time"]>limit).groupby(["Factory",level]).agg(Shipments=("Order ID","nunique"),Avg=("Lead Time","mean"),Std=("Lead Time","std"),Delay=("Late","mean")).reset_index()
    g=g[g.Shipments>=min_n].copy()
    g["Delay"]*=100
    spread=g.Avg.max()-g.Avg.min()
    g["Score"]=100*(g.Avg.max()-g.Avg)/spread if spread else 100.0
    return g.sort_values("Score",ascending=False).round(2)

def main():
    st.set_page_config("Nassau Route Efficiency",layout="wide")
    st.title("Factory-to-Customer Route Efficiency")
    st.caption("Lead times are offset-corrected: the raw ship dates are 2.5–4.5 years after the order dates.")
    d=st.cache_data(load)()
    s=st.sidebar
    dr=s.date_input("Order date range",(d["Order Date"].min(),d["Order Date"].max()))
    if len(dr)==2: d=d[d["Order Date"].between(pd.Timestamp(dr[0]),pd.Timestamp(dr[1]))]
    for col in ["Region","State/Province","Ship Mode"]:
        pick=s.multiselect(col,sorted(d[col].unique()))
        if pick: d=d[d[col].isin(pick)]
    limit=s.slider("Delay threshold (days)",0,11,5)
    min_n=s.slider("Minimum orders per route",1,50,10)
    if d.empty: st.warning("No data for these filters."); return
    a,b,c=st.columns(3)
    a.metric("Orders",d["Order ID"].nunique()); b.metric("Avg lead time",f"{d['Lead Time'].mean():.2f} d"); c.metric("Delayed",f"{(d['Lead Time']>limit).mean():.1%}")
    t1,t2,t3,t4=st.tabs(["Routes","Map","Ship modes","Drill-down"])
    with t1:
        level=st.radio("Route level",["State/Province","Region"],horizontal=True)
        r=routes(d,limit,level,min_n)
        st.subheader("Top 10"); st.dataframe(r.head(10),hide_index=True)
        st.subheader("Bottom 10"); st.dataframe(r.tail(10).iloc[::-1],hide_index=True)
        if len(r): st.plotly_chart(px.bar(r,x=level,y="Avg",color="Factory",barmode="group",title="Average lead time by route"))
    with t2:
        g=d.groupby("State/Province").agg(Avg=("Lead Time","mean"),Orders=("Order ID","nunique")).reset_index()
        g["Code"]=g["State/Province"].map(ABBR)
        st.plotly_chart(px.choropleth(g,locations="Code",locationmode="USA-states",color="Avg",scope="usa",hover_name="State/Province",hover_data=["Orders"],color_continuous_scale="RdYlGn_r"))
        st.subheader("Bottlenecks: high volume and slower than average")
        st.dataframe(g[(g.Orders>=g.Orders.quantile(.75))&(g.Avg>d["Lead Time"].mean())].drop(columns="Code").sort_values("Avg",ascending=False),hide_index=True)
        st.plotly_chart(px.bar(d.groupby("Region",as_index=False)["Lead Time"].mean(),x="Region",y="Lead Time"))
    with t3:
        st.plotly_chart(px.box(d,x="Ship Mode",y="Lead Time"))
        st.dataframe(d.groupby("Ship Mode").agg(Lines=("Row ID","size"),Avg_Days=("Lead Time","mean"),Avg_Sales=("Sales","mean"),Avg_Cost=("Cost","mean"),Avg_Profit=("Gross Profit","mean")).round(2))
        st.caption("Cost is manufacturing cost; the data has no shipping cost.")
    with t4:
        state=st.selectbox("State",sorted(d["State/Province"].unique()))
        x=d[d["State/Province"]==state].sort_values("Order Date")
        st.dataframe(routes(x,limit,min_n=1),hide_index=True)
        st.dataframe(x[["Order ID","Order Date","Ship Mode","Factory","Product Name","Lead Time"]],hide_index=True)

if __name__=="__main__": main()
