# Fuentes revisadas para la tabla de la sección 2.1

Las fórmulas se transcriben de los PDF aportados por el autor. Se conservan
las convenciones de cada publicación; no se reconstruyen costes ausentes.

## Muñoz-Coreas y Thapliyal

- PDF `1p.pdf`, artículo de ACM JETC 14(3), 2018.
- Páginas 2 y 4: 2n+1 qubits.
- Página 11, ecuación (2): T = (7/2)n^2 + 21n - 28.
- Página 13, conclusión: el artículo afirma verificación formal del circuito.
  La tabla atribuye esa validación a la fuente; no se añade una afirmación
  de simulación o ejecución física.

## Sajadimanesh et al.

- PDF `2p.pdf`, IEEE Access 2024, DOI 10.1109/ACCESS.2024.3455997.
- Página 10, sección V.A: ambos diseños informan 3n/2+3 registros/qubits de
  arquitectura y excluyen las ancillas temporales de la comparación.
- Exacto: T = n^2/2 + 9n + 4. Aproximado: T = 2n + 24.
- El diseño aproximado omite propagación de acarreo en bloques seleccionados.
- Páginas 9--11: aplicaciones y pruebas de los circuitos de cuatro bits en
  IBM Montreal y Brisbane; la Fig. 8 incluye las variantes exacta y aproximada.
- La tabla informa el tipo de evaluación, sin atribuir éxito uniforme a
  las pruebas ruidosas del circuito exacto.

## Heavey

- PDF `a1(1).pdf`, Optimised T counts and active volume estimates for high-
  and low-level arithmetic subroutines, arXiv:2504.19626v2, 7 September 2026.
- Páginas 10 y 12: sección 4.1 y Tabla 2, T = (7/4)n^2 + (35/2)n + 14,
  ancho 3n para la raíz cuadrada no restauradora exacta.
- Página 22, Fig. 11: el resumen da 3n+1. Se informa la discrepancia y se
  conserva el valor de Tabla 2, sin reconciliarlo mediante una hipótesis.
- La validación del recurso de raíz cuadrada es analítica. El apéndice A.1
  enlaza simulación de bloques de bajo nivel; no se presenta como una prueba
  experimental del circuito completo de raíz cuadrada.

## Kupryianau y Niemiec

- PDF `electronics-15-02334.pdf`, Electronics 2026, 15, 2334;
  DOI 10.3390/electronics15112334.
- Página 15: ancho 2n+1.
- Páginas 19--20: fórmula T = (7/2)n^2 + 21n - 28 y Tabla 4(b), con
  valores 112, 224 y 364 para n=4,6,8, respectivamente.
- Sección 5.3: comprobación sin ruido; se presentan también modelos de ruido
  y pruebas en IBM Marrakesh. Las pruebas físicas incluyen n=4,6,8.
- El diseño es exacto; el ruido físico se distingue de aproximación aritmética.

## TT198

- Realización unitaria original ya validada en este proyecto: 10 qubits,
  84 T, entrada de seis bits, aproximación del LSB, comprobación exhaustiva
  y simulación con parámetros históricos de ruido del backend.

## SHA-256 de los PDF utilizados

- Muñoz-Coreas--Thapliyal: `1p.pdf`
  `3415f415e56e6c75c55c1d4832394ab3bb38d7da7c401d987026c788b14d9f79`
- Sajadimanesh et al.: `2p.pdf`
  `a1f7dc3f4dfc80f3960300998cbfdcf9c18ab50f7959624e8f0f8d45397981ee`
- Heavey: `a1(1).pdf`
  `aff8f30cd542282caa1ea89375dc81f5fdf3f48a11ac4ccab9519f515640389b`
- Kupryianau--Niemiec: `electronics-15-02334.pdf`
  `3b54415fdc6e235e51d49a0ed7e84b97712d84ab6343cb77a1d85a7e90b47aad`
