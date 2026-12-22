import os
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from google import genai
from google.genai import types

def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Falta la variable de entorno GEMINI_API_KEY")

    client = genai.Client(api_key=api_key)
    ahora = datetime.now(ZoneInfo("Europe/Madrid"))
    fecha_str = ahora.strftime("%d/%m/%Y %H:%M")

    prompt = f"""
    Hoy es {fecha_str} (hora de España). Busca y resume las últimas noticias financieras, tendencias del mercado y movimientos más destacados del último día usando datos reales y actualizados.
    Devuelve EXCLUSIVAMENTE un objeto JSON válido (sin texto adicional ni bloques markdown ```json) con esta estructura exacta:
    {{
      "fecha": "{fecha_str}",
      "resumen_ejecutivo": ["viñeta 1", "viñeta 2", "viñeta 3", "viñeta 4", "viñeta 5"],
      "noticias": [
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}},
        {{"titulo": "...", "fuente": "...", "categoria": "...", "resumen": "...", "url": "https://..."}}
      ],
      "mercados": [
        {{"activo": "IBEX 35", "categoria": "Renta variable", "nivel": 0.0, "sufijo": " pts", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "Euro Stoxx 50", "categoria": "Renta variable", "nivel": 0.0, "sufijo": " pts", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "S&P 500", "categoria": "Renta variable", "nivel": 0.0, "sufijo": " pts", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "Nasdaq 100", "categoria": "Renta variable", "nivel": 0.0, "sufijo": " pts", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "MSCI Emerging Markets", "categoria": "Renta variable", "nivel": 0.0, "sufijo": " pts", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "Bono español 10A", "categoria": "Renta fija", "nivel": 0.0, "sufijo": "%", "varNum": 0.0, "variacion": "+0 pb", "lectura": "..."}},
        {{"activo": "Bund alemán 10A", "categoria": "Renta fija", "nivel": 0.0, "sufijo": "%", "varNum": 0.0, "variacion": "+0 pb", "lectura": "..."}},
        {{"activo": "Treasury EE. UU. 10A", "categoria": "Renta fija", "nivel": 0.0, "sufijo": "%", "varNum": 0.0, "variacion": "+0 pb", "lectura": "..."}},
        {{"activo": "EUR/USD", "categoria": "Materias primas", "nivel": 0.0, "sufijo": "", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "Brent", "categoria": "Materias primas", "nivel": 0.0, "sufijo": " $", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "Oro", "categoria": "Materias primas", "nivel": 0.0, "sufijo": " $", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "Bitcoin (BTC)", "categoria": "Criptoactivos", "nivel": 0.0, "sufijo": " $", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}},
        {{"activo": "Ethereum (ETH)", "categoria": "Criptoactivos", "nivel": 0.0, "sufijo": " $", "varNum": 0.0, "variacion": "+0,00%", "lectura": "..."}}
      ],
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
    Regla importante: "nivel" y "varNum" deben ser siempre números reales (sin comillas, sin símbolos de moneda ni %, usando punto decimal).
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[{"google_search": {}}],
            temperature=0.2,
        ),
    )

    texto = response.text.strip()
    texto = re.sub(r"^```(?:json)?\s*", "", texto)
    texto = re.sub(r"\s*```$", "", texto)

    datos = json.loads(texto)

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)

    print(f"data.json actualizado correctamente: {fecha_str}")

if __name__ == "__main__":
    main()