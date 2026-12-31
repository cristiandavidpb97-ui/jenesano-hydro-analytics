# Preguntas de entrevista sobre este proyecto (con respuestas modelo)

Formato: pregunta → qué quiere medir el entrevistador → respuesta modelo (en español; en inglés abajo las 10 más
probables). Practica en voz alta; una buena respuesta dura 45–90 segundos.

## A. Negocio y contexto

**1. Cuéntame el proyecto en un minuto.**
Mide: síntesis y enfoque en resultados.
> Evalué si una microcentral de 50 kW sobre el río Jenesano es viable. Con 20 años de caudales diarios del IDEAM simulé
> la generación día a día (378 MWh/año, 86 % de factor de planta) y construí un flujo de caja a 20 años. Resultado: es
> viable solo como autogeneración colectiva con los incentivos de la Ley 1715 (VPN +184 M COP, TIR 18 % frente a un WACC
> de 15 %); sin incentivos el VPN es negativo. Lo entregué como pipeline en Python con pruebas, una app en Streamlit y un
> informe PDF automático.

**2. ¿Quién sería el usuario de esta herramienta y qué decisión toma con ella?**
> Un desarrollador o una alcaldía que evalúa pequeñas centrales. La decisión es invertir o no, y bajo qué esquema
> (autogeneración vs venta a la red). La app permite cambiar supuestos (inversión, tarifa, deuda) y ver si el VPN cambia de signo.

**3. ¿Cuál fue el hallazgo más importante?**
> Que el tamaño de la central no lo limita el río sino la norma: el río ofrece más de 6.000 MWh/año y la central usa el
> 6 %. Y que la viabilidad depende más de la tarifa y de los incentivos que de la ingeniería.

**4. ¿Qué harías distinto con más tiempo o datos?**
> Usar la serie diaria original (no la reconstruida desde la curva de duración) para medir con exactitud la duración de
> las paradas; conseguir cotizaciones reales de obra civil y turbina; y calibrar la demanda con medidores por usuario.

## B. Datos e hidrología

**5. ¿Cómo limpiaste los datos y por qué solo recortas los valores altos?**
Mide: criterio con datos, no solo técnica.
> Apliqué un capping por rango intercuartílico (Q3 + 1,5·IQR = 20,96 m³/s). Solo el 8 % de los días supera ese límite y
> son crecidas con error de medición; no afectan el diseño porque la central turbina como máximo 0,49 m³/s. Los caudales
> bajos son los que deciden el diseño y no se tocan. Resultado: la media baja de 7,7 a 6,5 m³/s, pero Q50 y Q95 no cambian.

**6. ¿Qué es la curva de duración de caudales y cómo se calcula en pandas/NumPy?**
> Es la probabilidad de que un caudal sea igualado o superado. Se ordena la serie de mayor a menor y a cada valor se le
> asigna su posición relativa; en código uso `np.percentile(serie, 100 − p)` para p de 0 a 100.

**7. ¿Por qué Q95 como caudal ecológico y qué pasaría con 0,55 m³/s (Resolución 865)?**
> Q95 es el caudal que el río mantiene el 95 % del tiempo; es el criterio hidrológico usual y el más defendible con datos.
> Con 0,55 m³/s la central pararía más días en estiaje y la energía baja; está en la página de escenarios de la app.

**8. ¿Qué diferencia hay entre promediar el "año típico" y simular los 5.663 días?**
> El año típico promedia los caudales de cada fecha y "suaviza" los días secos: al simular con él la energía da 417 MWh, un
> 10 % más que con la serie completa (378). Por eso la energía anual se calcula con la serie completa o con la CDC.

## C. Modelo de energía

**9. Explica la ecuación de potencia y cada término.**
> P = ρ·g·Q·H·η. ρ = 1.000 kg/m³, g = 9,81 m/s², Q = caudal turbinado (máximo 0,49 m³/s), H = altura neta (15 m brutos
> menos 1,29 m de pérdidas), η = turbina (0,81) × transmisión (0,97) × generador (0,92). Da 47,6 kW en bornes.

**10. ¿Por qué iteras para calcular la potencia?**
> Porque la eficiencia del generador depende de su carga (fracción de los 50 kW) y la carga depende de la potencia.
> Es un punto fijo: asumo η, calculo P, recalculo η con esa carga y repito; converge en pocas vueltas.

**11. ¿Qué es el factor de planta y por qué aquí es tan alto (86 %)?**
> Energía real / energía si operara a potencia nominal todo el año. Es alto porque la central toma una fracción pequeña
> del río: está a plena carga el 87 % del tiempo. Las hidroeléctricas colombianas promedian cerca del 60 %.

**12. ¿Por qué no una central más grande si el río lo permite?**
> Porque 50 kW es el límite de la clase "microcentral" (UPME/OLADE), que simplifica trámites y permite el esquema de
> autogeneración colectiva. Pasar a 100 kW implica más tubería, más inversión y otro marco regulatorio.

**13. ¿Cómo validaste que el código reproduce la monografía?**
> Con tests: 47,6 kW en bornes (±0,1), 378 MWh/año (±1 %), pérdidas de tubería 0,86 m, Q50 y Q95 de la CDC. Si una fórmula
> cambia, el test falla.

## D. Finanzas

**14. Describe el flujo de caja línea por línea.**
> Ingresos = energía × tarifa evitada, inflados al 5 %. OPEX = mantenimiento, seguros, operación, administración y una
> reposición mayor en el año 10. Resto depreciación e intereses para obtener la utilidad antes de impuestos; aplico
> compensación de pérdidas y la deducción especial de la Ley 1715; impuesto del 35 %. Al resultado neto le sumo la
> depreciación (no es caja) y le resto el abono a capital. Año 0: −inversión + crédito.

**15. ¿Cómo entran los incentivos de la Ley 1715 y cuánto valen?**
> Tres efectos: no se paga IVA sobre la inversión (−168 M COP), depreciación acelerada del 33 % (adelanta el escudo
> fiscal) y deducción del 50 % de la inversión contra la renta durante 15 años. Juntos mueven el VPN de −108 M a +184 M.

**16. VPN, TIR y LCOE: ¿cuándo usas cada uno?**
> VPN responde "¿crea valor al costo de capital?" y permite comparar proyectos de distinto tamaño. TIR es la tasa que hace
> VPN = 0, útil para comparar con el WACC pero engañosa con flujos no convencionales. LCOE es el costo por kWh a lo largo de
> la vida útil, ideal para comparar con la tarifa: aquí 603 COP/kWh frente a 749 de tarifa evitada.

**17. ¿Cómo calculaste el WACC?**
> 60 % capital propio al 18,18 % (TES a 10 años 13,18 % + prima de 5 %) y 40 % deuda al 16 % con escudo fiscal del 35 %
> (10,4 %). Ponderado: 15,07 %.

**18. ¿Por qué el escenario de venta a la red no es viable?**
> Porque el precio de contratos del mercado regulado (327 COP/kWh) es menos de la mitad de la tarifa evitada (749). La
> autogeneración vale lo que el usuario deja de pagar a la red.

**19. ¿Cómo replicaste el Excel en Python y cómo sabes que está bien?**
> Leí las fórmulas celda por celda, las escribí como operaciones vectorizadas y recalculé el libro con LibreOffice para
> tener valores de referencia. Los tests exigen igualdad al peso en VPN, TIR, B/C, paybacks, LCOE e inversión de equilibrio.

## E. Riesgo

**20. ¿Qué es un análisis tornado y qué mostró?**
> Mover una variable a la vez a su rango y ver el VPN. Energía y tarifa son las más influyentes (±350 M), luego inversión
> (−255 M si sube 20 %); inflación, WACC y OPEX pesan menos.

**21. Explica el Monte Carlo: distribuciones, resultado e interpretación.**
> 10.000 casos sorteando energía, tarifa, inversión, OPEX, inflación y WACC de distribuciones triangulares con los rangos
> del análisis de sensibilidad. P(VPN ≥ 0) ≈ 60 % con incentivos. Interpretación: el proyecto es viable en el caso base
> pero con riesgo relevante; conviene cerrar primero la incertidumbre de la inversión con cotizaciones.

**22. ¿Por qué limitaste la energía a +10 % en el Monte Carlo?**
> Techo físico: 47,6 kW las 8.760 horas son 417 MWh. La central ya está a plena carga el 87 % del tiempo; un año húmedo
> no agrega energía, pero un año seco puede quitar un 31 %.

**23. ¿Qué es la correlación de Spearman y para qué la usas aquí?**
> Correlación de rangos, robusta a relaciones no lineales. La uso para ordenar qué entrada explica más la variación del
> VPN en el Monte Carlo (sensibilidad global, complementa al tornado).

## F. Ingeniería de software y datos

**24. ¿Por qué separar configuración (YAML) de código?**
> Para cambiar supuestos sin tocar código, versionar cada cambio en Git y que tests, pipeline y app lean la misma fuente.

**25. ¿Qué significa "vectorizado" y por qué importa?**
> Operar sobre arreglos completos con NumPy en lugar de bucles en Python. Con 5.663 días da igual; con millones de filas es
> la diferencia entre segundos y horas, y es como trabajan pandas y Spark.

**26. ¿Cómo funciona la app de Streamlit y cómo evitas recalcular todo en cada clic?**
> Streamlit reejecuta el script completo en cada interacción. Con `@st.cache_data` guardo los resultados de funciones
> puras (cargar datos, Monte Carlo por n y semilla) y solo se recalculan cuando cambian sus argumentos.

**27. ¿Qué hace tu CI?**
> En cada push instala dependencias, corre `ruff` (estilo), `pytest` (19 pruebas) y un pipeline corto; sube el PDF como
> artefacto. Si algo falla, el commit queda en rojo.

**28. ¿Qué harías para llevar esto a producción para muchos sitios?**
> Parametrizar la estación y el sitio, cargar las series del IDEAM con la API de datos.gov.co, guardar resultados en una
> base (PostgreSQL), orquestar con una tarea programada (GitHub Actions o Airflow) y servir la app detrás de un login.

**29. ¿Qué parte del código no escribiste tú y cómo lo manejas?**
> Usé asistencia de IA para la estructura del paquete, la app y las pruebas, a partir de mi monografía y mi modelo en
> Excel. Lo revisé línea a línea, lo validé contra mis resultados y documenté la división en `WHAT_I_BUILT.md`. Sé
> explicar cada función.

**30. ¿Qué aprendiste de datos con este proyecto?**
> Que la limpieza debe responder al problema (recortar solo lo que no afecta la decisión), que un modelo sin pruebas no
> es confiable, y que la comunicación (app, PDF, un hallazgo claro) vale tanto como el cálculo.

## Top 10 in English (practice out loud)

1. **Walk me through the project.** → "I turned my thesis into a data product: a Python pipeline that takes 20 years of
   daily streamflow, simulates a 50 kW run-of-river plant day by day and evaluates a 20-year cash flow with and without
   Colombia's renewable-energy incentives. The plant is viable only under self-generation with incentives: NPV +184 M COP,
   IRR 18 % vs a 15 % WACC."
2. **How did you clean the data?** → "IQR capping on the high tail only; floods carry measurement error and don't affect a
   design that turbines at most 0.49 m³/s. Low flows drive the design, so I never touch them."
3. **What is a flow-duration curve?** → "The probability that a flow is equalled or exceeded; `np.percentile(series, 100 − p)`."
4. **Explain the power equation.** → "P = ρ·g·Q·H·η; 47.6 kW at the generator terminals with the design flow and 13.7 m net head."
5. **Why is the plant factor so high?** → "The plant takes a small share of the river and runs at full load 87 % of the time."
6. **How do incentives work?** → "VAT exclusion, 33 % accelerated depreciation and a 50 % special deduction; together they
   move NPV from −108 M to +184 M COP."
7. **NPV vs IRR vs LCOE?** → "Value at the cost of capital; the rate that zeroes NPV; cost per kWh to compare with the tariff."
8. **What did the Monte Carlo show?** → "About 60 % probability of a positive NPV; energy and tariff explain most of the variance."
9. **How did you validate the code?** → "19 pytest tests pin every result to the thesis and to the recalculated Excel model, to the peso."
10. **What would you do next?** → "Use the raw daily series, get real civil-works quotes, store results in PostgreSQL and schedule the pipeline."
