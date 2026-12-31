# Guía en español: qué hace cada archivo y por qué

Esta guía está pensada para que estudies el repositorio **en orden** y puedas explicar cada pieza como tuya. Léela con
el código abierto al lado. Tiempo estimado de estudio: 6–8 horas repartidas en una semana.

## 0. Mapa mental (5 minutos)

```
datos IDEAM ──► hydrology.py ──► curva de duración (CDC), año típico, estadísticas
                                        │
                                        ▼
                                 energy.py ──► potencia día a día, energía anual, estados, balance mensual
                                        │  (E_bruta = 377,77 MWh)
                                        ▼
                                finance.py ──► flujo de caja 20 años, VPN, TIR, LCOE, tornado
                                        │
                                        ▼
                              montecarlo.py ──► distribución del VPN, P(VPN ≥ 0)
                                        │
                        ┌───────────────┴───────────────┐
                        ▼                               ▼
                 plots.py + report.py              app/ (Streamlit)
                 figuras PNG + PDF                 páginas interactivas
```

Todo se controla desde `config/params.yaml`. Si cambias un número allí, cambia en el pipeline, en los tests y en la app.

## 1. `config/params.yaml` — los supuestos (30 min)

Es un archivo YAML: pares `clave: valor` con sangría. Python lo lee con `yaml.safe_load` y lo convierte en un
diccionario anidado: `params["plant"]["design_flow_m3s"]` devuelve `0.49`.

Por qué está separado del código: en una empresa, el analista cambia supuestos (precios, tasas) sin tocar código, y el
historial de Git muestra **qué supuesto cambió y cuándo**. Esta separación "código/configuración" es una pregunta
frecuente de entrevista.

Ejercicio: cambia `inflation` a `0.07`, corre `python scripts/run_pipeline.py --mc-runs 300` y observa el VPN.

## 2. `src/jenesano/hydrology.py` — hidrología (1 h)

| Función | Qué hace | Por qué |
|---|---|---|
| `_read_semicolon_csv` | Lee CSV con `;` y coma decimal | Es el formato de Excel en español; `pandas` necesita saberlo |
| `load_fdc`, `load_typical_year`, `load_summary` | Cargan los tres CSV de la monografía | Son los datos "derivados" que ya calculaste |
| `load_raw_daily` | Lee la descarga del DHIME buscando columnas que contengan "fecha" y "valor" | El IDEAM cambia nombres de columnas; buscar por palabra clave evita que el código se rompa |
| `resample_daily_from_fdc` | Crea una serie diaria sintética sorteando percentiles de la CDC | Permite que todo funcione sin el archivo original; conserva la distribución, no la secuencia |
| `iqr_capping` | Recorta valores > Q3 + 1,5·IQR | Igual que en la monografía: las crecidas tienen error de medición y no afectan el diseño; los caudales bajos sí, y no se tocan |
| `flow_duration_curve` | `np.percentile(serie, 100 − p)` para p = 0…100 | La CDC es la probabilidad de **igualar o superar** un caudal: por eso se invierte el percentil |
| `exceedance_flow` | Interpola Q_p | Q50, Q70, Q95 salen de aquí |
| `typical_year`, `monthly_stats`, `describe` | Agregaciones con `groupby` | Lo que un analista hace todos los días: agrupar y resumir |

Concepto clave para entrevista: **`attrs`** del `Series` guarda metadatos (`source`) para que la app diga de dónde
salió la serie. Es una forma barata de trazabilidad.

## 3. `src/jenesano/energy.py` — energía (1,5 h)

`PlantParams` es un `@dataclass`: una clase que solo guarda datos con valores por defecto. `from_params` la construye
desde el YAML. Las "propiedades" (`@property`) calculan valores derivados, por ejemplo el caudal del río al que la
central para: `Q95 + 0,15·Q_d = 0,38 m³/s`.

`electrical_power_kw` es la función central. Léela línea por línea:

1. `available = Q − Q95` → lo que la ley permite turbinar.
2. `running = available ≥ 0,15·Q_d` → mínimo técnico de la Michell-Banki.
3. `qt = min(available, Q_d)` → la turbina no admite más que el caudal de diseño.
4. `hn = H_b − 0,23 − 1,06·(qt/Q_d)²` → las pérdidas crecen con el cuadrado del caudal (Darcy-Weisbach).
5. `hydraulic = ρ·g·qt·hn·η_t(q)·η_tr / 1000` → potencia en el eje del generador, en kW.
6. El **bucle** de 25 iteraciones: la eficiencia del generador depende de su carga `c = P/50`, y `P` depende de la
   eficiencia. Se resuelve por punto fijo: se asume una eficiencia, se calcula P, se corrige la eficiencia, y se repite.
   Converge en 3–4 vueltas.
7. `np.where(running, power, 0)` → días parados.

Todo está **vectorizado** con NumPy: en vez de un `for` por día, se opera sobre arreglos completos. Con 5.663 días es
instantáneo; con 50 millones de filas sería la diferencia entre segundos y horas. Pregunta típica de entrevista.

`simulate` arma el `DataFrame` diario y clasifica cada día en `full`, `partial`, `stopped` con `np.select`.
`annual_summary` saca la energía anual como **promedio diario × 365,25**: así no importa si faltan días en la serie.
`monthly_balance` compara generación con la demanda residencial del SUI.
`design_flow_sweep` repite la simulación para varios Q_d (es lo que respalda la Tabla 24 de la monografía).
`penstock_losses` implementa Colebrook-White por iteración y Darcy-Weisbach; el test comprueba 0,86 m de fricción.

## 4. `src/jenesano/finance.py` — finanzas (2 h, la parte que más preguntan)

`FinanceParams` guarda todos los supuestos financieros más cinco **multiplicadores** (`energy_mult`, `price_mult`,
`capex_mult`, `opex_mult`, `wacc_shift`) que valen 1 o 0 en el caso base. Gracias a ellos, el tornado y el Monte Carlo
reutilizan la misma función sin duplicar código.

`capex_breakdown`: suma capítulos → imprevistos (10 %) → inversión base → IVA (19 % sobre el 70 % gravado) → total sin
incentivos. Con Ley 1715 el IVA no se paga: total con incentivos = inversión base.

`loan_schedule`: crédito con cuota fija (`npf.pmt`, igual que `PMT` de Excel). Cada año: interés = saldo × tasa;
abono = cuota − interés.

`cash_flow`, año por año (lee el DataFrame que produce para seguirlo):

| Línea | Fórmula | Nota |
|---|---|---|
| Factor de inflación | (1 + i)^(t−1) | El año 1 está en pesos de hoy |
| Energía | E_bruta × disponibilidad (0,95) | 377,77 × 0,95 = 358,9 MWh |
| Ingresos | energía × 1000 × precio × inflación | 748,91 COP/kWh es la tarifa evitada (CU − Cv) |
| OPEX | mantenimiento 1,5 % + seguros 0,5 % de la inversión base + operación + administración + tasa de agua, todo inflado; reposición mayor (10 % de equipos) en el año 10 | |
| Depreciación | sin incentivos: lineal 20 años; con Ley 1715: 33,3 % anual (3 años) | Menos impuesto en los primeros años |
| Intereses | del cuadro del crédito | Van al estado de resultados |
| Utilidad antes de impuestos | ingresos − OPEX − depreciación − intereses (+ salvamento en el año 20) | |
| Pérdidas por compensar | si la utilidad es negativa se acumula y se descuenta en años con utilidad | Como lo permite el Estatuto Tributario |
| Deducción especial | Ley 1715 art. 11: 50 % de la inversión, hasta el 50 % de la renta líquida de cada año, durante 15 años | Se lleva un "saldo" que se consume |
| Impuesto | 35 % de la renta gravable | |
| Flujo neto | resultado neto + depreciación − abono a capital | La depreciación no es salida de caja; el abono sí |
| Año 0 | −inversión + crédito (40 %) | Lo que pone el inversionista es el 60 % |

`indicators`: VPN = flujo 0 + Σ flujo_t/(1+WACC)^t · TIR con `npf.irr` · B/C = VP(ingresos)/(inversión + VP(OPEX)) ·
payback por interpolación lineal en el año en que el acumulado cruza cero · **LCOE real**: inversión más OPEX en pesos
de hoy, descontados a la tasa real ((1+WACC)/(1+i) − 1), dividido entre la energía descontada. Es el "costo por kWh" que
se compara con la tarifa.

`breakeven_capex`: bisección sobre `capex_mult` hasta que el VPN sea cero. `tornado`: seis casos, los mismos del Excel.

Validación: `tests/test_finance.py` compara **al peso** con el Excel recalculado en LibreOffice. Si cambias una fórmula
y el test falla, sabes exactamente qué línea rompiste.

## 5. `src/jenesano/montecarlo.py` — riesgo (45 min)

`sample_inputs` sortea 10.000 combinaciones con distribuciones **triangulares** (mínimo, más probable, máximo), que son
las que se usan cuando solo se conoce el rango y el valor típico. `run` evalúa el flujo de caja para cada una.
`summary` da media, mediana, P5, P95 y la probabilidad de VPN ≥ 0. `input_importance` calcula la correlación de
Spearman entre cada entrada y el VPN: dice **qué variable explica más el riesgo** (energía y precio, luego inversión).

Decisión de modelado que debes poder defender: la energía tiene techo físico de +10 % porque la central ya está a plena
carga el 87 % del tiempo (47,6 kW × 8.760 h = 417 MWh); un año húmedo no genera más. En cambio puede caer 31 % en un
año seco.

## 6. `plots.py`, `report.py`, `scripts/run_pipeline.py` (30 min)

`plots.py` fija una paleta y un estilo (`plt.rcParams`) y define una función por figura; cada una recibe los datos y
devuelve la figura o la guarda. `report.py` arma el PDF con `reportlab` (tablas + imágenes). `run_pipeline.py` orquesta
todo en orden y escribe `outputs/results.json`; es el "punto de entrada" que correría una tarea programada.

## 7. `app/` — Streamlit (1 h)

- `common.py`: carga de datos con `@st.cache_data` (se calcula una vez y se reutiliza), paleta de Plotly, formateadores.
- `Home.py`: métricas de portada y enlaces.
- `pages/*.py`: Streamlit crea una página por archivo. Los **sliders del sidebar** cambian `PlantParams` o `FinanceParams`
  y toda la página se recalcula; así funciona el modelo reactivo de Streamlit (reejecuta el script de arriba abajo).
- `5_Escenarios.py`: separa los cambios "de central" (se vuelve a simular) de los "financieros".

Para publicarla gratis: sube el repo a GitHub → <https://share.streamlit.io> → "New app" → `app/Home.py`.

## 8. Tests y CI (30 min)

`pytest` ejecuta las funciones `test_*`. Cada `assert` compara contra la monografía o el Excel con una tolerancia
(`pytest.approx`). `.github/workflows/ci.yml` instala dependencias, corre `ruff` (estilo), los tests y un pipeline corto
en cada `push`; si algo falla, GitHub marca el commit en rojo. En una entrevista: "mis resultados están protegidos por
tests que fallan si cambio una fórmula sin querer".

## 9. Cómo contarlo en 60 segundos

> "Convertí mi tesis en un producto de datos: un pipeline en Python que toma 20 años de caudales del IDEAM, simula día a
> día una microcentral de 50 kW y evalúa un flujo de caja a 20 años con y sin incentivos de la Ley 1715. Repliqué mi modelo
> de Excel en Python y lo validé al peso con pruebas automáticas; agregué un Monte Carlo de 10.000 casos y una app en
> Streamlit para que cualquiera cambie supuestos y vea el VPN. El hallazgo: el proyecto solo es viable como autogeneración
> y con incentivos, y la energía y la tarifa son las variables que más mueven el resultado."
