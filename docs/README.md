# Documentación de GeoLab Suite v3.0

Índice de la documentación técnica. El punto de entrada del proyecto es el
[`README.md`](../README.md) de la raíz.

| Documento | Contenido |
|-----------|-----------|
| [`formulas.md`](formulas.md) | Fórmulas implementadas, variables, unidades, condiciones de validez y referencias normativas. |
| [`arquitectura.md`](arquitectura.md) | Capas, estructura de archivos, estado de sesión, flujo de cálculo, gráficas y PDF. |
| [`auditoria.md`](auditoria.md) | Hallazgos de la revisión, correcciones aplicadas y evidencia de cada una. |
| [`seguridad.md`](seguridad.md) | Modelo de amenazas, controles, resultados reales de Bandit/pip-audit y riesgos residuales. |
| [`pruebas.md`](pruebas.md) | Estrategia de pruebas, resultados, cobertura por módulo y límites. |
| [`rendimiento.md`](rendimiento.md) | Método de medición y resultados locales del motor, las gráficas y el PDF. |
| [`instalacion.md`](instalacion.md) | Instalación en Windows/Linux, ejecución, CI y solución de problemas. |

## Estado verificado en esta revisión

- 270 pruebas aprobadas (217 unitarias, 53 de integración), 0 fallidas.
- Cobertura de ramas sobre `core/`: 93.26 % (umbral 90 %).
- Ruff: sin hallazgos; 69 archivos ya formateados.
- Bandit: 0 hallazgos sobre 5219 líneas.
- pip-audit: sin vulnerabilidades conocidas en `requirements.txt`.

Las cifras corresponden a la ejecución local registrada; no se extrapolan a otros
equipos ni a una ejecución de CI no observada.
