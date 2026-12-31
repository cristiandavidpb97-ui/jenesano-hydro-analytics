# Arquitectura y decisiones

```mermaid
flowchart LR
    A[IDEAM DHIME csv<br/>o CDC de la monografía] --> B[hydrology.py<br/>capping IQR · CDC · año típico]
    B --> C[energy.py<br/>regla de operación · simulación diaria]
    C --> D[finance.py<br/>flujo de caja 20 años · VPN/TIR/LCOE]
    D --> E[montecarlo.py<br/>10.000 casos]
    C & D & E --> F[plots.py · report.py<br/>PNG + PDF]
    C & D & E --> G[app/ Streamlit<br/>6 páginas]
    Y[config/params.yaml] -.-> B & C & D & E
    T[tests/ · CI] -.valida.-> C & D
```

## Decisiones

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Supuestos en YAML | Constantes en el código | Trazabilidad en Git; una sola fuente para pipeline, tests y app |
| Serie diaria reconstruida desde la CDC cuando falta el archivo del IDEAM | Fallar si no hay archivo | El repo público no debe redistribuir datos del IDEAM; todo corre igual y la app avisa la fuente |
| Réplica del Excel línea por línea | Modelo financiero "simplificado" | Permite validar al peso y defender cada cifra con la monografía |
| Multiplicadores en `FinanceParams` | Funciones separadas para tornado y Monte Carlo | Una sola función `cash_flow` para todo; menos código, menos errores |
| Monte Carlo con triangulares | Normales | Solo se conocen mínimo, típico y máximo; la triangular no inventa colas |
| Techo de energía +10 % | ±20 % simétrico | Límite físico de 47,6 kW × 8.760 h |
| Streamlit + Plotly | Dash, Power BI | Gratis, en Python, despliegue en un clic en Streamlit Community Cloud |
| reportlab para el PDF | LaTeX, docx | Sin dependencias del sistema; corre en CI |

## Cómo extender

- Otra estación: cambia `site`, `hydrology` y `plant` en el YAML y coloca el CSV del IDEAM en `data/raw/`.
- Otra tecnología de turbina: reemplaza `turbine_curve` (q, η) por la curva del fabricante.
- Tarifas dinámicas: sustituye `price_self_generation` por una serie anual en `finance.py` (`price = tarifa[t] · inflación`).
