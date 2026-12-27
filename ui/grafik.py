"""Hisse Detay'ın mum grafiği. Plotly yalnızca bu sayfada yüklenir.

Eksenler sabittir: telefonda parmakla kaydırma grafiği değil sayfayı kaydırır; dönem, grafiğin üstündeki
düğmelerle seçilir. Lejant grafiğin üstünde HTML olarak durur, dar ekranda satır kırar.
"""

import pandas as pd
import plotly.graph_objects as go

from ui import tema
from ui.bicim import dolar, sayi, yuzde

YUKSEKLIK = 440
AYAR = {"displayModeBar": False, "scrollZoom": False, "responsive": True}
LEJANT = (
    '<div class="ui-lejant" aria-label="Grafik lejantı">'
    f'<span><i style="background:{tema.SMA5}"></i>5 günlük ortalama</span>'
    f'<span><i style="background:{tema.SMA200}"></i>200 günlük ortalama</span>'
    '<span><i class="yukari"></i>Alış</span><span><i class="asagi"></i>Çıkış</span></div>'
)


def _cizgi(seri: pd.Series, ad: str, renk: str) -> go.Scatter:
    return go.Scatter(x=seri.index, y=seri, mode="lines", name=ad, line=dict(color=renk, width=2),
                      hovertemplate=ad + ": %{y:,.2f}<extra></extra>")


def _isaret(noktalar: list[tuple], ad: str, sembol: str, renk: str) -> go.Scatter:
    """noktalar: (gün, y, üzerine gelince görünen metin)"""
    x, y, metin = zip(*noktalar) if noktalar else ((), (), ())
    return go.Scatter(x=x, y=y, mode="markers", name=ad, text=metin, hovertemplate="%{text}<extra></extra>",
                      marker=dict(symbol=sembol, size=13, color=renk, line=dict(color=tema.ZEMIN, width=2)))


def mum(df: pd.DataFrame, sma5: pd.Series, sma200: pd.Series, islemler: list[dict]) -> go.Figure:
    """df: gösterilecek dönemin OHLC tablosu; ortalamalar aynı günlerde. islemler: karne.ardisik_islemler."""
    pay = (df["High"].max() - df["Low"].min()) * 0.035
    alis = [(i["alis_tarihi"], df.at[i["alis_tarihi"], "Low"] - pay, f"Alış {dolar(i['alis'])} · skor {sayi(i['skor'], 1)}")
            for i in islemler if i.get("alis_tarihi") in df.index]
    cikis = [(i["satis_tarihi"], df.at[i["satis_tarihi"], "High"] + pay, f"Çıkış {dolar(i['satis'])} · net {yuzde(i['net'] * 100)}")
             for i in islemler if i.get("satis_tarihi") in df.index]
    fig = go.Figure([
        go.Candlestick(
            x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"], name="Fiyat", whiskerwidth=0,
            increasing=dict(line=dict(color=tema.ARTI, width=1), fillcolor=tema.ARTI),
            decreasing=dict(line=dict(color=tema.EKSI, width=1), fillcolor=tema.EKSI),
            text=[f"Açılış {sayi(o)} · En yüksek {sayi(h)}<br>En düşük {sayi(l)} · Kapanış {sayi(c)}"
                  for o, h, l, c in zip(df["Open"], df["High"], df["Low"], df["Close"])], hoverinfo="text"),
        _cizgi(sma200, "200 günlük ort.", tema.SMA200),
        _cizgi(sma5, "5 günlük ort.", tema.SMA5),
        _isaret(alis, "Alış", "triangle-up", tema.VURGU_METIN),
        _isaret(cikis, "Çıkış", "triangle-down", tema.METIN),
    ])
    yazi = dict(family=tema.YAZI, size=12, color=tema.METIN_2)
    fig.update_layout(
        height=YUKSEKLIK, margin=dict(l=4, r=4, t=8, b=4), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=yazi, separators=",.", showlegend=False, hovermode="x unified", dragmode=False,
        hoverlabel=dict(bgcolor=tema.KART_2, bordercolor=tema.CIZGI_GUCLU, font={**yazi, "color": tema.METIN}),
    )
    kapali = pd.bdate_range(df.index[0], df.index[-1]).difference(df.index)     # tatiller boşluk bırakmasın
    fig.update_xaxes(
        rangebreaks=[dict(bounds=["sat", "mon"]), dict(values=list(kapali))], rangeslider_visible=False, fixedrange=True,
        showgrid=False, automargin=True, linecolor=tema.CIZGI, tickfont=dict(size=11, color=tema.METIN_3), nticks=6, hoverformat="%d.%m.%Y",
        tickformatstops=[dict(dtickrange=[None, "M1"], value="%d.%m"), dict(dtickrange=["M1", None], value="%m.%Y")],
    )
    fig.update_yaxes(side="right", fixedrange=True, gridcolor=tema.IZGARA, zeroline=False, nticks=6, automargin=True,
                     tickfont=dict(size=11, color=tema.METIN_3), tickformat=",.0f" if df["Close"].iloc[-1] >= 100 else ",.2f")
    return fig
