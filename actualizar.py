import os
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
import yfinance as yf
from google import genai
from google.genai import types


def fetch_yf_quote(symbol):
    """Devuelve (ultimo, anterior) usando yfinance o (None, None) si falla."""
    try:
        hist = yf.Ticker(symbol).history(period="7d")
        if hist is None or hist.empty or "Close" not in hist:
            return None, None
        closes = hist["Close"].dropna()
        if len(closes) >= 2:
            return float(closes.iloc[-1]), float(closes.iloc[-2])
        if len(closes) == 1:
            val = float(closes.iloc[-1])
            return val, val
    except Exception as e:
        print(f"Aviso yfinance {symbol}: {e}")
    return None, None


def fetch_coingecko_eur():
    """Devuelve precios y variación real 24h en EUR desde CoinGecko."""
    headers = {"User-Agent": "ResumenFinancieroBot/1.0"}
    url = "https://api.coingecko.com/api/v3/simple/price"
    params = {"ids": "bitcoin,ethereum", "vs_currencies": "eur", "include_24hr_change": "true"}
    try:
        res = requests.get(url, params=params, headers=headers, timeout=10)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        print(f"Aviso CoinGecko: {e}")
        return {}


def fmt_pct(pct):
    sign = "+" if pct > 0 else ""
    return f"{sign}{pct:.2f}%".replace(".", ",")


def fmt_pb(pb):
    sign = "+" if pb > 0 else ""
    return f"{sign}{pb:.0f} pb"


def collect_real_markets():
    """Recoge cotizaciones y variaciones reales 1D."""
    # EUR/USD para convertir materias primas a euros
    eurusd_last, eurusd_prev = fetch_yf_quote("EURUSD=X")
    fx = eurusd_last if eurusd_last and eurusd_last > 0 else 1.08

    # Índices, ETF emergentes, Treasury 10A, materias primas
    specs = [
        ("IBEX 35", "^IBEX", "Renta variable", " pts", "BME:IBEX", ["ibex", "espana", "bolsa espanola", "banca", "santander"]),
        ("Euro Stoxx 50", "^STOXX50E", "Renta variable", " pts", "INDEX:SX5E", ["euro stoxx", "eurozona", "europa", "bce"]),
        ("S&P 500", "^GSPC", "Renta variable", " pts", "SP:SPX", ["s&p", "wall street", "ee. uu.", "eeuu", "bolsa"]),
        ("Nasdaq 100", "^NDX", "Renta variable", " pts", "NASDAQ:NDX", ["nasdaq", "tecnolog", "ia", "semiconductores", "wall street"]),
        ("MSCI Emerging Markets", "EEM", "Renta variable", " $", "AMEX:EEM", ["emergentes", "msci", "china", "india", "latinoamerica"]),
        ("Treasury EE. UU. 10A", "^TNX", "Renta fija", "%", "TVC:US10Y", ["treasury", "bono", "renta fija", "fed", "pce", "tipos"]),
    ]

    results = {}

    for name, yf_sym, cat, suf, tv_sym, kws in specs:
        last, prev = fetch_yf_quote(yf_sym)
        if last is None:
            continue
        if yf_sym == "^TNX":
            if last > 20:
                last /= 10.0
                prev /= 10.0
            pb = (last - prev) * 100.0
            results[name] = {
                "activo": name, "simbolo": yf_sym, "categoria": cat,
                "nivel": round(last, 2), "sufijo": suf,
                "varNum": round(pb / 100.0, 2), "variacion": fmt_pb(pb),
                "tvSymbol": tv_sym, "keywords": kws,
                "lectura": ""
            }
        else:
            pct = ((last - prev) / prev) * 100.0 if prev else 0.0
            results[name] = {
                "activo": name, "simbolo": yf_sym, "categoria": cat,
                "nivel": round(last, 2), "sufijo": suf,
                "varNum": round(pct, 2), "variacion": fmt_pct(pct),
                "tvSymbol": tv_sym, "keywords": kws,
                "lectura": ""
            }

    # EUR/USD
    if eurusd_last is not None:
        pct = ((eurusd_last - eurusd_prev) / eurusd_prev) * 100.0 if eurusd_prev else 0.0
        results["EUR/USD"] = {
            "activo": "EUR/USD", "simbolo": "EURUSD=X", "categoria": "Materias primas",
            "nivel": round(eurusd_last, 4), "sufijo": "",
            "varNum": round(pct, 2), "variacion": fmt_pct(pct),
            "tvSymbol": "FX:EURUSD", "keywords": ["eur/usd", "euro", "dolar", "divisas", "bce", "fed"],
            "lectura": ""
        }

    # Materias primas convertidas a EUROS
    for name, yf_sym, tv_sym, kws in [
        ("Brent", "BZ=F", "TVC:UKOIL", ["brent", "petroleo", "crudo", "opep", "opec", "energia"]),
        ("Oro", "GC=F", "TVC:GOLD", ["oro", "gold", "refugio", "metales"]),
    ]:
        last_usd, prev_usd = fetch_yf_quote(yf_sym)
        if last_usd is not None:
            last_eur = last_usd / fx
            pct = ((last_usd - prev_usd) / prev_usd) * 100.0 if prev_usd else 0.0
            results[name] = {
                "activo": name, "simbolo": yf_sym, "categoria": "Materias primas",
                "nivel": round(last_eur, 2), "sufijo": " €",
                "varNum": round(pct, 2), "variacion": fmt_pct(pct),
                "tvSymbol": tv_sym, "keywords": kws,
                "lectura": f"Convertido a euros (equiv. {last_usd:.2f} $)."
            }

    # Criptomonedas en EUROS (CoinGecko con fallback a yfinance)
    cg = fetch_coingecko_eur()
    for name, cg_id, yf_sym, tv_sym, kws in [
        ("Bitcoin (BTC)", "bitcoin", "BTC-EUR", "BINANCE:BTCEUR", ["bitcoin", "btc", "cripto"]),
        ("Ethereum (ETH)", "ethereum", "ETH-EUR", "BINANCE:ETHEUR", ["ethereum", "eth", "ether", "cripto"]),
    ]:
        if cg_id in cg and isinstance(cg[cg_id].get("eur"), (int, float)):
            price = float(cg[cg_id]["eur"])
            chg = float(cg[cg_id].get("eur_24h_change") or 0.0)
            results[name] = {
                "activo": name, "simbolo": yf_sym, "categoria": "Criptoactivos",
                "nivel": round(price, 2), "sufijo": " €",
                "varNum": round(chg, 2), "variacion": fmt_pct(chg),
                "tvSymbol": tv_sym, "coingeckoId": cg_id, "keywords": kws,
                "lectura": ""
            }
        else:
            last, prev = fetch_yf_quote(yf_sym)
            if last is not None:
                pct = ((last - prev) / prev) * 100.0 if prev else 0.0
                results[name] = {
                    "activo": name, "simbolo": yf_sym, "categoria": "Criptoactivos",
                    "nivel": round(last, 2), "sufijo": " €",
                    "varNum": round(pct, 2), "variacion": fmt_pct(pct),
                    "tvSymbol": tv_sym, "coingeckoId": cg_id, "keywords": kws,
                    "lectura": ""
                }

    return results


def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Falta la variable de entorno GEMINI_API_KEY")

    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    fecha_str = ahora.strftime("%d/%m/%Y %H:%M")
    edicion = "Mañana (09:00 CET)" if ahora.hour < 15 else "Noche (21:00 CET)"

    # 1. Recopilar precios reales y variaciones 1D con APIs financieras
    reales = collect_real_markets()
    resumen_precios = "\n".join(
        f"- {v['activo']}: {v['nivel']}{v['sufijo']} (Var. 1D: {v['variacion']})"
        for v in reales.values()
    )

    # 2. Pedir a Gemini las noticias, análisis macro/sectorial y los 2 bonos europeos
    client = genai.Client(api_key=api_key)
    prompt = f"""
    Hoy es {fecha_str} (hora de España, edición: {edicion}).
    Estos son los datos REALES ya verificados de cierre/24h (úsalos tal cual, sin alterarlos):
    {resumen_precios}

    Busca en Google:
    1. La rentabilidad actual (%) y variación diaria en puntos básicos (pb) del Bono español 10A y del Bund alemán 10A.
    2. Las 6 noticias financieras más destacadas de hoy relacionadas con bolsas, bancos centrales, energía/Brent, tecnología/IA, cripto y banca/IBEX 35.

    Devuelve EXCLUSIVAMENTE un JSON válido (sin texto adicional ni bloques markdown) con esta estructura exacta:
    {{
      "bonos_europa": {{
        "Bono español 10A": {{"nivel": 3.0, "pb": 0}},
        "Bund alemán 10A": {{"nivel": 2.5, "pb": 0}}
      }},
      "resumen_ejecutivo": ["viñeta 1", "viñeta 2", "viñeta 3", "viñeta 4", "viñeta 5"],
      "noticias": [
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}}
      ],
      "lecturas": {{
        "IBEX 35": "...",
        "Euro Stoxx 50": "...",
        "S&P 500": "...",
        "Nasdaq 100": "...",
        "MSCI Emerging Markets": "...",
        "Bono español 10A": "...",
        "Bund alemán 10A": "...",
        "Treasury EE. UU. 10A": "...",
        "EUR/USD": "...",
        "Brent": "...",
        "Oro": "...",
        "Bitcoin (BTC)": "...",
        "Ethereum (ETH)": "..."
      }},
      "macro": {{
        "espana_euro": "...",
        "eeuu": "...",
        "emergentes": "...",
        "global": "..."
      }},
      "areas_clave": {{
        "cripto": "...",
        "materias_primas_divisas": "...",
        "ma_ipos": "...",
        "finanzas_personales_espana": "..."
      }},
      "sectores": [
        {{"sector": "Banca comercial y de inversión", "comportamiento": "...", "claves": "..."}},
        {{"sector": "Seguros y reaseguros", "comportamiento": "...", "claves": "..."}},
        {{"sector": "Gestión de activos y fondos", "comportamiento": "...", "claves": "..."}},
        {{"sector": "Tecnología e inteligencia artificial", "comportamiento": "...", "claves": "..."}},
        {{"sector": "Energía y renovables", "comportamiento": "...", "claves": "..."}},
        {{"sector": "Inmobiliario (SOCIMIs y REITs)", "comportamiento": "...", "claves": "..."}}
      ],
      "regiones": {{
        "espana_euro": "...",
        "eeuu": "...",
        "emergentes": "...",
        "global": "..."
      }}
    }}
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[{"google_search": {}}],
            temperature=0.1,
        ),
    )

    texto = response.text.strip()
    texto = re.sub(r"^```(?:json)?\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto)
    gemini_data = json.loads(texto)

    # Añadir los 2 bonos europeos devueltos por Gemini
    bonos_eu = gemini_data.get("bonos_europa", {})
    for name, sym, tv_sym, kws in [
        ("Bono español 10A", "ES10Y", "TVC:ES10Y", ["bono espanol", "espana", "prima de riesgo", "renta fija", "deuda"]),
        ("Bund alemán 10A", "DE10Y", "TVC:DE10Y", ["bund", "alemania", "renta fija", "bce", "deuda"]),
    ]:
        info = bonos_eu.get(name) or {}
        if isinstance(info.get("nivel"), (int, float)):
            pb = float(info.get("pb") or 0)
            reales[name] = {
                "activo": name, "simbolo": sym, "categoria": "Renta fija",
                "nivel": round(float(info["nivel"]), 2), "sufijo": "%",
                "varNum": round(pb / 100.0, 2), "variacion": fmt_pb(pb),
                "tvSymbol": tv_sym, "keywords": kws, "lectura": ""
            }

    # Inyectar las lecturas de Gemini sin tocar los números reales
    lecturas = gemini_data.get("lecturas", {})
    ordered_names = [
        "IBEX 35", "Euro Stoxx 50", "S&P 500", "Nasdaq 100", "MSCI Emerging Markets",
        "Bono español 10A", "Bund alemán 10A", "Treasury EE. UU. 10A",
        "EUR/USD", "Brent", "Oro", "Bitcoin (BTC)", "Ethereum (ETH)"
    ]

    mercados_final = []
    for name in ordered_names:
        if name in reales:
            item = reales[name]
            extra_lectura = lecturas.get(name, "").strip()
            if extra_lectura:
                item["lectura"] = f"{item['lectura']} {extra_lectura}".strip()
            mercados_final.append(item)

    datos_final = {
        "fecha": fecha_str,
        "edicion": edicion,
        "resumen_ejecutivo": gemini_data.get("resumen_ejecutivo", []),
        "noticias": gemini_data.get("noticias", []),
        "mercados": mercados_final,
        "macro": gemini_data.get("macro", {}),
        "areas_clave": gemini_data.get("areas_clave", {}),
        "sectores": gemini_data.get("sectores", []),
        "regiones": gemini_data.get("regiones", {}),
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(datos_final, f, ensure_ascii=False, indent=2)

    print(f"data.json actualizado correctamente ({edicion}): {fecha_str}")


if __name__ == "__main__":
    main()